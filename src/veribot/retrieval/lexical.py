from __future__ import annotations

import re

_TOKEN = re.compile(r"[A-Za-z0-9]+")
_STOP = frozenset("a an the of to in on for and or is are was were be do does did what which who how "
                  "when where show me list find about with that this it its as at by from".split())


def match_expression(query: str) -> str | None:
    """Turn free text into a safe FTS5 OR-query. Every token is quoted, so user text can never be
    interpreted as FTS5 syntax. Returns None when nothing searchable remains."""
    tokens = [t.lower() for t in _TOKEN.findall(query)]
    keep = [t for t in tokens if t not in _STOP and len(t) > 1] or [t for t in tokens if len(t) > 1]
    if not keep:
        return None
    return " OR ".join(f'"{t}"' for t in dict.fromkeys(keep))
