# Sanchari – AI Travel Booking Assistant

**Your Journey, One Conversation Away.**

Sanchari is an intelligent conversational travel assistant that helps users discover destinations, explore flights and hotels, plan trips, and navigate the booking process through natural language.

---

## Features

* Open **Ask Sanchari** in the bottom-right corner of the webpage. Your messages appear on the right and replies from the n8n workflow appear on the left. **Chat history** opens conversations saved in this browser. Choose **New chat** to start a separate conversation.

* **Travel Search Catalogs**: The catalog API provides flight options (Google Flights via SerpAPI) and hotel stays (Google Hotels via SerpAPI) with local caching and sample results when API credentials are unavailable.
* **Payment & Post-Booking Add-ons**: Razorpay checkout integration with server-side HMAC-SHA256 signature verification, test-mode fallback, and post-booking upsells (travel insurance & airport transfers).
* **Digital Tickets & Vouchers**: Renders interactive boarding passes (downloadable as PNG via `html2canvas`) and hotel reservation vouchers.
* **Transactional & Recovery Emails**: Brevo SMTP API integration for booking confirmation emails and abandoned-cart recovery campaigns (with console logging fallback).
* **Catalog & MCP Endpoints**: Structured JSON catalog endpoints (`/api/catalog/flights`, `/api/catalog/hotels`) and Model Context Protocol endpoints (`/api/mcp/tools`, `/api/mcp/execute`).

---

## Technology Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | React 18, Vite, Tailwind CSS, Axios, Lucide React, html2canvas |
| **Backend** | Python 3.10+, FastAPI, Uvicorn, Pydantic |
| **Chat Replies** | n8n production webhook |
| **Travel Agents** | LangGraph |
| **Travel Search** | SerpAPI (Google Flights & Google Hotels) with local disk cache (`.cache/serpapi/`) |
| **Payments** | Razorpay |
| **Email** | Brevo SMTP API |
| **Persistence** | SQLite (`src/app/db/roamly.db`), session `.pkl` files (`sessions/`), JSON audit log (`audit_trail.json`) |

---

## Architecture Overview

```text
React Frontend (Vite + Tailwind CSS, Port 3000)
        │
        ▼
FastAPI Gateway (Port 8000)
        │
        ├──► n8n Webhook (Chat Replies)
        ├──► Travel Catalogs
        │       ├──► Flight Agent ──► SerpAPI Google Flights (or Mock Fallback)
        │       ├──► Hotel Agent  ──► SerpAPI Google Hotels (or Mock Fallback)
        │
        └──► Services: Razorpay Payments | Brevo Email | Audit Log | SQLite / Sessions
```

---

## Folder Structure

```text
Travel-Assistant-main/
├── frontend/
│   └── react-app/
│       ├── public/
│       │   └── roamly-icon.svg
│       ├── src/
│       │   ├── components/
│       │   │   ├── ChatInterface.jsx
│       │   │   ├── FlightTicket.jsx
│       │   │   ├── HotelCard.jsx
│       │   │   ├── HotelTicket.jsx
│       │   │   ├── MessageBubble.jsx
│       │   │   ├── PaymentCheckoutCard.jsx
│       │   │   ├── TypingIndicator.jsx
│       │   │   └── UpsellOfferCard.jsx
│       │   ├── App.jsx
│       │   ├── index.css
│       │   └── main.jsx
│       ├── index.html
│       ├── package.json
│       ├── tailwind.config.js
│       └── vite.config.js
├── src/
│   └── app/
│       ├── agents/
│       │   ├── flight_agent.py
│       │   └── hotel_agent.py
│       ├── api/
│       │   └── routes.py
│       ├── db/
│       │   ├── checkpointer.py
│       │   └── database.py
│       ├── orchestrator/
│       │   ├── flight_flow.py
│       │   ├── graph.py
│       │   ├── hotel_flow.py
│       │   ├── itinerary_flow.py
│       │   └── nlu_parser.py
│       ├── schemas/
│       │   ├── chat.py
│       │   └── state.py
│       ├── services/
│       │   ├── audit_service.py
│       │   ├── campaign_service.py
│       │   ├── email_service.py
│       │   └── payment_service.py
│       ├── utils/
│       │   ├── cache.py
│       │   └── mock_data.py
│       ├── config.py
│       └── main.py
├── .env.example
├── requirements.txt
└── README.md
```

---

## Installation Instructions

### Prerequisites
* Python 3.10+
* Node.js 18+ and npm

### 1. Backend Setup
From the project root (`Travel-Assistant-main/`):

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS / Linux:
source .venv/bin/activate

pip install -r requirements.txt
```

### 2. Chat Webhook

Copy `.env.example` to `.env` and set `N8N_WEBHOOK_URL` to your n8n production webhook URL. The `/health` response reports `n8n` in the `conversation` field when the webhook is configured.

The backend sends a JSON `POST` with the text in `message` and `chatInput`, the conversation ID in `sessionId`, and `requestId` when supplied. The webhook workflow returns a JSON object such as `{"reply": "Where would you like to go?"}`. The chat displays the `reply` text and provides a retry button if the workflow fails to return a reply.

### Optional service credentials
The local demo works with sample travel results and test payments. To enable integrations, copy `.env.example` to `.env` in the project root and fill in the corresponding credentials.

```env
SERPAPI_API_KEY=your_serpapi_key_here
BREVO_API_KEY=your_brevo_api_key_here
BREVO_SENDER_EMAIL=your_email@example.com
RAZORPAY_KEY_ID=your_razorpay_key_id_here
RAZORPAY_KEY_SECRET=your_razorpay_key_secret_here
```

### 3. Frontend Setup
```bash
cd frontend/react-app
npm install
```

---

## Startup Instructions

### Start the Backend
From the project root:
```bash
python src/app/main.py
```
The FastAPI server starts at `http://localhost:8000` (health check: `GET /health`).

### Start the Frontend
In a separate terminal, from `frontend/react-app`:
```bash
npm run dev
```
The React app starts at `http://localhost:3000`.

### Deploy on Render

Create a Docker Web Service from the `updated` branch. Select the Free plan and set the health check path to `/health`. Set `N8N_WEBHOOK_URL` in the service environment or add a Render secret file named `sanchari.env` containing that variable. The root Dockerfile builds the site and serves it alongside the API at the Render URL. Audit and recovery endpoints are available in local development.

---

## API Integration Details

* **SerpAPI (`SERPAPI_API_KEY`)**: Powers live `google_flights` and `google_hotels` queries in `flight_agent.py` and `hotel_agent.py`, cached locally in `.cache/serpapi/` for 1 hour.
* **Razorpay (`RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`)**: Creates gated payment orders (`/api/payment/create-order`) and verifies signatures (`/api/payment/verify`).
* **Brevo (`BREVO_API_KEY`, `BREVO_SENDER_EMAIL`)**: Sends HTML boarding passes, hotel vouchers, and abandonment recovery emails.
* **Backend Endpoints**:
  * `POST /api/chat` — Send a message to n8n and return the workflow reply
  * `POST /api/payment/create-order`, `POST /api/payment/verify`, `POST /api/payment/failure` — Razorpay payment lifecycle
  * `GET /api/catalog/flights`, `GET /api/catalog/hotels` — Structured travel search catalog
  * `GET /api/mcp/tools`, `POST /api/mcp/execute` — MCP tool definitions and execution
  * `GET /api/audit` — Audit log retrieval
  * `POST /api/campaigns/check-abandoned` — Trigger abandoned booking recovery emails

---

## Known Limitations

* New chat replies display text from n8n. Native booking and map cards in saved transcripts can still be viewed.
* Without `SERPAPI_API_KEY`, flight and hotel searches return local mock data from `src/app/utils/mock_data.py`.
* Without `RAZORPAY_KEY_ID` / `RAZORPAY_KEY_SECRET` and `BREVO_API_KEY`, payments use test/mock order verification and emails are printed to the backend console rather than sent.
* Session state is stored in memory and local `.pkl` files under `sessions/`; there is no user authentication or multi-user account system.

---

## Attribution

Sanchari is customized and rebranded from the open-source **Travel-Assistant** project originally created by **Soujanya S P** ([GitHub](https://github.com/Soujuhegde/Travel-Assistant)).
