/**
 * chat.js – AI chat interface logic.
 * Sends messages to the Gemini agent, displays responses with tool-call traces.
 */
import { Agent, escapeHtml, isLoggedIn, getUser, logout } from "./api.js";
import { refreshCart, showToast } from "./cart.js";

// Guard: redirect to login if not authenticated
if (!isLoggedIn()) {
  window.location.href = "/login.html";
}

// ── State ─────────────────────────────────────────
let chatHistory  = [];   // [{role, content}]
let isWaiting    = false;

// ── DOM refs ──────────────────────────────────────
const messagesEl  = document.getElementById("chat-messages");
const inputEl     = document.getElementById("chat-input");
const sendBtn     = document.getElementById("send-btn");
const welcomeEl   = document.getElementById("chat-welcome");
const userNameEl  = document.getElementById("user-name-display");
const userDietEl  = document.getElementById("user-diet-display");
const userInitEl  = document.getElementById("user-initials");

// ── Init ──────────────────────────────────────────
const user = getUser();
if (user) {
  if (userNameEl) userNameEl.textContent = user.name || "User";
  if (userDietEl) userDietEl.textContent = user.diet || "nonveg";
  if (userInitEl) userInitEl.textContent = (user.name || "U")[0].toUpperCase();
  updateDietBadge(user.diet);
}

function updateDietBadge(diet) {
  const badge = document.getElementById("diet-badge");
  if (!badge) return;
  const icons = { veg: "🌿", nonveg: "🍗", jain: "🕉️", eggetarian: "🥚" };
  badge.textContent = `${icons[diet] || ""} ${diet}`;
}

// ── Send message ──────────────────────────────────
async function sendMessage(text) {
  text = text?.trim();
  if (!text || isWaiting) return;

  // Hide welcome screen
  if (welcomeEl) welcomeEl.style.display = "none";

  // Send prior history (excluding the message we're sending right now)
  const priorHistory = chatHistory.slice(-20);

  // Add user message to UI and local history
  appendMessage("user", text);
  chatHistory.push({ role: "user", content: text });

  // Clear input
  if (inputEl) { inputEl.value = ""; inputEl.style.height = "auto"; }

  // Show typing indicator
  const typingId = showTyping();
  isWaiting = true;
  if (sendBtn) sendBtn.disabled = true;

  try {
    const result = await Agent.chat(text, priorHistory);

    removeTyping(typingId);

    // Add assistant response to UI
    appendMessage("assistant", result.response, result.tool_calls || []);

    // Update history with assistant reply
    chatHistory.push({ role: "assistant", content: result.response });

    // Refresh cart in case agent added items
    await refreshCart();

  } catch (err) {
    removeTyping(typingId);
    appendMessage("assistant", `❌ Sorry, something went wrong: ${err.message}`, []);
    showToast(err.message, "error");
  } finally {
    isWaiting = false;
    if (sendBtn) sendBtn.disabled = false;
    if (inputEl) inputEl.focus();
  }
}

// ── Render functions ──────────────────────────────
function appendMessage(role, text, toolCalls = []) {
  const wrapper = document.createElement("div");
  wrapper.className = `message ${role}`;

  const avatar = document.createElement("div");
  avatar.className = "msg-avatar";
  avatar.textContent = role === "user" ? (user?.name?.[0] || "U") : "🧞";

  const bubble = document.createElement("div");
  bubble.className = "msg-bubble";
  bubble.innerHTML = formatMarkdown(text);

  // Tool call trace (escaped safely because summaries contain untrusted dish/restaurant names)
  if (toolCalls.length > 0) {
    const trace = document.createElement("div");
    trace.className = "tool-trace";
    trace.innerHTML = toolCalls.map(tc => {
      const duration = typeof tc.duration_ms === "number" ? ` <span style="opacity:.65;">(${tc.duration_ms}ms)</span>` : "";
      return `
      <div class="tool-call">
        <span class="tool-icon">⚙️</span>
        <span class="tool-name">${escapeHtml(tc.tool)}</span>${duration}
        <span style="color:var(--text-muted);margin-left:4px;">— ${escapeHtml(tc.result_summary)}</span>
      </div>`;
    }).join("");
    bubble.appendChild(trace);
  }

  wrapper.appendChild(avatar);
  wrapper.appendChild(bubble);
  messagesEl.appendChild(wrapper);
  messagesEl.scrollTop = messagesEl.scrollHeight;
}

/** Convert basic markdown to HTML safely */
function formatMarkdown(text) {
  // Escape HTML first to prevent injection
  const escaped = text
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");

  return escaped
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/\*(.+?)\*/g, "<em>$1</em>")
    .replace(/`(.+?)`/g, "<code>$1</code>")
    .replace(/\n- /g, "\n• ")
    .replace(/\n/g, "<br>");
}

function showTyping() {
  const id = "typing-" + Date.now();
  const wrapper = document.createElement("div");
  wrapper.className = "message assistant";
  wrapper.id = id;

  const avatar = document.createElement("div");
  avatar.className = "msg-avatar";
  avatar.textContent = "🧞";

  const indicator = document.createElement("div");
  indicator.className = "typing-indicator";
  indicator.innerHTML = `
    <span class="typing-dot"></span>
    <span class="typing-dot"></span>
    <span class="typing-dot"></span>
  `;

  wrapper.appendChild(avatar);
  wrapper.appendChild(indicator);
  messagesEl.appendChild(wrapper);
  messagesEl.scrollTop = messagesEl.scrollHeight;
  return id;
}

function removeTyping(id) {
  document.getElementById(id)?.remove();
}

// ── Event listeners ───────────────────────────────
if (sendBtn) {
  sendBtn.addEventListener("click", () => sendMessage(inputEl?.value));
}

if (inputEl) {
  inputEl.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendMessage(inputEl.value);
    }
  });
  // Auto-resize textarea
  inputEl.addEventListener("input", () => {
    inputEl.style.height = "auto";
    inputEl.style.height = Math.min(inputEl.scrollHeight, 120) + "px";
  });
}

// Suggestion chips
document.querySelectorAll(".chip[data-msg]").forEach((chip) => {
  chip.addEventListener("click", () => sendMessage(chip.dataset.msg));
});

// New chat button (preserve welcome element instead of wiping it)
document.getElementById("btn-new-chat")?.addEventListener("click", () => {
  chatHistory = [];
  if (messagesEl) {
    messagesEl.innerHTML = "";
    if (welcomeEl) {
      welcomeEl.style.display = "flex";
      messagesEl.appendChild(welcomeEl);
    }
  }
});

// Browse restaurants nav
document.getElementById("btn-restaurants")?.addEventListener("click", () => {
  window.location.href = "/restaurants.html";
});

// Logout button
document.getElementById("btn-logout")?.addEventListener("click", logout);

// My orders nav
document.getElementById("btn-my-orders")?.addEventListener("click", () => {
  window.location.href = "/orders.html";
});

// Profile nav
document.getElementById("btn-profile")?.addEventListener("click", () => {
  window.location.href = "/profile.html";
});

// ── Load cart on page load ─────────────────────────
refreshCart();
