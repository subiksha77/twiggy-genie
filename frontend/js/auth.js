/**
 * auth.js – Handles login and register form submissions.
 */
import { Auth, saveAuth, isLoggedIn } from "./api.js";

// If already logged in, go to main app
if (isLoggedIn() && !window.location.pathname.includes("profile")) {
  window.location.href = "/index.html";
}

// ── Toast helper ──────────────────────────────────
function showError(el, msg) {
  if (el) { el.textContent = msg; el.style.display = "block"; }
}

function hideError(el) {
  if (el) { el.style.display = "none"; el.textContent = ""; }
}

// ── Login form ────────────────────────────────────
const loginForm = document.getElementById("login-form");
if (loginForm) {
  loginForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const errorEl = document.getElementById("login-error");
    hideError(errorEl);

    const btn = loginForm.querySelector("button[type=submit]");
    btn.disabled = true;
    btn.innerHTML = '<span class="spinner"></span> Logging in…';

    try {
      const data = await Auth.login({
        email: loginForm.email.value.trim(),
        password: loginForm.password.value,
      });
      saveAuth(data.access_token, data.user);
      window.location.href = "/index.html";
    } catch (err) {
      showError(errorEl, err.message);
      btn.disabled = false;
      btn.textContent = "Login";
    }
  });
}

// ── Register form ─────────────────────────────────
const registerForm = document.getElementById("register-form");
if (registerForm) {
  registerForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const errorEl = document.getElementById("register-error");
    hideError(errorEl);

    const password = registerForm.password.value;
    const confirm  = registerForm.confirm_password.value;
    if (password !== confirm) {
      showError(errorEl, "Passwords do not match.");
      return;
    }

    const btn = registerForm.querySelector("button[type=submit]");
    btn.disabled = true;
    btn.innerHTML = '<span class="spinner"></span> Creating account…';

    // Parse allergens
    const allergenStr = registerForm.allergens?.value || "";
    const allergens = allergenStr
      .split(",")
      .map((a) => a.trim().toLowerCase())
      .filter(Boolean);

    try {
      const data = await Auth.register({
        name:            registerForm.user_name.value.trim(),
        email:           registerForm.email.value.trim(),
        password,
        city:            registerForm.city.value,
        diet:            registerForm.diet.value,
        allergens,
        default_budget:  parseFloat(registerForm.budget?.value || "500"),
        delivery_address: registerForm.delivery_address?.value?.trim() || null,
      });
      saveAuth(data.access_token, data.user);
      window.location.href = "/index.html";
    } catch (err) {
      showError(errorEl, err.message);
      btn.disabled = false;
      btn.textContent = "Create Account";
    }
  });
}
