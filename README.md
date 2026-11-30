# Sanchari – AI Travel Booking Assistant

**Your Journey, One Conversation Away.**

Sanchari is an intelligent conversational travel assistant that helps users discover destinations, explore flights and hotels, plan trips, and navigate the booking process through natural language.

---

## Features

* Open **Ask Sanchari** in the bottom-right corner of the webpage. Messages from **You** appear on the right and replies from **Sanchari** appear on the left. Reopen the widget to continue the active booking. **Chat history** opens saved conversations from this browser, including previous tabs. Select a chat to read its transcript or choose **New chat** to start another booking.

* **Natural-Language Travel Search**: Search live flight options (Google Flights via SerpAPI) and hotel stays (Google Hotels via SerpAPI) with automatic local disk caching and mock-data fallback when API credentials are not configured.
* **Stateful Multi-Turn Booking Workflows**: LangGraph-powered orchestrator that collects origin/destination, travel dates, passenger/guest details, handles mid-flow Q&A interruptions, and preserves booking state across turns.
* **AI Trip & Itinerary Planning**: Generates structured day-by-day travel itineraries with local tips, transportation, and packing guidance.
* **Payment & Post-Booking Add-ons**: Razorpay checkout integration with server-side HMAC-SHA256 signature verification, test-mode fallback, and post-booking upsells (travel insurance & airport transfers).
* **Digital Tickets & Vouchers**: Renders interactive boarding passes (downloadable as PNG via `html2canvas`) and hotel reservation vouchers.
* **Transactional & Recovery Emails**: Brevo SMTP API integration for booking confirmation emails and abandoned-cart recovery campaigns (with console logging fallback).
* **Catalog & MCP Endpoints**: Structured JSON catalog endpoints (`/api/catalog/flights`, `/api/catalog/hotels`) and Model Context Protocol endpoints (`/api/mcp/tools`, `/api/mcp/execute`) plus an immutable audit trail (`/api/audit`).

---

## Technology Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | React 18, Vite, Tailwind CSS, Axios, Lucide React, html2canvas |
| **Backend** | Python 3.10+, FastAPI, Uvicorn, Pydantic |
| **Agent Orchestration** | LangGraph (`StateGraph`, `MemorySaver`) |
| **Conversational AI** | Local Qwen3-4B-Instruct through llama.cpp, or hosted inference through Groq |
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
        ├──► LangGraph Orchestrator (NLU Parser, State & Interruptions)
        │       ├──► Flight Agent ──► SerpAPI Google Flights (or Mock Fallback)
        │       ├──► Hotel Agent  ──► SerpAPI Google Hotels (or Mock Fallback)
        │       └──► Itinerary Flow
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
│       │   ├── cleaner.py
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

### 2. Conversational AI

On Windows x64, run `python scripts/install_local_ai.py` once to download Qwen3-4B-Instruct-2507 and the llama.cpp Vulkan runtime (about 2.5 GB). The backend starts the model on loopback when it starts. This installation already has the files. To select a particular GPU, set `LOCAL_AI_DEVICE` in `.env` to its llama.cpp device name. The `/health` response reports `local`, `cloud`, or `booking rules` in the `conversation` field.

As an alternative, configure `GROQ_API_KEY` for hosted inference. A configured key takes priority over the local model. With either model, Sanchari uses recent messages and the active booking to answer questions, interpret informal requests, and apply corrections to a flight search.

### Optional service credentials
The local demo works with sample travel results and test payments. To enable integrations, copy `.env.example` to `.env` in the project root and fill in the corresponding credentials.

```env
GROQ_API_KEY=your_groq_api_key_here
SERPAPI_API_KEY=your_serpapi_key_here
BREVO_API_KEY=your_brevo_api_key_here
BREVO_SENDER_EMAIL=your_email@example.com
SARVAM_API_KEY=your_sarvam_api_key_here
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

---

## API Integration Details

* **Groq (`GROQ_API_KEY`)**: Powers `ChatGroq` in `nlu_parser.py` and `graph.py` for structured intent extraction, entity parsing, and travel Q&A.
* **SerpAPI (`SERPAPI_API_KEY`)**: Powers live `google_flights` and `google_hotels` queries in `flight_agent.py` and `hotel_agent.py`, cached locally in `.cache/serpapi/` for 1 hour.
* **Razorpay (`RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`)**: Creates gated payment orders (`/api/payment/create-order`) and verifies signatures (`/api/payment/verify`).
* **Brevo (`BREVO_API_KEY`, `BREVO_SENDER_EMAIL`)**: Sends HTML boarding passes, hotel vouchers, and abandonment recovery emails.
* **Backend Endpoints**:
  * `POST /api/chat` — Main conversational booking & itinerary endpoint
  * `POST /api/payment/create-order`, `POST /api/payment/verify`, `POST /api/payment/failure` — Razorpay payment lifecycle
  * `GET /api/catalog/flights`, `GET /api/catalog/hotels` — Structured travel search catalog
  * `GET /api/mcp/tools`, `POST /api/mcp/execute` — MCP tool definitions and execution
  * `GET /api/audit` — Audit log retrieval
  * `POST /api/campaigns/check-abandoned` — Trigger abandoned booking recovery emails

---

## Known Limitations

* If both model options are unavailable, the app uses its built-in travel booking rules.
* Without `SERPAPI_API_KEY`, flight and hotel searches return local mock data from `src/app/utils/mock_data.py`.
* Without `RAZORPAY_KEY_ID` / `RAZORPAY_KEY_SECRET` and `BREVO_API_KEY`, payments use test/mock order verification and emails are printed to the backend console rather than sent.
* Session state is stored in memory and local `.pkl` files under `sessions/`; there is no user authentication or multi-user account system.

---

## Attribution

Sanchari is customized and rebranded from the open-source **Travel-Assistant** project originally created by **Soujanya S P** ([GitHub](https://github.com/Soujuhegde/Travel-Assistant)).
