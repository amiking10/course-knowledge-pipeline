"""Desktop startup, publish gate and incremental updates without network access."""
import importlib.util
import os
from pathlib import Path
from queue import Queue
import sys

import pymupdf
import pytest

from course_pipeline import desktop_runner as runner

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("desktop", ROOT / "scripts" / "desktop.py")
desktop = importlib.util.module_from_spec(spec)
spec.loader.exec_module(desktop)


def pdf(path, text="Operating systems and signals"):
    with pymupdf.open() as doc:
        doc.new_page().insert_text((50, 75), text)
        path.write_bytes(doc.tobytes())


@pytest.fixture
def course(tmp_path):
    source = tmp_path / "לימודים" / "OS (Winter) & Lab"
    source.mkdir(parents=True)
    pdf(source / "הרצאה 1.pdf")
    output = desktop.destination(source, tmp_path / "program")
    return source, output


def test_folder_selection_isolated(tmp_path, course):
    root = tmp_path / "program"
    (root / "nested").mkdir(parents=True)
    for bad in [root, tmp_path, root / "nested", tmp_path / "missing"]:
        with pytest.raises(ValueError):
            desktop.destination(bad, root)
    src, out = course
    assert out.name == "OS__Winter____Lab"
    runner.prepare(src, out, backend="pymupdf-diagnostic")
    other = tmp_path / "new" / src.name
    other.mkdir(parents=True)
    with pytest.raises(ValueError, match="Another course"):
        desktop.destination(other, root)


def test_update_cache_only_and_changed_document(course, monkeypatch):
    src, out = course
    private, upload = out / "INTERNAL", out / "UPLOAD_TO_CHATGPT"
    with pytest.raises(ValueError, match="No saved"):
        runner.prepare(src, out, cache_only=True)
    assert "1 parsed" in runner.prepare(src, out, backend="pymupdf-diagnostic")
    assert (private / "QUALITY_REPORT.html").exists()
    assert (private / "PROJECT_INSTRUCTIONS.md").exists()
    assert (upload / "course_original_visuals.pdf").exists()
    assert not (upload / "COURSE_KNOWLEDGE.md").exists()
    assert not list(upload.glob("*.sqlite*"))
    previous = {p.name: p.read_bytes() for p in upload.iterdir()}
    db = private / "course.sqlite3"
    before = db.read_bytes()
    with monkeypatch.context() as m:
        m.setattr(runner, "cli", lambda *a: pytest.fail("must never call parse"))
        assert "0 parsed" in runner.prepare(src, out, cache_only=True)
        pdf(src / "next.pdf", "Scheduling")
        with pytest.raises(ValueError, match="cache changed"):
            runner.prepare(src, out, cache_only=True)
    assert db.read_bytes() == before
    assert (upload / "manifest.json").read_bytes() == previous["manifest.json"]
    assert "1 parsed   /   1 reused" in runner.prepare(src, out)


def test_failed_verification_keeps_old_upload(course, monkeypatch):
    from course_pipeline.saved_courses import refresh
    src, out = course
    runner.prepare(src, out, backend="pymupdf-diagnostic")
    upload = out / "UPLOAD_TO_CHATGPT"
    db = out / "INTERNAL/course.sqlite3"
    original = db.read_bytes()
    snapshot = {f.name: f.read_bytes() for f in upload.iterdir()}
    pdf(src / "next.pdf", "Scheduling")
    with monkeypatch.context() as patch:
        patch.setattr(runner, "verify_export", lambda *a, **kw: {"passed": False, "errors": ["bad index"]})
        with pytest.raises(ValueError, match="bad index"):
            runner.prepare(src, out)
    assert {f.name: f.read_bytes() for f in upload.iterdir()} == snapshot
    assert db.read_bytes() == original
    assert refresh(out)[1]["reused"] == 1
    monkeypatch.setattr("course_pipeline.cli.parse", lambda *a: pytest.fail("unexpected reparse"))
    assert "0 parsed   /   2 reused" in runner.prepare(src, out)
    assert refresh(out)[1]["reused"] == 2
    assert not list(db.parent.glob("retry-*.sqlite3"))


def test_locked_database_rolls_back_both_folders_and_can_retry(course, monkeypatch):
    src, out = course
    runner.prepare(src, out, backend="pymupdf-diagnostic")
    db = out / "INTERNAL/course.sqlite3"
    before = {p: p.read_bytes() for p in out.rglob("*") if p.is_file()}
    pdf(src / "next.pdf", "Scheduling")
    rename = Path.rename

    def locked(self, target):
        if target == db and self.name.startswith("retry-"):
            raise PermissionError("database locked")
        return rename(self, target)

    with monkeypatch.context() as patch:
        patch.setattr(Path, "rename", locked)
        with pytest.raises(PermissionError, match="locked"):
            runner.prepare(src, out)
    assert all(p.read_bytes() == data for p, data in before.items())
    pdf(src / "next.pdf", "New version")
    assert "1 parsed   /   1 reused" in runner.prepare(src, out)


def test_failed_first_build_resumes_successful_pages(course, monkeypatch):
    from course_pipeline import cli
    src, out = course
    pdf(src / "extra.pdf", "New")
    original = cli.parse

    def fail_one(path, backend):
        if path.name == "extra.pdf":
            raise ValueError("Failed test input")
        return original(path, backend)

    with monkeypatch.context() as patch:
        patch.setattr(cli, "parse", fail_one)
        with pytest.raises(SystemExit):
            runner.prepare(src, out, backend="pymupdf-diagnostic")
    assert not (out / "INTERNAL/course.sqlite3").exists()
    assert not (out / "UPLOAD_TO_CHATGPT").exists()
    assert "1 parsed   /   1 reused" in runner.prepare(src, out, backend="pymupdf-diagnostic")


def test_publish_rolls_back_locked_upload(tmp_path, monkeypatch):
    course = tmp_path / "OS"
    (course / "INTERNAL").mkdir(parents=True)
    work = course / "INTERNAL" / "building"
    for base, value in [(course, "old"), (work, "new")]:
        for name in ["INTERNAL", "UPLOAD_TO_CHATGPT"]:
            (base / name).mkdir(parents=True, exist_ok=True)
            (base / name / "note.md").write_text(value)
    rename = Path.rename
    def locked(self, target):
        if self == work / "UPLOAD_TO_CHATGPT":
            raise PermissionError("locked")
        return rename(self, target)
    monkeypatch.setattr(Path, "rename", locked)
    with pytest.raises(PermissionError):
        runner.publish(work, course)
    for name in ["INTERNAL", "UPLOAD_TO_CHATGPT"]:
        assert (course / name / "note.md").read_text() == "old"


def test_worker_propagates_failure_and_streams_progress(tmp_path, monkeypatch):
    log = tmp_path / "desktop.log"
    (tmp_path / ".venv").mkdir()
    monkeypatch.setattr(desktop, "LOG", log)
    monkeypatch.setattr(desktop, "DATA", tmp_path)
    monkeypatch.setattr(desktop, "ENGINE", Path(sys.executable))
    monkeypatch.setattr(desktop, "ROOT", tmp_path)
    def simulated(*args, **kwargs):
        import io
        class Process:
            stdout = io.StringIO("@stage 70 Preparing files\n@error simulated setup problem\n")
            returncode = 1
            def __enter__(self): return self
            def __exit__(self, *args): pass
        assert args[0][1:3] == ["-X", "utf8"]
        assert kwargs["shell"] is False
        return Process()
    monkeypatch.setattr(desktop.subprocess, "Popen", simulated)
    events = Queue()
    desktop.start_worker(None, False, True, events)
    assert ("progress", 70, "Preparing files") in events.queue
    assert events.queue[-1] == ("error", 0, "simulated setup problem")
    assert not any(x[0] == "done" for x in events.queue)


@pytest.mark.skipif(sys.platform != "win32" and not os.getenv("DISPLAY"), reason="Needs a desktop")
def test_real_window_selection_success_failure_and_copy(tk_session, course, monkeypatch):
    import tkinter as tk
    src, out = course
    root = tk.Toplevel(tk_session)
    root.withdraw()
    try:
        ui = desktop.Window(root)
        monkeypatch.setattr(ui.dialog, "askdirectory", lambda **kw: "")
        ui.pick()
        assert ui.source is None
        monkeypatch.setattr(ui.dialog, "askdirectory", lambda **kw: str(src))
        ui.choose.invoke()
        assert ui.source == src and ui.go["state"] == "normal"
        (out / "INTERNAL").mkdir(parents=True)
        (out / "INTERNAL" / "PROJECT_INSTRUCTIONS.md").write_text("Test course")
        ui.queue.put(("progress", 100, "Ready"))
        ui.queue.put(("done", out, ""))
        ui.poll()
        ui.outputs[-1].invoke()
        assert root.clipboard_get() == "Test course"
        # A saved-course refresh must clear another course's active upload controls.
        launched = []
        class DeferredWorker:
            def __init__(self, **kwargs):
                self.args = kwargs["args"]
            def start(self):
                launched.append(self.args)

        monkeypatch.setattr(desktop.threading, "Thread", DeferredWorker)
        monkeypatch.setattr(ui, "show_saved", lambda ready, errors: launched.append((ready, errors)))
        ui.refresh_saved()
        assert ui.source is None and ui.result is None and ui.busy
        assert all(b["state"] == "disabled" for b in ui.outputs)
        ready = {out: ("revision", {})}
        ui.queue.put(("refreshed", ready, {}))
        ui.poll()
        ui.open_study()
        assert launched == [(str(src),), (ready, {}), (ready, {})]
        ui.queue.put(("error", 0, "File locked"))
        ui.poll()
        assert ui.status["text"] == "File locked"
        assert all(b["state"] == "disabled" for b in ui.outputs)
        root.update_idletasks()
    finally:
        root.destroy()


def test_launcher_uses_local_python_or_interactive_setup():
    cmd = (ROOT / "START_UNIVERSE.cmd").read_text(encoding="utf-8")
    assert 'pushd "%~dp0"' in cmd and 'scripts\\desktop.py' in cmd
    assert "3.11 3.12" in cmd and "winget install" in cmd
    assert "ExecutionPolicy" not in cmd


@pytest.mark.skipif(sys.platform != "win32", reason="Windows double-click entry point")
def test_cmd_opens_window_from_unrelated_working_directory(tmp_path):
    import shutil
    import subprocess
    import time

    # Isolate the launcher from the runner's real installation. Do not install packages.
    folder = tmp_path / "UNI-VERSE (Demo) & Test"
    (folder / "scripts").mkdir(parents=True)
    subprocess.run([sys.executable, "-m", "venv", "--without-pip", str(folder / ".venv")], check=True)
    shutil.copyfile(ROOT / "START_UNIVERSE.cmd", folder / "START_UNIVERSE.cmd")
    shutil.copyfile(ROOT / "scripts" / "desktop.py", folder / "scripts" / "ui.py")
    (folder / "scripts" / "desktop.py").write_text(
        "import runpy, tkinter as tk\n"
        "from pathlib import Path\n"
        "ui = runpy.run_path('scripts/ui.py')\n"
        "root = tk.Tk()\n"
        "app = ui['Window'](root)\n"
        "root.update()\n"
        "Path('opened.txt').write_text(root.title())\n"
        "root.destroy()\n", encoding="utf-8")
    subprocess.run(['cmd.exe', '/d', '/c', 'call', str(folder / 'START_UNIVERSE.cmd')],
                   cwd=tmp_path, check=True, timeout=30)
    flag = folder / "opened.txt"
    for _ in range(100):
        if flag.exists() and flag.stat().st_size:
            break
        time.sleep(.1)
    assert "UNI-VERSE" in flag.read_text()
