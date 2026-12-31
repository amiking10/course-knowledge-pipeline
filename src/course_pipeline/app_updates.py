"""Portable Windows releases only. Never install from a branch or a course file."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path, PureWindowsPath
import re
import shutil
import stat
import subprocess
import tempfile
from urllib.error import HTTPError
from urllib.request import Request, urlopen
import zipfile

from . import __version__

REPO = "amiking10/course-knowledge-pipeline"
API = f"https://api.github.com/repos/{REPO}/releases/latest"
ASSET = "UNI-VERSE-Windows-x64.zip"
LIMIT = 128 * 1024 * 1024
STABLE = r"(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})"
REQUIRED = ("runtime/python.exe", "runtime/pythonw.exe", "scripts/desktop.py",
            "src/course_pipeline/__init__.py", "src/course_pipeline/app_updates.py",
            "START_UNIVERSE.cmd", "pyproject.toml")


def version(name):
    match = re.fullmatch(STABLE + r"(?:rc([0-9]+))?", name)
    if not match:
        raise ValueError("Invalid UNI-VERSE version.")
    major, minor, patch, rc = match.groups()
    return (int(major), int(minor), int(patch), rc is None, int(rc or 0))


def release(info, current):
    tag = info["tag_name"]
    if info["draft"] or info["prerelease"] or not re.fullmatch("v" + STABLE, tag):
        return None
    if version(tag[1:]) <= version(current):
        return None
    expected = f"https://github.com/{REPO}/releases/download/{tag}/{ASSET}"
    assets = [a for a in info["assets"] if a["name"] == ASSET]
    if len(assets) != 1:
        raise ValueError("Missing Windows package.")
    asset = assets[0]
    if (asset["browser_download_url"] != expected or not 0 < asset["size"] <= LIMIT
            or not re.fullmatch("sha256:[a-f0-9]{64}", asset.get("digest") or "")):
        raise ValueError("Release identity could not be verified.")
    return tag, asset


def unpack(archive, destination, tag):
    seen, total = set(), 0
    with zipfile.ZipFile(archive) as z:
        for item in z.infolist():
            name = item.filename.rstrip("/")
            parts = name.split("/")
            total += item.file_size
            if (item.orig_filename != item.filename or total > 4 * LIMIT or len(seen) >= 15000 or name.casefold() in seen
                    or stat.S_ISLNK(item.external_attr >> 16)
                    or parts[0] not in {"runtime", "src", "scripts", "tests", "docs",
                                       "START_UNIVERSE.cmd", "pyproject.toml", "README.md"}
                    or any(not p or p.endswith((" ", ".")) or re.search(r'[\\:*?"<>|\x00-\x1f]', p)
                           or PureWindowsPath(p).is_reserved() for p in parts)):
                raise ValueError("Unexpected path or size in Windows package.")
            seen.add(name.casefold())
            if not item.is_dir():
                path = destination.joinpath(*parts)
                path.parent.mkdir(parents=True, exist_ok=True)
                with z.open(item) as source, path.open("xb") as output:
                    shutil.copyfileobj(source, output)
    if any(not (destination / path).is_file() for path in REQUIRED):
        raise ValueError("Incomplete Windows release.")
    import tomllib
    with (destination / "pyproject.toml").open("rb") as f:
        if tomllib.load(f)["project"]["version"] != tag[1:]:
            raise ValueError("Release version mismatch.")


def selected(home):
    base = home / ".releases"
    try:
        if base.resolve() != base or (base / "paused").exists():
            return home
        tag = (base / "active").read_text(encoding="ascii").strip()
        if not re.fullmatch("v" + STABLE, tag) or version(tag[1:]) <= version(__version__):
            return home
        folder = base / tag
        if all((folder / p).is_file() and (folder / p).resolve() == folder / p for p in REQUIRED):
            return folder
    except (OSError, ValueError):
        pass
    return home


def stage(home, tag, asset, response):
    base = home / ".releases"
    if base.resolve() != base or not re.fullmatch("v" + STABLE, tag):
        raise ValueError("Invalid update destination.")
    base.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=base) as tmp:
        tmp = Path(tmp)
        archive = tmp / "release.zip"
        digest = hashlib.sha256()
        with archive.open("xb") as out:
            while block := response.read(1024 * 1024):
                if out.tell() + len(block) > asset["size"]:
                    raise ValueError("Excess update data.")
                out.write(block)
                digest.update(block)
        if archive.stat().st_size != asset["size"] or "sha256:" + digest.hexdigest() != asset["digest"]:
            raise ValueError("Incomplete or changed download.")
        folder = tmp / "app"
        unpack(archive, folder, tag)
        probe = ("import sys, tkinter, sqlite3;sys.path.insert(0,'src');"
                 "from course_pipeline import __version__,course_updates,app_updates,study_window;"
                 "assert __version__==sys.argv[1];import runpy;runpy.run_path('scripts/desktop.py')")
        subprocess.run([folder / "runtime/python.exe", "-I", "-B", "-c", probe, tag[1:]],
                       check=True, timeout=45, cwd=folder, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        folder.rename(base / tag)
        pointer = tmp / "active"
        pointer.write_text(tag, encoding="ascii")
        pointer.replace(base / "active")
    return f"{tag} ready. Reopen UNI-VERSE to apply."


def check(home):
    if (home / ".releases/paused").exists():
        return "Automatic updates paused."
    if not (home / "runtime/pythonw.exe").exists():
        return "Source installation. Update via Git."
    if selected(home) != home:
        return "Update ready. Reopen UNI-VERSE."
    try:
        with urlopen(Request(API, headers={"User-Agent": "UNI-VERSE-Desktop"}), timeout=8) as response:
            info = json.loads(response.read(1024 * 1024))
    except HTTPError as exc:
        if exc.code == 404:
            return "No stable release available."
        raise
    candidate = release(info, __version__)
    if not candidate:
        return "No newer stable release."
    tag, asset = candidate
    with urlopen(asset["browser_download_url"], timeout=30) as response:
        return stage(home, tag, asset, response)
