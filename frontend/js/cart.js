/**
 * cart.js – Live cart panel logic.
 * Updates the right-side cart panel in real time.
 */
import { Cart, Orders, escapeHtml } from "./api.js";

let _cartData = null;
let _onCartUpdate = null;

export function onCartUpdate(fn) { _onCartUpdate = fn; }

export async function refreshCart() {
  try {
    _cartData = await Cart.get();
    renderCart(_cartData);
    return _cartData;
  } catch (e) {
    console.warn("Cart refresh failed:", e.message);
    return null;
  }
}

function renderCart(cart) {
  const panel    = document.getElementById("cart-items");
  const emptyEl  = document.getElementById("cart-empty");
  const footer   = document.getElementById("cart-footer");
  const countEl  = document.getElementById("cart-count");

  if (!panel) return;

  if (!cart || !cart.items || cart.items.length === 0) {
    panel.innerHTML = "";
    if (emptyEl) emptyEl.style.display = "flex";
    if (footer)  footer.style.display  = "none";
    if (countEl) countEl.textContent   = "0";
    return;
  }

  if (emptyEl) emptyEl.style.display = "none";
  if (footer)  footer.style.display  = "flex";
  if (countEl) countEl.textContent   = cart.item_count;

  panel.innerHTML = cart.items.map((item) => `
    <div class="cart-item" data-id="${item.id}">
      <span class="veg-dot ${escapeHtml(item.veg_type)}" title="${escapeHtml(item.veg_type)}"></span>
      <div class="cart-item-info">
        <div class="cart-item-name" title="${escapeHtml(item.dish_name)}">${escapeHtml(item.dish_name)}</div>
        <div class="cart-item-meta">${escapeHtml(item.restaurant_name || "")}</div>
        <div class="cart-item-qty">
          <button class="qty-btn" onclick="window._cartDecrement(${item.id}, ${item.quantity})">−</button>
          <span>${item.quantity}</span>
          <button class="qty-btn" onclick="window._cartIncrement(${item.id}, ${item.quantity})">+</button>
        </div>
      </div>
      <div class="cart-item-price">₹${item.total_price}</div>
    </div>
  `).join("");

  // Totals
  const subtotalEl  = document.getElementById("cart-subtotal");
  const deliveryEl  = document.getElementById("cart-delivery");
  const totalEl     = document.getElementById("cart-total");
  const restaurantEl = document.getElementById("cart-restaurant");

  if (subtotalEl)   subtotalEl.textContent   = `₹${cart.subtotal}`;
  if (deliveryEl)   deliveryEl.textContent   = cart.delivery_charge > 0 ? `₹${cart.delivery_charge}` : "Free";
  if (totalEl)      totalEl.textContent      = `₹${cart.total}`;
  if (restaurantEl) restaurantEl.textContent = cart.restaurant_name || "";

  if (_onCartUpdate) _onCartUpdate(cart);
}

// Quantity controls exposed to inline onclick
window._cartIncrement = async (itemId, currentQty) => {
  try {
    await Cart.update(itemId, currentQty + 1);
    await refreshCart();
  } catch (e) { showToast(e.message, "error"); }
};

window._cartDecrement = async (itemId, currentQty) => {
  try {
    if (currentQty <= 1) {
      await Cart.remove(itemId);
    } else {
      await Cart.update(itemId, currentQty - 1);
    }
    await refreshCart();
  } catch (e) { showToast(e.message, "error"); }
};

// ── Preview order ─────────────────────────────────
const previewBtn = document.getElementById("btn-preview");
if (previewBtn) {
  previewBtn.addEventListener("click", async () => {
    previewBtn.disabled = true;
    previewBtn.innerHTML = '<span class="spinner"></span>';
    try {
      const preview = await Orders.preview();
      window._currentPreview = preview;
      showPreviewModal(preview);
    } catch (e) {
      showToast(e.message, "error");
    } finally {
      previewBtn.disabled = false;
      previewBtn.textContent = "🧾 Preview Order";
    }
  });
}

// ── Clear cart ─────────────────────────────────────
const clearBtn = document.getElementById("btn-clear-cart");
if (clearBtn) {
  clearBtn.addEventListener("click", async () => {
    if (!confirm("Clear your cart?")) return;
    try {
      await Cart.clear();
      await refreshCart();
      showToast("Cart cleared.", "info");
    } catch (e) {
      showToast(e.message, "error");
    }
  });
}

// ── Preview modal ─────────────────────────────────
function showPreviewModal(preview) {
  const modal = document.getElementById("preview-modal");
  const body  = document.getElementById("preview-body");
  if (!modal || !body) return;

  const issues = [...(preview.dietary_issues || []), ...(preview.allergen_issues || [])];
  const issuesHtml = issues.length
    ? `<div class="alert alert-warning">⚠️ ${escapeHtml(issues.join(" "))}</div>`
    : `<div class="alert alert-success">✅ All dietary and allergen checks passed.</div>`;

  const highValueBlock = preview.needs_extra_confirmation
    ? `<div class="alert alert-warning" style="margin-top:10px;">
        ⚠️ This order exceeds ₹2,000.
        <label style="display:flex;align-items:center;gap:8px;margin-top:6px;cursor:pointer;">
          <input type="checkbox" id="confirm-high-value-checkbox">
          <span>I explicitly confirm placing this high-value order (₹${preview.total}).</span>
        </label>
      </div>`
    : "";

  body.innerHTML = `
    <h3 style="margin-bottom:12px">🧾 Order Preview</h3>
    <p><strong>Restaurant:</strong> ${escapeHtml(preview.restaurant_name || "N/A")}</p>
    <p><strong>Estimated delivery:</strong> ${preview.estimated_delivery_minutes ?? "N/A"} min</p>
    <p><strong>Total:</strong> ₹${preview.total}</p>
    ${issuesHtml}
    ${highValueBlock}
    <div style="margin-top:12px;">
      <strong>Items:</strong>
      <ul style="padding-left:18px;margin-top:6px;">
        ${(preview.cart?.items || []).map(i =>
          `<li>${escapeHtml(i.dish_name)} × ${i.quantity} — ₹${i.total_price}</li>`
        ).join("")}
      </ul>
    </div>
    <p style="font-size:0.75rem;color:var(--text-muted);margin-top:12px;">
      Confirmation ID expires at ${new Date(preview.confirmation_expires_at).toLocaleTimeString()}
    </p>
  `;

  modal.style.display = "flex";
}

// ── Place order from modal ─────────────────────────
const placeBtn = document.getElementById("btn-place-order");
if (placeBtn) {
  placeBtn.addEventListener("click", async () => {
    const preview = window._currentPreview;
    if (!preview?.confirmation_id) {
      showToast("No valid preview. Please preview first.", "error");
      return;
    }
    const hvCheckbox = document.getElementById("confirm-high-value-checkbox");
    if (preview.needs_extra_confirmation && (!hvCheckbox || !hvCheckbox.checked)) {
      showToast("Please check the high-value confirmation box for orders over ₹2,000.", "warning");
      return;
    }
    placeBtn.disabled = true;
    placeBtn.innerHTML = '<span class="spinner"></span> Placing…';
    try {
      const order = await Orders.place(preview.confirmation_id, Boolean(hvCheckbox?.checked));
      closeModal();
      await refreshCart();
      showToast(`🎉 Order #${order.id} placed! ETA: ${order.estimated_delivery_minutes} min`, "success");
      window._currentPreview = null;
    } catch (e) {
      showToast(e.message, "error");
    } finally {
      placeBtn.disabled = false;
      placeBtn.textContent = "✅ Confirm & Place Order";
    }
  });
}

function closeModal() {
  const modal = document.getElementById("preview-modal");
  if (modal) modal.style.display = "none";
}

document.getElementById("modal-close")?.addEventListener("click", closeModal);
document.getElementById("preview-modal")?.addEventListener("click", (e) => {
  if (e.target.id === "preview-modal") closeModal();
});

// ── Toast (re-exported for other modules) ─────────
export function showToast(msg, type = "info") {
  let container = document.querySelector(".toast-container");
  if (!container) {
    container = document.createElement("div");
    container.className = "toast-container";
    document.body.appendChild(container);
  }
  const toast = document.createElement("div");
  toast.className = `toast ${type}`;
  const icons = { success: "✅", error: "❌", info: "ℹ️", warning: "⚠️" };
  toast.innerHTML = `${icons[type] || ""} ${escapeHtml(msg)}`;
  container.appendChild(toast);
  setTimeout(() => toast.remove(), 4000);
}
