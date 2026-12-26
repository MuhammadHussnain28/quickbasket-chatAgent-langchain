"""The backend for the website: login, chat and tickets (A1, A2, A8 to A12)."""

# No "from __future__ import annotations" here: FastAPI must read the real types
# of the functions inside create_app.

import secrets
import time
from collections.abc import Callable
from pathlib import Path
from typing import Annotated, Any

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.staticfiles import StaticFiles
from langchain_core.messages import HumanMessage
from pydantic import BaseModel, Field

from copilot.config import (
    get_db_path,
    get_embeddings,
    get_frontend_origin,
    get_index_name,
    get_max_messages,
    get_min_score,
    get_model,
    get_vector_client,
)
from copilot.customer_agent import (
    APOLOGY,
    build_customer_agent,
    check_login,
    load_customers,
    normalize_customer_id,
    run_message,
    thread_config,
)
from copilot.knowledge import HelpSearch
from copilot.limits import LoginLock, MessageLimit
from copilot.logs import log_event
from copilot.safety import check_input
from copilot.store import Store
from copilot.tickets import TicketDesk, chat_summary, detect_handover, hand_over
from copilot.triage import find_order_id

WEB_DIR = Path(__file__).resolve().parent.parent / "web"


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
    max_messages: int | None = None,
    clock: Callable[[], float] = time.monotonic,
) -> FastAPI:
    """Build the backend. Anything left out is made from the settings, so tests can pass fakes."""
    people = customers if customers is not None else load_customers()
    tickets = desk if desk is not None else TicketDesk(get_db_path())
    chat_model = model if model is not None else get_model()
    agent = build_customer_agent(
        chat_model,
        store if store is not None else Store(db_path=get_db_path()),
        tickets,
        search if search is not None else _search_from_settings(),
        people,
        log_path=log_path,
    )
    sessions: dict[str, str] = {}  # token -> customer ID, only inside this app
    message_limit = MessageLimit(
        max_messages if max_messages is not None else get_max_messages(), clock
    )
    login_lock = LoginLock(clock)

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
        result = login_lock.check(customer_id, check_login(people, customer_id, body.last4))
        ok = result == "ok"
        level = "INFO" if ok else "WARNING"
        log_event(log_path, "login", level=level, customer_id=customer_id, ok=ok)
        if result == "locked":
            detail = "Too many wrong tries. Please try again in 10 minutes."
            raise HTTPException(status_code=429, detail=detail)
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
        def log(event: str, level: str = "INFO", **fields: Any) -> None:
            thread_id = f"{customer_id}:{body.chat_id}"
            ids = {"thread_id": thread_id, "customer_id": customer_id}
            log_event(log_path, event, level=level, **ids, **fields)

        if not message_limit.allow(customer_id):
            log("rate_limited", level="WARNING")
            detail = "You have sent many messages. Please wait up to 10 minutes and try again."
            raise HTTPException(status_code=429, detail=detail)

        def make_ticket(reason: str) -> dict[str, str] | None:
            """Hand this message to our team. A failure here never stops the chat."""
            try:
                past = agent.get_state(thread_config(customer_id, body.chat_id)).values
                messages = [*past.get("messages", []), HumanMessage(content=body.message)]
                order_id = find_order_id(body.message)
                own = order_id in people[customer_id]["order_ids"]
                made = hand_over(
                    tickets,
                    chat_model,
                    log,
                    customer_id=customer_id,
                    reason=reason,
                    text=body.message,
                    order_id=order_id if own else None,
                    chat=chat_summary(messages),
                )
                return {"ticket_id": made["ticket_id"], "status": made["status"]}
            except Exception as exc:
                log("error", level="ERROR", where="handover", error=type(exc).__name__)
                return None

        # Decided by our rules before the AI answers. Blocked messages make no ticket here.
        reason = None if check_input(body.message) else detect_handover(body.message)
        ticket = make_ticket(reason) if reason else None
        try:
            answer, tool_broke = run_message(
                agent,
                customer_id,
                body.chat_id,
                body.message,
                ticket_id=ticket["ticket_id"] if ticket else None,
            )
        except Exception as exc:
            # Only the error type: the full message could hold private details.
            log("error", level="ERROR", where="chat", error=type(exc).__name__)
            answer, tool_broke = {"reply": APOLOGY, "sources": [], "ticket": None}, False

        # A safety ticket is the most important one, so the customer sees that one.
        if reason != "safety" or not ticket:
            ticket = answer["ticket"] or ticket
        if tool_broke and not ticket:
            ticket = make_ticket("tool_error")
        if ticket:
            status = ticket["status"].replace("_", " ")
            ending = f"Ticket {ticket['ticket_id']} ({status}). Our team replies within 24 hours."
            if reason == "safety":
                ending = f"Your message is marked as urgent.\n{ending}"
            answer["reply"] = f"{answer['reply']}\n\n{ending}"
        return {"chat_id": body.chat_id, **answer, "ticket": ticket}

    @app.get("/api/tickets")
    def my_tickets(customer_id: Annotated[str, Depends(session_customer)]) -> dict[str, Any]:
        return {"tickets": tickets.for_customer(customer_id)}

    # The website itself. Last, so that every /api address above wins.
    app.mount("/", StaticFiles(directory=WEB_DIR, html=True), name="web")
    return app
