"""Save the whole SlideMind database to one private file, or put such a file back into an empty database.

    python scripts/backup.py save
    python scripts/backup.py restore <file>

It asks for the database address without showing it (or reads DATABASE_URL_FOR_BACKUP). Saving only reads.
Restoring stops if the database already holds rows. Files go to "SlideMind backups" in your home folder:
they hold user data, so never put them in the repository."""
import argparse
import base64
import getpass
import gzip
import json
import os
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from scripts.copy_database import BATCH, _plain, _url  # noqa: E402

from sqlalchemy import DateTime, LargeBinary, create_engine, func, inspect, select, text  # noqa: E402

FOLDER = Path.home() / "SlideMind backups"


def _tables():
    import models  # noqa: F401 - registers the tables
    from database import db
    return db.metadata


def save(url: str, path: Path, out=print) -> dict:
    """Write every row, then read the file again and compare. The file gets its final name only when it is complete."""
    meta, src = _tables(), create_engine(_url(url))
    path.parent.mkdir(parents=True, exist_ok=True)
    part, have, counts = path.with_name(path.name + ".part"), inspect(src), {}
    with src.connect() as s, gzip.open(part, "wt", encoding="utf-8") as f:
        if src.dialect.name == "postgresql":  # one moment in time, and unable to write
            s = s.execution_options(isolation_level="REPEATABLE READ", postgresql_readonly=True)
        for t in meta.sorted_tables:
            if not have.has_table(t.name):
                continue
            present = {c["name"] for c in have.get_columns(t.name)}
            expected, n = s.execute(select(func.count()).select_from(t)).scalar(), 0
            for row in s.execution_options(yield_per=BATCH).execute(select(*[c for c in t.columns if c.name in present])).mappings():
                f.write(json.dumps({"table": t.name, "row": {k: _plain(v) for k, v in row.items()}}, default=str) + "\n")
                n += 1
            if n != expected:
                raise RuntimeError(f"{t.name}: read {n} of {expected} rows")
            counts[t.name] = n
        f.write(json.dumps({"counts": counts}) + "\n")
    if check(part) != counts:
        raise RuntimeError("The saved file does not match the database.")
    part.replace(path)
    out(f"Saved {sum(counts.values())} rows from {len(counts)} tables ({path.stat().st_size / 1e6:.1f} MB): {path}")
    return counts


def _lines(path):
    with gzip.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            yield json.loads(line)


def check(path) -> dict:
    """Counts the rows in a file and compares them with the totals written at its end."""
    seen, total = {}, None
    for line in _lines(path):
        if "counts" in line:
            total = line["counts"]
        else:
            seen[line["table"]] = seen.get(line["table"], 0) + 1
    if total is None or {k: v for k, v in total.items() if v} != seen:
        raise RuntimeError("This backup file is incomplete.")
    return total


def _typed(table, row):
    done = {}
    for k, v in row.items():
        if k not in table.c:
            continue
        kind = table.c[k].type
        if v is not None and isinstance(kind, DateTime):
            v = datetime.fromisoformat(v)
        elif v is not None and isinstance(kind, LargeBinary):
            v = base64.b64decode(v["base64"])
        done[k] = v
    return done


def restore(path, url: str, out=print) -> dict:
    counts, meta, dst = check(path), _tables(), create_engine(_url(url))
    if dst.dialect.name == "postgresql":
        with dst.begin() as c:
            c.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    meta.create_all(dst)
    count = lambda c, name: c.execute(select(func.count()).select_from(meta.tables[name])).scalar()  # noqa: E731
    with dst.begin() as d:  # everything arrives or nothing does
        full = [t.name for t in meta.sorted_tables if count(d, t.name)]
        if full:
            raise SystemExit(f"This database already has rows in: {', '.join(full)}. Use an empty one.")
        name, rows = None, []

        def flush():
            if rows:
                d.execute(meta.tables[name].insert(), rows)
                rows.clear()

        for line in _lines(path):
            if "counts" in line:
                continue
            if line["table"] != name or len(rows) >= BATCH:
                flush()
                name = line["table"]
            rows.append(_typed(meta.tables[name], line["row"]))
        flush()
        wrong = [n for n, c in counts.items() if count(d, n) != c]
        if wrong:
            raise RuntimeError(f"Row counts differ in {', '.join(wrong)}; nothing was kept.")
    out(f"Restored {sum(counts.values())} rows. All tables match.")
    return counts


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=["save", "restore"])
    ap.add_argument("file", nargs="?")
    a = ap.parse_args()
    if a.action == "restore" and not a.file:
        raise SystemExit("Name the backup file to restore.")
    address = os.getenv("DATABASE_URL_FOR_BACKUP") or getpass.getpass("Database address (hidden while you paste): ").strip()
    if a.action == "save":
        save(address, Path(a.file) if a.file else FOLDER / f"slidemind-{datetime.now():%Y-%m-%d-%H%M}.jsonl.gz")
    else:
        restore(a.file, address)
