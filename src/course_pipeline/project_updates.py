"""Local, manual Project handoff. Never read ChatGPT or the original documents."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import json
from pathlib import Path
import re
import shutil
import tempfile

from .core import hash_file

INDEX = "COURSE_INDEX.md"
INSTRUCTIONS = "PROJECT_INSTRUCTIONS.md"
RECEIPT = "last-confirmed-upload.json"
PUBLIC = {INDEX, "INDEX.md", "manifest.json", "COURSE_KNOWLEDGE.md",
          "course_original_visuals.pdf", "course_original_visuals.manifest.json", "AI_RECOVERY.md"}


def public(name):
    return name in PUBLIC or bool(re.fullmatch(r"course_sources_[0-9]{3,}\.md", name))


def regular(path):
    if path.is_symlink() or path.resolve() != path.absolute() or not path.is_file():
        raise ValueError(f"Missing or redirected file: {path.name}. Refresh saved courses.")
    return path


def read(path):
    return json.loads(regular(path).read_text(encoding="utf-8"))


def capture(upload, revision):
    """Bind the exact public payload to a completed build or saved-text revision."""
    if not upload.is_dir():
        return None
    files = {p.name: hash_file(regular(p)) for p in upload.iterdir() if public(p.name)}
    if "manifest.json" not in files or not any(k.startswith("course_sources_") for k in files):
        raise ValueError("A complete local upload package is required.")
    original_index = files.get(INDEX)
    files[INDEX] = hash_file(regular(revision / INDEX))
    files[INSTRUCTIONS] = hash_file(regular(revision / INSTRUCTIONS))
    return dict(files=files, original_index=original_index)


def _receipt(course):
    path = course / "INTERNAL" / RECEIPT
    if not path.exists() and not path.is_symlink():
        return None
    data = read(path)
    if (not isinstance(data, dict) or data.get("course") != course.name
            or not isinstance(data.get("files"), dict) or INSTRUCTIONS not in data["files"]
            or any((not public(k) and k != INSTRUCTIONS)
                   or not isinstance(v, str) or not re.fullmatch("[0-9a-f]{64}", v)
                   for k, v in data["files"].items())):
        raise ValueError("Invalid upload record. Check the saved course folder.")
    return data["files"]


def _record(course, revision):
    normal = revision == course / "INTERNAL"
    path = revision / ("verification.json" if normal else "refresh.json")
    if not path.is_file():
        return None
    report = read(path)
    if not isinstance(report, dict) or (normal and not report.get("passed")):
        return None
    return report.get("project_package")


def _changes(previous, target):
    if previous is None:
        return {name: "Check" for name in sorted(target)}
    changes = {}
    for name in sorted(previous.keys() | target.keys()):
        if name not in target:
            changes[name] = "Review removal"
        elif name not in previous:
            changes[name] = "Add"
        elif target[name] != previous[name]:
            changes[name] = "Replace"
    return changes


def overview(course):
    """Read only small reports for the list. Recheck file bytes on demand."""
    from .saved_courses import recent_study, _validate_manifest
    rows = read(course / "UPLOAD_TO_CHATGPT/manifest.json")
    _validate_manifest(rows)
    try:
        revision = recent_study(course)
    except ValueError:
        revision = None
    record = _record(course, revision) if revision else None
    if not record:
        status = "Refresh saved text"
    else:
        previous = _receipt(course)
        count = len(_changes(previous, record["files"]))
        status = ("No upload record" if previous is None else
                  f"{count} to review" if count else "Matches record")
    return len(rows), sum(row["pages"] for row in rows), status


@dataclass(frozen=True)
class Plan:
    course: Path
    revision: Path
    files: dict
    previous: dict | None
    changes: dict
    original: bool

    @property
    def upload(self):
        return [k for k, action in self.changes.items()
                if public(k) and action in ("Add", "Replace", "Check")]

    def path(self, name):
        if name not in self.files or not (public(name) or name == INSTRUCTIONS):
            raise ValueError("Unknown Project file.")
        folder = self.revision if name in (INDEX, INSTRUCTIONS) else self.course / "UPLOAD_TO_CHATGPT"
        return regular(folder / name)


def compare(course, *, original=False):
    from .saved_courses import recent_study
    revision = recent_study(course)
    recorded = _record(course, revision)
    if not recorded:
        raise ValueError("Refresh saved text first. This does not parse documents.")
    package = capture(course / "UPLOAD_TO_CHATGPT", revision)
    if recorded != package:
        raise ValueError("Package changed since verification. Refresh saved text and check again.")
    target = package["files"]
    previous = _receipt(course)
    if original:
        if previous is not None or revision == course / "INTERNAL" or not package["original_index"]:
            raise ValueError("Use the original folder only for the first saved-text refresh.")
        previous = {**target, INDEX: package["original_index"]}
        # Instructions are separate Project settings. Never infer that they match.
        previous.pop(INSTRUCTIONS)
    return Plan(course, revision, target, previous, _changes(previous, target), original)


def _recheck(plan):
    if compare(plan.course, original=plan.original) != plan:
        raise ValueError("The local course or upload record changed. Check again.")


def stage_files(plan):
    """Copy just the requested public files. Never move or delete a course file."""
    if not plan.upload:
        raise ValueError("No source files to prepare.")
    _recheck(plan)
    private = plan.course / "INTERNAL"
    with tempfile.TemporaryDirectory(dir=private, prefix="staging-") as tmp:
        stage = Path(tmp) / "files"
        stage.mkdir()
        for name in plan.upload:
            copy = stage / name
            shutil.copyfile(plan.path(name), copy)
            if hash_file(copy) != plan.files[name]:
                raise ValueError("A file changed during copying. Check the course again.")
        output = private / ("project-update-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
        stage.rename(output)
        return output


def confirm_uploaded(plan):
    """Call only after the user confirms both Project sources and settings."""
    _recheck(plan)
    private = plan.course / "INTERNAL"
    data = dict(course=plan.course.name, confirmed=datetime.now().isoformat(), files=plan.files)
    with tempfile.TemporaryDirectory(dir=private, prefix="confirming-") as tmp:
        new = Path(tmp) / RECEIPT
        new.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        new.replace(private / RECEIPT)
