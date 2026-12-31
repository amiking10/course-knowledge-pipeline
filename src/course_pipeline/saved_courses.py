"""Offline upgrades of existing course packages. Never scan or parse originals here."""
from __future__ import annotations

import json
import re
import shutil
import sqlite3
import tempfile
from contextlib import closing
from datetime import datetime
from pathlib import Path, PureWindowsPath

from .core import Store, Page, hash_file
from .exporter import export_project
from .import_export import read_prior_export
from .pdf_bundle import page_offsets
from .project_instructions import write_project_instructions
from .project_updates import capture
from .topic_index import make_index
from . import __version__


def courses(folder):
    """Accept a previous program folder, data/courses, one course or its upload."""
    root = Path(folder).resolve()
    if root.name == "UPLOAD_TO_CHATGPT":
        root = root.parent
    if (root / "data/courses").is_dir():
        root = root / "data/courses"
    elif (root / "courses").is_dir():
        root = root / "courses"

    def saved(p):
        return (p / "UPLOAD_TO_CHATGPT").is_dir() or (p / "INTERNAL/course.sqlite3").is_file()

    found = [root] if saved(root) else sorted(p for p in root.iterdir() if p.is_dir() and saved(p))
    if not found:
        raise ValueError("Choose the previous UNI-VERSE folder or its data/courses folder.")
    return found


def snapshot(db, target):
    """Take a transactionally consistent backup including committed WAL pages."""
    if target.exists() or db.resolve() != db or not db.is_file():
        raise ValueError("Select a saved course with a regular database file.")
    with closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True, timeout=4)) as src:
        with closing(sqlite3.connect(target)) as dest:
            src.backup(dest)
            if dest.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                raise ValueError("The saved database failed its integrity check.")


def _validate_manifest(rows):
    if not isinstance(rows, list) or not rows:
        raise ValueError("Missing saved sources.")
    ids, names = set(), set()
    for row in rows:
        if not isinstance(row, dict) or not all(isinstance(row.get(k), str)
                                               for k in ("source_path", "source_id", "source_sha256")):
            raise ValueError("Invalid saved source metadata. Keep the previous package.")
        name, sid = row["source_path"], row["source_id"]
        if (not name or PureWindowsPath(name).anchor or ".." in PureWindowsPath(name).parts
                or "\n" in name or "\r" in name or name in names or sid in ids
                or not re.fullmatch("[A-Za-z0-9-]+", sid)
                or not re.fullmatch("[0-9a-f]{64}", row["source_sha256"])
                or type(row["pages"]) is not int or row["pages"] < 1):
            raise ValueError("Unsafe or duplicate source metadata. Keep the previous package.")
        names.add(name)
        ids.add(sid)


def archive_identity(upload):
    files = [upload / "manifest.json", *sorted(upload.glob("course_sources_*.md"))]
    if any(f.resolve() != f or f.is_symlink() for f in files):
        raise ValueError("Choose an archive without redirected files.")
    return {f.name: hash_file(f) for f in files}


def import_saved_text(upload, store):
    """Restore page text only into an empty, temporary index for archive-only users."""
    if store.sources():
        raise ValueError("Use an empty temporary store for an export-only refresh.")
    rows = json.loads((upload / "manifest.json").read_text(encoding="utf-8"))
    _validate_manifest(rows)
    index, contents = read_prior_export(upload)
    for name, row in index.items():
        sid, sha = row["source_id"], row["source_sha256"]
        store.conn.execute("INSERT INTO sources(source_id,relative_path,sha256,byte_size,ext,state) "
                           "VALUES(?,?,?,0,?,'active')", (sid, name, sha, Path(name).suffix))
        pages = [Page(i, contents[name, i], [], ["archived_text_unverified"], "archive")
                 for i in range(1, row["pages"] + 1)]
        store.save_pages(sid, pages, "archive", sha)


def validate_snapshot(store, upload, tmp):
    active = [s for s in store.sources() if s["state"] == "active"]
    if not active or any(s["sha256"] != s["last_parsed_hash"] for s in active):
        raise ValueError("Saved database contains unfinished updates. No changes published.")
    for s in active:
        pages = store.pages(s["source_id"])
        if not pages or [p["page_no"] for p in pages] != list(range(1, len(pages) + 1)):
            raise ValueError("Incomplete page sequence in saved database.")
    export_project(store, tmp)
    manifest = json.loads((tmp / "manifest.json").read_text(encoding="utf-8"))
    _validate_manifest(manifest)
    if not upload.exists():
        return
    public = json.loads((upload / "manifest.json").read_text(encoding="utf-8"))
    _validate_manifest(public)
    if sorted(public, key=lambda r: r["source_id"]) != sorted(manifest, key=lambda r: r["source_id"]):
        raise ValueError("Database and upload source lists differ. No changes published.")
    names = {p.name for p in tmp.glob("course_sources_*.md")}
    if names != {p.name for p in upload.glob("course_sources_*.md")} or any(
        (tmp / n).read_text(encoding="utf-8") != (upload / n).read_text(encoding="utf-8")
        for n in names
    ):
        # Older exports may have used another bundle size. Compare every
        # reconstructed page, retaining the same identity and provenance checks.
        if read_prior_export(tmp) != read_prior_export(upload):
            raise ValueError("The saved text differs from the database. Keep both copies and review them.")


def refresh(course):
    """Publish a new, private revision. Existing uploads, original files and DB stay untouched."""
    course = Path(course).absolute()
    private, upload = course / "INTERNAL", course / "UPLOAD_TO_CHATGPT"
    db = private / "course.sqlite3"
    paths = [course, private, upload, db, private / "PROJECT_INSTRUCTIONS.md"]
    if upload.is_dir():
        paths.extend(upload.iterdir())
    if any(p.resolve() != p or p.is_symlink() for p in paths):
        raise ValueError("Choose a course without redirected folders or files.")
    has_db = db.is_file()
    if not has_db and not (upload / "manifest.json").is_file():
        raise ValueError("No database or source package found.")
    private.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=private, prefix="checking-") as temp:
        root = Path(temp)
        stage = root / "ready"
        backup = stage / "backup"
        backup.mkdir(parents=True)
        for f in [private / "PROJECT_INSTRUCTIONS.md", upload / "COURSE_INDEX.md", upload / "manifest.json"]:
            if f.is_file():
                shutil.copyfile(f, backup / f.name)
        if has_db:
            snapshot(db, backup / db.name)
            shutil.copyfile(backup / db.name, root / "temp.db")
        with Store(root / "temp.db") as store:
            if has_db:
                validate_snapshot(store, upload, root / "comparison")
            else:
                identity = archive_identity(upload)
                import_saved_text(upload, store)
            make_index(store, stage)
            # Rebuild for exact reproducibility, with no alterations to source bundles.
            make_index(store, root / "check")
            for name in ["COURSE_INDEX.md", "COURSE_INDEX.json", "STUDY_MAP.json"]:
                if hash_file(stage / name) != hash_file(root / "check" / name):
                    raise ValueError("Index validation failed.")
            study = json.loads((stage / "STUDY_MAP.json").read_text(encoding="utf-8"))
            visual_map = upload / "course_original_visuals.manifest.json"
            if visual_map.is_file():
                page_offsets(json.loads(visual_map.read_text(encoding="utf-8")), study["documents"])
            report = dict(universe_version=__version__, course=course.name, parsed=0, reused=len(study["documents"]),
                          pages=sum(d["pages"] for d in study["documents"]),
                          source="saved database" if has_db else "archived Markdown",
                          original_files_checked=False, index_reproduced=True,
                          previous_upload_unchanged=True, created=datetime.now().isoformat())
            if not has_db:
                if identity != archive_identity(upload):
                    raise ValueError("The saved export changed during refresh. Close other tools and retry.")
                report["archive_sha256"] = identity
        write_project_instructions(course.name, stage / "PROJECT_INSTRUCTIONS.md")
        report["project_package"] = capture(upload, stage)
        (stage / "refresh.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        final = private / ("study-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
        stage.rename(final)
    return final, report


def refresh_all(folder, notify=lambda message: None):
    """Process independent saved courses, including those with only a complete export."""
    ready, errors = {}, {}
    for course in courses(folder):
        notify(f"Checking saved text for {course.name}")
        try:
            ready[course] = refresh(course)
        except (OSError, ValueError, sqlite3.Error, KeyError, TypeError) as exc:
            errors[course] = str(exc)
    return ready, errors


def recent_study(course):
    private = course / "INTERNAL"
    if private.resolve() != private:
        raise ValueError("Unexpected link in course path.")
    options = [private, *private.glob("study-*")]
    valid = [p for p in options if p.resolve() == p and (p / "STUDY_MAP.json").is_file()]
    if not valid:
        raise ValueError("Refresh saved courses first.")
    return max(valid, key=lambda p: (p / "STUDY_MAP.json").stat().st_mtime_ns)
