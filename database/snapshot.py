"""Back up or restore SQLite without overwriting an existing file."""

import argparse
import os
from pathlib import Path

from database import DATABASE, connection


def verify_snapshot(db):
    if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
        raise ValueError("Database integrity check failed")
    if db.execute("PRAGMA foreign_key_check").fetchone():
        raise ValueError("Broken database references")
    db.execute("SELECT id, name, entry_fee FROM attractions LIMIT 1")


def copy_database(source, destination):
    with connection(source, "ro") as original:
        verify_snapshot(original)
        os.close(os.open(destination, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
        complete = False
        try:
            with connection(destination, "rw") as snapshot:
                original.backup(snapshot)
                verify_snapshot(snapshot)
            complete = True
        finally:
            if not complete:
                destination.unlink()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("backup", "restore"))
    parser.add_argument("snapshot", type=Path)
    args = parser.parse_args()
    if args.action == "backup":
        copy_database(DATABASE, args.snapshot)
    else:
        copy_database(args.snapshot, DATABASE)
