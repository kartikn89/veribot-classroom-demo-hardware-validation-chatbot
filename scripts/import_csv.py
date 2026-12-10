"""Import a real project (e.g. the group's SBC requirements + verification matrix) from CSV files.

    python scripts/import_csv.py --name "SBC Project" --requirements reqs.csv --tests tests.csv \
        --matrix matrix.csv [--revisions revisions.csv] [--db data/veribot.sqlite3]
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from veribot.config import load_settings  # noqa: E402
from veribot.importer import import_project  # noqa: E402
from veribot.repositories.db import Database  # noqa: E402
from veribot.retrieval.coordinator import RetrievalCoordinator  # noqa: E402
from veribot.services import Services  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True)
    ap.add_argument("--requirements", required=True)
    ap.add_argument("--tests", required=True)
    ap.add_argument("--matrix", required=True)
    ap.add_argument("--revisions")
    ap.add_argument("--db")
    a = ap.parse_args()
    s = load_settings()
    db = Database(a.db or s.db_path)
    db.initialise()
    counts = import_project(Services.create(db), a.name, a.requirements, a.tests, a.matrix, a.revisions)
    RetrievalCoordinator(db).rebuild_index()
    print("Imported:", counts)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
