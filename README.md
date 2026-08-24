# PayPilot AI — Agentic Commerce & Revenue Growth Agent

> **Built for the Razorpay AI Builder Internship 2026**  
> **Track 1: AI Growth & Agentic Commerce**

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![Tests Passing](https://img.shields.io/badge/tests-41%20passed-brightgreen.svg)]()
[![Payment Mode](https://img.shields.io/badge/Razorpay-TEST%20MODE%20ACTIVE-informational.svg)]()
[![Safety Guard](https://img.shields.io/badge/Payment%20Guard-14--Point%20Checks-success.svg)]()
[![Webhook](https://img.shields.io/badge/Razorpay%20Webhook-HMAC--SHA256-blueviolet.svg)]()

---

## 📌 Executive Summary

**PayPilot AI** transforms e-commerce from passive browsing into an autonomous, explainable, and guarded growth engine. It bridges natural-language customer shopping intent with authentic **Razorpay Test Mode** payment verification, while delivering real-time revenue analytics and automated campaign orchestration to merchants.

Unlike superficial chat demos with mocked numbers:
- **Every metric** is computed strictly from database records (`orders`, `order_items`, `audit_logs`).
- **The AI NEVER directly transfers money** — all payments pass through an immutable **14-point deterministic Payment Guard**.
- **Real Razorpay Test Mode** order creation and backend HMAC-SHA256 signature verification.
- **Atomic inventory reduction** occurs strictly upon successful payment verification.
- **Multi-turn conversational memory** allows reference resolution ("Add the cheaper one", "Add those socks").

---

## 👥 Customer & Merchant Journeys

### Customer Journey
```mermaid
graph TD
    A[Natural Language Intent] --> B[Catalog Search & Discovery]
    B --> C[Explainable Scoring & Comparison]
    C --> D[Cart with Price Locking & Attribution]
    D --> E[Contextual Cross-Sell Suggestion]
    E --> F[Explicit Customer Confirmation]
    F --> G[14-Point Payment Guard Validation]
    G --> H[Razorpay Test Mode / Demo Checkout]
    H --> I[Backend Signature Verification]
    I --> J[Paid Order Receipt + Inventory Update]
```

### Merchant Journey
```mermaid
graph TD
    M[Merchant Dashboard] --> N[Real Business KPIs & AOV]
    M --> O[Commerce Conversion Funnel]
    M --> P[AI Revenue Attribution Breakdown]
    M --> Q[Automated Growth Opportunities]
    M --> R[AI Campaign Orchestrator - Draft / Approve / Active]
    M --> S[Grounded Revenue Insights Agent]
    M --> T[CSV Ledger & Audit Exports]
```

---

## 🏗️ System Architecture

```mermaid
graph TB
    subgraph Frontend["Customer & Merchant Interface"]
        UI["Shop View (3-Column Dark UI)"]
        MD["Merchant Growth Dashboard"]
        AT["Audit Trail Stream"]
        ARCH["Architecture Explainer"]
        RZP_UI["Razorpay Checkout Modal"]
    end

    subgraph Backend["Flask Application Layer"]
        API["REST API Controllers (app.py)"]
        CFG["Centralized Config (.env)"]
    end

    subgraph AgenticLayer["Agentic AI Orchestrator"]
        AGENT["PayPilot Agent (Gemini 2.5 Flash)"]
        MEM["Session Memory & Reference Context"]
        TOOLS["10+ Deterministic Tools"]
        TRACE["Safe Execution Trace"]
    end

    subgraph SafetyLayer["Financial Safety & Verification"]
        GUARD["14-Point Deterministic Payment Guard"]
        RZP_SVC["Razorpay Client (HMAC-SHA256)"]
        SNAP["Immutable Order Snapshots"]
    end

    subgraph DatabaseLayer["SQLite Persistence"]
        DB[(paypilot.db)]
        PROD[Product Catalog]
        CART[Cart Items & Attribution]
        ORDERS[Orders & OrderItems]
        AUDIT[Audit Trail Logs]
        CAMPAIGNS[Growth Campaigns]
    end

    UI --> API
    MD --> API
    API --> AGENT
    AGENT --> TOOLS
    TOOLS --> PROD
    TOOLS --> CART
    API --> GUARD
    GUARD --> RZP_SVC
    RZP_SVC --> RZP_UI
    RZP_UI --> API
    API --> DB
```

---

## 🛡️ 14-Point Deterministic Payment Guard

The Payment Guard sits between the AI and real financial transactions. The AI can **request** checkout, but only the Payment Guard can **approve** order creation.

| # | Check Invariant | Validation Rule |
|---|---|---|
| 1 | **Customer Confirmation** | Customer must explicitly confirm intent to pay |
| 2 | **Cart Integrity** | Active cart session exists in database |
| 3 | **Cart Not Empty** | Cart contains at least 1 valid product |
| 4 | **Product Existence** | Products exist in active catalog |
| 5 | **Active Status** | Inactive products are rejected |
| 6 | **Positive Quantities** | Integer quantities $\ge 1$ |
| 7 | **Quantity Bounds** | Cart size within normal bounds ($\le 25$) |
| 8 | **Inventory Availability** | Real-time stock is sufficient |
| 9 | **Authoritative Server Total** | Recalculated server-side, never trusting client payload |
| 10 | **Price Integrity** | Cart price equals current catalog database price |
| 11 | **Amount Match** | Requested payment == Server-calculated total |
| 12 | **Currency Validation** | Strict INR currency requirement |
| 13 | **Safety Limit** | Total $\le$ `MAX_PAYMENT_AMOUNT_INR` (₹1,00,000) |
| 14 | **Idempotency Guard** | Rejects duplicate active order processing |

---

## ⚡ Explainable Recommendation Scoring

Recommendation scores (0-100%) are calculated deterministically across 5 dimensions:

$$\text{Recommendation Score} = (0.30 \times \text{Category}) + (0.25 \times \text{Budget}) + (0.25 \times \text{Preference}) + (0.15 \times \text{Rating}) + (0.05 \times \text{Stock})$$

Every recommendation includes a **"Why This?"** breakdown showing exact percentage fits for Budget Match, Category Match, Rating, and Keyword alignment.

---

## 📈 Real Merchant Growth Intelligence

All metrics on the Merchant Dashboard are computed from SQLite database queries:
- **Total Conversations**: Unique customer sessions
- **Verified Test Orders**: Orders with status `PAID`
- **Verified Test Revenue**: Sum of paid order totals
- **AI-Attributed Revenue**: Purchases attributed to `AI_RECOMMENDED` and `AI_CROSS_SELL` items
- **Cross-Sell Revenue & Acceptance Rate**: Incremental basket additions from contextual pairings
- **Blocked Payment Actions**: Safety interceptions by Payment Guard
- **Commerce Funnel**: Conversion rates across Conversations $\rightarrow$ Searches $\rightarrow$ Recommendations $\rightarrow$ Cart Adds $\rightarrow$ Checkouts $\rightarrow$ Paid Orders
- **Growth Opportunities Engine**: Automated alerts for accessory attachment gaps, low inventory, and campaign suggestions
- **AI Growth Campaign Orchestrator**: Merchant draft/approval lifecycle with strict discount bounds ($\le 15\%$)
- **CSV Data Exports**: One-click download of Orders Ledger and Audit Trail logs

---

## 🧪 Quickstart & Setup

### Prerequisites
- Python 3.11+
- Git

### 1. Clone & Environment Setup
```bash
git clone https://github.com/your-username/PayPilot-ai.git
cd Paypilot-ai

# Create virtual environment (optional)
python -m venv venv
venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Configure `.env`
Copy the template and add your keys:
```bash
copy .env.example .env
```

Edit `.env`:
```env
# Google Gemini AI
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-2.5-flash

# Razorpay (TEST MODE only - leave blank for DEMO MODE)
RAZORPAY_KEY_ID=
RAZORPAY_KEY_SECRET=

# Payment Safety Limits
MAX_PAYMENT_AMOUNT_INR=100000
ENABLE_SAFETY_DEMO=true
APP_ENV=development
```

### 3. Run the Application
```bash
python app.py
```
Open **[http://localhost:5000](http://localhost:5000)** in your browser.

---

## 🧪 Running Test Suite

PayPilot AI includes 38 comprehensive automated unit and integration tests:

```bash
python -m pytest tests/ -v
```

### Test Coverage Breakdown:
- `tests/test_products.py`: Search, category, min/max price, rating filters, comparison, explainable scoring
- `tests/test_cart.py`: Cart CRUD, price locking, attribution tracking, quantity limits
- `tests/test_payment_guard.py`: Full 14-point deterministic validation checks
- `tests/test_merchant_analytics.py`: KPI computations, funnel stages, attribution, CSV exports
- `tests/test_campaigns.py`: Campaign orchestrator, discount bounds, state transitions
- `tests/test_order_lifecycle.py`: Order snapshots, Razorpay test/demo verification, atomic inventory decrement

---

## 🎬 Live 5-Minute Pitch Demo Sequence

1. **Natural-Language Discovery**:
   - In chat: *"I need running shoes under ₹3000"*
   - AI executes `search_products` and presents Sprint Pro (₹2,799) and FlexRun (₹2,299).
2. **Explainability & Comparison**:
   - In chat: *"Compare Sprint Pro and FlexRun"*
   - AI generates side-by-side feature, rating, and suitability breakdown.
3. **Cart Selection**:
   - In chat: *"Add Sprint Pro"*
   - Cart updates to 1 item (₹2,799) tagged with `⚡ AI Recommended`.
4. **Contextual Cross-Sell**:
   - In chat: *"What accessories go well with it?"*
   - AI suggests Performance Running Socks (₹499) with pairing rationale.
   - In chat: *"Add the socks"*
   - Cart updates to 2 items (₹3,298) with `🔗 AI Cross-Sell` attribution.
5. **Guarded Checkout**:
   - In chat: *"Checkout"* $\rightarrow$ AI summarizes cart: *"Proceed with ₹3298?"*
   - In chat: *"Yes"* $\rightarrow$ 14-Point Payment Guard approves $\rightarrow$ Checkout opens $\rightarrow$ Completes payment $\rightarrow$ Order confirmed with inventory reduction.
6. **Safety Mismatch Demo**:
   - Click red button **"🛡️ Safety Test: Mismatch Defense"**.
   - Simulates tampered ₹5,298 payment against ₹3,298 cart $\rightarrow$ Immediate **PAYMENT BLOCKED** modal.
7. **Merchant Growth Intelligence**:
   - Switch to **📈 Merchant Growth** tab.
   - Inspect live-updated KPIs, conversion funnel, AI attribution, growth opportunities, and CSV exports.

---

## 📁 Repository Structure

```
Paypilot-ai/
├── agent/                  # AI Commerce Agent
│   ├── agent.py            # Gemini function-calling orchestrator & memory
│   ├── prompts.py          # System prompt with strict safety guardrails
│   └── tools.py            # 10+ Tool declarations
├── database/               # Database Layer
│   ├── database.py         # SQLAlchemy engine & session management
│   ├── models.py           # Product, CartItem, Order, OrderItem, AuditLog, Campaign
│   └── seed.py             # 15 catalog products + initial campaign seed
├── payments/               # Payment & Safety Layer
│   ├── payment_guard.py    # 14-point deterministic validation engine
│   └── razorpay_client.py  # Razorpay Test Mode & Demo fallback wrapper
├── services/               # Core Business Logic
│   ├── cart_service.py     # Cart CRUD, order snapshots, atomic inventory
│   ├── recommendation_service.py # Scoring model, comparisons, cross-sells
│   ├── merchant_service.py # Real-time KPIs, funnel, attribution, CSV export
│   ├── campaign_service.py # AI Growth Campaign orchestrator
│   └── audit_service.py    # Immutable audit logging & actor tracking
├── static/                 # Frontend Assets
│   ├── css/style.css       # Full dark theme design system
│   └── js/app.js           # Multi-view application logic & Razorpay checkout
├── templates/              # HTML Templates
│   └── index.html          # Shop, Merchant, Audit, Architecture views
├── tests/                  # Test Suite (38 tests)
│   ├── conftest.py         # Test DB isolation
│   ├── test_products.py    # Search & comparison tests
│   ├── test_cart.py        # Cart & attribution tests
│   ├── test_payment_guard.py # 14-point safety tests
│   ├── test_merchant_analytics.py # KPI & funnel tests
│   ├── test_campaigns.py   # Campaign orchestrator tests
│   └── test_order_lifecycle.py # Stock & verification tests
├── app.py                  # Flask application entry point & routes
├── config.py               # Centralized configuration & environment loader
├── requirements.txt        # Python dependencies
├── .env.example            # Environment variables template
└── README.md               # Project documentation
```

---

## 🔒 Security & Guardrails

- **Zero Secret Exposure**: Public Razorpay Key ID only sent to client; `RAZORPAY_KEY_SECRET` never exposed.
- **Server-Side Authoritative Pricing**: Client-side prices are completely untrusted.
- **HMAC-SHA256 Signature Verification**: Orders marked `PAID` strictly upon valid signature verification.
- **Bounded AI Authority**: AI cannot perform financial debits or manipulate discounts beyond merchant limits.
- **Protected Environment**: `.env` and `*.db` files strictly gitignored.
