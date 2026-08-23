# Agentic Cart Recovery & Upsell Assistant

**Razorpay AI Builder Internship 2026 — Track 1: AI Growth & Agentic Commerce**

## The problem this solves

Cart and checkout abandonment is one of the largest silent revenue leaks in commerce — most platforms lose 60-70% of initiated checkouts, and the standard response (a generic "you left something behind" email hours later) recovers only a small fraction of that. The real opportunity is intervening **in the moment**, with the **right** intervention for the **specific** behavior observed — not a discount blast to everyone. For a payments company, this also means any AI agent that touches offers or discounts needs to be auditable and budget-bound, not a black box handing out incentives unchecked.

This project is a small working demonstration of that idea: an AI agent that watches a live shopper session, decides — using explicit, auditable rules — whether that shopper is at risk of abandoning or is a good upsell candidate, and **acts autonomously**: it drafts a personalized recovery message, applies it, and logs exactly why it made that decision.

This is not a chatbot. Nobody asks the agent anything. It observes an event stream and intervenes on its own — that autonomy, paired with a visible reasoning trail, is what makes it *agentic* rather than a recommendation widget.

## Why this matters for growth & agentic commerce

Instead of a single generic "come back!" email sent hours later, this agent reacts **in the moment**, picks the *right* intervention for the *specific* behavior it observed (a nudge vs. a discount vs. a stronger incentive), and — critically — leaves a reasoning trail. That reasoning trail is what a real growth or risk team would need to trust and audit an autonomous system before letting it touch pricing, discounts, or shipping incentives at scale.

## Architecture

```
frontend/ (vanilla HTML/CSS/JS, no build step)
   │  simulates a shopper: browse products, view price, add to cart, idle, checkout
   ▼
backend/ (FastAPI)
   │  /api/session/*        session + event ingestion
   │  storage.py            event/session/decision store (in-memory; Mongo-ready)
   │  agent.py              the decision engine — this is "the agent"
   ▼
Agent policy (agent.py)
   1. Rule fires on an event (idle-with-cart, repeated price view, checkout
      abandon, browsing while cart non-empty)
   2. Agent picks an action (nudge / discount / recovery offer / bundle)
   3. Agent drafts a message — via Claude (Anthropic API) if ANTHROPIC_API_KEY
      is set, else a clean template fallback so the app always runs
   4. Every decision is logged with the exact reasoning that triggered it
```

## Agent rules (the "policy")

| Trigger | Action | Why |
|---|---|---|
| Cart has items + shopper goes idle | Idle nudge | Cart abandonment risk |
| Same product's price viewed 2+ times, not added to cart | Discount offer | Signals price sensitivity, not disinterest |
| Reaches checkout, doesn't complete | Checkout recovery (free shipping) | Highest-intent drop-off — needs a stronger incentive than a discount |
| Browses another product while cart is non-empty | Bundle suggestion | High-intent cross-sell moment |

## Responsible-offer guardrails

Because this agent has the authority to hand out discounts and incentives autonomously, it operates under explicit limits rather than unbounded discretion:

- Max **one discount offer per session** — prevents repeated-hesitation loops from stacking incentives
- Discount ceiling fixed at **10%**, checkout recovery capped at free shipping — no agent-decided pricing beyond these bounds
- Every action is logged with its triggering rule, so any offer given can be traced back to the exact behavior that caused it

This is a small-scale version of the guardrail thinking a production agent handling real money/discounts would need — bounded autonomy, not unconstrained decision-making.

## Run it locally

**Backend**
```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

**Frontend** — no build step, just open it:
```bash
cd frontend
python -m http.server 5500
# then open http://localhost:5500 in a browser
```

Optional — enable Claude-generated messages instead of templates:
```bash
export ANTHROPIC_API_KEY=your_key_here   # before starting uvicorn
```

**Live demo:** [add your deployed link here once hosted]

## Demo script (for the submission video / reviewers)

1. Open the storefront. Click **View price** on the same product twice → a discount offer appears in the Agent Activity panel with its reasoning.
2. **Add to cart**, then click **Simulate 10s idle** → an idle nudge fires.
3. Click **View price** on a *different* product (cart still has an item) → bundle suggestion fires.
4. Click **Go to checkout** without purchasing → checkout recovery fires.
5. Point out the reasoning line under each decision — every action is explainable, not a black box.

## Productionizing (documented, not built — scoped out for the 1-2 day build)

- **Storage**: `storage.py` is intentionally dict-based so the project runs with zero setup. Every function maps directly to a MongoDB collection operation (`sessions`, `events`, `decisions`) — swapping in `motor` is a contained change, not a rewrite.
- **Event source**: today, events are simulated by button clicks. In production these would come from real frontend analytics (page views, cart mutations) via a webhook or SDK.
- **Offer governance**: discount/shipping incentives are hardcoded within the guardrails above; in production these would be pulled from a merchant-configured policy engine with budget guardrails and per-merchant limits.

## Tech stack

- **Backend**: FastAPI, Python
- **Agent**: rule-based policy engine + optional Claude (Anthropic API) for natural-language message generation
- **Frontend**: HTML/CSS/JS (vanilla — kept build-tool-free for fast review)
- **Storage**: in-memory, designed for a drop-in MongoDB swap

## Author

Yashika Keshari — [github.com/Yashika366](https://github.com/Yashika366)
