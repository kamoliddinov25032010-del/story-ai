"""Checks on a model's reply before it can reach a customer.

Pure functions, no I/O, so they can be unit-tested. The rule behind all of them:
every price, phone number, time, link and promise in the reply must already be
written in the owner's information. Anything else is a guess and is blocked.
"""
from __future__ import annotations

import re

# A link or handle the customer could follow: the scheme-less host (or the @handle) is what gets checked.
LINK = re.compile(r"(?:https?://|www\.|t\.me/)\S+|@\w{5,}", re.IGNORECASE)
# "400 000", "29,900", "+998 90 123 45 67": digit groups joined by a space, dot, comma or apostrophe
NUMBER = re.compile(r"\d+(?:[ .,'’]\d{3})*")
TIME = re.compile(r"\b(\d{1,2}):(\d{2})\b")
# Promises the model must never make on the owner's behalf unless the owner wrote them down.
PROMISE = re.compile(
    r"\b(chegirma|aksiya|bepul|kafolat|qaytarib|qaytarish|bron|skidka|акци\w*|скидк\w*|бесплатн\w*|гарант\w*|"
    r"discount\w*|promo\w*|guarantee\w*|refund\w*|booking|bonus\w*)\b",
    re.IGNORECASE,
)
# A short number next to money or percent is a price all the same: "25 ming", "99$", "20%"
SHORT_AMOUNT = re.compile(
    r"(?<![\d.,])(\d{1,2})\s*(?:%|\$|€|(?:ming|mln|million|so['’ʻ]?m|сум|тыс|млн|usd)(?!\w))|\$\s*(\d{1,2})(?![\d.,])",
    re.IGNORECASE)
MIN_DIGITS = 3  # shorter numbers ("2 ta", "5 kun") are too common to be a fact on their own


def _digit_groups(text: str) -> set[str]:
    """Each number as a whole: "400 000" and "400,000" both become "400000"."""
    found = set()
    for match in NUMBER.findall(text):
        digits = re.sub(r"\D", "", match)
        if len(digits) >= MIN_DIGITS:
            found.add(digits)
    return found


def _times(text: str) -> set[str]:
    """Times are compared by value: "9:00" and "09:00" are the same time."""
    return {f"{int(h):02d}:{m}" for h, m in TIME.findall(text)}


def _host(link: str) -> str:
    """"https://www.Owner.uz/kurs?x=1" -> "owner.uz"; "@owner_kanal" stays as it is."""
    link = link.rstrip(".,;:!?)\"'").lower()
    if link.startswith("@"):
        return link
    link = re.sub(r"^(https?://)?(www\.)?", "", link)
    return re.split(r"[/?#]", link, maxsplit=1)[0]


def reply_problem(reply: str, info: str) -> str | None:
    """Return the reason the reply must not be sent, or None if every fact in it is grounded."""
    info_lower = info.lower()
    for link in LINK.findall(reply):  # findall returns whole matches here, since the pattern has no group
        host = _host(link)
        if not host or host not in info_lower:
            return f"link host {host!r} is not in the owner's info"
    unknown_numbers = _digit_groups(reply) - _digit_groups(info)
    if unknown_numbers:
        return f"number {sorted(unknown_numbers)[0]!r} is not in the owner's info"
    written = set(re.findall(r"\d+", info))
    for match in SHORT_AMOUNT.finditer(reply):
        amount = match.group(1) or match.group(2)
        if amount not in written:
            return f"amount {amount!r} is not in the owner's info"
    unknown_times = _times(reply) - _times(info)
    if unknown_times:
        return f"time {sorted(unknown_times)[0]!r} is not in the owner's info"
    for word in PROMISE.findall(reply):
        if word.lower() not in info_lower:
            return f"promise word {word!r} is not in the owner's info"
    return None
