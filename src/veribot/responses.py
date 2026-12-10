"""Outcome-aware response generator. Renders what the service ACTUALLY returned; it can never infer
success from model wording (FR-09)."""
from __future__ import annotations

from dataclasses import dataclass, field

from veribot.domain.types import OperationResult, OutcomeKind

BADGE = {
    OutcomeKind.SUCCESS: "✅", OutcomeKind.BLOCKED: "⛔", OutcomeKind.CONFIG_ERROR: "⚠️",
    OutcomeKind.REJECTED: "🚫", OutcomeKind.FAILED: "❌", OutcomeKind.CLARIFICATION: "❓",
    OutcomeKind.PENDING_CONFIRMATION: "⏳", OutcomeKind.MODEL_UNAVAILABLE: "🔌",
    OutcomeKind.EXPIRED: "⌛", OutcomeKind.UNSUPPORTED: "ℹ️", OutcomeKind.SIMULATION: "🧪",
}


@dataclass
class ConversationResult:
    kind: OutcomeKind
    text: str
    options: list[dict] = field(default_factory=list)      # clarification choices
    pending_summary: str | None = None
    interpreter: str = ""                                  # "qwen" | "rules" | "structured" | ""
    simulated: bool = False                                # produced via the rule-based stand-in
    data: dict = field(default_factory=dict)
    committed: bool = False                                # True only after a successful COMMIT of a write


def _table(rows: list[dict], cols: list[str]) -> str:
    if not rows:
        return "_none_"
    head = "| " + " | ".join(cols) + " |\n|" + "---|" * len(cols) + "\n"
    return head + "\n".join("| " + " | ".join(str(r.get(c, "")) for c in cols) + " |" for r in rows)


def render_read(intent: str, res: OperationResult) -> str:
    d = res.data
    if res.kind in (OutcomeKind.REJECTED, OutcomeKind.FAILED, OutcomeKind.UNSUPPORTED):
        return res.message
    if intent == "list_projects":
        return "**Projects**\n\n" + _table(d["projects"], ["project_id", "name"])
    if intent == "list_revisions":
        return "**Revisions**\n\n" + _table(d["revisions"], ["project", "label", "description"])
    if intent == "list_defects":
        rows = [{**r, "requirements": ", ".join(r["requirements"])} for r in d["defects"]]
        return "**Defects**\n\n" + _table(rows, ["key", "project", "severity", "status", "requirements", "title"])
    if intent == "list_runs":
        return f"**Runs for revision {d['revision']}**\n\n" + _table(d["runs"], ["run_id", "test", "result", "validity", "executed_at"])
    if intent == "show_requirement":
        q = d["requirement"]
        tests = ", ".join(f"{t['key']}{'' if t['mandatory'] else ' (optional)'}" for t in q["tests"]) or "none"
        return f"**{q['key']} – {q['title']}**\n\n{q['description']}\n\nLinked tests: {tests}"
    if intent == "show_test_case":
        t = d["test"]
        reqs = ", ".join(f"{r['key']}{'' if r['mandatory'] else ' (optional)'}" for r in t["requirements"]) or "none"
        return f"**{t['key']} – {t['title']}**\n\n{t['description']}\n\nLinked requirements: {reqs}"
    if intent == "search":
        out = "**Search results** (" + d["mode"] + ")\n\n"
        out += _table([{"record": h["key"], "type": h["type"], "title": h["title"],
                        "found by": "+".join(sorted(h["ranks"]))} for h in d["hits"]], ["record", "type", "title", "found by"])
        if d["notes"]:
            out += "\n\n_" + " ".join(d["notes"]) + "_"
        return out
    if intent == "show_revision_status":
        return render_gate(d, res)
    if intent == "simulate_verification":
        verdict = ("it would be **permitted** (a real run would still ask for confirmation and then record an event)"
                   if d["would_succeed"] else "it would be **blocked**" if not d["configuration_error"]
                   else "it would fail with a **configuration error** (no mandatory tests)")
        extra = "\n\n" + "\n".join(f"- {m}" for m in d["blockers"]) if d["blockers"] else ""
        return (f"**SIMULATION - nothing was recorded.** If you verified revision {d['revision']} now, {verdict}." + extra)
    return res.message


def render_gate(d: dict, res: OperationResult) -> str:
    lab = d["revision"]["label"]
    if d["configuration_error"]:
        return (f"Revision {lab} **cannot be evaluated**: no mandatory tests are configured for its project "
                "(configuration error). This is never treated as a pass.")
    head = (f"Revision {lab}: the verification gate currently **passes** ({d['passed']}/{d['total']} mandatory tests "
            "have a newest valid PASS; no blocking defects)." if d["permitted"] else
            f"Revision {lab}: the gate currently **blocks** verification ({d['passed']}/{d['total']} mandatory tests passing).")
    lines = [head]
    if d["blockers"]:
        lines += ["", "Blockers:"] + [f"- `{b['code']}` {b['message']}" for b in d["blockers"]]
    lines += ["", "_This is a live evaluation of current evidence. "
              f"Recorded verification events for this revision: {d['event_count']}"
              + (f" (latest {d['last_event']})." if d["last_event"] else ".") + "_"]
    return "\n".join(lines)


def render_write(intent: str, res: OperationResult) -> str:
    if res.kind is OutcomeKind.SUCCESS:
        extra = " (this request was already processed; nothing was repeated)" if res.data.get("replayed") else ""
        if intent == "verify_revision":
            return f"The verification event was recorded at {res.data.get('occurred_at', '')} UTC{extra}."
        return res.message + extra
    if res.kind is OutcomeKind.BLOCKED:
        return ("I can't verify this revision. No verification event was recorded.\n\n"
                + "\n".join(f"- {m}" for m in res.data.get("blockers", [])))
    if res.kind is OutcomeKind.CONFIG_ERROR:
        return "No mandatory tests are configured, so this revision can't be verified (configuration error). No event was recorded."
    if res.kind is OutcomeKind.EXPIRED:
        return res.message
    if res.kind is OutcomeKind.FAILED:
        return f"That did not complete and nothing was saved. {res.message}"
    return f"Nothing was changed. {res.message}"


def unavailable_text(reason: str) -> str:
    return ("Natural-language interpretation is unavailable right now"
            + (f" ({reason})" if reason else "")
            + ". Nothing was executed. You can retry later, or use the **structured forms** in the "
              "Actions tab (they use the same confirmation and verification rules).")
