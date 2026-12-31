"""Build a relocatable, local-only study app from a clean CPython x64 installation."""
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def build(destination):
    if sys.platform != "win32" or sys.maxsize <= 2**32 or sys.version_info[:2] not in [(3, 11), (3, 12)]:
        raise RuntimeError("Build on Windows with x64 CPython 3.11 or 3.12.")
    base = Path(sys.base_prefix)
    app = destination / "UNI-VERSE"
    runtime = app / "runtime"
    runtime.mkdir(parents=True)
    # CPython's regression suite includes thousands of fixtures and test keys.
    # Keep the runtime, ensurepip and licences while omitting the test suite.
    exclude = shutil.ignore_patterns("site-packages", "__pycache__", "*.pyc", "*.pdb",
                                     "*.exe.config", "test", "_test*.pyd")
    for folder in ("DLLs", "Lib", "tcl"):
        shutil.copytree(base / folder, runtime / folder, ignore=exclude)
    for filename in ("python.exe", "pythonw.exe", "LICENSE.txt"):
        shutil.copyfile(base / filename, runtime / filename)
    for dll in base.glob("*.dll"):
        shutil.copyfile(dll, runtime / dll.name)
    # Only include tracked application files. Never package data or installed libraries.
    tracked = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT).decode().split("\0")
    for name in tracked:
        if (name in {"pyproject.toml", "START_UNIVERSE.cmd", "README.md", "docs/STUDY.md",
                     "docs/RELEASE_NOTES.md", "scripts/desktop.py", "tests/test_docling_smoke.py"}
                or name.startswith("src/course_pipeline/") and name.endswith(".py")):
            (app / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, app / name)
    # The portable build has no development checkout, PowerShell scripts or Git.
    readme = app / "README.md"
    guide = readme.read_text(encoding="utf-8").split("## Advanced installation")[0]
    readme.write_text(guide.rstrip() + "\n", encoding="utf-8")
    notes = app / "docs/RELEASE_NOTES.md"
    current = notes.read_text(encoding="utf-8").split("\n# ", 1)[0]
    notes.write_text(current.rstrip() + "\n", encoding="utf-8")
    if (runtime / "Lib/test").exists() or any(runtime.rglob("*.pem")):
        raise RuntimeError("Unexpected test certificates in the Python runtime.")
    return app


def smoke(app):
    # A different location and a minimal PATH expose reliance on the build installation.
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("PYTHON", "TCL_", "TK_"))}
    env["PATH"] = str(Path(os.environ["SYSTEMROOT"]) / "System32")
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    with tempfile.TemporaryDirectory() as tmp:
        # Windows may supply TEMP through an 8.3 alias. Use a canonical working
        # directory, just as the launcher does, keeping redirection checks active.
        tmp = Path(tmp).resolve()
        moved = tmp / "לימודים (test) & demo"
        shutil.copytree(app, moved)
        python = moved / "runtime/python.exe"
        code = """
import runpy, sys, tkinter as tk
from pathlib import Path
root = Path(sys.executable).resolve().parents[1]
assert Path(sys.prefix).resolve() == root / 'runtime', sys.prefix
sys.path.insert(0, str(root / 'src'))
from course_pipeline import __version__
from course_pipeline.course_manager import Manager
from course_pipeline.core import Store, Page
from course_pipeline.saved_courses import refresh
from course_pipeline.study_window import Desk
with Store(':memory:') as store:
    assert not store.sources()
ui = runpy.run_path(str(root / 'scripts/desktop.py'))
w = tk.Tk()
app = ui['Window'](w)
w.update()
manager = app.open_manager()
w.update()
manager.close()
course = Path.cwd() / 'demo'
source = Path.cwd() / 'synthetic'
source.mkdir()
(source / 'test.pdf').write_bytes(b'placeholder')
with Store(course / 'INTERNAL/course.sqlite3') as store:
    store.scan(source)
    row = store.sources()[0]
    store.save_pages(row['source_id'], [Page(1,'Sampling and bandwidth',[],[],'hybrid')], 'hybrid', row['sha256'])
revision, report = refresh(course)
assert report['parsed'] == 0
desk = Desk(w, course, revision)
w.update()
desk.next()
assert 'Sampling' in w.clipboard_get() or 'sampling' in w.clipboard_get().lower() or 'bandwidth' in w.clipboard_get().lower()
desk.record('Hint')
assert len(desk.events) == 1
w.destroy()
print('Portable desktop started', __version__)
"""
        subprocess.run([python, "-I", "-X", "utf8", "-c", code], env=env, cwd=tmp, check=True)
        subprocess.run([python, "-I", "-m", "venv", moved / ".venv"], env=env, cwd=tmp, check=True)
        subprocess.run([moved / ".venv/Scripts/python.exe", "-I", "-c", "import tkinter,pip,sqlite3"],
                       env=env, cwd=tmp, check=True)


if __name__ == "__main__":
    app = build(ROOT / "dist")
    smoke(app)
    shutil.make_archive(str(app.parent / "UNI-VERSE-Windows-x64"), "zip", app)
