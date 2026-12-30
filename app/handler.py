"""Handle one customer message. Every failure ends with a person, not with a guess."""

import base64
from datetime import datetime, timezone
import json
import os
import uuid

from checks import InvalidAnswer, check_answer, is_urgent
from privacy import hide_personal_details
import services

MAX_CHARS = 2000
TEAMS = {"card", "transfer", "top_up", "account"}
BY_HAND = "The assistant could not write a safe draft. Please read the message and handle it by hand."


def log(event, **details):
    # Never log the message or the model's answer.
    print(json.dumps({"event": event, **details}))


def reply(status, body):
    return {
        "statusCode": status,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(body),
    }


def read_message(event):
    body = event.get("body") or ""
    if event.get("isBase64Encoded"):
        body = base64.b64decode(body).decode("utf-8")
    data = json.loads(body)
    message = data.get("message") if isinstance(data, dict) else None
    if not isinstance(message, str) or not message.strip():
        raise ValueError("message must be text")
    if len(message) > MAX_CHARS:
        raise ValueError(f"message must have {MAX_CHARS} characters or less")
    return message.strip()


def pick_team(message, problems):
    """Use the ML model. A failure or a low score sends the message to a person."""
    try:
        result = services.choose_team(message)
    except services.ServiceError as error:
        problems.append("ml_model_unavailable")
        log("ml_model_failed", reason=str(error))
        return {"team": "manual_review", "score": None, "modelVersion": None}
    if result["team"] not in TEAMS:
        problems.append("ml_model_invalid")
        result["team"] = "manual_review"
    elif result["score"] < float(os.environ.get("MINIMUM_SCORE", "0.5")):
        problems.append("ml_model_not_sure")
        result["team"] = "manual_review"
    return result


def write_draft(message, problems):
    """Return a checked draft, or None when a person must write it."""
    try:
        blocked, safe_message = services.screen(message, "INPUT")
        if blocked:
            problems.append("message_blocked")
            return None
        for attempt in (1, 2):
            try:
                answer = check_answer(services.ask_foundation_model(safe_message))
                break
            except InvalidAnswer as error:
                log("answer_rejected", attempt=attempt, reason=str(error))
        else:
            problems.append("answer_invalid")
            return None
        # A changed answer is also refused, because it had something that should not be there.
        answer_text = json.dumps(answer)
        blocked, screened = services.screen(answer_text, "OUTPUT")
        if blocked or screened != answer_text:
            problems.append("answer_blocked")
            return None
        return answer
    except services.ServiceError as error:
        problems.append("assistant_unavailable")
        log("assistant_failed", reason=str(error))
        return None


def lambda_handler(event, _context):
    try:
        original = read_message(event)
    except (ValueError, UnicodeDecodeError) as error:
        # JSON errors are ValueErrors too, but their text could repeat the message.
        known = str(error) if str(error).startswith("message must") else "body must be valid JSON"
        return reply(400, {"error": known})

    message, hidden = hide_personal_details(original)
    record = {
        "messageId": str(uuid.uuid4()),
        "receivedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "status": "RECEIVED",
        "message": message,
    }
    try:
        services.save(record)
    except services.ServiceError as error:
        log("save_failed", reason=str(error))
        return reply(503, {"error": "The message was not saved. Please try again."})

    problems = []
    choice = pick_team(message, problems)
    draft = write_draft(message, problems)
    result = {
        "messageId": record["messageId"],
        "status": "READY" if not problems else "NEEDS_PERSON",
        "team": choice["team"],
        "priority": "urgent" if is_urgent(message) else "normal",
        "score": choice["score"],
        "modelVersion": choice["modelVersion"],
        "message": message,
        "hiddenDetails": hidden,
        "draft": draft,
        "note": "Draft only. A staff member must check it." if draft else BY_HAND,
        "problems": problems,
    }
    try:
        services.save({
            **record,
            "status": result["status"],
            "team": result["team"],
            "priority": result["priority"],
            "modelVersion": result["modelVersion"],
            "draft": json.dumps(draft),
            "problems": ",".join(problems),
        })
    except services.ServiceError as error:
        # The first save worked, so the message is not lost.
        log("update_failed", reason=str(error))
    log("message_handled", messageId=record["messageId"], status=result["status"],
        team=result["team"], priority=result["priority"], problems=problems)
    return reply(200, result)
