"""Copy the whole SlideMind database to a new, empty one (for example Render -> Neon), then compare every table.

    SOURCE_DATABASE_URL=...  TARGET_DATABASE_URL=...  python scripts/copy_database.py --backup backup.jsonl.gz

The source is only read. The target must hold no rows; the script stops if it does. Stop the web service first so
nothing is written during the copy. Switch DATABASE_URL only after it prints "All tables match".
Keep the backup file private: it holds user data."""
import argparse
import base64
import gzip
import json
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
os.environ["SLIDEMIND_SKIP_AUTOAPP"] = "1"

from sqlalchemy import create_engine, func, inspect, select, text  # noqa: E402

BATCH = 200


def _url(raw: str) -> str:
    return raw.replace("postgres://", "postgresql://", 1) if raw.startswith("postgres://") else raw


def _plain(v):
    if isinstance(v, (bytes, memoryview)):
        return {"base64": base64.b64encode(bytes(v)).decode()}
    if hasattr(v, "tolist"):
        return v.tolist()
    return v


def copy(source_url: str, target_url: str, backup_path: str | None = None, out=print) -> bool:
    import models  # noqa: F401 - registers the tables
    from database import db

    src, dst = create_engine(_url(source_url)), create_engine(_url(target_url))
    if src.url == dst.url:
        raise SystemExit("Source and target are the same database.")
    if dst.dialect.name == "postgresql":
        with dst.begin() as c:
            c.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    db.metadata.create_all(dst)
    tables = db.metadata.sorted_tables
    have = inspect(src)
    with dst.connect() as d:
        full = [t.name for t in tables if d.execute(select(func.count()).select_from(t)).scalar()]
    if full:
        raise SystemExit(f"The target already has rows in: {', '.join(full)}. Use an empty database.")

    backup = gzip.open(backup_path, "xt", encoding="utf-8") if backup_path else None
    ok = True
    try:
        # one transaction on the target: either everything arrives or nothing does
        with src.connect() as s, dst.begin() as d:
            if src.dialect.name == "postgresql":
                s = s.execution_options(isolation_level="REPEATABLE READ", postgresql_readonly=True)
            for t in tables:
                if not have.has_table(t.name):
                    out(f"{t.name}: not in the source, skipped")
                    continue
                present = {c["name"] for c in have.get_columns(t.name)}
                cols = [c for c in t.columns if c.name in present]
                n = 0
                result = s.execution_options(yield_per=BATCH).execute(select(*cols))
                for part in result.mappings().partitions(BATCH):
                    rows = [dict(r) for r in part]
                    if backup:
                        for r in rows:
                            backup.write(json.dumps({"table": t.name, "row": {k: _plain(v) for k, v in r.items()}}, default=str) + "\n")
                    d.execute(t.insert(), rows)
                    n += len(rows)
                expected = s.execute(select(func.count()).select_from(t)).scalar()
                got = d.execute(select(func.count()).select_from(t)).scalar()
                same = expected == got == n
                ok &= same
                out(f"{t.name}: {expected} -> {got} {'ok' if same else 'MISMATCH'}")
            if not ok:
                raise RuntimeError("Row counts differ; the copy was undone.")
    finally:
        if backup:
            backup.close()
    out("All tables match.")
    return True


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--backup", help="also write every row to this new .jsonl.gz file")
    a = ap.parse_args()
    try:
        s_url, t_url = os.environ["SOURCE_DATABASE_URL"], os.environ["TARGET_DATABASE_URL"]
    except KeyError as e:
        raise SystemExit(f"Set {e.args[0]} first.")
    copy(s_url, t_url, a.backup)
