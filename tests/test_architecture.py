"""R-ARCH-01 / NFR-04 / NFR-10 / R-DEP-01 enforced as automated checks (static, over the source tree)."""
import ast
import re
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src" / "veribot"
ROOT = SRC.parents[1]


def py_files(*parts):
    base = SRC.joinpath(*parts)
    return [base] if base.is_file() else sorted(base.rglob("*.py"))


def imports(path: Path) -> set[str]:
    mods = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            mods |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            mods.add(node.module)
    return mods


SQL = re.compile(r"\b(SELECT\s.+\sFROM|INSERT\s+(?:OR\s+\w+\s+)?INTO|UPDATE\s+\w+\s+SET|DELETE\s+FROM|"
                 r"CREATE\s+(?:TABLE|VIRTUAL|TRIGGER)|PRAGMA|BEGIN\s+IMMEDIATE)\b", re.I | re.S)


def code_strings(path: Path) -> str:
    """All string literals that are NOT docstrings (docstrings may legitimately mention SQL terms)."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    doc_nodes = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(getattr(first, "value", None), ast.Constant):
                doc_nodes.add(id(first.value))
    return "\n".join(n.value for n in ast.walk(tree) if isinstance(n, ast.Constant)
                     and isinstance(n.value, str) and id(n) not in doc_nodes)


def test_sql_and_sqlite_only_in_repositories():
    offenders = []
    for f in SRC.rglob("*.py"):
        if "repositories" in f.parts:
            continue
        if "sqlite3" in imports(f) or SQL.search(code_strings(f)):
            offenders.append(str(f.relative_to(SRC)))
    assert offenders == [], f"SQL/sqlite3 outside repositories: {offenders}"


def test_domain_and_policy_have_no_ui_model_or_sqlite_dependencies():
    banned = ("sqlite3", "streamlit", "transformers", "torch", "sentence_transformers")
    for f in py_files("domain") + py_files("services", "verification.py"):
        bad = [m for m in imports(f) if m.split(".")[0] in banned]
        assert not bad, f"{f.name} imports {bad}"


def test_model_adapters_and_nlp_have_no_database_access():
    for f in py_files("llm") + py_files("nlp"):
        mods = imports(f)
        assert not any(m.startswith(("veribot.repositories", "veribot.services", "sqlite3")) for m in mods), \
            f"{f.relative_to(SRC)} must not reach the database: {sorted(mods)}"


def test_ui_does_not_touch_sql_or_repositories_directly():
    for f in py_files("ui"):
        assert not any(m.startswith(("sqlite3", "veribot.repositories")) for m in imports(f)), f.name


def test_custom_orchestration_no_langchain_or_langgraph():
    for f in list(SRC.rglob("*.py")) + [ROOT / "app.py"]:
        bad = [m for m in imports(f) if m.split(".")[0] in ("langchain", "langgraph", "langchain_core")]
        assert not bad, f"{f.name}: {bad}"
    reqs = (ROOT / "requirements.txt").read_text().lower()
    assert "langchain" not in reqs and "langgraph" not in reqs


def test_verification_policy_is_a_pure_function_with_no_clock_or_io():
    tree = ast.parse((SRC / "services" / "verification.py").read_text())
    fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "evaluate_verification")
    names = {n.id for n in ast.walk(fn) if isinstance(n, ast.Name)} | {n.attr for n in ast.walk(fn) if isinstance(n, ast.Attribute)}
    assert not names & {"execute", "now", "open", "connect", "clock", "uow", "db"}


def test_confirm_verification_is_not_a_model_proposable_shortcut():
    # The model can only propose intents from the allowlist, and writes need a ConfirmedCommand.
    from veribot.domain.types import SUPPORTED_INTENTS, WRITE_INTENTS
    assert "approve_verification" not in SUPPORTED_INTENTS and "set_status" not in SUPPORTED_INTENTS
    assert set(WRITE_INTENTS) == {"record_run", "invalidate_run", "create_defect", "update_defect_status", "verify_revision"}


def test_r_dep_01_requirements_pin_institutional_stack_and_do_not_pin_torch():
    reqs = (ROOT / "requirements.txt").read_text()
    for pin in ("transformers==4.51.3", "accelerate==1.7.0", "huggingface-hub==0.30.2", "safetensors==0.5.3"):
        assert pin in reqs
    assert not re.search(r"^\s*torch\b", reqs, re.M), "torch must come from the institutional build, not requirements"
    constraints = (ROOT / "constraints" / "institutional-py312.txt").read_text()
    assert "torch==2.8.0" in constraints          # protects the preinstalled build during resolution


def test_no_secrets_in_repo_tree():
    pat = re.compile(r"(AIza[0-9A-Za-z_-]{30,}|hf_[A-Za-z0-9]{30,}|sk-[A-Za-z0-9]{20,})")
    for f in ROOT.rglob("*"):
        if f.is_file() and f.suffix in {".py", ".md", ".txt", ".json", ".example", ".toml", ".ini"} and not any(part in {".git", ".venv", "__pycache__", ".pytest_cache"} for part in f.parts):
            assert not pat.search(f.read_text(errors="ignore")), f"possible secret in {f}"
