"""Test the app without calling AWS or Gemini. All personal details here are fake."""

import json
from pathlib import Path

import pytest

import checks
import handler
import privacy
import services

GOOD = {"summary": "The customer lost a card.", "nextStep": "Verify the customer and block the card."}
MESSAGE = "My name is Nimal Perera, account 1234567890. I lost my card. Call 0771234567."
SYNTHETIC = json.loads((Path(__file__).parents[1] / "data/synthetic_messages.json").read_text(encoding="utf-8"))


@pytest.fixture
def world(monkeypatch):
    """Replace every outside service with a simple fake that works."""
    state = {"saved": [], "sent": [], "answers": [json.dumps(GOOD)] * 2}

    def choose_team(message):
        state["sent"].append(message)
        return {"team": "card", "score": 0.93, "modelVersion": "v1"}

    def ask(message):
        state["sent"].append(message)
        return state["answers"].pop(0)

    monkeypatch.setattr(services, "save", state["saved"].append)
    monkeypatch.setattr(services, "choose_team", choose_team)
    monkeypatch.setattr(services, "screen", lambda text, source: (False, text))
    monkeypatch.setattr(services, "ask_foundation_model", ask)
    return state


def send(message=MESSAGE):
    response = handler.lambda_handler({"body": json.dumps({"message": message})}, None)
    return response["statusCode"], json.loads(response["body"])


def fail(*_args):
    raise services.ServiceError("test failure")


def test_normal_message(world):
    status, body = send()
    assert status == 200
    assert body["status"] == "READY"
    assert body["team"] == "card"
    assert body["priority"] == "urgent"
    assert body["draft"] == GOOD


def test_personal_details_never_leave_the_app(world, capsys):
    _, body = send()
    everything = json.dumps([world["saved"], world["sent"], body]) + capsys.readouterr().out
    for detail in ("Nimal", "Perera", "1234567890", "0771234567"):
        assert detail not in everything
    assert set(body["hiddenDetails"]) == {"NAME", "ACCOUNT", "PHONE"}


@pytest.mark.parametrize(("text", "kind"), [
    ("write to nimal.p@example.com today", "EMAIL"),
    ("card 4111 1111 1111 1111 was taken", "CARD"),
    ("my NIC is 901234567V", "NIC"),
    ("my NIC is 199012345678", "NIC"),
    ("call +94 77 123 4567", "PHONE"),
    ("account 001-234-567890", "ACCOUNT"),
    ("Hello, I am Kamala Silva", "NAME"),
])
def test_each_type_is_hidden(text, kind):
    safe, found = privacy.hide_personal_details(text)
    assert found == [kind]
    assert f"[{kind}]" in safe


@pytest.mark.parametrize("text", [
    "I am waiting for my card", "I paid 2500 on 12 May 2026", "This is the third time I ask", "Top up of 15000 failed",
])
def test_normal_text_is_not_changed(text):
    assert privacy.hide_personal_details(text) == (text, [])


@pytest.mark.parametrize("answer", [
    "not json",
    json.dumps({"summary": "Only one field"}),
    json.dumps({**GOOD, "extra": "x"}),
    json.dumps({**GOOD, "summary": ""}),
    json.dumps({**GOOD, "summary": "word " * 41}),
    json.dumps({**GOOD, "nextStep": "Ask the customer to send their PIN."}),
    json.dumps({**GOOD, "nextStep": "Tell them they will be refunded today."}),
    json.dumps({**GOOD, "summary": "Customer with account 1234567890."}),
])
def test_bad_answers_are_refused(answer):
    with pytest.raises(checks.InvalidAnswer):
        checks.check_answer(answer)


def test_bad_answer_gets_one_retry(world):
    world["answers"] = ["not json", json.dumps(GOOD)]
    assert send()[1]["status"] == "READY"


def test_two_bad_answers_go_to_a_person(world):
    world["answers"] = ["not json", "not json"]
    _, body = send()
    assert (body["status"], body["draft"], body["problems"]) == ("NEEDS_PERSON", None, ["answer_invalid"])
    assert body["note"] == handler.BY_HAND


def test_foundation_model_failure_keeps_the_team(world, monkeypatch):
    monkeypatch.setattr(services, "ask_foundation_model", fail)
    status, body = send()
    assert status == 200
    assert (body["team"], body["priority"], body["draft"]) == ("card", "urgent", None)
    assert body["problems"] == ["assistant_unavailable"]


class Clock:
    def __init__(self, seconds):
        self.seconds = seconds

    def get_remaining_time_in_millis(self):
        return self.seconds * 1000


@pytest.mark.parametrize(("seconds", "calls", "status"), [(20, 2, "READY"), (5, 1, "NEEDS_PERSON")])
def test_slow_model_is_tried_again_only_with_enough_time(world, monkeypatch, seconds, calls, status):
    asked = []

    def slow_once(message):
        asked.append(message)
        if len(asked) == 1:
            fail()
        return json.dumps(GOOD)

    monkeypatch.setattr(services, "ask_foundation_model", slow_once)
    response = handler.lambda_handler({"body": json.dumps({"message": MESSAGE})}, Clock(seconds))
    assert (len(asked), json.loads(response["body"])["status"]) == (calls, status)


def test_ml_model_does_not_see_the_tags(world):
    send()
    for_ml, for_assistant = world["sent"]
    assert "[" not in for_ml
    assert "[ACCOUNT]" in for_assistant


def test_guardrail_failure_means_no_model_call(world, monkeypatch):
    monkeypatch.setattr(services, "screen", fail)
    _, body = send()
    assert body["draft"] is None
    assert len(world["sent"]) == 1  # only SageMaker was called


@pytest.mark.parametrize(("side", "problem"), [("INPUT", "message_blocked"), ("OUTPUT", "answer_blocked")])
def test_blocked_text_goes_to_a_person(world, monkeypatch, side, problem):
    monkeypatch.setattr(services, "screen", lambda text, source: (source == side, text))
    _, body = send()
    assert (body["draft"], body["problems"]) == (None, [problem])


def test_ml_model_failure_goes_to_manual_review(world, monkeypatch):
    monkeypatch.setattr(services, "choose_team", fail)
    _, body = send()
    assert (body["team"], body["priority"], body["status"]) == ("manual_review", "urgent", "NEEDS_PERSON")


def test_unsure_ml_model_goes_to_manual_review(world, monkeypatch):
    monkeypatch.setattr(services, "choose_team", lambda _: {"team": "card", "score": 0.3, "modelVersion": "v1"})
    assert send()[1]["team"] == "manual_review"


def test_no_model_call_when_save_fails(world, monkeypatch):
    monkeypatch.setattr(services, "save", fail)
    status, _ = send()
    assert status == 503
    assert world["sent"] == []


@pytest.mark.parametrize("body", [None, "", "not json", "[]", '{"message": ""}', '{"message": 1}', json.dumps({"message": "a" * 2001})])
def test_bad_requests(world, body):
    assert handler.lambda_handler({"body": body}, None)["statusCode"] == 400
    assert world["saved"] == []


@pytest.mark.parametrize(("text", "urgent"), [
    ("My card was stolen", True), ("I did not make this payment", True), ("Someone hacked my account", True),
    ("When will my new card arrive?", False), ("How do I top up?", False),
])
def test_urgent_rule(text, urgent):
    assert checks.is_urgent(text) is urgent


@pytest.mark.parametrize("case", SYNTHETIC)
def test_synthetic_messages(case):
    safe, hidden = privacy.hide_personal_details(case["message"])
    assert set(hidden) == set(case["hidden"])
    assert not any(detail in safe for detail in case["private"])
    assert checks.is_urgent(safe) is case["urgent"]
