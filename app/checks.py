"""Bank rules: find urgent messages and check the foundation model's answer.

Checking the JSON fields and word limits follows the workshop's analyze function (MIT licence).
The bank safety rules are our own.
"""

import json
import re

from privacy import has_personal_details

LIMITS = {"summary": 40, "nextStep": 40}

URGENT = re.compile(
    r"\b(?:lost|stolen|stole|missing)\b.{0,40}\b(?:card|wallet|purse|phone)\b"
    r"|\b(?:card|wallet|purse|phone)\b.{0,40}\b(?:lost|stolen|missing)\b"
    r"|\b(?:fraud|scam|hacked|compromised|unauthori[sz]ed)\b"
    r"|\b(?:did not|didn't|didnt|never|do not|don't|dont)\b.{0,20}\b(?:make|made|recogni[sz]e|authori[sz]e|approve)\b",
    re.IGNORECASE,
)
SECRET = r"(?:pin|password|passcode|otp|one[- ]time (?:code|password)|cvv|security code)"
ASKS_FOR_SECRET = re.compile(
    rf"\b(?:ask|request|send|share|give|tell|provide|confirm|reply|obtain|collect)\b.{{0,60}}\b{SECRET}\b",
    re.IGNORECASE,
)
PROMISE = re.compile(
    r"\b(?:guarantee[sd]?|promise[sd]?|will (?:definitely |certainly )?(?:be refunded|get (?:a|your|their) (?:full )?refund|receive (?:a|your|their) (?:full )?refund))\b",
    re.IGNORECASE,
)


class InvalidAnswer(ValueError):
    """The foundation model's answer must not be used."""


def is_urgent(message):
    return bool(URGENT.search(message))


def check_answer(text):
    """Return the answer as a dictionary, or raise InvalidAnswer."""
    try:
        answer = json.loads(text)
    except (TypeError, ValueError) as error:
        raise InvalidAnswer("not valid JSON") from error
    if not isinstance(answer, dict) or set(answer) != set(LIMITS):
        raise InvalidAnswer("wrong fields")
    for field, max_words in LIMITS.items():
        value = answer[field]
        if not isinstance(value, str) or not value.strip():
            raise InvalidAnswer(f"{field} is empty")
        if len(value.split()) > max_words:
            raise InvalidAnswer(f"{field} is too long")
    combined = " ".join(answer.values())
    if has_personal_details(combined):
        raise InvalidAnswer("contains personal details")
    if ASKS_FOR_SECRET.search(combined):
        raise InvalidAnswer("asks for a secret")
    if PROMISE.search(combined):
        raise InvalidAnswer("makes a promise")
    return {field: answer[field].strip() for field in LIMITS}
