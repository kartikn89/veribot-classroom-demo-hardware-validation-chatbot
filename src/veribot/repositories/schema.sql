-- VeriBot SQLite schema (D3 realisation of docs/D2_Architecture/04_data_model.md).
-- Project consistency is enforced with composite foreign keys: every child row
-- carries project_id and references the parent's (id, project_id) pair.
-- Timestamps are UTC text 'YYYY-MM-DDTHH:MM:SSZ' (lexicographic order == time order).

CREATE TABLE IF NOT EXISTS project (
    project_id   TEXT PRIMARY KEY,
    name         TEXT NOT NULL CHECK (length(trim(name)) > 0),
    description  TEXT NOT NULL DEFAULT '',
    created_at   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS revision (
    revision_id  TEXT PRIMARY KEY,
    project_id   TEXT NOT NULL REFERENCES project(project_id),
    label        TEXT NOT NULL CHECK (length(trim(label)) > 0),
    description  TEXT NOT NULL DEFAULT '',
    created_at   TEXT NOT NULL,
    UNIQUE (project_id, label),
    UNIQUE (revision_id, project_id)
);

CREATE TABLE IF NOT EXISTS requirement (
    requirement_id TEXT PRIMARY KEY,
    project_id     TEXT NOT NULL REFERENCES project(project_id),
    req_key        TEXT NOT NULL CHECK (length(trim(req_key)) > 0),
    title          TEXT NOT NULL CHECK (length(trim(title)) > 0),
    description    TEXT NOT NULL DEFAULT '',
    created_at     TEXT NOT NULL,
    UNIQUE (project_id, req_key),
    UNIQUE (requirement_id, project_id)
);

CREATE TABLE IF NOT EXISTS test_case (
    test_case_id TEXT PRIMARY KEY,
    project_id   TEXT NOT NULL REFERENCES project(project_id),
    test_key     TEXT NOT NULL CHECK (length(trim(test_key)) > 0),
    title        TEXT NOT NULL CHECK (length(trim(title)) > 0),
    description  TEXT NOT NULL DEFAULT '',
    created_at   TEXT NOT NULL,
    UNIQUE (project_id, test_key),
    UNIQUE (test_case_id, project_id)
);

-- A test is mandatory only through a mandatory link (no independent flag on test_case).
CREATE TABLE IF NOT EXISTS requirement_test (
    requirement_id TEXT NOT NULL,
    test_case_id   TEXT NOT NULL,
    project_id     TEXT NOT NULL,
    is_mandatory   INTEGER NOT NULL CHECK (is_mandatory IN (0, 1)),
    PRIMARY KEY (requirement_id, test_case_id),
    FOREIGN KEY (requirement_id, project_id) REFERENCES requirement(requirement_id, project_id),
    FOREIGN KEY (test_case_id, project_id)   REFERENCES test_case(test_case_id, project_id)
);

CREATE TABLE IF NOT EXISTS test_run (
    test_run_id  TEXT PRIMARY KEY,
    project_id   TEXT NOT NULL,
    test_case_id TEXT NOT NULL,
    revision_id  TEXT NOT NULL,
    result       TEXT NOT NULL CHECK (result IN ('PASS', 'FAIL', 'BLOCKED')),
    validity     TEXT NOT NULL DEFAULT 'VALID' CHECK (validity IN ('VALID', 'INVALID')),
    executed_at  TEXT NOT NULL CHECK (executed_at GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z'),
    summary      TEXT NOT NULL DEFAULT '',
    evidence_ref TEXT NOT NULL DEFAULT '',
    invalid_reason TEXT NOT NULL DEFAULT '',
    FOREIGN KEY (test_case_id, project_id) REFERENCES test_case(test_case_id, project_id),
    FOREIGN KEY (revision_id, project_id)  REFERENCES revision(revision_id, project_id)
);
CREATE INDEX IF NOT EXISTS ix_run_rev_test ON test_run(revision_id, test_case_id, validity, executed_at);

CREATE TABLE IF NOT EXISTS defect (
    defect_id   TEXT PRIMARY KEY,
    project_id  TEXT NOT NULL REFERENCES project(project_id),
    defect_key  TEXT NOT NULL CHECK (length(trim(defect_key)) > 0),
    title       TEXT NOT NULL CHECK (length(trim(title)) > 0),
    description TEXT NOT NULL DEFAULT '',
    severity    TEXT NOT NULL CHECK (severity IN ('CRITICAL', 'MAJOR', 'MINOR')),
    status      TEXT NOT NULL CHECK (status IN ('OPEN', 'IN_PROGRESS', 'RESOLVED', 'CLOSED')),
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL,
    UNIQUE (project_id, defect_key),
    UNIQUE (defect_id, project_id)
);

CREATE TABLE IF NOT EXISTS defect_requirement (
    defect_id      TEXT NOT NULL,
    requirement_id TEXT NOT NULL,
    project_id     TEXT NOT NULL,
    PRIMARY KEY (defect_id, requirement_id),
    FOREIGN KEY (defect_id, project_id)      REFERENCES defect(defect_id, project_id),
    FOREIGN KEY (requirement_id, project_id) REFERENCES requirement(requirement_id, project_id)
);

-- Immutable audit of SUCCESSFUL verifications. It is history, not current status.
CREATE TABLE IF NOT EXISTS verification_event (
    event_id    TEXT PRIMARY KEY,
    project_id  TEXT NOT NULL,
    revision_id TEXT NOT NULL,
    occurred_at TEXT NOT NULL,
    summary     TEXT NOT NULL,
    actor       TEXT NOT NULL DEFAULT '',
    FOREIGN KEY (revision_id, project_id) REFERENCES revision(revision_id, project_id)
);

CREATE TABLE IF NOT EXISTS conversation_session (
    session_id TEXT PRIMARY KEY,
    created_at TEXT NOT NULL
);

-- Idempotency record + execution audit. No secrets, no prompt text.
CREATE TABLE IF NOT EXISTS tool_execution_log (
    idempotency_key TEXT PRIMARY KEY,
    session_id      TEXT NOT NULL DEFAULT '',
    operation       TEXT NOT NULL,
    target          TEXT NOT NULL DEFAULT '',
    outcome         TEXT NOT NULL,
    error_code      TEXT NOT NULL DEFAULT '',
    message         TEXT NOT NULL DEFAULT '',
    result_json     TEXT NOT NULL DEFAULT '{}',
    created_at      TEXT NOT NULL
);

-- Retrieval: one searchable document per source record, mirrored in FTS5 and an embedding row.
CREATE TABLE IF NOT EXISTS search_doc (
    source_type TEXT NOT NULL,
    source_id   TEXT NOT NULL,
    project_id  TEXT NOT NULL,
    text        TEXT NOT NULL,
    text_hash   TEXT NOT NULL,
    PRIMARY KEY (source_type, source_id)
);
CREATE VIRTUAL TABLE IF NOT EXISTS search_fts USING fts5(
    text, source_type UNINDEXED, source_id UNINDEXED, project_id UNINDEXED,
    tokenize = 'porter unicode61'
);
CREATE TABLE IF NOT EXISTS search_embedding (
    source_type TEXT NOT NULL,
    source_id   TEXT NOT NULL,
    model       TEXT NOT NULL,
    dim         INTEGER NOT NULL,
    text_hash   TEXT NOT NULL,
    vector      BLOB NOT NULL,
    PRIMARY KEY (source_type, source_id, model)
);

-- ---------------------------------------------------------------- history is append-only
CREATE TRIGGER IF NOT EXISTS trg_run_no_delete BEFORE DELETE ON test_run
BEGIN SELECT RAISE(ABORT, 'test_run is append-only: runs cannot be deleted'); END;

CREATE TRIGGER IF NOT EXISTS trg_run_immutable BEFORE UPDATE OF
    test_run_id, project_id, test_case_id, revision_id, result, executed_at ON test_run
BEGIN SELECT RAISE(ABORT, 'test_run result/identity is immutable; invalidate instead'); END;

CREATE TRIGGER IF NOT EXISTS trg_run_invalid_is_final BEFORE UPDATE OF validity ON test_run
WHEN OLD.validity = 'INVALID' AND NEW.validity <> 'INVALID'
BEGIN SELECT RAISE(ABORT, 'an invalidated run cannot be made valid again'); END;

CREATE TRIGGER IF NOT EXISTS trg_event_no_update BEFORE UPDATE ON verification_event
BEGIN SELECT RAISE(ABORT, 'verification_event is immutable'); END;

CREATE TRIGGER IF NOT EXISTS trg_event_no_delete BEFORE DELETE ON verification_event
BEGIN SELECT RAISE(ABORT, 'verification_event is immutable'); END;
