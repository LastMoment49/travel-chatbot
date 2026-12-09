import httpx
from fastapi import APIRouter, HTTPException, Query
from app.schemas.chat import ChatRequest, ChatResponse
from app.config import settings
from app.services.audit_service import audit_service
import uuid
import pickle
import os
import asyncio
from pathlib import Path
from weakref import WeakValueDictionary
from typing import Optional

router = APIRouter()
local_router = APIRouter()

SESSIONS_FILE = "sessions.pkl"
SESSIONS_DIR = "sessions"
os.makedirs(SESSIONS_DIR, exist_ok=True)
sessions = {}
chat_locks = WeakValueDictionary()

def load_sessions():
    global sessions
    # 1. Load legacy sessions.pkl if it exists
    if os.path.exists(SESSIONS_FILE):
        try:
            with open(SESSIONS_FILE, "rb") as f:
                sessions.update(pickle.load(f))
            print(f"Loaded {len(sessions)} active sessions from legacy {SESSIONS_FILE}")
        except Exception as e:
            print(f"Error loading legacy sessions: {e}")
            
    # 2. Load individual sessions from directory
    try:
        if os.path.exists(SESSIONS_DIR):
            loaded_count = 0
            for filename in os.listdir(SESSIONS_DIR):
                if filename.endswith(".pkl"):
                    session_id = filename[:-4]
                    filepath = os.path.join(SESSIONS_DIR, filename)
                    try:
                        with open(filepath, "rb") as f:
                            sessions[session_id] = pickle.load(f)
                            loaded_count += 1
                    except Exception as e:
                        print(f"Error loading individual session {filename}: {e}")
            print(f"Loaded {loaded_count} individual sessions from {SESSIONS_DIR}. Total in-memory: {len(sessions)}")
    except Exception as e:
        print(f"Error reading sessions directory: {e}")

def save_session(session_id: str):
    if session_id not in sessions:
        return
    try:
        session_dir = Path(SESSIONS_DIR).resolve()
        session_file = session_dir / f"{session_id}.pkl"
        if session_file.parent != session_dir or session_file.is_reserved() or session_file.resolve().parent != session_dir:
            return
        with session_file.open("wb") as f:
            pickle.dump(sessions[session_id], f)
    except Exception as e:
        print(f"Error saving session {session_id} to file: {e}")

# Load sessions on startup
load_sessions()

@router.post("/chat", response_model=ChatResponse)
async def chat_endpoint(request: ChatRequest):
    session_id = request.session_id or str(uuid.uuid4())

    lock = chat_locks.setdefault(session_id, asyncio.Lock())
    async with lock:
        # A tab can reload while its last reply is still in flight.
        last_turn = sessions.get(session_id, {}).get("last_n8n_turn", {})
        if request.request_id and last_turn.get("id") == request.request_id:
            return ChatResponse(message=last_turn["message"])

        message = await request_n8n_reply(request, session_id)
        if request.request_id:
            sessions.setdefault(session_id, {})["last_n8n_turn"] = {
                "id": request.request_id,
                "message": message,
            }
            save_session(session_id)
        audit_service.log_event(
            event_type="SEARCH_QUERY",
            session_id=session_id,
            actor="user",
            payload={"message": request.message},
        )
        return ChatResponse(message=message)


async def request_n8n_reply(request: ChatRequest, session_id: str) -> str:
    if not settings.N8N_WEBHOOK_URL:
        raise HTTPException(status_code=503, detail="The chat workflow is not configured.")

    payload = {
        "message": request.message,
        "chatInput": request.message,
        "sessionId": session_id,
    }
    if request.request_id:
        payload["requestId"] = request.request_id

    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(75, connect=5)) as client:
            response = await client.post(settings.N8N_WEBHOOK_URL, json=payload)
        response.raise_for_status()
        data = response.json()
    except httpx.TimeoutException as exc:
        raise HTTPException(status_code=504, detail="The chat workflow took too long to respond.") from exc
    except (httpx.HTTPError, httpx.InvalidURL, ValueError) as exc:
        raise HTTPException(status_code=502, detail="The chat workflow could not return a reply.") from exc

    reply = data.get("reply") if isinstance(data, dict) else None
    if not isinstance(reply, str) or not reply.strip():
        raise HTTPException(status_code=502, detail="The chat workflow returned an empty or invalid reply.")
    return reply


@local_router.get("/audit")
def get_audit_trail(
    session_id: Optional[str] = Query(None, description="Filter by session ID"),
    event_type: Optional[str] = Query(None, description="Filter by event type"),
    status: Optional[str] = Query(None, description="Filter by status"),
    limit: int = Query(50, description="Max records to return")
):
    """
    Returns the local chat audit trail.
    """
    logs = audit_service.get_logs(session_id=session_id, event_type=event_type, status=status, limit=limit)
    return {
        "total_records": len(logs),
        "audit_logs": logs
    }
