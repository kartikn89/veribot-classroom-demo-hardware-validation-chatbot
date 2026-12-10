"""Context resolver: maps untrusted mentions to CURRENT persisted records (D2 stage 3).

The model cannot establish identity: it only supplies text. IDs come from here, through the services
(read-only). Ambiguity or an unknown reference returns a Clarification and nothing is prepared.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from veribot.dialogue.state import ConversationContext
from veribot.domain.types import WRITE_INTENTS
from veribot.nlp.validation import Clarification, ValidatedProposal
from veribot.services import Services

PRONOUNS = {"it", "that", "this", "same", "the same", "that one", "this one", "the same one"}
ID_PREFIX = "@id:"          # an already-resolved id (from a clarification choice or a structured form)
_STOP = {"the", "a", "an", "test", "tests", "case", "of", "for", "on", "rev", "revision"}


@dataclass(frozen=True)
class ResolvedCommand:
    intent: str
    args: dict
    summary: str = ""
    labels: dict = field(default_factory=dict)       # human labels for ids, for responses

    @property
    def is_write(self) -> bool:
        return self.intent in WRITE_INTENTS


def _tokens(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in _STOP]


def _norm_key(text: str) -> tuple[list[str], int | None]:
    parts = re.findall(r"[a-z]+|\d+", text.lower())
    nums = [p for p in parts if p.isdigit()]
    return [p for p in parts if not p.isdigit()], (int(nums[-1]) if nums else None)


def key_matches(mention: str, key: str) -> bool:
    ma, mn = _norm_key(mention)
    ka, kn = _norm_key(key)
    if re.sub(r"[^a-z0-9]", "", mention.lower()) == re.sub(r"[^a-z0-9]", "", key.lower()):
        return True
    return mn is not None and mn == kn and bool(ma) and all(a in ka for a in ma)


class ContextResolver:
    def __init__(self, services: Services):
        self.s = services

    # ------------------------------------------------------------------ defaults from session focus
    def apply_defaults(self, intent: str, entities: dict, ctx: ConversationContext) -> dict:
        e = dict(entities)
        needs_rev = intent in ("show_revision_status", "list_runs", "record_run", "verify_revision", "simulate_verification")
        if needs_rev and not e.get("revision") and ctx.revision_id:
            e["revision"] = ID_PREFIX + ctx.revision_id
        if e.get("test", "").lower() in PRONOUNS and ctx.last_test_id:
            e["test"] = ID_PREFIX + ctx.last_test_id
        if e.get("defect", "").lower() in PRONOUNS and ctx.last_defect_id:
            e["defect"] = ID_PREFIX + ctx.last_defect_id
        return e

    # ------------------------------------------------------------------ generic matcher
    @staticmethod
    def _choose(mention: str, candidates: list, kind: str, entities: dict, intent: str, slot: str,
                id_of, key_of, title_of, label_of):
        raw = mention.strip()
        if raw.startswith(ID_PREFIX):
            hit = [c for c in candidates if id_of(c) == raw[len(ID_PREFIX):]]
            if hit:
                return hit[0]
            return Clarification(f"That {kind} no longer exists. Which {kind} do you mean?", slot,
                                 intent=intent, entities={k: v for k, v in entities.items() if k != slot})
        exact = [c for c in candidates if id_of(c).lower() == raw.lower()]
        if not exact:
            exact = [c for c in candidates if key_of(c) and key_matches(raw, key_of(c))]
        if len(exact) == 1:
            return exact[0]
        found = exact
        if not found:
            mt = _tokens(raw)
            if mt:
                found = [c for c in candidates if all(any(m == t or t.startswith(m) or m.startswith(t) and len(m) > 3
                                                          for t in _tokens(title_of(c) + " " + (key_of(c) or "")))
                                                      for m in mt)]
        if len(found) == 1:
            return found[0]
        rest = {k: v for k, v in entities.items() if k != slot}
        if len(found) > 1:
            opts = tuple({"label": label_of(c), "value": ID_PREFIX + id_of(c)} for c in found[:8])
            return Clarification(f"I found {len(found)} {kind}s matching '{raw}'. Which one do you mean?",
                                 slot, opts, intent=intent, entities=rest)
        return Clarification(f"I couldn't find a {kind} matching '{raw}'. Which {kind} do you mean?", slot,
                             intent=intent, entities=rest)

    # ------------------------------------------------------------------ main entry
    def resolve(self, p: ValidatedProposal, ctx: ConversationContext):
        e, intent = dict(p.entities), p.intent
        cat = self.s.catalog
        projects = cat.list_projects()
        project = None
        if e.get("project"):
            r = self._choose(e["project"], projects, "project", e, intent, "project", lambda x: x.project_id,
                             lambda x: None, lambda x: x.name, lambda x: x.name)
            if isinstance(r, Clarification):
                return r
            project = r
        elif ctx.project_id:
            project = next((x for x in projects if x.project_id == ctx.project_id), None)
        args: dict = {}
        labels: dict = {}

        def need_project(for_slot: str):
            nonlocal project
            if project is None and len(projects) == 1:
                project = projects[0]
            if project is None:
                opts = tuple({"label": x.name, "value": ID_PREFIX + x.project_id} for x in projects)
                return Clarification("Which project do you mean?", "project", opts, intent=intent,
                                     entities={k: v for k, v in e.items() if k != "project"})
            return None

        revision = None
        if e.get("revision") and intent != "create_defect":
            revs = cat.list_revisions(project.project_id if project else None)
            def rlabel(r):
                pn = next((x.name for x in projects if x.project_id == r.project_id), r.project_id)
                return f"{pn} – revision {r.label}"
            mention = re.sub(r"^(?:rev(?:ision)?\.?\s*)", "", e["revision"].strip(), flags=re.I) \
                if not e["revision"].startswith(ID_PREFIX) else e["revision"]
            r = self._choose(mention, revs, "revision", e, intent, "revision", lambda x: x.revision_id,
                             lambda x: x.label, lambda x: "", rlabel)
            if isinstance(r, Clarification):
                return r
            revision = r
            project = next(x for x in projects if x.project_id == revision.project_id)
            args["revision_id"] = revision.revision_id
            labels["revision"] = f"{project.name} revision {revision.label}"

        explicit_project = bool(e.get("project")) or revision is not None   # revision fixes the project

        def pool(list_fn):
            if project is not None and explicit_project:
                return list_fn(project.project_id)
            if project is not None:
                # session focus only: prefer the focused project, but a unique key elsewhere may still match
                return list_fn(project.project_id) + [x for p in projects if p.project_id != project.project_id
                                                      for x in list_fn(p.project_id)]
            return [x for p in projects for x in list_fn(p.project_id)]

        def infer_project(record):
            nonlocal project
            if project is None:
                project = next(p for p in projects if p.project_id == record.project_id)

        test = req = dfct = None
        if e.get("test"):
            tests = pool(cat.list_tests)
            r = self._choose(e["test"], tests, "test case", e, intent, "test", lambda x: x.test_case_id,
                             lambda x: x.key, lambda x: x.title, lambda x: f"{x.key} – {x.title}")
            if isinstance(r, Clarification):
                return r
            test = r
            infer_project(test)
            args["test_case_id"] = test.test_case_id
            labels["test"] = f"{test.key} ({test.title})"
        if e.get("requirement") and intent in ("show_requirement",):
            r = self._choose(e["requirement"], pool(cat.list_requirements), "requirement", e, intent,
                             "requirement", lambda x: x.requirement_id, lambda x: x.key, lambda x: x.title,
                             lambda x: f"{x.key} – {x.title}")
            if isinstance(r, Clarification):
                return r
            req = r
            infer_project(req)
            args["requirement_id"] = req.requirement_id
            labels["requirement"] = f"{req.key} ({req.title})"
        if e.get("defect"):
            r = self._choose(e["defect"], pool(self.s.defects.list_defects), "defect", e, intent,
                             "defect", lambda x: x.defect_id, lambda x: x.key, lambda x: x.title,
                             lambda x: f"{x.key} – {x.title}")
            if isinstance(r, Clarification):
                return r
            dfct = r
            infer_project(dfct)
            args["defect_id"] = dfct.defect_id
            labels["defect"] = f"{dfct.key} ({dfct.title})"

        # ---- intent-specific completion
        if intent in ("list_revisions", "list_defects", "search"):
            explicit = bool(e.get("project"))
            if project and (explicit or intent != "search"):    # search stays global unless a project is named
                args["project_id"] = project.project_id
            if intent == "search":
                args["query"] = e["query"]
        elif intent == "list_runs":
            pass
        elif intent == "record_run":
            if test.project_id != revision.project_id:
                return Clarification("That test belongs to a different project than the revision. "
                                     "Which test do you mean?", "test", intent=intent,
                                     entities={k: v for k, v in e.items() if k != "test"})
            args["result"] = e["result"]
            args["summary"] = e.get("description", "")
        elif intent == "invalidate_run":
            runs_found = []
            for rev in cat.list_revisions(project.project_id if project else None):
                runs_found += [r for r in self.s.runs.list_runs(rev.revision_id)]
            rid = e["run"][len(ID_PREFIX):] if e["run"].startswith(ID_PREFIX) else e["run"].strip()
            match = next((r for r in runs_found if r.test_run_id.lower() == rid.lower()), None)
            if not match:
                return Clarification(f"I couldn't find a run with ID '{rid}'. Which run (ID) do you mean?", "run",
                                     intent=intent, entities={k: v for k, v in e.items() if k != "run"})
            args["run_id"], args["reason"] = match.test_run_id, e["reason"]
            labels["run"] = f"{match.test_run_id} ({match.result.value} at {match.executed_at})"
        elif intent == "create_defect":
            reqs = []
            if e.get("requirements") or e.get("requirement"):
                err = need_project("requirements") if project is None else None
                if err:
                    return err
                all_reqs = cat.list_requirements(project.project_id)
                for m in [x.strip() for x in (e.get("requirements") or e["requirement"]).split(",") if x.strip()]:
                    r = self._choose(m, all_reqs, "requirement", e, intent, "requirements", lambda x: x.requirement_id,
                                     lambda x: x.key, lambda x: x.title, lambda x: f"{x.key} – {x.title}")
                    if isinstance(r, Clarification):
                        return r
                    reqs.append(r)
            else:
                err = need_project("title")
                if err:
                    return err
            args.update(project_id=project.project_id, title=e["title"], severity=e["severity"],
                        requirement_ids=[r.requirement_id for r in reqs], description=e.get("description", ""))
            labels["requirements"] = ", ".join(r.key for r in reqs) or "none"
        elif intent == "update_defect_status":
            args["status"] = e["status"]
        # remember
        if project:
            ctx.project_id = project.project_id
        if revision:
            ctx.revision_id = revision.revision_id
        if test:
            ctx.last_test_id = test.test_case_id
        if dfct:
            ctx.last_defect_id = dfct.defect_id
        if project:
            labels["project"] = project.name
        return ResolvedCommand(intent, args, "", labels)

    # ------------------------------------------------------------------ re-validation at confirmation
    def revalidate(self, intent: str, args: dict) -> str | None:
        """Re-check mutable references just before execution. Returns an error text or None."""
        cat = self.s.catalog
        try:
            if "revision_id" in args:
                rev = cat.get_revision(args["revision_id"])
                if "test_case_id" in args:
                    t = next((x for x in cat.list_tests(rev.project_id) if x.test_case_id == args["test_case_id"]), None)
                    if t is None:
                        return "The test case no longer exists in this revision's project."
            if "defect_id" in args:
                if not any(d.defect_id == args["defect_id"] for p in cat.list_projects()
                           for d in self.s.defects.list_defects(p.project_id)):
                    return "The defect no longer exists."
            if "run_id" in args:
                found = any(r.test_run_id == args["run_id"] for rv in cat.list_revisions()
                            for r in self.s.runs.list_runs(rv.revision_id))
                if not found:
                    return "The run no longer exists."
        except Exception as exc:                                              # noqa: BLE001
            return str(exc)
        return None
