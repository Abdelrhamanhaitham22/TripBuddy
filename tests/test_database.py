import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from database import connection
from database.migrate import migrate
from database.seed import seed
from database.snapshot import copy_database


def test_legacy_upgrade_preserves_records_across_repeated_runs(tmp_path):
    path = tmp_path / "legacy.db"
    schema = Path("database/schema.sql").read_text(encoding="utf-8")
    with closing(sqlite3.connect(path)) as db, db:
        db.execute(schema)
        db.execute("""INSERT INTO attractions VALUES
            (42,'Legacy','nature','Park',30,31,0,60,0,'art','hours','notes','url','map','2026-12-25')""")
    migrate(path)
    migrate(path)
    with connection(path, "ro") as db:
        assert db.execute("PRAGMA user_version").fetchone()[0] >= 1
        assert db.execute("SELECT id, name FROM attractions").fetchall() == [(42, "Legacy")]


def test_unknown_version_is_never_downgraded(tmp_path):
    path = tmp_path / "future.db"
    with connection(path, "rwc") as db:
        db.execute("PRAGMA user_version = 999")
    with pytest.raises(ValueError, match="Unsupported database version"):
        migrate(path)
    with connection(path, "ro") as db:
        assert db.execute("PRAGMA user_version").fetchone() == (999,)


def test_incompatible_legacy_schema_is_not_marked_as_migrated(tmp_path):
    path = tmp_path / "legacy.db"
    with connection(path, "rwc") as db:
        db.execute("CREATE TABLE attractions (id INTEGER)")
    with pytest.raises(ValueError, match="legacy"):
        migrate(path)
    with connection(path, "ro") as db:
        assert db.execute("PRAGMA user_version").fetchone() == (0,)


def test_snapshot_survives_source_changes_and_refuses_overwrite(tmp_path):
    original = tmp_path / "guide.db"
    backup = tmp_path / "backup.db"
    restored = tmp_path / "restored.db"
    migrate(original)
    seed(original)
    copy_database(original, backup)
    with connection(original, "rw") as db:
        db.execute("DELETE FROM attractions")
    with pytest.raises(FileExistsError):
        copy_database(original, backup)
    copy_database(backup, restored)
    with connection(restored, "ro") as db:
        assert db.execute("SELECT count(*) FROM attractions").fetchone() == (15,)
        assert db.execute("PRAGMA user_version").fetchone()[0] >= 1


@pytest.mark.parametrize("failure", ["missing", "corrupt", "empty"])
def test_invalid_snapshot_never_creates_restore_target(tmp_path, failure):
    snapshot = tmp_path / "bad.db"
    destination = tmp_path / "guide.db"
    if failure != "missing":
        snapshot.write_bytes(b"bad" if failure == "corrupt" else b"")
    with pytest.raises(sqlite3.DatabaseError):
        copy_database(snapshot, destination)
    assert not destination.exists()
