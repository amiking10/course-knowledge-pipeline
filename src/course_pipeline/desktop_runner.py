"""Student workflow. Use the existing parser and export gate, staging results locally."""
from __future__ import annotations

import argparse
import json
import shutil
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path

from .cli import main as cli
from .core import Store
from .saved_courses import snapshot
from .exporter import export_project
from .knowledge import build_knowledge
from .pdf_bundle import export_pdf_bundle
from .project_instructions import write_project_instructions
from .quality_report import write_report
from .release_validation import verify_export
from .review_sample import create_review_set
from .topic_index import make_index
from .visual_queue import build_queue


def progress(percent, message):
    print(f"@stage {percent} {message}", flush=True)


def publish(stage, course):
    """Move previous outputs into private storage and roll back failed moves."""
    internal = course / "INTERNAL"
    targets = [(p, internal / p.name) for p in (stage / "INTERNAL").iterdir()]
    targets.append((stage / "UPLOAD_TO_CHATGPT", course / "UPLOAD_TO_CHATGPT"))
    previous = Path(tempfile.mkdtemp(dir=internal, prefix="previous-"))
    moved = []
    try:
        for new, target in targets:
            if target.resolve() != target:
                raise ValueError("Choose a course output without linked files.")
            old = previous / target.name
            if target.exists():
                target.rename(old)
            moved.append((new, target, old))
            new.rename(target)
    except Exception:
        for new, target, old in reversed(moved):
            if target.exists():
                target.rename(new)
            if old.exists():
                old.rename(target)
        raise


def prepare(source, course, *, cache_only=False, backend="hybrid"):
    source, course = Path(source).resolve(), Path(course).resolve()
    if not source.is_dir() or source.is_relative_to(course) or course.is_relative_to(source):
        raise ValueError("Choose a separate folder of original course documents.")
    private = course / "INTERNAL"
    db = private / "course.sqlite3"
    if private.resolve() != private or db.resolve() != db:
        raise ValueError("The course database must be stored inside its own course folder.")
    if not db.is_file() and (cache_only or (course / "UPLOAD_TO_CHATGPT").exists()):
        raise ValueError("No saved database here. Select the original course or restore its database.")
    private.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=private, prefix="building-") as tmp:
        stage = Path(tmp)
        upload, work = stage / "UPLOAD_TO_CHATGPT", stage / "INTERNAL"
        work.mkdir()
        progress(3, "Checking saved course files")
        if db.exists():
            with closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)) as original:
                active = original.execute("SELECT DISTINCT last_backend FROM sources "
                                          "WHERE state='active' AND last_backend IS NOT NULL").fetchall()
                if len(active) > 1:
                    raise ValueError("This course uses several parsers. Use the original advanced workflow.")
                if active:
                    backend = active[0][0]
                if cache_only:
                    db = stage / "snapshot.sqlite3"
                    with closing(sqlite3.connect(db)) as copy:
                        original.backup(copy)
        if cache_only:
            with Store(db) as cache:
                scan = cache.scan(source)
                if scan["missing"] or scan["added"] or scan["changed"] or cache.pending(backend):
                    raise ValueError("Files or cache changed. Turn off saved-text mode to update this course.")
                parsed, reused = 0, scan["unchanged"]
        else:
            if db.exists():
                # Retain a recovery point even if the next parse or verification fails.
                recovery = Path(tempfile.mkdtemp(dir=private, prefix="before-update-"))
                snapshot(db, recovery / db.name)
            progress(8, "Reading new or changed documents")
            result = cli(["--db", str(db), "--brief", "--report-file", str(work / "parse.json"),
                          "parse", str(source), "--backend", backend, "--progress"])
            parsed, reused = result["parsed"], result["reused"]
        if not parsed + reused:
            raise ValueError("No supported files found. Select a folder with PDF, PPTX or DOCX files.")
        with Store(db) as store:
            progress(70, "Preparing searchable source files")
            export_project(store, upload)
            pdf = any(s["state"] == "active" and s["ext"] == ".pdf" for s in store.sources())
            if pdf:
                progress(76, "Preserving original PDF pages")
                export_pdf_bundle(store, source, upload / "course_original_visuals.pdf")
            progress(82, "Building the course index")
            build_knowledge(store, work)
            make_index(store, work)
            shutil.copyfile(work / "COURSE_INDEX.md", upload / "COURSE_INDEX.md")
            write_project_instructions(source.name, work / "PROJECT_INSTRUCTIONS.md")
            progress(90, "Checking text and preparing the quality report")
            report = write_report(store, work)
            build_queue(store, work / "review", source)
            if pdf:
                create_review_set(store, source, work / "content_audit")
            progress(96, "Verifying pages, sources and index")
            gate = verify_export(store, upload, source_dir=source, require_visuals=pdf,
                                 quality_report_path=work / "QUALITY_REPORT.json",
                                 strict_indexes=True, compact_upload=True)
            if not gate["passed"]:
                raise ValueError("Verification failed. " + " ".join(gate["errors"][:2]))
        (work / "verification.json").write_text(json.dumps(gate, indent=2), encoding="utf-8")
        publish(stage, course)
        summary = (f"{report['total_pages']} pages   /   {parsed} parsed   /   {reused} reused"
                   f"   /   {report['summary']['action_required_pages']} need review")
        progress(100, summary)
        return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("course", type=Path)
    parser.add_argument("--cache-only", action="store_true")
    args = parser.parse_args()
    try:
        prepare(args.source, args.course, cache_only=args.cache_only)
    except (ValueError, OSError, sqlite3.Error) as exc:
        print(f"@error {exc}", flush=True)
        raise SystemExit(1)
