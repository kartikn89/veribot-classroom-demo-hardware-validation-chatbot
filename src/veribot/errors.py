"""Typed errors shared across layers. Messages are safe to show to users (no SQL text)."""


class VeriBotError(Exception):
    code = "ERROR"


class ValidationRejected(VeriBotError):
    """Input failed validation; nothing was written."""
    code = "VALIDATION"


class NotFound(VeriBotError):
    code = "NOT_FOUND"


class IntegrityRejected(VeriBotError):
    """A database constraint (FK, unique, CHECK, immutability trigger) rejected the change."""
    code = "INTEGRITY"


class RepositoryBusy(VeriBotError):
    """SQLite writer lock could not be obtained; the caller may retry."""
    code = "BUSY"


class PersistenceFailure(VeriBotError):
    code = "PERSISTENCE"
