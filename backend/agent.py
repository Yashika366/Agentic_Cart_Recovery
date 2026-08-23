
import os
import json
from typing import Any, Dict, Optional

try:
    import requests
except ImportError:  
    requests = None

ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY")
ANTHROPIC_MODEL = "claude-sonnet-4-6"


PRICE_HESITATION_THRESHOLD = 2   
IDLE_WITH_CART_ACTION = "idle_nudge"
PRICE_HESITATION_ACTION = "discount_offer"
CHECKOUT_ABANDON_ACTION = "checkout_recovery"
CROSS_SELL_ACTION = "bundle_suggestion"

ACTION_LABELS = {
    IDLE_WITH_CART_ACTION: "Idle-with-cart nudge",
    PRICE_HESITATION_ACTION: "Price hesitation → discount offer",
    CHECKOUT_ABANDON_ACTION: "Checkout abandonment recovery",
    CROSS_SELL_ACTION: "Cross-sell bundle suggestion",
}


def _template_message(action: str, ctx: Dict[str, Any]) -> str:
    product = ctx.get("product_name", "your item")
    if action == IDLE_WITH_CART_ACTION:
        return f"Still thinking about {product}? It's waiting in your cart — complete your order in the next 10 minutes."
    if action == PRICE_HESITATION_ACTION:
        return f"We noticed you checked the price of {product} a couple of times — here's 10% off to help you decide: CODE SAVE10."
    if action == CHECKOUT_ABANDON_ACTION:
        return f"You were just one step away from getting {product}! Complete checkout now and get free priority shipping."
    if action == CROSS_SELL_ACTION:
        return f"Since you liked {product}, shoppers often pair it with a bundle offer — save 15% by adding a related item now."
    return "We're here if you need anything!"


def _reasoning(action: str, ctx: Dict[str, Any]) -> str:
    if action == IDLE_WITH_CART_ACTION:
        return (f"Session went idle for {ctx.get('idle_seconds', 'a while')}s with "
                f"{ctx.get('cart_size', 1)} item(s) still in cart — cart abandonment risk detected.")
    if action == PRICE_HESITATION_ACTION:
        return (f"User viewed the price of '{ctx.get('product_name')}' "
                f"{ctx.get('view_count')} times without adding to cart — signals price sensitivity, "
                f"not disinterest, so a discount is more effective than a generic nudge.")
    if action == CHECKOUT_ABANDON_ACTION:
        return "User reached the checkout page but did not complete payment — highest-intent drop-off point, so a stronger incentive (free shipping) is used instead of a discount to protect margin."
    if action == CROSS_SELL_ACTION:
        return f"User added '{ctx.get('product_name')}' to cart and browsed a related product — high-intent moment for a complementary upsell."
    return "Default fallback rule."


def _call_claude(action: str, ctx: Dict[str, Any]) -> Optional[str]:
    """Optionally enhance the message using Claude. Fails silently to template."""
    if not ANTHROPIC_API_KEY or requests is None:
        return None
    prompt = (
        f"You are a growth marketing assistant for an e-commerce checkout agent. "
        f"Write ONE short, warm, non-pushy message (max 30 words) for this situation: "
        f"action_type={action}, product={ctx.get('product_name')}, context={json.dumps(ctx)}. "
        f"Return ONLY the message text, no quotes, no preamble."
    )
    try:
        resp = requests.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": ANTHROPIC_API_KEY,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
            json={
                "model": ANTHROPIC_MODEL,
                "max_tokens": 100,
                "messages": [{"role": "user", "content": prompt}],
            },
            timeout=8,
        )
        resp.raise_for_status()
        data = resp.json()
        text = "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")
        return text.strip() or None
    except Exception:
        return None


def build_decision(action: str, ctx: Dict[str, Any]) -> Dict[str, Any]:
    message = _call_claude(action, ctx) or _template_message(action, ctx)
    return {
        "action": action,
        "label": ACTION_LABELS.get(action, action),
        "message": message,
        "reasoning": _reasoning(action, ctx),
        "context": ctx,
        "llm_enhanced": bool(ANTHROPIC_API_KEY),
    }


def evaluate(session: Dict[str, Any], event: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """
    Core agent policy. Called after every event is recorded.
    Returns a decision dict if the agent decides to act, else None.
    """
    etype = event["event_type"]
    payload = event["payload"]

    # Rule 1: checkout reached but abandoned
    if etype == "checkout_abandon":
        ctx = {"product_name": payload.get("product_name", "your cart"), "cart_size": len(session["cart"])}
        return build_decision(CHECKOUT_ABANDON_ACTION, ctx)

    # Rule 2: idle while cart has items
    if etype == "idle" and len(session["cart"]) > 0:
        ctx = {
            "idle_seconds": payload.get("idle_seconds", 10),
            "cart_size": len(session["cart"]),
            "product_name": session["cart"][-1]["name"] if session["cart"] else "your item",
        }
        return build_decision(IDLE_WITH_CART_ACTION, ctx)

    # Rule 3: repeated price views on the same product -> hesitation
    if etype == "view_price":
        product_id = payload.get("product_id")
        product_name = payload.get("product_name", "the item")
        views = session["price_views"].get(product_id, 0) + 1
        session["price_views"][product_id] = views
        if views >= PRICE_HESITATION_THRESHOLD:
            ctx = {"product_name": product_name, "view_count": views}
            return build_decision(PRICE_HESITATION_ACTION, ctx)
        return None

    # Rule 4: browsing a related product after already having something in cart -> cross-sell
    if etype == "view_product" and len(session["cart"]) > 0:
        ctx = {
            "product_name": session["cart"][-1]["name"],
            "browsed_product": payload.get("product_name"),
        }
        return build_decision(CROSS_SELL_ACTION, ctx)

    return None
