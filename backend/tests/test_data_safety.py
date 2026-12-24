"""Files survive without a disk, and the database copy is complete or not made at all."""
import gzip
import io
import json
import os
import sys
import types

import pytest

os.environ["SLIDEMIND_SKIP_AUTOAPP"] = "1"

from app import create_app
from database import db
from models import Presentation, Slide, StoredFile, User
from scripts.copy_database import copy
from services import storage


def _app(url="sqlite:///:memory:", **over):
    if url.startswith("postgresql"):
        over["SQLALCHEMY_ENGINE_OPTIONS"] = {}  # the defaults were chosen for SQLite
    return create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": url, **over})


def test_database_storage_round_trip():
    with _app(STORAGE_PROVIDER="database").app_context():
        key, provider = storage.save_asset_file("u1", "a.png", b"bytes", "image/png")
        assert provider == "database"
        storage.save_asset_file("u1", "a.png", b"bytes", "image/png")  # same file twice is fine
        db.session.commit()
        assert StoredFile.query.count() == 1
        assert storage.read_asset_file(key, provider) == b"bytes"
        assert storage.delete_asset_file(key, provider)
        db.session.commit()
        with pytest.raises(FileNotFoundError):
            storage.read_asset_file(key, provider)


def test_s3_uses_the_custom_endpoint_and_failure_keeps_the_file(monkeypatch):
    seen = {}

    class Client:
        def put_object(self, **k):
            if seen.get("fail"):
                raise RuntimeError("down")
            seen["put"] = k

        def get_object(self, **k):
            return {"Body": io.BytesIO(seen["put"]["Body"])}

    pytest.importorskip("botocore")
    monkeypatch.setitem(sys.modules, "boto3", types.SimpleNamespace(client=lambda *a, **k: seen.update(k) or Client()))
    with _app(STORAGE_PROVIDER="s3", S3_BUCKET="b", S3_ENDPOINT_URL="https://files.example.com").app_context():
        key, provider = storage.save_asset_file("u1", "a.png", b"x", "image/png")
        assert provider == "s3" and seen["endpoint_url"] == "https://files.example.com" and seen["put"]["Bucket"] == "b"
        assert storage.read_asset_file(key, "s3") == b"x"
        seen["fail"] = True
        key, provider = storage.save_asset_file("u1", "b.png", b"y", "image/png")
        assert provider == "database" and storage.read_asset_file(key, provider) == b"y"


def test_copy_database(tmp_path):
    src, dst = (f"sqlite:///{(tmp_path / n).as_posix()}" for n in ("src.db", "dst.db"))
    with _app(src).app_context():
        u = User(email="c@example.com")
        db.session.add(u)
        db.session.flush()
        p = Presentation(user_id=u.id, title="Kept", settings={"facts": [1]})
        db.session.add(p)
        db.session.flush()
        for i in range(450):  # more than two batches
            db.session.add(Slide(presentation_id=p.id, position=i, title=f"S{i}", content={"n": i}))
        storage._save_in_database("u/k", b"\x00\xff", "image/png")
        db.session.commit()
        backup = tmp_path / "b.jsonl.gz"
        assert copy(src, dst, str(backup), out=lambda *_: None)
    with gzip.open(backup, "rt", encoding="utf-8") as f:
        assert sum(json.loads(l)["table"] == "slides" for l in f) == 450
    with _app(dst).app_context():
        assert Slide.query.count() == 450 and Presentation.query.one().settings == {"facts": [1]}
        assert db.session.get(StoredFile, "u/k").data == b"\x00\xff"
        with pytest.raises(SystemExit, match="already has rows"):
            copy(src, dst, out=lambda *_: None)


@pytest.mark.skipif(not os.getenv("TEST_POSTGRES_URL"), reason="needs a PostgreSQL server (set in CI)")
def test_copy_database_between_postgres_servers_keeps_vectors_and_files():
    """The real move is PostgreSQL to PostgreSQL, with pgvector columns and binary files."""
    import sqlalchemy as sa
    from models import EMBED_DIM, Document, DocumentChunk

    base = os.environ["TEST_POSTGRES_URL"]
    admin = sa.create_engine(base, isolation_level="AUTOCOMMIT")
    urls = [base.rsplit("/", 1)[0] + "/" + n for n in ("copy_src", "copy_dst")]
    with admin.connect() as c:
        for n in ("copy_src", "copy_dst"):
            c.execute(sa.text(f"DROP DATABASE IF EXISTS {n} WITH (FORCE)"))
            c.execute(sa.text(f"CREATE DATABASE {n}"))
    with _app(urls[0]).app_context():
        u = User(email="pg@example.com")
        db.session.add(u)
        db.session.flush()
        d = Document(user_id=u.id, filename="a.txt", file_type="txt", size_bytes=1, content_hash="h", status="indexed")
        db.session.add(d)
        db.session.flush()
        db.session.add(DocumentChunk(document_id=d.id, user_id=u.id, chunk_index=0, text="t", embedding=[0.5] * EMBED_DIM))
        storage._save_in_database("u/k", b"\x00\xff", "image/png")
        db.session.commit()
        assert copy(urls[0], urls[1], out=lambda *_: None)
        db.session.remove()
        db.engine.dispose()
    with _app(urls[1]).app_context():
        assert [float(x) for x in DocumentChunk.query.one().embedding] == [0.5] * EMBED_DIM
        assert db.session.get(StoredFile, "u/k").data == b"\x00\xff"
        db.session.remove()
        db.engine.dispose()
