"""Create/refresh the local SQLite database from a seed JSON (placeholder data by default).

    python scripts/seed_db.py            # create + seed (idempotent)
    python scripts/seed_db.py --reset    # delete the DB file first
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from veribot.config import load_settings  # noqa: E402
from veribot.seed import build_database  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--reset", action="store_true")
    ap.add_argument("--seed")
    a = ap.parse_args()
    s = load_settings()
    if a.reset:
        for suffix in ("", "-wal", "-shm"):
            Path(s.db_path + suffix).unlink(missing_ok=True)
    services = build_database(s.db_path, a.seed or s.seed_path, s.busy_timeout_s)
    print(f"Database ready: {s.db_path}")
    for p in services.catalog.list_projects():
        print(f"  project {p.project_id}: {p.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
