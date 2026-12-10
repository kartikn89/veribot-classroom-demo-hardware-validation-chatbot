"""Headless Streamlit smoke test (Streamlit AppTest). Uses the rule stand-in and a temp database."""
from pathlib import Path

import pytest

pytest.importorskip("streamlit.testing.v1")
from streamlit.testing.v1 import AppTest  # noqa: E402


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("VERIBOT_DATABASE_PATH", str(tmp_path / "ui.sqlite3"))
    monkeypatch.setenv("VERIBOT_INTERPRETER", "rules")
    monkeypatch.setenv("VERIBOT_DENSE", "off")
    import streamlit as st
    st.cache_resource.clear()
    at = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=30)
    at.run()
    return at


def test_app_renders_without_exceptions(app):
    assert not app.exception
    assert [t.label for t in app.tabs] == ["💬 Chat", "🛠 Actions", "📋 Evidence", "🔎 Search"]


def test_chat_flow_verify_requires_confirmation(app):
    app.chat_input[0].set_value("list projects").run()
    assert not app.exception
    assert any("Alpha Board" in m.value for m in app.markdown)
    app.chat_input[0].set_value("verify rev A in beta board").run()
    assert not app.exception
    ctx = app.session_state["ctx"]
    assert ctx.pending is not None and ctx.pending.intent == "verify_revision"      # nothing written yet
    app.button(key="ok_chat").click().run()
    assert not app.exception and app.session_state["ctx"].pending is None
    last = app.session_state["chat"][-1][1]
    assert last.committed and "verification event was recorded" in last.text
