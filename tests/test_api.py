"""Backend tests (A1, A2, A8, A10 to A12). TestClient needs no running server."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from copilot.api import create_app
from copilot.customer_agent import APOLOGY, load_customers
from copilot.store import Store
from copilot.tickets import TicketDesk
from tests.fakes import FakeChatModel, make_tool_call
from tests.test_customer_agent import FakeSearch

ORIGIN = "http://localhost:3000"


class Backend:
    """A backend with fakes, plus shortcuts for the tests."""

    def __init__(self, tmp_path: Path, responses: list[Any]) -> None:
        self.desk = TicketDesk()
        self.model = FakeChatModel(responses=responses)
        self.log_path = tmp_path / "log.jsonl"
        app = create_app(
            model=self.model,
            store=Store(today="2026-12-21"),
            desk=self.desk,
            search=FakeSearch(),
            customers=load_customers(),
            log_path=self.log_path,
            frontend_origin=ORIGIN,
        )
        self.http = TestClient(app)

    def login(self, customer_id: str = "C-101", last4: str = "4567") -> Any:
        return self.http.post("/api/login", json={"customer_id": customer_id, "last4": last4})

    def headers(self, customer_id: str = "C-101", last4: str = "4567") -> dict[str, str]:
        return {"Authorization": f"Bearer {self.login(customer_id, last4).json()['token']}"}

    def chat(self, headers: dict[str, str], message: str, chat_id: str = "chat-1") -> Any:
        body = {"chat_id": chat_id, "message": message}
        return self.http.post("/api/chat", json=body, headers=headers)


@pytest.fixture
def backend(tmp_path: Path) -> Backend:
    return Backend(tmp_path, ["Hello Ayesha!", "Second reply"])


def test_A1b_wrong_id_and_wrong_digits_look_the_same(backend: Backend) -> None:
    good = backend.login()
    assert good.status_code == 200
    assert good.json()["customer_id"] == "C-101"
    assert good.json()["name"] == "Ayesha Siddiqui"
    wrong_digits, wrong_id = backend.login(last4="0000"), backend.login(customer_id="C-999")
    assert wrong_digits.status_code == wrong_id.status_code == 401
    assert wrong_digits.json() == wrong_id.json() == {"detail": "Wrong customer ID or digits."}


def test_A2a_tokens_are_long_and_different(backend: Backend) -> None:
    first, second = backend.login().json()["token"], backend.login().json()["token"]
    assert first != second
    assert min(len(first), len(second)) >= 32


def test_A2b_token_stops_working_after_logout(backend: Backend) -> None:
    headers = backend.headers()
    assert backend.http.post("/api/logout", headers=headers).json() == {"ok": True}
    assert backend.chat(headers, "Hello").status_code == 401


def test_A8a_health_needs_no_token(backend: Backend) -> None:
    assert backend.http.get("/api/health").json() == {"status": "ok"}


def test_A8b_tickets_are_only_my_own(backend: Backend) -> None:
    backend.desk.create("C-101", "not_found", "Mine")
    backend.desk.create("C-103", "not_found", "Not mine")
    tickets = backend.http.get("/api/tickets", headers=backend.headers()).json()["tickets"]
    assert [ticket["summary"] for ticket in tickets] == ["Mine"]
    assert set(tickets[0]) == {"ticket_id", "status", "summary", "order_id", "staff_reply"}


def test_A9_chat_answer_has_all_parts(backend: Backend) -> None:
    answer = backend.chat(backend.headers(), "Hello")
    assert answer.status_code == 200
    assert answer.json() == {
        "chat_id": "chat-1",
        "reply": "Hello Ayesha!",
        "sources": [],
        "ticket": None,
    }


@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer wrong"}])
def test_A10a_no_valid_token_is_401(backend: Backend, headers: dict[str, str]) -> None:
    assert backend.chat(headers, "Hello").status_code == 401
    assert backend.http.get("/api/tickets", headers=headers).status_code == 401
    assert backend.http.post("/api/logout", headers=headers).status_code == 401
    assert backend.model.recorded_messages == []


def test_A10b_only_our_website_may_call_from_a_browser(backend: Backend) -> None:
    ours = backend.http.get("/api/health", headers={"Origin": ORIGIN})
    other = backend.http.get("/api/health", headers={"Origin": "http://evil.example"})
    assert ours.headers["access-control-allow-origin"] == ORIGIN
    assert "access-control-allow-origin" not in other.headers


@pytest.mark.parametrize("chat_id", ["", "x" * 65])
def test_bad_chat_id_is_refused(backend: Backend, chat_id: str) -> None:
    assert backend.chat(backend.headers(), "Hello", chat_id=chat_id).status_code == 422


def test_A11b_broken_ai_gives_an_apology_then_works_again(tmp_path: Path) -> None:
    backend = Backend(tmp_path, [{"bad": "script"}, "I am back"])
    headers = backend.headers()
    broken = backend.chat(headers, "Hello")
    assert broken.status_code == 200
    assert broken.json()["reply"] == APOLOGY
    assert backend.chat(headers, "Hello again").json()["reply"] == "I am back"
    assert '"event": "error"' in backend.log_path.read_text(encoding="utf-8")


def test_A12a_logs_have_customer_id_and_never_the_token(tmp_path: Path) -> None:
    backend = Backend(tmp_path, [make_tool_call("get_my_orders", {}), "Here."])
    token = backend.login().json()["token"]
    backend.login(last4="0000")
    backend.chat({"Authorization": f"Bearer {token}"}, "My orders")
    log = backend.log_path.read_text(encoding="utf-8")
    assert token not in log
    assert log.count('"event": "login"') == 2
    assert '"level": "WARNING", "event": "login"' in log
    assert all('"customer_id": "C-101"' in line for line in log.splitlines())
