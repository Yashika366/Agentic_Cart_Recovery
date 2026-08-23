
from typing import Any, Dict, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

import agent
import storage

app = FastAPI(title="Agentic Cart Recovery & Upsell Assistant")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # demo only — restrict in production
    allow_methods=["*"],
    allow_headers=["*"],
)

PRODUCTS = [
    {"id": "p1", "name": "Wireless Headphones", "price": 2499},
    {"id": "p2", "name": "Smart Fitness Band", "price": 1799},
    {"id": "p3", "name": "Mechanical Keyboard", "price": 3499},
    {"id": "p4", "name": "Portable Charger 20000mAh", "price": 999},
]


class StartSessionRequest(BaseModel):
    user_name: Optional[str] = None


class EventRequest(BaseModel):
    event_type: str  # view_product | view_price | add_to_cart | idle | checkout_abandon | purchase
    payload: Dict[str, Any] = {}


@app.get("/api/products")
def list_products():
    return PRODUCTS


@app.post("/api/session/start")
def start_session(req: StartSessionRequest):
    session = storage.create_session(req.user_name)
    return session


@app.get("/api/session/{session_id}")
def get_session(session_id: str):
    session = storage.get_session(session_id)
    if not session:
        raise HTTPException(404, "Session not found")
    return session


@app.post("/api/session/{session_id}/event")
def post_event(session_id: str, req: EventRequest):
    session = storage.get_session(session_id)
    if not session:
        raise HTTPException(404, "Session not found")

    # Mutate session state based on event type BEFORE running agent policy
    if req.event_type == "add_to_cart":
        product_id = req.payload.get("product_id")
        product = next((p for p in PRODUCTS if p["id"] == product_id), None)
        if product:
            session["cart"].append(product)
            session["reached_checkout"] = False
    elif req.event_type == "checkout_abandon":
        session["reached_checkout"] = True
    elif req.event_type == "purchase":
        session["cart"] = []
        session["reached_checkout"] = False

    event = storage.add_event(session_id, req.event_type, req.payload)

    decision = agent.evaluate(session, event)
    stored_decision = None
    if decision:
        stored_decision = storage.add_decision(session_id, decision)

    return {"event": event, "decision": stored_decision, "session": session}


@app.get("/api/session/{session_id}/events")
def get_events(session_id: str):
    return storage.get_events(session_id)


@app.get("/api/session/{session_id}/decisions")
def get_session_decisions(session_id: str):
    return storage.get_decisions(session_id)


@app.get("/api/decisions")
def get_all_decisions():
    """Powers the live 'Agent Activity' panel — all decisions across all sessions."""
    return storage.get_all_decisions()


@app.post("/api/reset")
def reset():
    storage.reset_all()
    return {"status": "reset"}


@app.get("/api/health")
def health():
    return {"status": "ok"}
