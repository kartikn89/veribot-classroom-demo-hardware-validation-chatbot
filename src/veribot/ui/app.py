"""Streamlit UI: conversation + structured forms + evidence. Renders typed outcomes only; it holds no
SQL and enforces no policy (D2: UI layer)."""
from __future__ import annotations

import streamlit as st

from veribot.bootstrap import INTERPRETERS, build_runtime
from veribot.config import load_settings
from veribot.dialogue.state import ConversationContext
from veribot.domain.types import OutcomeKind
from veribot.responses import BADGE, ConversationResult

HELP = """**Try:** `list projects` · `is rev B verified?` · `what defects are open` · `which tests cover thermal` ·
`record the thermal-cycle test as passed on rev B` · `verify rev A` (then **Confirm**)."""


@st.cache_resource(show_spinner=False)
def _runtime(interpreter: str):
    return build_runtime(load_settings(), interpreter)


def _ctx() -> ConversationContext:
    if "ctx" not in st.session_state:
        st.session_state.ctx = ConversationContext()
        st.session_state.chat = []
    return st.session_state.ctx


def _push(res: ConversationResult) -> None:
    st.session_state.chat.append(("assistant", res))


def _render(res: ConversationResult) -> None:
    badge = BADGE.get(res.kind, "")
    tag = []
    if res.simulated:
        tag.append("🧪 interpreted by rule-based stand-in (simulation), not Qwen")
    elif res.interpreter == "qwen":
        tag.append("interpreted by Qwen2.5-3B")
    elif res.interpreter == "structured":
        tag.append("structured form")
    st.markdown(f"{badge} {res.text}")
    if tag:
        st.caption(" · ".join(tag) + f" · state: {res.kind.value}")


def _pending_controls(rt, ctx: ConversationContext, key: str) -> None:
    if ctx.pending:
        st.info(f"⏳ Waiting for confirmation: {ctx.pending.summary}\n\nExpires at {ctx.pending.expires_at} UTC.")
        c1, c2 = st.columns(2)
        if c1.button("✅ Confirm", key=f"ok_{key}"):
            _push(rt.orchestrator.confirm(ctx)); st.rerun()
        if c2.button("✖ Cancel", key=f"no_{key}"):
            _push(rt.orchestrator.cancel(ctx)); st.rerun()


def _chat_tab(rt, ctx) -> None:
    st.caption(HELP)
    for role, item in st.session_state.chat:
        with st.chat_message(role):
            if role == "user":
                st.markdown(item)
            else:
                _render(item)
    _pending_controls(rt, ctx, "chat")
    if prompt := st.chat_input("Ask VeriBot…"):
        st.session_state.chat.append(("user", prompt))
        _push(rt.orchestrator.handle_message(ctx, prompt))
        st.rerun()


def _actions_tab(rt, ctx) -> None:
    st.caption("Structured forms use the same validation, confirmation and verification rules as chat - "
               "and keep working when the language model is unavailable.")
    cat = rt.services.catalog
    projects = cat.list_projects()
    pname = {p.project_id: p.name for p in projects}
    revs = cat.list_revisions()
    rev_opts = {f"{pname[r.project_id]} – revision {r.label}": r.revision_id for r in revs}
    action = st.selectbox("Action", ["Verify revision", "Record test run", "Log defect", "Update defect status",
                                     "Invalidate run"])
    slots, intent = {}, ""
    if action == "Verify revision":
        intent = "verify_revision"
        slots["revision"] = "@id:" + rev_opts[st.selectbox("Revision", list(rev_opts))] if rev_opts else ""
    elif action == "Record test run":
        intent = "record_run"
        label = st.selectbox("Revision", list(rev_opts)) if rev_opts else None
        rev = next((r for r in revs if r.revision_id == rev_opts.get(label)), None)
        tests = cat.list_tests(rev.project_id) if rev else []
        t = st.selectbox("Test case", [f"{x.key} – {x.title}" for x in tests]) if tests else None
        tid = next((x.test_case_id for x in tests if t and t.startswith(x.key + " –")), "")
        slots = {"revision": "@id:" + rev.revision_id if rev else "", "test": "@id:" + tid if tid else "",
                 "result": st.selectbox("Result", ["PASS", "FAIL", "BLOCKED"])}
    elif action == "Log defect":
        intent = "create_defect"
        pid = st.selectbox("Project", list(pname), format_func=lambda x: pname[x]) if pname else None
        reqs = cat.list_requirements(pid) if pid else []
        chosen = st.multiselect("Linked requirements", [f"{q.key} – {q.title}" for q in reqs])
        slots = {"project": "@id:" + pid if pid else "", "title": st.text_input("Title"),
                 "severity": st.selectbox("Severity", ["MAJOR", "CRITICAL", "MINOR"]),
                 "requirements": ", ".join(c.split(" – ")[0] for c in chosen)}
    elif action == "Update defect status":
        intent = "update_defect_status"
        pid = st.selectbox("Project", list(pname), format_func=lambda x: pname[x], key="uds_p") if pname else None
        ds = rt.services.defects.list_defects(pid) if pid else []
        d = st.selectbox("Defect", [f"{x.key} – {x.title}" for x in ds]) if ds else None
        did = next((x.defect_id for x in ds if d and d.startswith(x.key + " –")), "")
        slots = {"project": "@id:" + pid if pid else "", "defect": "@id:" + did if did else "",
                 "status": st.selectbox("New status", ["OPEN", "IN_PROGRESS", "RESOLVED", "CLOSED"])}
    else:
        intent = "invalidate_run"
        label = st.selectbox("Revision", list(rev_opts), key="inv_r") if rev_opts else None
        runs = rt.services.runs.list_runs(rev_opts[label]) if label else []
        r = st.selectbox("Run", [f"{x.test_run_id} · {x.result.value} · {x.executed_at} · {x.validity.value}"
                                 for x in runs if x.validity.value == "VALID"]) if runs else None
        slots = {"run": r.split(" · ")[0] if r else "", "reason": st.text_input("Reason")}
    if st.button("Prepare action"):
        if rev_opts or intent in ("create_defect", "update_defect_status"):
            res = rt.orchestrator.handle_structured(ctx, intent, slots)
            st.session_state.chat.append(("assistant", res))
            _render(res)
    _pending_controls(rt, ctx, "actions")


def _evidence_tab(rt) -> None:
    cat = rt.services.catalog
    pname = {p.project_id: p.name for p in cat.list_projects()}
    for r in cat.list_revisions():
        d = rt.services.verification.current_decision(r.revision_id)
        icon = "⚠️" if d.configuration_error else ("✅" if d.permitted else "⛔")
        with st.expander(f"{icon} {pname[r.project_id]} – revision {r.label}: {d.summary()}"):
            if d.standings:
                st.dataframe([{"test": s.test_key, "newest valid run": s.status, "run": s.run_id or "",
                               "executed_at": s.executed_at or ""} for s in d.standings], use_container_width=True)
            for b in d.blockers:
                st.markdown(f"- `{b.code}` {b.message}")
            ev = rt.services.verification.events(r.revision_id)
            st.caption(f"Verification events recorded (history, not current status): {len(ev)}"
                       + (f" · latest {ev[-1].occurred_at}" if ev else ""))


def _search_tab(rt) -> None:
    q = st.text_input("Search requirements, tests, defects, revisions")
    if q:
        res = rt.retrieval.search(q, None, top_k=8)
        st.caption(f"mode: {res.mode} · {res.latency_ms:.1f} ms")
        for n in res.notes:
            st.warning(n)
        st.dataframe([{"record": h.key, "type": h.source_type, "title": h.title,
                       "found by": "+".join(sorted(h.ranks)), "score": round(h.score, 5)} for h in res.hits],
                     use_container_width=True)


def main() -> None:
    st.set_page_config(page_title="VeriBot", page_icon="🔧", layout="wide")
    ctx = _ctx()
    settings = load_settings()
    with st.sidebar:
        st.title("🔧 VeriBot")
        kind = st.selectbox("Interpreter", INTERPRETERS, index=INTERPRETERS.index(settings.interpreter)
                            if settings.interpreter in INTERPRETERS else 0,
                            help="qwen = Qwen2.5-3B via Transformers (needs the GPU runtime). "
                                 "rules = deterministic stand-in for machines without a GPU (labelled simulation). "
                                 "off = structured forms only.")
        if kind == "rules":
            st.warning("Rule-based stand-in active: responses are labelled simulation.")
        if st.button("Reset session"):
            ctx.reset(); st.session_state.chat = []; st.rerun()
        st.caption(f"Database: `{settings.db_path}`")
        st.caption("Verification is decided by deterministic code from current evidence, never by the model.")
    rt = _runtime(kind)
    t1, t2, t3, t4 = st.tabs(["💬 Chat", "🛠 Actions", "📋 Evidence", "🔎 Search"])
    with t1:
        _chat_tab(rt, ctx)
    with t2:
        _actions_tab(rt, ctx)
    with t3:
        _evidence_tab(rt)
    with t4:
        _search_tab(rt)
