"""Domain types: entities, commands, result states and verification evidence.

No SQL, Streamlit or Transformers imports are allowed in this package (checked by
tests/test_architecture.py, evidence R-ARCH-01).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class RunResult(str, Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    BLOCKED = "BLOCKED"


class Validity(str, Enum):
    VALID = "VALID"
    INVALID = "INVALID"


class Severity(str, Enum):
    CRITICAL = "CRITICAL"
    MAJOR = "MAJOR"
    MINOR = "MINOR"


class DefectStatus(str, Enum):
    OPEN = "OPEN"
    IN_PROGRESS = "IN_PROGRESS"
    RESOLVED = "RESOLVED"
    CLOSED = "CLOSED"


BLOCKING_SEVERITIES = frozenset({Severity.CRITICAL, Severity.MAJOR})
BLOCKING_STATUSES = frozenset({DefectStatus.OPEN, DefectStatus.IN_PROGRESS})


class OutcomeKind(str, Enum):
    """Response states the user must be able to tell apart (FR-09)."""
    SUCCESS = "SUCCESS"                  # committed change or successful read
    BLOCKED = "BLOCKED"                  # deterministic policy said no (e.g. gate)
    CONFIG_ERROR = "CONFIG_ERROR"        # e.g. zero mandatory tests
    REJECTED = "REJECTED"                # validation / integrity rejection, nothing written
    FAILED = "FAILED"                    # operational failure, rolled back
    CLARIFICATION = "CLARIFICATION"      # more input needed, nothing written
    PENDING_CONFIRMATION = "PENDING_CONFIRMATION"
    MODEL_UNAVAILABLE = "MODEL_UNAVAILABLE"
    SIMULATION = "SIMULATION"            # dry run: evaluated for real, nothing recorded
    EXPIRED = "EXPIRED"
    UNSUPPORTED = "UNSUPPORTED"


# ----------------------------------------------------------------------------- entities
@dataclass(frozen=True)
class Project:
    project_id: str
    name: str
    description: str = ""


@dataclass(frozen=True)
class Revision:
    revision_id: str
    project_id: str
    label: str
    description: str = ""


@dataclass(frozen=True)
class Requirement:
    requirement_id: str
    project_id: str
    key: str
    title: str
    description: str = ""


@dataclass(frozen=True)
class TestCase:
    __test__ = False  # not a pytest class
    test_case_id: str
    project_id: str
    key: str
    title: str
    description: str = ""


@dataclass(frozen=True)
class TestRun:
    __test__ = False
    test_run_id: str
    project_id: str
    test_case_id: str
    revision_id: str
    result: RunResult
    validity: Validity
    executed_at: str          # ISO-8601 UTC
    seq: int = 0              # insertion order; deterministic tie-break
    summary: str = ""
    evidence_ref: str = ""


@dataclass(frozen=True)
class Defect:
    defect_id: str
    project_id: str
    key: str
    title: str
    severity: Severity
    status: DefectStatus
    description: str = ""
    requirement_ids: tuple[str, ...] = ()


@dataclass(frozen=True)
class RequirementTestLink:
    requirement_id: str
    test_case_id: str
    is_mandatory: bool


@dataclass(frozen=True)
class VerificationEvent:
    event_id: str
    revision_id: str
    project_id: str
    occurred_at: str
    summary: str
    actor: str = ""


# ----------------------------------------------------------------------------- verification
@dataclass(frozen=True)
class VerificationEvidence:
    """Immutable snapshot handed to the pure evaluator (no SQL, no connection)."""
    revision: Revision
    links: tuple[RequirementTestLink, ...]
    tests: tuple[TestCase, ...]
    requirements: tuple[Requirement, ...]
    runs: tuple[TestRun, ...]          # all runs for this revision (any validity)
    defects: tuple[Defect, ...]        # defects in the project


@dataclass(frozen=True)
class Blocker:
    code: str
    message: str
    record_ids: tuple[str, ...] = ()


@dataclass(frozen=True)
class TestStanding:
    __test__ = False
    test_case_id: str
    test_key: str
    status: str                 # PASS | FAIL | BLOCKED | NOT_EXECUTED
    run_id: str | None = None
    executed_at: str | None = None


@dataclass(frozen=True)
class VerificationDecision:
    revision_id: str
    permitted: bool
    configuration_error: bool
    blockers: tuple[Blocker, ...]
    standings: tuple[TestStanding, ...]
    mandatory_total: int
    mandatory_passed: int

    def summary(self) -> str:
        if self.configuration_error:
            return "configuration error: no mandatory tests configured"
        if self.permitted:
            return f"all {self.mandatory_total} mandatory tests have a newest valid PASS; no blocking defects"
        return f"{len(self.blockers)} blocker(s); {self.mandatory_passed}/{self.mandatory_total} mandatory tests passing"


@dataclass(frozen=True)
class VerificationResult:
    decision: VerificationDecision
    event: VerificationEvent | None     # present only when a success event was committed
    kind: OutcomeKind


# ----------------------------------------------------------------------------- operations
@dataclass(frozen=True)
class OperationResult:
    kind: OutcomeKind
    message: str
    data: dict = field(default_factory=dict)
    error_code: str = ""


# Intents the system supports (allowlist). Writes are the ones needing confirmation.
READ_INTENTS = (
    "list_projects", "list_revisions", "show_revision_status", "list_runs", "list_defects",
    "show_requirement", "show_test_case", "search", "simulate_verification",
)
WRITE_INTENTS = ("record_run", "invalidate_run", "create_defect", "update_defect_status", "verify_revision")
SUPPORTED_INTENTS = READ_INTENTS + WRITE_INTENTS


@dataclass(frozen=True)
class IntentProposal:
    intent: str                 # one of SUPPORTED_INTENTS, or "unknown"
    confidence: float = 0.0
    source: str = "qwen"        # qwen | rules


@dataclass(frozen=True)
class EntityProposal:
    mentions: dict = field(default_factory=dict)   # slot -> raw text from the user
