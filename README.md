# Twiggy Genie – AI-Powered Food Ordering Agent

An AI-powered food ordering assistant that helps users discover restaurants, explore menus, manage carts, and place orders through natural-language conversations — while enforcing strict dietary, allergen, budget, and prompt-injection safety rules.

Built for the **India AI Open Round 2 – AI Engineer Challenge**, Twiggy Genie combines Google Gemini tool calling, the official Python MCP SDK (Streamable HTTP), and a FastAPI commerce backend.

**GitHub:** https://github.com/subiksha77/twiggy-genie

---

## Verified status (last verification run)

| Area | Result |
|---|---|
| Pytest suite | **77 passed, 0 failed** |
| MCP SDK integration | Official Python MCP SDK v2 (`MCPServer`), Streamable HTTP at `/mcp` |
| MCP tools | All 8 discovered and invoked successfully over a live HTTP session |
| MCP auth | 401 without a valid Bearer token |
| MCP user isolation | Other users receive "Order not found." for their orders |
| Gemini live tool calling | **Not verified** — the configured API key returns HTTP 401 (invalid/revoked) |
| Offline REST evaluation | 38/40 intents pass (95%), 0 constraint violations |
| The 2 failing intents | I006/I039 depend on restaurant **R077**, the only Hyderabad "Biryani" restaurant, which is **closed** in the official dataset (status left unchanged) |

> Do not treat any row as more verified than shown. Gemini live calls and MCP Inspector GUI screenshots were not captured in this session.

---

## Features

- **AI-Powered Food Discovery** — natural-language restaurant and dish search via Gemini function/tool calling.
- **Personalized Recommendations** — uses user diet, allergens, city, and budget.
- **Restaurant Search & Filters** — city, cuisine, vegetarian, price, rating, delivery ETA, dietary restrictions.
- **Menu Exploration** — per-restaurant menus filtered by the user's dietary and allergen profile.
- **Live Cart** — server-calculated prices and totals.
- **Order Preview & Confirmation** — time-limited, single-use `confirmation_id`.
- **Order Tracking & Cancellation** — full lifecycle with status history.
- **Eight MCP Tools** — exposed through an authenticated `/mcp` Streamable HTTP endpoint.
- **Authentication** — registration, login, JWT, bcrypt password hashing, per-user cart/order isolation.
- **Safety Guardrails** — dietary restrictions, allergen exclusion, ₹2,000 extra confirmation, prompt-injection protection.
- **Evaluation Framework** — 40 intents plus a pytest suite.

---

## Technology Stack

| Component | Technology |
|---|---|
| Backend | Python, FastAPI |
| AI Model | Google Gemini (`google-genai` and legacy `google-generativeai` supported) |
| AI Tool Calling | Gemini function calling |
| MCP | Official Python MCP SDK (v2 `MCPServer`, Streamable HTTP) |
| Database | SQLite by default (PostgreSQL via `DATABASE_URL`) |
| Validation | Pydantic |
| Auth | JWT (python-jose), bcrypt |
| Frontend | HTML, CSS, JavaScript (static, served by FastAPI) |
| Testing | pytest, pytest-asyncio |

---

## Architecture

```text
 User / Browser
      |
      v
 Frontend (HTML/JS, served by FastAPI)
      |
      |  REST (JSON) + Bearer JWT
      v
 FastAPI App
 |-- /api/auth, /api/restaurants, /api/cart, /api/orders, /api/profile
 |-- /api/agent/chat  ->  Gemini agent loop -> 8 shared tool functions
 |-- /mcp             ->  Official MCP SDK server (Streamable HTTP) -> same 8 tool functions
      |
      v
 SQLAlchemy + SQLite (or PostgreSQL)
      |
      v
 120 restaurants / 3,000 dishes / users, carts, orders, confirmations
```

Key point: the Gemini agent and MCP clients execute the **same** tool implementations (`app/mcp/tools.py` and `app/services/agent_service.py` → shared services). No duplicate business logic.

See [ARCHITECTURE.md](ARCHITECTURE.md) for the full design, schema, flows, and the confirmation-ID lifecycle.

---

## MCP Tools

All tools are discoverable at `POST /mcp` (JSON-RPC 2.0, Streamable HTTP) and require `Authorization: Bearer <JWT>`.

| # | Tool | Purpose |
|---|---|---|
| 1 | `search_restaurants` | Search restaurants with filters and automatic diet/allergen filtering |
| 2 | `get_menu` | Get a restaurant's menu filtered for the user |
| 3 | `add_to_cart` | Add a dish after full safety/availability/price validation |
| 4 | `view_cart` | View cart with server-calculated totals |
| 5 | `preview_order` | Validate and generate a time-limited `confirmation_id` |
| 6 | `place_order` | Place an order using a valid, unexpired, unused confirmation ID |
| 7 | `track_order` | Track an order owned by the caller |
| 8 | `cancel_order` | Cancel a PLACED/ACCEPTED order owned by the caller |

Typed Pydantic input/output schemas are used; invalid arguments return an MCP error (`isError: true` / JSON-RPC `-32602`).

---

## Safety & Guardrails

- Dietary restrictions enforced before add-to-cart and order placement.
- Allergen exclusion, with conservative handling of missing data.
- Orders over **₹2,000** require additional confirmation (`confirm_high_value=true`).
- `place_order` requires a valid, unexpired, single-use confirmation ID; the ID is invalidated when the cart changes.
- Closed restaurants cannot accept orders.
- Users can access only their own carts and orders (cross-user access returns 404/order not found).
- Restaurant/dish data is treated as untrusted; prompt injection is detected and sanitized.
- Gemini API key and JWT secret are read from the environment and never returned by the API.

---

## Dataset

Official challenge dataset, preserved with original IDs (120 restaurants, 3,000 dishes, 6 cities, 40 intents):

- Cities: Bengaluru, Mumbai, Delhi, Hyderabad, Chennai, Pune
- Files: `dataset/restaurants.json`, `dataset/dishes.json`, `dataset/intents.json`

> **Note on R077:** `R077` (Anjappar Bowl, Hyderabad, Biryani) is closed in the official dataset. Intents I006 and I039 depend on it, so they fail the "restaurant search" check. Its status was **not** modified. If the challenge expects these to pass, the dataset owner must update the official data — not the code.

---

## Installation

```bash
git clone https://github.com/subiksha77/twiggy-genie.git
cd twiggy-genie

python -m venv venv
# Windows
venv\Scripts\activate
# macOS / Linux
source venv/bin/activate

pip install -r requirements.txt
```

## Environment Setup

Copy `.env.example` to `.env` and fill in values:

```env
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-2.0-flash
SECRET_KEY=<generate a long random secret>
DATABASE_URL=sqlite:///./twiggy_genie.db
FRONTEND_URL=http://localhost:8000
APP_ENV=development
```

Generate a secret with:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

Never commit `.env`.

## Run the Backend

```bash
uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port 8000
```

Open http://127.0.0.1:8000 for the frontend and http://127.0.0.1:8000/docs for API docs.

## Run the Frontend

The frontend is static and served by FastAPI at `/`. To develop separately, serve `frontend/` with any static server (e.g. `npx serve frontend`) and set `FRONTEND_URL` accordingly.

## Seed the Database

```bash
python backend/seed.py
```

## Run Tests

```bash
python -m pytest
```

## Run Evaluations

Start the backend, then:

```bash
python evals/run_evals.py --url http://127.0.0.1:8000 --limit 40
```

> This is an offline REST evaluation (token, restaurant search, diet/allergen check, cart safety, confirmation required). It does **not** exercise live Gemini. A live Gemini evaluation requires a valid `GEMINI_API_KEY`.

## MCP Inspector

The server exposes Streamable HTTP at `/mcp`. With the official MCP Inspector:

```bash
npx @modelcontextprotocol/inspector
```

Then configure a **Streamable HTTP** server:

- URL: `http://127.0.0.1:8000/mcp` (or your deployed `/mcp`)
- Transport: Streamable HTTP
- Headers: `Authorization: Bearer <JWT from /api/auth/login>`

Verify all 8 tools appear, then invoke them. In this verification session, a real MCP client (Inspector SDK) confirmed all 8 tools, typed schemas, successful tool execution, 401 without a token, and cross-user isolation.

## Evaluation Results (verified)

From the last offline run:

| Metric | Result |
|---|---|
| Total intents | 40 |
| Passed | 38 |
| Failed | 2 (I006, I039 — R077 closed) |
| Task success rate | 0.95 |
| Constraint violations | 0 |
| Average latency | ~893 ms |
| pytest tests | 77 passed |

Full per-intent results: `evals/eval_results.json`.

Live Gemini evaluation: **not run** (API key invalid, HTTP 401).

## Deployment

Config files are included: `Procfile`, `render.yaml`, `requirements.txt`.

- Build: `pip install -r requirements.txt`
- Start: `uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port $PORT`
- Set `GEMINI_API_KEY`, `SECRET_KEY`, `DATABASE_URL`, `FRONTEND_URL` in your host's environment (do not commit secrets).
- Health: `GET /health`
- MCP: `POST /mcp` with Bearer auth

**No deployment URL is claimed** — none was configured or verified in this session. If you deploy, provide the real URL and update the Project Links section.

## Project Links

- **GitHub:** https://github.com/subiksha77/twiggy-genie
- **Live Application:** *(not deployed — add URL if available)*
- **MCP Endpoint:** *(same host as deployment + `/mcp`)*

## Screenshots

Screenshots were **not** captured in this session, so none are embedded. Add real captures to `screenshots/` (login, restaurant browsing, AI chat, tool trace, cart, order confirmation, order tracking, MCP Inspector) and reference them here. Do not use placeholder images presented as real results.

## Author

Subiksha.S — https://github.com/subiksha77

## License

MIT — see [LICENSE](LICENSE).