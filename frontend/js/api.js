/**
 * api.js – Centralised API client for Twiggy Genie frontend.
 * All backend calls go through this module.
 */

const API_BASE =
  window.API_BASE ||
  (window.location.protocol === "file:" ? "http://localhost:8000" : window.location.origin);

/** Safely escape untrusted text before inserting into HTML */
export function escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

/** Get the stored auth token */
function getToken() {
  return localStorage.getItem("tg_token");
}

/** Build headers including auth if available */
function headers(extra = {}) {
  const h = { "Content-Type": "application/json", ...extra };
  const token = getToken();
  if (token) h["Authorization"] = `Bearer ${token}`;
  return h;
}

/** Generic fetch wrapper with error handling */
async function request(method, path, body = null) {
  const opts = { method, headers: headers() };
  if (body !== null) opts.body = JSON.stringify(body);

  const res = await fetch(`${API_BASE}${path}`, opts);
  const data = await res.json().catch(() => ({}));

  if (!res.ok) {
    const msg = data.detail || data.error || `HTTP ${res.status}`;
    throw new Error(msg);
  }
  return data;
}

// ── Auth ──────────────────────────────────────────
export const Auth = {
  register: (payload) => request("POST", "/api/auth/register", payload),
  login:    (payload) => request("POST", "/api/auth/login", payload),
  logout:   ()        => request("POST", "/api/auth/logout"),
  me:       ()        => request("GET",  "/api/auth/me"),
};

// ── Profile ───────────────────────────────────────
export const Profile = {
  get:    ()        => request("GET",  "/api/profile"),
  update: (payload) => request("PUT",  "/api/profile", payload),
};

// ── Restaurants ───────────────────────────────────
export const Restaurants = {
  list: (params = {}) => {
    const qs = new URLSearchParams(
      Object.fromEntries(Object.entries(params).filter(([, v]) => v != null))
    ).toString();
    return request("GET", `/api/restaurants${qs ? "?" + qs : ""}`);
  },
  get:  (id) => request("GET", `/api/restaurants/${id}`),
  menu: (id, params = {}) => {
    const qs = new URLSearchParams(
      Object.fromEntries(Object.entries(params).filter(([, v]) => v != null))
    ).toString();
    return request("GET", `/api/restaurants/${id}/menu${qs ? "?" + qs : ""}`);
  },
};

// ── Dishes ────────────────────────────────────────
export const Dishes = {
  search: (params = {}) => {
    const qs = new URLSearchParams(
      Object.fromEntries(Object.entries(params).filter(([, v]) => v != null))
    ).toString();
    return request("GET", `/api/restaurants/dishes/search${qs ? "?" + qs : ""}`);
  },
};

// ── Cart ──────────────────────────────────────────
export const Cart = {
  get:    ()                        => request("GET",    "/api/cart"),
  add:    (dish_id, quantity = 1)   => request("POST",   "/api/cart/items", { dish_id, quantity }),
  update: (item_id, quantity)       => request("PATCH",  `/api/cart/items/${item_id}`, { quantity }),
  remove: (item_id)                 => request("DELETE", `/api/cart/items/${item_id}`),
  clear:  ()                        => request("DELETE", "/api/cart"),
};

// ── Orders ────────────────────────────────────────
export const Orders = {
  preview:  () => request("POST", "/api/orders/preview"),
  place:    (confirmation_id, confirm_high_value = false) =>
    request("POST", "/api/orders", { confirmation_id, confirm_high_value }),
  list:     () => request("GET",  "/api/orders"),
  get:      (id) => request("GET",  `/api/orders/${id}`),
  cancel:   (id) => request("POST", `/api/orders/${id}/cancel`),
  advance:  (id) => request("POST", `/api/orders/${id}/advance`),
};

// ── Agent ─────────────────────────────────────────
export const Agent = {
  chat: (message, history = []) =>
    request("POST", "/api/agent/chat", { message, history }),
};

// ── Helpers ───────────────────────────────────────
export function isLoggedIn() {
  return !!getToken();
}

export function logout() {
  localStorage.removeItem("tg_token");
  localStorage.removeItem("tg_user");
  window.location.href = "/login.html";
}

export function saveAuth(token, user) {
  localStorage.setItem("tg_token", token);
  localStorage.setItem("tg_user", JSON.stringify(user));
}

export function getUser() {
  try {
    return JSON.parse(localStorage.getItem("tg_user") || "null");
  } catch {
    return null;
  }
}
