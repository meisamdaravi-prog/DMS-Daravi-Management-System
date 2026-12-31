"""Run an isolated SQLite maintenance acceptance exercise."""
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile

PROJECT = Path(__file__).resolve().parents[1]

def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def files(root):
    return {p.relative_to(root).as_posix(): digest(p)
            for p in sorted(root.rglob("*")) if p.is_file()} if root.exists() else {}

def worker(action):
    import django
    django.setup()
    from django.core.management import call_command
    from django.core.files.uploadedfile import SimpleUploadedFile
    from django.db import connection
    from accounting.models import (Account, Attachment, Branch, FiscalPeriod,
                                   FiscalYear, Journal, JournalLine, DocumentEvent)
    from accounting.services import register_journal, transition_journal
    from accounting.attachments import add_attachment
    from accounting.reports import trial
    if action == "seed":
        call_command("migrate", verbosity=0)
        call_command("seed_demo", verbosity=0)
        year = FiscalYear.objects.get()
        j = register_journal(year=year, period=FiscalPeriod.objects.get(),
            branch=Branch.objects.get(), date=year.starts_on, actor="maintenance-drill",
            lines=[dict(account=Account.objects.get(code="102"), debit=100, credit=0),
                   dict(account=Account.objects.get(code="400"), debit=0, credit=100)])
        transition_journal(j.pk, "approved", "maintenance-drill")
        add_attachment(object_type="journal", object_id=j.pk, actor="maintenance-drill",
            upload=SimpleUploadedFile("sample.pdf", b"%PDF-1.4\nmaintenance sample\n"))
        return
    with connection.cursor() as cursor:
        cursor.execute("PRAGMA integrity_check")
        integrity = cursor.fetchall()
        cursor.execute("PRAGMA foreign_key_check")
        foreign_keys = cursor.fetchall()
    if integrity != [("ok",)] or foreign_keys:
        raise RuntimeError("SQLite integrity check failed")
    year = FiscalYear.objects.get()
    balances = trial(year=year)
    debit = sum(r["debit_balance"] for r in balances)
    credit = sum(r["credit_balance"] for r in balances)
    if debit != credit or debit <= 0:
        raise RuntimeError("Trial balance failed")
    from django.core.files.storage import default_storage
    attachments = {}
    for item in Attachment.objects.all():
        with default_storage.open(item.file_reference, "rb") as f:
            attachments[item.file_reference] = hashlib.sha256(f.read()).hexdigest()
    if not attachments:
        raise RuntimeError("No sample attachment")
    print(json.dumps({"journals": Journal.objects.count(),
        "lines": JournalLine.objects.count(), "events": DocumentEvent.objects.count(),
        "attachments": attachments, "debit": str(debit), "credit": str(credit),
        "trial": balances}, default=str, sort_keys=True))

def run_worker(root, action):
    env = os.environ.copy()
    env["DMS_DRILL_ROOT"] = str(root)
    env["DJANGO_SETTINGS_MODULE"] = "dms_preview.drill_settings"
    result = subprocess.run([sys.executable, str(Path(__file__).resolve()), "--worker", action],
                            cwd=PROJECT, env=env, text=True, capture_output=True)
    if result.returncode:
        raise RuntimeError(result.stderr or result.stdout)
    return json.loads(result.stdout) if action == "snapshot" else None

def main():
    with tempfile.TemporaryDirectory(prefix="dms-maintenance-") as tmp:
        base = Path(tmp)
        source, backup, restored = (base / n for n in ("source", "backup", "restored"))
        for path in (source, backup, restored):
            path.mkdir()
        run_worker(source, "seed")
        before = run_worker(source, "snapshot")
        # No writers are running during this exercise.
        with closing(sqlite3.connect(source / "data.sqlite3")) as src:
            with closing(sqlite3.connect(backup / "data.sqlite3")) as dst:
                src.backup(dst)
        shutil.copytree(source / "media", backup / "media")
        manifest = {"database": digest(backup / "data.sqlite3"), "media": files(backup / "media")}
        (backup / "manifest.json").write_text(json.dumps(manifest, sort_keys=True), encoding="utf-8")
        shutil.copy2(backup / "data.sqlite3", restored / "data.sqlite3")
        shutil.copytree(backup / "media", restored / "media")
        if digest(restored / "data.sqlite3") != manifest["database"] or files(restored / "media") != manifest["media"]:
            raise RuntimeError("Backup file comparison failed")
        after = run_worker(restored, "snapshot")
        if before != after:
            raise RuntimeError("Business snapshot comparison failed")
        print(json.dumps({"result": "PASS", "database": "SQLite",
            "checks": ["database integrity", "foreign keys", "backup file hashes",
                       "journal and event counts", "trial balance", "attachment content"],
            "journals": after["journals"], "attachments": len(after["attachments"]),
            "debit": after["debit"], "credit": after["credit"]}, indent=2))

if __name__ == "__main__":
    sys.path.insert(0, str(PROJECT))
    if len(sys.argv) == 3 and sys.argv[1] == "--worker":
        worker(sys.argv[2])
    else:
        main()
