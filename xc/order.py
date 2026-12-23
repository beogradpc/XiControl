"""How the home screen orders things: names the way people read them, and devices by how much is going on."""
from __future__ import annotations

import re
import unicodedata

_DIGITS = re.compile(r"(\d+)")
# letters that Unicode doesn't take apart into a base letter and a mark
_PLAIN = str.maketrans({"đ": "d", "ł": "l", "ø": "o", "ß": "ss", "æ": "ae", "œ": "oe", "ı": "i"})


def fold(text) -> str:
    """Lower case without accents: "Čajna kuhinja" -> "cajna kuhinja", so it sorts under C, not after Z."""
    s = unicodedata.normalize("NFKD", str(text or "").casefold())
    s = "".join(ch for ch in s if not unicodedata.combining(ch)).translate(_PLAIN)
    return " ".join(s.split())


def natural_key(text) -> tuple:
    """Sort key that ignores case and accents and counts numbers as numbers: "Lamp 2" before "Lamp 10"."""
    parts = _DIGITS.split(fold(text))
    return tuple((0, int(p), "") if p.isdigit() else (1, 0, p) for p in parts if p != "")


def room_id(name) -> str:
    """Rooms that differ only in capitals, accents or spaces are the same room."""
    return fold(name)


def status_rank(online, is_on) -> int:
    """0 switched on, 1 reachable, 2 not known yet, 3 offline - for "what is going on" first."""
    if online is False:
        return 3
    if is_on:
        return 0
    return 1 if online else 2
