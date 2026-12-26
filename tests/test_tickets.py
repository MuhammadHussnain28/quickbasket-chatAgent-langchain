"""Ticket desk, handover and staff desk tests (T1 to T7, T10 to T12)."""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest

from copilot import cli
from copilot.store import Store
from copilot.tickets import (
    MOVES,
    REASONS,
    STATUSES,
    TicketDesk,
    approve_refund_ticket,
    detect_handover,
    hand_over,
    reject_refund_ticket,
)
from tests.fakes import FakeChatModel
from tests.test_triage import make_triage

KETTLE = {"sku": "E-401", "amount": 6500, "refund_reason": "not_working"}


@pytest.fixture
def desk() -> TicketDesk:
    return TicketDesk()


def _kettle_ticket(desk: TicketDesk) -> str:
    made = desk.create(
        "C-103", "refund_review", "Kettle", category="refund", order_id="QB-1003", refund=KETTLE
    )
    return made["ticket_id"]


def test_T1a_tickets_survive_a_restart(tmp_path: Path) -> None:
    path = tmp_path / "new-folder" / "test.db"
    assert TicketDesk(path).create("C-101", "legal", "First")["ticket_id"] == "T-0001"
    reopened = TicketDesk(path)
    assert reopened.get("T-0001")["summary"] == "First"
    assert reopened.create("C-101", "not_found", "Second")["ticket_id"] == "T-0002"


def test_T2a_ticket_has_every_field(desk: TicketDesk) -> None:
    desk.create("C-101", "not_found", "Help", chat_summary="Call 0300-1234567 " + "x" * 600)
    ticket = desk.get("T-0001")
    assert set(ticket) == {
        "ticket_id", "customer_id", "order_id", "category", "priority", "status", "reason",
        "summary", "chat_summary", "created_at", "updated_at", "staff_reply", "internal_note",
        "sku", "amount", "refund_reason",
    }  # fmt: skip
    assert "[PHONE]" in ticket["chat_summary"]
    assert len(ticket["chat_summary"]) <= 500
    assert ticket["status"] == "open"


@pytest.mark.parametrize(
    "bad",
    [
        {"summary": ""},
        {"summary": "x" * 201},
        {"reason": "bored"},
        {"category": "billing"},
        {"priority": "critical"},
        {"refund": KETTLE},
    ],
)
def test_T2b_bad_ticket_uses_no_number(desk: TicketDesk, bad: dict[str, Any]) -> None:
    good = {"reason": "not_found", "summary": "Help"}
    assert desk.create("C-101", **{**good, **bad})["ok"] is False
    assert desk.create("C-101", "not_found", "x" * 200)["ticket_id"] == "T-0001"


def test_T3a_only_allowed_status_changes(desk: TicketDesk) -> None:
    paths = {
        "open": [],
        "in_progress": ["in_progress"],
        "waiting_on_customer": ["waiting_on_customer"],
        "resolved": ["resolved"],
        "closed": ["resolved", "closed"],
    }
    assert set(paths) == set(STATUSES) == set(MOVES)
    number = 0
    for start, path in paths.items():
        for target in STATUSES:
            number += 1
            ticket_id = desk.create(f"C-{number}", "not_found", "Help")["ticket_id"]
            assert all(desk.set_status(ticket_id, step)["ok"] for step in path)
            assert desk.set_status(ticket_id, target)["ok"] is (target in MOVES[start])
    assert desk.set_status("T-0001", "flying")["ok"] is False
    assert desk.set_status("T-9999", "resolved")["ok"] is False


def test_T4a_priority_comes_from_the_reason(desk: TicketDesk) -> None:
    for reason, priority in REASONS.items():
        assert desk.get(desk.create("C-101", reason, "x")["ticket_id"])["priority"] == priority
    raised = desk.create("C-102", "not_found", "x", priority="urgent")["ticket_id"]
    kept = desk.create("C-102", "legal", "x", priority="low")["ticket_id"]
    assert desk.get(raised)["priority"] == "urgent"
    assert desk.get(kept)["priority"] == "high"


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        ("Mujhe INSAAN  se baat karni hai", "asked_for_human"),
        ("I want to talk to a real person", "asked_for_human"),
        ("Where is my order?", None),
        ("The kettle gave a shock, I will call my lawyer, get me a manager", "safety"),
        ("I will call my lawyer, get me a manager", "legal"),
        ("I was shocked by the price", None),
        ("", None),
    ],
)
def test_T5_handover_reason(text: str, reason: str | None) -> None:
    assert detect_handover(text) == reason


def _hand_over(desk: TicketDesk, model: Any, text: str, **extra: Any) -> tuple[dict, list]:
    events: list[tuple[str, dict[str, Any]]] = []
    result = hand_over(
        desk,
        model,
        lambda event, **fields: events.append((event, fields)),
        customer_id="C-103",
        reason="asked_for_human",
        text=text,
        **extra,
    )
    return result, events


def test_T6a_triage_result_is_on_the_ticket(desk: TicketDesk) -> None:
    triage = make_triage(category="complaint", priority="urgent", summary="Rider was rude")
    _hand_over(desk, FakeChatModel(structured_responses=[triage]), "Your rider! Get me a human")
    ticket = desk.get("T-0001")
    assert (ticket["category"], ticket["priority"]) == ("complaint", "urgent")
    assert ticket["summary"] == "Rider was rude"
    assert "english" in ticket["internal_note"]


def test_T6a_ticket_survives_a_broken_triage(desk: TicketDesk) -> None:
    result, events = _hand_over(desk, FakeChatModel(), "Get me a human")
    assert result["ok"] is True
    assert desk.get("T-0001")["priority"] == "normal"
    assert desk.get("T-0001")["summary"] == "Get me a human"
    assert "ticket_created" in [name for name, _ in events]


def test_T6b_triage_ai_never_sees_a_phone_number(desk: TicketDesk) -> None:
    model = FakeChatModel(structured_responses=[make_triage()])
    _hand_over(desk, model, "Call me on 0300-1234567, I want a human")
    assert "0300-1234567" not in str(model.recorded_messages)
    assert "[PHONE]" in str(model.recorded_messages)


def test_T6c_only_new_tickets_are_triaged(desk: TicketDesk) -> None:
    model = FakeChatModel(structured_responses=[make_triage(), make_triage()])
    _hand_over(desk, model, "human please")
    _hand_over(desk, model, "human please!")
    assert len(model.recorded_messages) == 1


def test_T7a_same_problem_gives_the_same_ticket(desk: TicketDesk) -> None:
    first = desk.create("C-103", "asked_for_human", "Person please")
    second = desk.create("C-103", "asked_for_human", "Still waiting")
    assert (first["existing"], second["existing"]) == (False, True)
    assert first["ticket_id"] == second["ticket_id"]
    assert "Still waiting" in desk.get("T-0001")["internal_note"]
    assert desk.create("C-101", "asked_for_human", "Me too")["ticket_id"] == "T-0002"
    desk.set_status("T-0001", "resolved")
    assert desk.create("C-103", "asked_for_human", "Again")["existing"] is False


def test_T7b_same_order_can_only_get_more_urgent(desk: TicketDesk) -> None:
    desk.create("C-103", "not_found", "Question", order_id="QB-1003")
    again = desk.create("C-103", "safety", "It smokes", order_id="QB-1003")
    assert again["ticket_id"] == "T-0001"
    assert desk.get("T-0001")["priority"] == "urgent"
    desk.create("C-103", "not_found", "One more thing", order_id="QB-1003")
    assert desk.get("T-0001")["priority"] == "urgent"


def test_T7c_refund_is_never_lost_in_an_existing_ticket(desk: TicketDesk) -> None:
    desk.create("C-103", "not_found", "Question", order_id="QB-1003")
    assert _kettle_ticket(desk) == "T-0001"
    assert desk.get("T-0001")["amount"] == 6500
    assert _kettle_ticket(desk) == "T-0001"
    other = {"sku": "X-1", "amount": 2000, "refund_reason": "damaged"}
    made = desk.create("C-103", "refund_review", "Other item", order_id="QB-1003", refund=other)
    assert made["ticket_id"] == "T-0002"


def test_ticket_numbers_are_unique_with_two_programs(tmp_path: Path) -> None:
    desks = [TicketDesk(tmp_path / "test.db") for _ in range(2)]
    with ThreadPoolExecutor(8) as pool:
        made = list(pool.map(lambda n: desks[n % 2].create(f"C-{n}", "legal", "x"), range(100)))
    assert len({ticket["ticket_id"] for ticket in made}) == 100


def test_T10_customers_never_see_internal_notes(desk: TicketDesk) -> None:
    desk.create("C-101", "not_found", "Mine")
    desk.create("C-103", "not_found", "Not mine")
    desk.add_note("T-0001", "difficult customer")
    tickets = desk.for_customer("C-101")
    assert [set(ticket) for ticket in tickets] == [
        {"ticket_id", "status", "summary", "order_id", "staff_reply"}
    ]
    assert "difficult" not in str(tickets)


def test_T11a_urgent_first_then_oldest(desk: TicketDesk) -> None:
    for number, reason in enumerate(["not_found", "legal", "safety", "legal", "safety"], start=1):
        desk.create(f"C-{number}", reason, "x")
    desk.set_status("T-0005", "resolved")
    assert [t["ticket_id"] for t in desk.open_tickets()] == ["T-0003", "T-0002", "T-0004", "T-0001"]


def test_T11_reply_waits_for_the_customer(desk: TicketDesk) -> None:
    desk.create("C-101", "not_found", "Help")
    assert desk.reply("T-0001", "On the way")["ok"] is True
    assert desk.reply("T-0001", "Nearly there")["ok"] is True
    ticket = desk.for_customer("C-101")[0]
    assert (ticket["status"], ticket["staff_reply"]) == ("waiting_on_customer", "Nearly there")
    desk.set_status("T-0001", "resolved")
    assert desk.reply("T-0001", "Too late")["ok"] is False
    assert desk.reply("T-9999", "Hello")["ok"] is False


def test_T11b_approve_pays_and_resolves(desk: TicketDesk) -> None:
    store = Store(today="2026-12-21")
    result = approve_refund_ticket(desk, store, _kettle_ticket(desk))
    assert result == {"ok": True, "refund_id": "RF-0001", "amount": 6500}
    ticket = desk.get("T-0001")
    assert ticket["status"] == "resolved"
    assert "6,500" in ticket["staff_reply"]
    assert approve_refund_ticket(desk, store, "T-0001")["ok"] is False
    assert len(store.list_refunds()) == 1


def test_T11c_approval_on_day_8_pays_nothing(desk: TicketDesk) -> None:
    store = Store(today="2026-12-22")
    result = approve_refund_ticket(desk, store, _kettle_ticket(desk))
    assert result["ok"] is False
    assert "expired" in result["error"]
    assert desk.get("T-0001")["status"] == "open"
    assert store.list_refunds() == []


def test_T11d_reject_needs_a_reason(desk: TicketDesk) -> None:
    ticket_id = _kettle_ticket(desk)
    assert reject_refund_ticket(desk, ticket_id, "  ")["ok"] is False
    assert reject_refund_ticket(desk, ticket_id, "Photo shows misuse")["ok"] is True
    ticket = desk.for_customer("C-103")[0]
    assert ticket["status"] == "resolved"
    assert "Photo shows misuse" in ticket["staff_reply"]


def test_T11e_only_open_refund_tickets_can_be_decided(desk: TicketDesk) -> None:
    store = Store(today="2026-12-21")
    desk.create("C-101", "not_found", "Just a question")
    for ticket_id in ["T-0001", "T-9999"]:
        assert approve_refund_ticket(desk, store, ticket_id)["ok"] is False
        assert reject_refund_ticket(desk, ticket_id, "No")["ok"] is False
    assert desk.get("T-0001")["status"] == "open"


@pytest.fixture
def staff(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TicketDesk:
    """A saved desk, with the staff commands pointed at the same files."""
    path = tmp_path / "test.db"
    monkeypatch.setenv("DB_PATH", str(path))
    monkeypatch.setenv("STORE_TODAY", "2026-12-21")
    monkeypatch.setattr(cli, "DEFAULT_LOG_PATH", tmp_path / "log.jsonl")
    return TicketDesk(path)


def test_T11f_staff_commands(staff: TicketDesk, capsys: pytest.CaptureFixture[str]) -> None:
    _kettle_ticket(staff)
    staff.create("C-101", "not_found", "Gift cards?")
    cli.main(["staff", "tickets"])
    listing = capsys.readouterr().out
    assert listing.index("T-0001") < listing.index("T-0002")
    cli.main(["staff", "ticket", "t-0001"])
    assert "refund_reason" in capsys.readouterr().out
    cli.main(["staff", "reply", "T-0002", "Not yet, sorry"])
    assert staff.get("T-0002")["staff_reply"] == "Not yet, sorry"
    cli.main(["staff", "status", "T-0002", "resolved"])
    assert staff.get("T-0002")["status"] == "resolved"
    cli.main(["staff", "approve", "T-0001"])
    assert "RF-0001" in capsys.readouterr().out
    assert staff.get("T-0001")["status"] == "resolved"


def test_T11f_reject_command(staff: TicketDesk) -> None:
    _kettle_ticket(staff)
    cli.main(["staff", "reject", "T-0001", "Too old"])
    assert "Too old" in staff.get("T-0001")["staff_reply"]


@pytest.mark.parametrize(
    "command", [["ticket", "T-9999"], ["approve", "T-9999"], ["status", "T-9999", "closed"]]
)
def test_T11f_wrong_number_gives_a_short_message(
    staff: TicketDesk, capsys: pytest.CaptureFixture[str], command: list[str]
) -> None:
    with pytest.raises(SystemExit):
        cli.main(["staff", *command])
    assert "T-9999" in capsys.readouterr().err


def test_T12_staff_decisions_are_logged(staff: TicketDesk) -> None:
    _kettle_ticket(staff)
    cli.main(["staff", "approve", "T-0001"])
    lines = [json.loads(line) for line in cli.DEFAULT_LOG_PATH.read_text("utf-8").splitlines()]
    events = {line["event"]: line for line in lines}
    assert set(events) == {"approval", "refund_paid", "ticket_updated"}
    assert events["approval"]["decision"] == "approve"
    assert events["refund_paid"]["refund_id"] == "RF-0001"
    assert events["ticket_updated"]["status"] == "resolved"
    assert all(line["customer_id"] == "C-103" for line in lines)
