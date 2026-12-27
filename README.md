# 🍔 Twiggy Genie – AI-Powered Food Ordering Agent

An AI-powered food ordering assistant that helps users discover restaurants, explore menus, manage carts, and place orders through natural-language conversations.

Built for the **India AI Open Round 2 – AI Engineer Challenge**, Twiggy Genie combines Google Gemini, Model Context Protocol (MCP), and a custom food commerce API to create an intelligent and secure food-ordering experience.

## ✨ Features

- **AI-Powered Food Discovery:** Find restaurants and dishes using natural-language requests.
- **Personalized Recommendations:** Considers user preferences, dietary requirements, allergens, city, and budget.
- **Restaurant Search:** Filter restaurants by city, cuisine, vegetarian options, price, rating, availability, and estimated delivery time.
- **Smart Menu Exploration:** Retrieve restaurant menus and discover suitable dishes.
- **Live Cart Management:** Add, remove, and update food items with server-side price calculation.
- **Order Confirmation:** Preview orders before placing them, with secure confirmation IDs.
- **Order Tracking:** Track order progress through its lifecycle.
- **MCP Integration:** Exposes commerce capabilities through eight MCP tools.
- **User Authentication:** Secure authentication and user-specific carts and orders.
- **Safety Guardrails:** Enforces dietary restrictions, allergen exclusions, budget safeguards, and prompt-injection protection.
- **Evaluation Framework:** Includes automated tests and sample-intent evaluations.

## 🛠️ Technology Stack

| Component | Technology |
|---|---|
| Backend | Python, FastAPI |
| AI Model | Google Gemini |
| AI Integration | Gemini Function/Tool Calling |
| Agent Tool Protocol | Model Context Protocol (MCP) |
| MCP Transport | Streamable HTTP |
| Database | SQLite |
| Data Validation | Pydantic |
| Authentication | JWT, bcrypt |
| Frontend | HTML, CSS, JavaScript |
| Testing | Pytest |

## 🏗️ Architecture

```text
                  User
                   |
                   v
             Genie Web App
                   |
                   v
             AI Agent (Gemini)
                   |
             MCP Client
                   |
                   v
           MCP Server (/mcp)
                   |
          Authentication Layer
                   |
                   v
           Twiggy Commerce API
                   |
                   v
              SQLite DB
                   |
        Restaurants, Menus,
        Carts and Orders
```

The AI agent understands user requests and selects the appropriate commerce tools. The backend validates every operation, enforces user permissions and safety rules, and manages the order lifecycle.

## 🔧 MCP Tools

Twiggy Genie exposes the following eight tools:

| Tool | Description |
|---|---|
| `search_restaurants` | Search restaurants using filters and preferences. |
| `get_menu` | Retrieve a restaurant's menu. |
| `add_to_cart` | Add selected dishes to the user's cart. |
| `view_cart` | View the current cart. |
| `preview_order` | Calculate and preview the order before confirmation. |
| `place_order` | Place an order using a valid confirmation ID. |
| `track_order` | Track an existing order. |
| `cancel_order` | Cancel an eligible order. |

**MCP Endpoint:**

```text
/mcp
```

The MCP server uses authenticated requests and Streamable HTTP transport.

## 🔐 Safety and Guardrails

Safety is enforced at the backend level rather than relying only on AI instructions.

- Dietary restrictions are validated before items are added.
- Allergen information is checked before recommending or ordering dishes.
- Missing allergen information is handled conservatively.
- Orders exceeding ₹2,000 require additional confirmation.
- Orders require a valid, unexpired confirmation ID.
- Confirmation IDs are single-use and invalidated when the cart changes.
- Closed restaurants cannot accept orders.
- Users can access only their own carts and orders.
- Restaurant descriptions and other external data are treated as untrusted input to prevent prompt injection.

## 📦 Dataset

The project uses the official challenge dataset.

- 120 restaurants
- 3,000 dishes
- 6 cities
- 40 sample evaluation intents

Supported cities:

- Bengaluru
- Mumbai
- Delhi
- Hyderabad
- Chennai
- Pune

Original dataset identifiers are preserved.

## 🚀 Getting Started

### 1. Clone the repository

```bash
git clone https://github.com/YOUR_USERNAME/twiggy-genie.git
cd twiggy-genie
```

### 2. Create a virtual environment

```bash
python -m venv venv
```

Activate it:

**Windows**

```bash
venv\Scripts\activate
```

**macOS / Linux**

```bash
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

Create a `.env` file in the project root.

Example:

```env
GEMINI_API_KEY=your_gemini_api_key
SECRET_KEY=your_secure_secret_key
DATABASE_URL=sqlite:///./twiggy.db
```

Use the actual variable names required by your project configuration. Never commit your `.env` file.

### 5. Start the application

Use the startup command configured in your project. For a standard FastAPI application:

```bash
uvicorn app.main:app --reload
```

Replace `app.main:app` if your actual application entry point is different.

### 6. Open the application

```text
http://127.0.0.1:8000
```

## 🧪 Testing

Run the automated test suite:

```bash
pytest -v
```

Run the evaluation script using the command configured in your project.

The evaluation framework covers restaurant discovery, dietary restrictions, allergens, budget constraints, cart operations, order confirmation, and prompt-injection scenarios.

## 📊 Evaluation Results

Update this section with your final verified evaluation results before submission.

| Metric | Result |
|---|---|
| Total evaluation intents | 40 |
| Passed intents | 38 |
| Failed intents | 2 |
| Success rate | 95% |
| Constraint violations | 0 |
| Automated pytest tests | 77 passed |

*These are the reported offline evaluation results. Update them if your final test run produces different results. Live Gemini and MCP Inspector results should be reported separately.*

## 🌐 Project Links

- **GitHub Repository:** https://github.com/YOUR_USERNAME/twiggy-genie
- **Live Application:** [Add deployment URL]
- **MCP Endpoint:** [Add deployed URL]/mcp

## 📸 Screenshots

Add actual project screenshots in a `screenshots/` directory and update the image paths below.

| Feature | Screenshot |
|---|---|
| Login and Registration | `screenshots/login.png` |
| Restaurant Browsing | `screenshots/restaurants.png` |
| AI Chat | `screenshots/ai-chat.png` |
| Cart and Order Preview | `screenshots/cart.png` |
| Order Tracking | `screenshots/order-tracking.png` |
| MCP Inspector | `screenshots/mcp-inspector.png` |

## 🔮 Future Improvements

- Voice-based food ordering.
- Hinglish conversational support.
- Group food ordering.
- Improved recommendation personalization.
- Real-time delivery updates.
- Expanded restaurant and cuisine recommendations.

## 👨‍💻 Author

Subiksha.S

GitHub: Subiksha.S(https://github.com/subiksha77

## 📄 License

This project is licensed under the MIT License. See the `LICENSE` file for details.

---

**Twiggy Genie – Making food ordering smarter, simpler, and more conversational with AI.** 🍔
