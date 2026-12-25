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


def test_files_never_go_to_renders_temporary_disk(monkeypatch):
    with _app(STORAGE_PROVIDER="local").app_context():
        assert storage.get_storage_provider() == "local"
        monkeypatch.setenv("RENDER", "true")
        assert storage.get_storage_provider() == "database"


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


def _fill(url):
    """One row of each awkward kind: dates, files, JSON, empty values and vectors."""
    from models import EMBED_DIM, Document, DocumentChunk
    u = User(email="b@example.com")
    db.session.add(u)
    db.session.flush()
    p = Presentation(user_id=u.id, title="Käse 蜂", settings={"facts": [1]})
    d = Document(user_id=u.id, filename="a.txt", file_type="txt", size_bytes=1, content_hash="h", status="indexed")
    db.session.add_all([p, d])
    db.session.flush()
    db.session.add_all([Slide(presentation_id=p.id, position=i, title=f"S{i}", content={"n": i}) for i in range(450)])
    db.session.add(DocumentChunk(document_id=d.id, user_id=u.id, chunk_index=0, text="t", embedding=[0.5] * EMBED_DIM))
    storage._save_in_database("u/k", b"\x00\xff", "image/png")
    db.session.commit()
    return u.created_at


def _backup_round_trip(src, dst, tmp_path):
    from models import EMBED_DIM, DocumentChunk
    from scripts import backup
    quiet, path = (lambda *_: None), tmp_path / "x" / "b.jsonl.gz"
    with _app(src).app_context():
        made = _fill(src)
        saved = backup.save(src, path, out=quiet)
        db.session.remove()
        db.engine.dispose()
    assert saved["slides"] == 450 and [f.name for f in path.parent.iterdir()] == ["b.jsonl.gz"]
    with _app(dst).app_context():
        assert backup.restore(path, dst, out=quiet) == saved
        u, p = User.query.one(), Presentation.query.one()
        assert u.created_at.replace(tzinfo=None) == made.replace(tzinfo=None) and u.session_version is None
        assert p.title == "Käse 蜂" and p.settings == {"facts": [1]} and len(p.slides) == 450
        assert [float(x) for x in DocumentChunk.query.one().embedding] == [0.5] * EMBED_DIM
        assert db.session.get(StoredFile, "u/k").data == b"\x00\xff"
        db.session.remove()
        with pytest.raises(SystemExit, match="already has rows"):
            backup.restore(path, dst, out=quiet)
        db.engine.dispose()
    return path


def test_backup_and_restore(tmp_path):
    from scripts import backup
    path = _backup_round_trip(*(f"sqlite:///{(tmp_path / n).as_posix()}" for n in ("a.db", "b.db")), tmp_path)
    with gzip.open(path, "rt", encoding="utf-8") as f:
        lines = f.readlines()
    for name, kept in (("cut.gz", lines[:-1]), ("gap.gz", lines[:5] + lines[6:])):
        with gzip.open(tmp_path / name, "wt", encoding="utf-8") as f:
            f.writelines(kept)
        with pytest.raises(RuntimeError, match="incomplete"):
            backup.restore(tmp_path / name, f"sqlite:///{(tmp_path / 'c.db').as_posix()}", out=lambda *_: None)


@pytest.mark.skipif(not os.getenv("TEST_POSTGRES_URL"), reason="needs a PostgreSQL server (set in CI)")
def test_backup_restore_and_sign_in_codes_on_postgres(tmp_path):
    import sqlalchemy as sa
    from services import login_codes
    base = os.environ["TEST_POSTGRES_URL"]
    with sa.create_engine(base, isolation_level="AUTOCOMMIT").connect() as c:
        for n in ("bk_src", "bk_dst"):
            c.execute(sa.text(f"DROP DATABASE IF EXISTS {n} WITH (FORCE)"))
            c.execute(sa.text(f"CREATE DATABASE {n}"))
    urls = [base.rsplit("/", 1)[0] + "/" + n for n in ("bk_src", "bk_dst")]
    _backup_round_trip(*urls, tmp_path)
    with _app(urls[1], SECRET_KEY="s").app_context():
        code = login_codes.create("a@example.com")
        with pytest.raises(login_codes.TooManyCodes):
            login_codes.create("a@example.com")
        assert not login_codes.check("a@example.com", "x") and login_codes.check("a@example.com", code)
        assert not login_codes.check("a@example.com", code)
        db.session.remove()
        db.engine.dispose()
