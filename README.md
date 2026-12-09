# Sanchari – AI Travel Guide

Sanchari helps travelers explore destinations, get travel advice, and plan itineraries through a web chat.

- **Destination explorer** uses the bundled guide in `shared/destinations.json`.
- **Ask Sanchari** sends chat messages to n8n and displays its text replies.
- **Chat history** saves conversations in the browser.

## Architecture

```text
Traveler → React (Vite + Tailwind CSS) → FastAPI → n8n webhook
                │                          │
                ├── Bundled destinations   ├── Session files
                └── Browser chat history   └── Local audit log
```

## Run locally

Use Python 3.10+ and Node.js 18+.

1. Install backend dependencies with `pip install -r requirements.txt`.
2. Copy `.env.example` to `.env` and set `N8N_WEBHOOK_URL` to the n8n production webhook URL.
3. Run `python src/app/main.py` to start FastAPI on port 8000.
4. In `frontend/react-app`, run `npm install` and `npm run dev`. Open <http://localhost:3000>.

FastAPI sends the message, session ID, and optional request ID to n8n. The workflow should return a JSON object such as `{"reply": "Where would you like to go?"}`.

## API

- `POST /api/chat` forwards a message to n8n and returns the reply.
- `GET /health` reports whether the n8n webhook is configured.
- `GET /api/audit` reads the local audit log during development.

## Deploy on Render

The root Dockerfile builds the React site and serves it alongside FastAPI. Create a Docker Web Service, set the health check to `/health`, and set `N8N_WEBHOOK_URL` in the service environment or the `sanchari.env` Render secret file.

## Attribution

Sanchari is customized and rebranded from the open-source [Travel-Assistant](https://github.com/Soujuhegde/Travel-Assistant) project originally created by Soujanya S P.
