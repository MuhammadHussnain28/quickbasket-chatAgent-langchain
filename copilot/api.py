"""The backend for the website: login, chat and tickets (A1, A2, A8 to A12)."""

# No "from __future__ import annotations" here: FastAPI must read the real types
# of the functions inside create_app.

import secrets
from pathlib import Path
from typing import Annotated, Any

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

from copilot.config import (
    get_embeddings,
    get_frontend_origin,
    get_index_name,
    get_min_score,
    get_model,
    get_vector_client,
)
from copilot.customer_agent import (
    APOLOGY,
    build_customer_agent,
    chat_once,
    check_login,
    load_customers,
    normalize_customer_id,
)
from copilot.knowledge import HelpSearch
from copilot.logs import log_event
from copilot.store import Store
from copilot.tickets import TicketDesk


class LoginRequest(BaseModel):
    """What the login screen sends."""

    customer_id: str = Field(max_length=20)
    last4: str = Field(max_length=20)


class ChatRequest(BaseModel):
    """What the chat screen sends."""

    chat_id: str = Field(min_length=1, max_length=64)
    message: str


def _search_from_settings() -> HelpSearch:
    """Connect the help search to the real Gemini and Pinecone."""
    return HelpSearch(
        get_vector_client(),
        get_embeddings(),
        collection=get_index_name(),
        min_score=get_min_score(),
    )


def create_app(
    model: Any = None,
    store: Store | None = None,
    desk: TicketDesk | None = None,
    search: Any = None,
    customers: dict[str, dict[str, Any]] | None = None,
    log_path: str | Path = "logs/copilot.jsonl",
    frontend_origin: str | None = None,
) -> FastAPI:
    """Build the backend. Anything left out is made from the settings, so tests can pass fakes."""
    people = customers if customers is not None else load_customers()
    tickets = desk if desk is not None else TicketDesk()
    agent = build_customer_agent(
        model if model is not None else get_model(),
        store if store is not None else Store(),
        tickets,
        search if search is not None else _search_from_settings(),
        people,
        log_path=log_path,
    )
    sessions: dict[str, str] = {}  # token -> customer ID, only inside this app

    app = FastAPI(title="QuickBasket Customer Assistant")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[frontend_origin or get_frontend_origin()],
        allow_methods=["GET", "POST"],
        allow_headers=["Authorization", "Content-Type"],
    )
    bearer = HTTPBearer(auto_error=False)

    def session_token(
        credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    ) -> str:
        """Return the token when it belongs to a session, else answer 401 (A10)."""
        if credentials is None or credentials.credentials not in sessions:
            raise HTTPException(status_code=401, detail="Please log in.")
        return credentials.credentials

    def session_customer(token: Annotated[str, Depends(session_token)]) -> str:
        """Return the customer who owns the session (A3)."""
        return sessions[token]

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/api/login")
    def login(body: LoginRequest) -> dict[str, str]:
        customer_id = normalize_customer_id(body.customer_id)
        ok = check_login(people, customer_id, body.last4)
        level = "INFO" if ok else "WARNING"
        log_event(log_path, "login", level=level, customer_id=customer_id, ok=ok)
        if not ok:
            raise HTTPException(status_code=401, detail="Wrong customer ID or digits.")
        token = secrets.token_urlsafe(32)
        sessions[token] = customer_id
        return {"token": token, "customer_id": customer_id, "name": people[customer_id]["name"]}

    @app.post("/api/logout")
    def logout(token: Annotated[str, Depends(session_token)]) -> dict[str, bool]:
        sessions.pop(token, None)
        return {"ok": True}

    @app.post("/api/chat")
    def chat(
        body: ChatRequest, customer_id: Annotated[str, Depends(session_customer)]
    ) -> dict[str, Any]:
        try:
            answer = chat_once(agent, customer_id, body.chat_id, body.message)
        except Exception as exc:
            log_event(
                log_path,
                "error",
                level="ERROR",
                thread_id=f"{customer_id}:{body.chat_id}",
                customer_id=customer_id,
                where="chat",
                error=type(exc).__name__,  # the full message could hold private details
            )
            answer = {"reply": APOLOGY, "sources": [], "ticket": None}
        return {"chat_id": body.chat_id, **answer}

    @app.get("/api/tickets")
    def my_tickets(customer_id: Annotated[str, Depends(session_customer)]) -> dict[str, Any]:
        return {"tickets": tickets.for_customer(customer_id)}

    return app
