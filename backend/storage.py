
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
import itertools
import uuid

_sessions: Dict[str, Dict[str, Any]] = {}
_events: Dict[str, List[Dict[str, Any]]] = {}
_decisions: Dict[str, List[Dict[str, Any]]] = {}
_decision_counter = itertools.count(1)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def create_session(user_name: Optional[str] = None) -> Dict[str, Any]:
    session_id = str(uuid.uuid4())[:8]
    _sessions[session_id] = {
        "session_id": session_id,
        "user_name": user_name or "Guest",
        "created_at": _now(),
        "cart": [],
        "price_views": {},
        "reached_checkout": False,
        "last_action_at": _now(),
        "last_decision_action": None,
    }
    _events[session_id] = []
    _decisions[session_id] = []
    return _sessions[session_id]


def get_session(session_id: str) -> Optional[Dict[str, Any]]:
    return _sessions.get(session_id)


def add_event(session_id: str, event_type: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    event = {
        "event_type": event_type,
        "payload": payload,
        "timestamp": _now(),
    }
    _events.setdefault(session_id, []).append(event)
    if session_id in _sessions:
        _sessions[session_id]["last_action_at"] = event["timestamp"]
    return event


def get_events(session_id: str) -> List[Dict[str, Any]]:
    return _events.get(session_id, [])


def add_decision(session_id: str, decision: Dict[str, Any]) -> Dict[str, Any]:
    decision = dict(decision)
    decision["id"] = next(_decision_counter)
    decision["session_id"] = session_id
    decision["timestamp"] = _now()
    _decisions.setdefault(session_id, []).append(decision)
    if session_id in _sessions:
        _sessions[session_id]["last_decision_action"] = decision["action"]
    return decision


def get_decisions(session_id: str) -> List[Dict[str, Any]]:
    return _decisions.get(session_id, [])


def get_all_decisions() -> List[Dict[str, Any]]:
    all_decisions = [d for decisions in _decisions.values() for d in decisions]
    return sorted(all_decisions, key=lambda d: d["id"], reverse=True)


def reset_all() -> None:
    _sessions.clear()
    _events.clear()
    _decisions.clear()
