"""Deterministic rule-based STAND-IN for Qwen.

This is NOT the required language model. It exists so that (a) the app and test-suite run on a laptop
without a GPU, and (b) evaluators can exercise the conversation flow. Everything it proposes goes
through exactly the same validator / resolver / confirmation / executor path as Qwen output, and
every response produced through it is flagged ``simulated`` in the UI. Its accuracy on this repo's
phrasing says nothing about Qwen's accuracy.
"""
from __future__ import annotations

import json
import re

_TEST = re.compile(r"\b((?:[a-z]+-)*tc[-_ ]?(?:[a-z]+[-_ ]?)?\d+)\b", re.I)
_REQ = re.compile(r"\b((?:[a-z]+-)*req[-_ ]?(?:[a-z]+[-_ ]?)?\d+)\b", re.I)
_DEF = re.compile(r"\b((?:[a-z]+-)*def[-_ ]?(?:[a-z]+[-_ ]?)?\d+)\b", re.I)
_RUN = re.compile(r"\b(run_[a-z0-9_]+)\b", re.I)
_REV = re.compile(r"\b(?:rev|revision)\b\.?\s*[-:]?\s*([A-Za-z0-9][\w.]*)", re.I)
_REV_ON = re.compile(r"\b(?:on|for|of|in)\s+([A-Z][A-Za-z0-9]?)\b(?!\w)")
_RESULT = re.compile(r"\b(passed|pass|passing|failed|fail|failing|blocked)\b", re.I)
_SEVERITY = re.compile(r"\b(critical|major|minor)\b", re.I)
_STATUS = re.compile(r"\b(reopen(?:ed)?|re-open|resolved?|closed?|in[ _-]progress)\b", re.I)
_TITLE_Q = re.compile(r"[\"“']([^\"”']{3,120})[\"”']")
_TITLE_COLON = re.compile(r"\bdefect\b(?:\s+(?:titled|called|named))?\s*[:\-–]\s*(.+?)(?=\s+(?:affects?|linked|for requirement|severity)\b|[.]?$)", re.I)
_REASON = re.compile(r"\b(?:because|reason[:\s]|since|as)\s+(.+)$", re.I)
_TEST_TITLE = re.compile(r"\bthe\s+([a-z][\w -]{2,40}?)\s+test\b", re.I)
_PROJ = re.compile(r"\b(?:in|of|for|on|from)\s+(?:the\s+)?([A-Za-z][\w-]+)\s+(?:board|project)\b|\bproject\s+([A-Za-z][\w-]+)", re.I)


def _first(rx, text):
    m = rx.search(text)
    return m.group(1) if m else None


def _entities(msg: str) -> dict:
    e: dict[str, str] = {}
    if (m := _first(_TEST, msg)):
        e["test"] = m
    elif (m := _first(_TEST_TITLE, msg)):
        if m.lower() not in ("this", "that", "same", "next", "last", "first", "failing", "passing"):
            e["test"] = m
    pm = _PROJ.search(msg)
    if pm and (pm.group(1) or pm.group(2)).lower() not in ("this", "that", "the", "a", "an"):
        e["project"] = pm.group(1) or pm.group(2)
    reqs = [m.group(1) for m in _REQ.finditer(msg)]
    if reqs:
        e["requirement"] = reqs[0]
        e["requirements"] = ", ".join(reqs)
    if (m := _first(_DEF, msg)):
        e["defect"] = m
    if (m := _first(_RUN, msg)):
        e["run"] = m
    rev = _first(_REV, msg) or _first(_REV_ON, msg)
    if rev and rev.lower() not in ("s",):
        e["revision"] = rev
    if (m := _first(_RESULT, msg)):
        e["result"] = m
    if (m := _first(_SEVERITY, msg)):
        e["severity"] = m
    if (m := _first(_STATUS, msg)):
        e["status"] = m
    return e


def _classify(msg: str, last_intent: str | None, has_focus: bool = False) -> str:
    t = msg.lower()
    has_test = bool(_TEST.search(msg))
    if re.search(r"\b(simulate|simulation|dry[- ]?run|what if|what would happen|preview)\b", t) and re.search(r"\b(verif|sign[- ]?off)", t):
        return "simulate_verification"
    if re.search(r"\b(invalidate|void|discard|retract)\b", t) and ("run" in t or _RUN.search(msg)):
        return "invalidate_run"
    if _DEF.search(msg) and _STATUS.search(msg) and re.search(r"\b(close|resolve|reopen|re-open|mark|set|move)\b", t):
        return "update_defect_status"
    if re.search(r"\b(close|resolve|reopen|re-open)\b.*\bdefect\b", t):
        return "update_defect_status"
    if re.search(r"\b(log|create|raise|file|report|add|open (?:a|an|new))\b.*\bdefect\b", t) and \
            not re.search(r"^\s*(list|show|which|what)\b", t):
        return "create_defect"
    if _RESULT.search(msg) and (has_test or _TEST_TITLE.search(msg)) and \
            not re.search(r"^\s*(did|has|have|is|was|what|which|show|list)\b", t):
        return "record_run"
    if re.search(r"\b(record|log|add)\b.*\b(run|result)\b", t) or (has_test and re.search(r"^\W*(record|log|add|enter)\b", t)):
        return "record_run"
    if re.search(r"^\W*(?:please\s+|can you\s+|could you\s+)?(?:verify|sign[- ]?off|certify)\b", t) or \
            re.search(r"\brecord (?:a )?verification\b", t):
        return "verify_revision"
    if re.search(r"\bdefects?\b", t) and re.search(r"\b(list|show|which|what|open|any|are there|outstanding)\b", t):
        return "list_defects"
    if re.search(r"\b(status|verified|verifiable|ready|blocking|blockers?|blocked by|gate|can we verify|"
                 r"why (?:can.?t|isn.?t|is|not)|sign[- ]?off)\b", t) and (has_focus or re.search(r"\b(rev|revision)\b|\bon [A-Z]\b|\b[A-Z]\?", msg)):
        return "show_revision_status"
    if re.search(r"\b(runs?|results?|history|executions?)\b", t):
        return "list_runs"
    if _REQ.search(msg) and re.search(r"\b(show|describe|what is|what's|tell me|details?)\b", t):
        return "show_requirement"
    if has_test and re.search(r"\b(show|describe|what is|what's|tell me|details?)\b", t):
        return "show_test_case"
    if re.search(r"\b(search|find|look for|looking for|which (?:tests?|requirements?|defects?)|anything about|"
                 r"related to|cover(?:s|ing)?)\b", t):
        return "search"
    if re.search(r"\brevisions?\b", t) and re.search(r"\b(list|show|what|which|all)\b", t):
        return "list_revisions"
    if re.search(r"\bprojects?\b", t):
        return "list_projects"
    if last_intent and (_entities(msg) and len(t.split()) <= 8):
        return last_intent                       # short follow-up such as "and for rev A?"
    return "unknown"


def _strip_query(msg: str) -> str:
    q = re.sub(r"^\W*(?:please\s+)?(?:search(?: for)?|find|look(?:ing)? for|which (?:tests?|requirements?|defects?)"
               r"(?: cover(?:s)?| are related to)?|anything about|related to)\s*", "", msg.strip(), flags=re.I)
    return q.strip(" ?.!") or msg.strip(" ?.!")


class RuleBasedInterpreter:
    name = "rules"
    simulated = True

    def propose(self, message: str, context_summary: dict) -> str:
        intent = _classify(message, context_summary.get("last_intent"), bool(context_summary.get("revision")))
        ents = _entities(message)
        if intent == "search":
            ents = {"query": _strip_query(message)}
        elif intent == "create_defect":
            title = _first(_TITLE_Q, message) or _first(_TITLE_COLON, message)
            if title:
                ents["title"] = title.strip()
            ents.pop("result", None)
        elif intent == "invalidate_run":
            if (m := _first(_REASON, message)):
                ents["reason"] = m.strip(" .")
        elif intent == "list_defects":
            ents.pop("status", None)
        if intent in ("show_revision_status", "verify_revision", "list_runs") and "revision" not in ents:
            pass                                   # resolver supplies the session's current revision
        return json.dumps({"intent": intent, "entities": ents})
