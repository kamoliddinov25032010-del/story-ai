"""Last checks on a model's reply, before it is sent to a customer or a group.

Pure functions, no I/O. `clean_reply` either returns the reply ready to send, or None: the bot then
asks the owner instead of sending something that would look wrong. It catches what a grounding
check cannot: markup, leaked internals, an echo of the question, a reply in the wrong script, and
a reply that runs on for paragraphs.
"""
from __future__ import annotations

import re

MAX_CUSTOMER_CHARS = 600  # a chat reply is a few sentences; longer text is cut at a sentence end
_CYRILLIC = re.compile(r"[\u0400-\u04FF]")
_LATIN = re.compile(r"[A-Za-z]")
_LEAK = re.compile(r"owner_info|<conversation|conversation>|can_answer|\"thought\"|\"reply\"|\bthought:", re.IGNORECASE)
_MARKUP = re.compile(r"\*\*|__|`+|^\s{0,3}#{1,6}\s*|^\s*[-*•]\s+", re.MULTILINE)
_SENTENCE_END = re.compile(r"[.!?…](?=\s|$)")
_WORDS = re.compile(r"[^\W_]+")


def _norm(text: str) -> str:
    return " ".join(_WORDS.findall(text.lower()))


def _tidy(reply: str) -> str:
    """Plain text: no Markdown, no bullets, one paragraph, single spaces."""
    text = _MARKUP.sub("", reply)
    return " ".join(text.split())


def _cut(text: str) -> str | None:
    """Shorten to the last full sentence that fits; None when no sentence fits at all."""
    if len(text) <= MAX_CUSTOMER_CHARS:
        return text
    ends = [m.end() for m in _SENTENCE_END.finditer(text[:MAX_CUSTOMER_CHARS])]
    return text[: ends[-1]].strip() if ends else None


def script_mismatch(message: str, reply: str) -> bool:
    """A Cyrillic question gets a Cyrillic answer, a Latin question a Latin one (Uzbek Latin included)."""
    asked_cyr, asked_lat = len(_CYRILLIC.findall(message)), len(_LATIN.findall(message))
    said_cyr, said_lat = len(_CYRILLIC.findall(reply)), len(_LATIN.findall(reply))
    if asked_cyr >= 3 and asked_lat == 0 and said_cyr == 0 and said_lat > 0:
        return True
    return asked_lat >= 3 and asked_cyr == 0 and said_cyr > 0 and said_lat == 0


def clean_reply(reply: str, message: str, info: str, grounded) -> str | None:
    """The reply ready to send, or None. `grounded(reply, info)` is the facts check (grounding.reply_problem)."""
    if _LEAK.search(reply):
        return None  # internals of the prompt must never reach a customer
    text = _tidy(reply)
    if not text or not (_WORDS.search(text)):
        return None
    if _norm(text) == _norm(message):
        return None  # the bot repeating the question back is never an answer
    if script_mismatch(message, text):
        return None
    text = _cut(text)
    if not text:
        return None
    if grounded(text, info) is not None:
        return None
    return text
