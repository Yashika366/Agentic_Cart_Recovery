const API_BASE = "http://localhost:8000/api";

let sessionId = null;
let products = [];
let cart = [];
let renderedDecisionIds = new Set();

const el = (id) => document.getElementById(id);

async function api(path, opts = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...opts,
  });
  if (!res.ok) throw new Error(`API error ${res.status} on ${path}`);
  return res.json();
}

async function init() {
  products = await api("/products");
  renderProducts();

  const session = await api("/session/start", {
    method: "POST",
    body: JSON.stringify({ user_name: "Demo Shopper" }),
  });
  sessionId = session.session_id;
  el("sessionPill").textContent = `session: ${sessionId}`;

  pollDecisions();
  setInterval(pollDecisions, 2000);
}

function renderProducts() {
  const wrap = el("products");
  wrap.innerHTML = "";
  products.forEach((p) => {
    const card = document.createElement("div");
    card.className = "product-card";
    card.innerHTML = `
      <div class="product-card__name">${p.name}</div>
      <div class="product-card__price">₹${p.price.toLocaleString("en-IN")}</div>
      <div class="product-card__row">
        <button class="btn" data-view="${p.id}">View price</button>
        <button class="btn btn--primary" data-add="${p.id}">Add to cart</button>
      </div>
    `;
    wrap.appendChild(card);
  });

  wrap.querySelectorAll("[data-view]").forEach((btn) =>
    btn.addEventListener("click", () => onViewPrice(btn.dataset.view))
  );
  wrap.querySelectorAll("[data-add]").forEach((btn) =>
    btn.addEventListener("click", () => onAddToCart(btn.dataset.add))
  );
}

function findProduct(id) {
  return products.find((p) => p.id === id);
}

async function sendEvent(event_type, payload = {}) {
  if (!sessionId) return;
  return api(`/session/${sessionId}/event`, {
    method: "POST",
    body: JSON.stringify({ event_type, payload }),
  });
}

async function onViewPrice(productId) {
  const p = findProduct(productId);

  // If shopper already has something else in cart and browses a different
  // product, that's a cross-sell moment — let the agent see it as browsing.
  const isDifferentFromCart = cart.length > 0 && !cart.some((c) => c.id === p.id);
  if (isDifferentFromCart) {
    await sendEvent("view_product", { product_id: p.id, product_name: p.name });
    await pollDecisions();
  }

  await sendEvent("view_price", { product_id: p.id, product_name: p.name });
  await pollDecisions();
}

async function onAddToCart(productId) {
  const p = findProduct(productId);
  cart.push(p);
  renderCart();
  await sendEvent("add_to_cart", { product_id: p.id, product_name: p.name });
  await pollDecisions();
}

async function onViewOtherProduct() {
  // Used implicitly: viewing a price on a product NOT in cart while cart has items
  // is treated server-side via the view_product rule when triggered explicitly.
}

function renderCart() {
  el("cartCount").textContent = `${cart.length} item${cart.length === 1 ? "" : "s"}`;
  const wrap = el("cartItems");
  if (cart.length === 0) {
    wrap.innerHTML = `<div class="cart-empty">Cart is empty</div>`;
  } else {
    wrap.innerHTML = cart
      .map((p) => `<div class="cart-item"><span>${p.name}</span><span>₹${p.price.toLocaleString("en-IN")}</span></div>`)
      .join("");
  }
  const total = cart.reduce((sum, p) => sum + p.price, 0);
  el("cartTotal").textContent = `Total: ₹${total.toLocaleString("en-IN")}`;
}

el("idleBtn").addEventListener("click", async () => {
  await sendEvent("idle", { idle_seconds: 12 });
  await pollDecisions();
});

el("checkoutBtn").addEventListener("click", async () => {
  if (cart.length === 0) return;
  const lastItem = cart[cart.length - 1];
  await sendEvent("checkout_abandon", { product_name: lastItem.name });
  await pollDecisions();
});

el("purchaseBtn").addEventListener("click", async () => {
  if (cart.length === 0) return;
  await sendEvent("purchase", {});
  cart = [];
  renderCart();
  await pollDecisions();
});

el("resetBtn").addEventListener("click", async () => {
  await api("/reset", { method: "POST" });
  cart = [];
  renderedDecisionIds = new Set();
  el("agentLog").innerHTML = `<div class="agent-log__empty">Waiting for shopper activity…</div>`;
  renderCart();
  const session = await api("/session/start", {
    method: "POST",
    body: JSON.stringify({ user_name: "Demo Shopper" }),
  });
  sessionId = session.session_id;
  el("sessionPill").textContent = `session: ${sessionId}`;
});

function timeAgo(iso) {
  const d = new Date(iso);
  return d.toLocaleTimeString();
}

async function pollDecisions() {
  let decisions;
  try {
    decisions = await api("/decisions");
  } catch (e) {
    return;
  }
  if (decisions.length === 0) return;

  const log = el("agentLog");
  const emptyMsg = log.querySelector(".agent-log__empty");
  if (emptyMsg) emptyMsg.remove();

  // decisions come back newest-first; render newest at top, skip already-rendered
  const newOnes = decisions.filter((d) => !renderedDecisionIds.has(d.id));
  newOnes
    .sort((a, b) => a.id - b.id) // insert oldest-of-the-new first so order feels natural
    .forEach((d) => {
      renderedDecisionIds.add(d.id);
      const card = document.createElement("div");
      card.className = "decision-card";
      card.dataset.action = d.action;
      card.innerHTML = `
        <div class="decision-card__top">
          <span class="decision-card__label">${d.label}</span>
          <span class="decision-card__time">${timeAgo(d.timestamp)}</span>
        </div>
        <div class="decision-card__message">${d.message}</div>
        <div class="decision-card__reasoning">reason: ${d.reasoning}</div>
      `;
      log.prepend(card);
    });
}

init();
