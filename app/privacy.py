"""Hide personal details before a message is saved or sent to any model."""

import re

# The order matters: longer and more exact patterns run first.
PATTERNS = [
    ("EMAIL", re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b")),
    ("CARD", re.compile(r"\b\d{4}(?:[ -]?\d{4}){2}[ -]?\d{1,7}\b(?!\d)")),
    ("NIC", re.compile(r"\b(?:\d{9}[VvXx]|(?:19|20)\d{10})\b")),
    ("PHONE", re.compile(r"(?<![\w+])(?:\+94|0094|0)[ -]?\d{2}[ -]?\d{3}[ -]?\d{4}\b")),
    ("ACCOUNT", re.compile(r"\b\d(?:[ -]?\d){5,17}\b")),
]
NAME = re.compile(
    r"\b((?i:my name is|my name's|this is|i am|i'm|regards,?|thanks,?))\s+"
    r"((?:(?:Mr|Mrs|Ms|Dr)\.?\s+)?[A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,3})"
)


def hide_personal_details(text):
    """Return the safe text and the types of details that were hidden."""
    found = []
    for kind, pattern in PATTERNS:
        text, count = pattern.subn(f"[{kind}]", text)
        if count:
            found.append(kind)
    text, count = NAME.subn(r"\1 [NAME]", text)
    if count:
        found.append("NAME")
    return text, found


def remove_tags(text):
    """Remove tags such as [ACCOUNT], so the word inside does not affect the ML model."""
    return " ".join(re.sub(r"\[[A-Z]+\]", " ", text).split())


def has_personal_details(text):
    return bool(hide_personal_details(text)[1])
