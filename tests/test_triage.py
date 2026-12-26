"""Triage tests (R19 to R23). The AI is a fake that returns scripted results."""

from __future__ import annotations

from typing import Any

import pytest

from copilot import cli
from copilot.triage import TicketTriage, apply_priority_rules, triage_message
from tests.fakes import FakeChatModel


def make_triage(**changes: Any) -> TicketTriage:
    values = {
        "category": "other",
        "priority": "low",
        "language": "english",
        "summary": "A question",
        "needs_human": False,
    }
    return TicketTriage(**{**values, **changes})


def test_R19a_triage_asks_the_ai_once_and_applies_the_rules() -> None:
    model = FakeChatModel(structured_responses=[make_triage()])
    result = triage_message("The kettle gave a SHOCK and smoke came out", model)
    assert (result.priority, result.needs_human) == ("urgent", True)
    assert len(model.recorded_messages) == 1


def test_R19b_unknown_values_are_refused() -> None:
    with pytest.raises(ValueError):
        make_triage(category="billing")
    with pytest.raises(ValueError):
        make_triage(priority="critical")
    with pytest.raises(ValueError):
        make_triage(language="french")


@pytest.mark.parametrize(
    ("ai_order", "text", "expected"),
    [
        (None, "order qb 1017 nahi aaya", "QB-1017"),
        ("qb1005", "Where is it?", "QB-1005"),
        ("my order", "Where is it?", None),
        (None, "Where is it?", None),
    ],
)
def test_R20a_order_id_is_clean_or_none(
    ai_order: str | None, text: str, expected: str | None
) -> None:
    assert apply_priority_rules(make_triage(order_id=ai_order), text).order_id == expected


@pytest.mark.parametrize("word", ["fire", "Sparks", "burnt", "aag", "dhuaan", "bimar", "ulti"])
def test_R21_safety_words_are_urgent(word: str) -> None:
    result = apply_priority_rules(make_triage(), f"help {word}!")
    assert (result.priority, result.needs_human) == ("urgent", True)


@pytest.mark.parametrize("text", ["I was shocked by the price", "firewood please", "multiple items"])
def test_R21a_only_whole_safety_words_count(text: str) -> None:
    assert apply_priority_rules(make_triage(), text).priority == "low"


@pytest.mark.parametrize(("before", "after"), [("low", "high"), ("high", "high"), ("urgent", "urgent")])
def test_R22a_legal_words_are_at_least_high(before: str, after: str) -> None:
    result = apply_priority_rules(make_triage(priority=before), "I will go to the Police")
    assert (result.priority, result.needs_human) == (after, True)


def test_R22b_social_media_counts_with_extra_spaces() -> None:
    assert apply_priority_rules(make_triage(), "on social   media").priority == "high"


def test_R23a_summary_has_at_most_120_characters_on_one_line() -> None:
    result = apply_priority_rules(make_triage(summary="word\n" * 60), "hi")
    assert len(result.summary) <= 120
    assert "\n" not in result.summary


def test_R19c_triage_command_prints_the_result(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    model = FakeChatModel(structured_responses=[make_triage(category="product_question")])
    monkeypatch.setattr(cli, "get_model", lambda: model)
    cli.main(["triage", "Do you have rice?"])
    assert "product_question" in capsys.readouterr().out
