"""Validation of UNTRUSTED model output and of proposals (contract stage 3 in D2)."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass

from veribot.domain.types import EntityProposal, IntentProposal, SUPPORTED_INTENTS, WRITE_INTENTS
from veribot.nlp.prompt import SLOTS

MAX_VALUE_LEN = 300


class MalformedModelOutput(ValueError):
    """Output is not a valid proposal; it can never dispatch anything."""


def extract_json_object(raw: str) -> dict:
    if not isinstance(raw, str) or not raw.strip():
        raise MalformedModelOutput("empty model output")
    text = raw.strip()
    text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.M).strip()
    start = text.find("{")
    if start < 0:
        raise MalformedModelOutput("no JSON object found")
    depth = 0
    for i in range(start, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                try:
                    obj = json.loads(text[start:i + 1])
                except json.JSONDecodeError as exc:
                    raise MalformedModelOutput("invalid JSON") from exc
                if not isinstance(obj, dict):
                    raise MalformedModelOutput("JSON root is not an object")
                return obj
    raise MalformedModelOutput("unterminated JSON object")


def validate_intent_object(obj: dict) -> IntentProposal:
    intent = obj.get("intent")
    if not isinstance(intent, str):
        raise MalformedModelOutput("intent missing or not a string")
    intent = intent.strip().lower()
    if intent not in SUPPORTED_INTENTS and intent != "unknown":
        intent = "unknown"          # unsupported intent: never executed
    conf = obj.get("confidence", 1.0)
    conf = float(conf) if isinstance(conf, (int, float)) and not isinstance(conf, bool) else 1.0
    return IntentProposal(intent, max(0.0, min(1.0, conf)))


def validate_entities_object(obj: dict) -> EntityProposal:
    ents = obj.get("entities", {})
    if ents is None:
        ents = {}
    if not isinstance(ents, dict):
        raise MalformedModelOutput("entities is not an object")
    clean: dict[str, str] = {}
    for k, v in ents.items():
        if k not in SLOTS:
            continue                  # unknown slot names are ignored, never forwarded
        if isinstance(v, list):
            v = ", ".join(str(x) for x in v)
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            v = str(v)
        if not isinstance(v, str):
            raise MalformedModelOutput(f"entity '{k}' is not text")
        v = v.strip()
        if len(v) > MAX_VALUE_LEN:
            raise MalformedModelOutput(f"entity '{k}' is too long")
        if v:
            clean[k] = v
    return EntityProposal(clean)


# ----------------------------------------------------------------------------- proposal validation
REQUIRED_SLOTS: dict[str, tuple[str, ...]] = {
    "list_projects": (), "list_revisions": (), "list_defects": (), "search": ("query",),
    "show_revision_status": ("revision",), "list_runs": ("revision",),
    "show_requirement": ("requirement",), "show_test_case": ("test",),
    "record_run": ("test", "revision", "result"), "invalidate_run": ("run", "reason"),
    "create_defect": ("title", "severity"), "update_defect_status": ("defect", "status"),
    "verify_revision": ("revision",), "simulate_verification": ("revision",),
}
SLOT_QUESTIONS = {
    "revision": "Which revision do you mean?", "test": "Which test case do you mean?",
    "result": "What was the result: PASS, FAIL or BLOCKED?", "run": "Which run (ID) do you mean?",
    "reason": "What is the reason?", "title": "What is the defect title?",
    "severity": "What severity is it: CRITICAL, MAJOR or MINOR?", "defect": "Which defect do you mean?",
    "status": "What status: OPEN, IN_PROGRESS, RESOLVED or CLOSED?", "requirement": "Which requirement do you mean?",
    "query": "What would you like to search for?",
}

_RESULT_WORDS = {"pass": "PASS", "passed": "PASS", "passing": "PASS", "ok": "PASS", "fail": "FAIL", "failed": "FAIL",
                 "failing": "FAIL", "blocked": "BLOCKED", "block": "BLOCKED"}
_STATUS_WORDS = {"open": "OPEN", "reopen": "OPEN", "reopened": "OPEN", "in progress": "IN_PROGRESS",
                 "in_progress": "IN_PROGRESS", "inprogress": "IN_PROGRESS", "resolved": "RESOLVED",
                 "resolve": "RESOLVED", "fixed": "RESOLVED", "closed": "CLOSED", "close": "CLOSED"}


def normalise_value(slot: str, value: str) -> str | None:
    v = value.strip()
    if slot == "result":
        return _RESULT_WORDS.get(v.lower(), v.upper() if v.upper() in ("PASS", "FAIL", "BLOCKED") else None)
    if slot == "severity":
        return v.upper() if v.upper() in ("CRITICAL", "MAJOR", "MINOR") else None
    if slot == "status":
        key = v.lower().replace("-", " ")
        return _STATUS_WORDS.get(key, v.upper() if v.upper() in ("OPEN", "IN_PROGRESS", "RESOLVED", "CLOSED") else None)
    return v


@dataclass(frozen=True)
class ValidatedProposal:
    intent: str
    entities: dict
    source: str = "qwen"

    @property
    def is_write(self) -> bool:
        return self.intent in WRITE_INTENTS


@dataclass(frozen=True)
class Clarification:
    question: str
    missing_slot: str = ""
    options: tuple = ()          # tuple of {"label","value"}
    unsupported: bool = False
    intent: str = ""
    entities: dict | None = None


def validate_proposal(intent: IntentProposal, entities: EntityProposal) -> ValidatedProposal | Clarification:
    if intent.intent == "unknown" or intent.intent not in SUPPORTED_INTENTS:
        return Clarification("I can list projects, revisions, runs and defects, show a revision's verification "
                             "status, search the records, record test runs, log defects and verify a revision. "
                             "Which of those do you want?", unsupported=True)
    ents = dict(entities.mentions)
    for slot in ("result", "severity", "status"):
        if slot in ents:
            norm = normalise_value(slot, ents[slot])
            if norm is None:
                return Clarification(f"'{ents[slot]}' is not a valid {slot}. " + SLOT_QUESTIONS[slot],
                                     slot, intent=intent.intent, entities={k: v for k, v in ents.items() if k != slot})
            ents[slot] = norm
    for slot in REQUIRED_SLOTS[intent.intent]:
        if not ents.get(slot):
            return Clarification(SLOT_QUESTIONS[slot], slot, intent=intent.intent, entities=ents)
    return ValidatedProposal(intent.intent, ents, intent.source)
