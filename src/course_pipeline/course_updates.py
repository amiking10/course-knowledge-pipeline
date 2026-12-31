"""Upgrade saved courses and optionally maintain one user-selected folder per course."""
from __future__ import annotations

import json
from pathlib import Path
import tempfile

from . import __version__
from .core import hash_file
from .project_updates import INDEX, INSTRUCTIONS, compare, read, regular
from .saved_courses import recent_study, refresh


def _links(data):
    file = data / "linked-folders.json"
    if not file.exists():
        return {}
    links = read(file)
    if not isinstance(links, dict):
        raise ValueError("Check linked-folders.json in the application data folder.")
    return links


def _save(data, links, name="linked-folders.json"):
    data.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=data) as tmp:
        file = Path(tmp) / name
        file.write_text(json.dumps(links, indent=2), encoding="utf-8")
        file.replace(data / file.name)


def linked(data, course):
    return str(course) in _links(data)


def disconnect(data, course):
    links = _links(data)
    links.pop(str(course), None)
    _save(data, links)


def _check_folder(data, course, folder):
    if (not folder.is_absolute() or folder.resolve() != folder or not folder.is_dir()
            or any(folder.is_relative_to(p) or p.is_relative_to(folder) for p in (data.parent, course))):
        raise ValueError("Choose a dedicated folder outside the application and course.")


def connect(data, course, folder):
    """Only called after explicit approval to maintain a new empty folder."""
    _check_folder(data, course, folder)
    links = _links(data)
    if str(course) in links or any(Path(row["path"]) == folder for row in links.values()):
        raise ValueError("Already linked. Disconnect the old folder first.")
    if any(folder.iterdir()):
        raise ValueError("Choose an empty folder. Use a separate folder for each course.")
    plan = compare(course)
    links[str(course)] = dict(path=str(folder), files={})
    _save(data, links)
    return publish_link(data, plan)


def publish_link(data, plan):
    """Keep cloud clients out of INTERNAL. Stop on edits, retirements or unrelated files."""
    links = _links(data)
    link = links.get(str(plan.course))
    if not link:
        return 0
    folder = Path(link["path"])
    _check_folder(data, plan.course, folder)
    target = {k: v for k, v in plan.files.items() if k != INSTRUCTIONS}
    previous = link["files"]
    found = {p.name for p in folder.iterdir()}
    if previous.keys() - target.keys() or found - target.keys() or previous.keys() - found:
        raise ValueError("Linked folder contents changed. Review removals and reconnect an empty folder.")
    changed = []
    for name, sha in target.items():
        before = hash_file(regular(folder / name)) if name in found else None
        if before != sha:
            if before != previous.get(name):
                raise ValueError(f"External edit in {name}. No files replaced. Review and reconnect.")
            changed.append((name, before))
    # Publish navigation last. A retry accepts already-copied target files after interruption.
    for name, before in sorted(changed, key=lambda item: item[0] == INDEX):
        dest = folder / name
        with tempfile.TemporaryDirectory(dir=folder) as tmp:
            staged = Path(tmp) / name
            with plan.path(name).open("rb") as src, staged.open("xb") as out:
                while chunk := src.read(1024 * 1024):
                    out.write(chunk)
            if hash_file(staged) != target[name]:
                raise ValueError("Source changed while copying. Check the course again.")
            if before is None:
                if dest.exists() or dest.is_symlink():
                    raise ValueError(f"New file in linked folder: {name}. Check before retrying.")
                staged.rename(dest)
            else:
                if hash_file(regular(dest)) != before:
                    raise ValueError(f"External edit in {name}. Check before retrying.")
                staged.replace(dest)
    if previous != target:
        link["files"] = target
        _save(data, links)
    return len(changed)


def upgrade(course):
    """One successful revision per version. An old upload record remains independent."""
    if course.resolve() != course or not course.is_dir():
        raise ValueError("Saved course unavailable or redirected.")
    try:
        revision = recent_study(course)
    except ValueError:
        revision = None
    if revision:
        report = revision / ("verification.json" if revision == course / "INTERNAL" else "refresh.json")
        if report.exists() and read(report).get("universe_version") == __version__:
            return False
    refresh(course)
    return True


def remember(data, paths):
    """Keep the original location of courses imported via Refresh saved courses."""
    file = data / "saved-locations.json"
    saved = set(read(file)) if file.is_file() else set()
    saved.update(str(p) for p in paths if p.parent != data / "courses")
    if saved:
        _save(data, sorted(saved), file.name)


def library(data):
    root = data / "courses"
    if data.resolve() != data or root.resolve() != root:
        raise ValueError("Use a local application data folder without links.")
    saved = {p for p in root.iterdir() if (p / "UPLOAD_TO_CHATGPT").is_dir()
             or (p / "INTERNAL/course.sqlite3").is_file()} if root.is_dir() else set()
    locations = data / "saved-locations.json"
    if locations.is_file():
        saved.update(map(Path, read(locations)))
    saved.update(map(Path, _links(data)))
    return sorted(saved)


def maintain(data, notify=lambda msg: None):
    saved, links = library(data), _links(data)
    updated, copied, review, errors = 0, 0, [], {}
    for course in saved:
        try:
            notify(f"Checking {course.name}")
            updated += int(upgrade(course))
            if str(course) in links or (course / "UPLOAD_TO_CHATGPT").is_dir():
                plan = compare(course)
                if str(course) in links:
                    copied += publish_link(data, plan)
                    if INSTRUCTIONS in plan.changes:
                        review.append(course.name + " (settings)")
                elif plan.changes:
                    review.append(course.name)
        except Exception as exc:
            errors[course] = str(exc) or type(exc).__name__
    return updated, copied, review, errors
