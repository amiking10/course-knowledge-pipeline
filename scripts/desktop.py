"""Windows desktop entry point. Only standard-library imports before setup."""
from __future__ import annotations

import os
from pathlib import Path
from queue import Empty, Queue
import re
import sqlite3
import subprocess
import sys
import threading
import traceback
from contextlib import closing

ROOT = Path(__file__).resolve().parents[1]
HOME = ROOT.parent.parent if ROOT.parent.name == ".releases" else ROOT
DATA = HOME / "data"
ENGINE = ROOT / ".venv" / "Scripts" / "python.exe"
LOG = DATA / "desktop.log"
PAPER, INK, MUTED, TEAL = "#f5f7f9", "#132d3f", "#476174", "#006e60"


def destination(source, root=HOME):
    source, root = Path(source).resolve(), Path(root).resolve()
    if not source.is_dir() or source.is_relative_to(root) or root.is_relative_to(source):
        raise ValueError("Choose a folder outside UNI-VERSE. Keep your original course files separate.")
    name = re.sub(r"[^\w-]", "_", source.name).strip("_")
    if not name or len(source.name) > 100 or not any(c.isalnum() for c in name):
        raise ValueError("Choose a course folder with a short, recognizable name.")
    target = root / "data" / "courses" / name
    if target.resolve() != target:
        raise ValueError("Course output must not be a link. Choose another folder.")
    db = target / "INTERNAL" / "course.sqlite3"
    if db.exists():
        with closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)) as conn:
            if conn.execute("SELECT 1 FROM sqlite_master WHERE name='course_metadata'").fetchone():
                bound = conn.execute("SELECT value FROM course_metadata WHERE key='source_root'").fetchone()
                if bound and Path(bound[0]) != source:
                    raise ValueError("Another course already uses this name. Select its original folder or rename the new one.")
    return target


def start_worker(source, cache_only, repair, queue):
    """Keep installation and conversion off the UI thread. Stream safe stage updates."""
    def send(pct, msg):
        queue.put(("progress", pct, msg))

    def run(args, hint, *, probe=False):
        # Isolated Python ignores PYTHONUTF8. Request UTF-8 explicitly for Windows pipes.
        command = [str(args[0]), "-X", "utf8", *map(str, args[1:])]
        proc = subprocess.Popen(command, cwd=ROOT, stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                encoding="utf-8", errors="replace", shell=False,
                                env={**os.environ, "PYTHONUTF8": "1", "PYTHONUNBUFFERED": "1"},
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        error = hint
        with proc, proc.stdout:
            for line in proc.stdout:
                log.write(line)
                log.flush()
                if line.startswith("@stage "):
                    _, pct, msg = line.rstrip().split(" ", 2)
                    send(int(pct), msg)
                elif line.startswith("@error "):
                    error = line[7:].strip()
                elif line.startswith("  FAILED:"):
                    error = "Could not read " + line[9:].strip()
                elif m := re.match(r"\[PARSE\s+(\d+)%\] (.*)", line):
                    send(8 + int(m[1]) * 60 // 100, m[2])
                elif line.startswith("[PARSE] "):
                    send(None, line[8:].strip())
        if proc.returncode and not probe:
            raise RuntimeError(error)
        return proc.returncode == 0

    try:
        DATA.mkdir(exist_ok=True)
        course = destination(source) if source else None
        with LOG.open("w", encoding="utf-8") as log:
            send(0, "Checking your installation")
            imports = "import pymupdf, course_pipeline.desktop_runner"
            if not cache_only:
                imports += ", docling.document_converter"
            imports += ("; from pathlib import Path; "
                        "assert Path(course_pipeline.desktop_runner.__file__).resolve().is_relative_to(Path.cwd() / 'src')")
            check = [ENGINE, "-I", "-c", imports]
            marker = ROOT / ".venv" / "uni-verse-setup-pending"
            if (repair or not ENGINE.exists() or (marker.exists() and not cache_only)
                    or not run(check, "", probe=True)):
                if not ENGINE.exists():
                    send(0, "Creating the local workspace")
                    python = Path(sys.executable).with_name("python.exe")
                    run([python, "-I", "-m", "venv", ROOT / ".venv"],
                        "Could not set up Python. Extract the ZIP into a writable folder.")
                send(0, "Installing course tools. The first download can take several minutes.")
                if not cache_only:
                    marker.touch()
                extras = "inspect" if cache_only else "parse,inspect,retrieval,dev"
                run([ENGINE, "-I", "-m", "pip", "install", "-e", f".[{extras}]"],
                    "Installation failed. Check your connection and available disk space, then retry.")
                run(check, "Python could not load a required library. Open the log for details.")
                if not cache_only:
                    send(0, "Testing the installed parser on a small sample PDF")
                    run([ENGINE, "-I", "-m", "pip", "check"], "Some Python packages conflict. See the log.")
                    run([ENGINE, "-I", "-m", "pytest", "-q", "tests/test_docling_smoke.py"],
                        "Parser setup failed. Check your internet connection and try installation again.")
                    marker.unlink(missing_ok=True)
            warning = ""
            if not cache_only:
                try:
                    from course_pipeline.local_ocr import models
                    send(6, "Checking English and Hebrew OCR models")
                    models(ROOT / "data/ocr-models", download=True)
                except Exception as exc:
                    log.write(f"Optional OCR unavailable: {exc}\n")
                    warning = "OCR models unavailable. Retry with Study → OCR → Set up OCR."
            if course:
                args = [ENGINE, "-I", "-u", "-m", "course_pipeline.desktop_runner", source, course]
                if cache_only:
                    args.append("--cache-only")
                run(args, "Course preparation stopped. Review the log before retrying.")
                try:
                    from course_pipeline.course_updates import linked, publish_link
                    from course_pipeline.project_updates import compare
                    if linked(DATA, course):
                        publish_link(DATA, compare(course))
                except Exception as exc:
                    warning += f" Linked folder needs attention: {exc}"
            queue.put(("done", course, warning))
    except Exception as exc:
        try:
            with LOG.open("a", encoding="utf-8") as log:
                traceback.print_exc(file=log)
        except OSError:
            pass
        queue.put(("error", 0, str(exc)))


class Window:
    def __init__(self, root):
        import tkinter as tk
        from tkinter import filedialog, messagebox, ttk
        self.root, self.dialog, self.alert = root, filedialog, messagebox
        self.data = DATA
        self.queue = Queue()
        self.busy = False
        self.result = self.source = None
        self.refreshed = None
        root.title("UNI-VERSE  |  Course builder")
        root.configure(bg=PAPER)
        root.resizable(True, False)
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.option_add("*Font", "{Segoe UI} 10")
        box = tk.Frame(root, bg=PAPER, padx=28, pady=22)
        box.pack(fill="both", expand=True)
        box.columnconfigure(0, weight=1)

        def label(row, value, size=10, ink=INK, bold=False, gap=5):
            widget = tk.Label(box, text=value, bg=PAPER, fg=ink, anchor="w", justify="left",
                              font=("Segoe UI", size, "bold" if bold else "normal"), wraplength=610)
            widget.grid(row=row, column=0, sticky="ew", pady=(gap, 0))
            return widget

        def button(parent, title, action, primary=False):
            return tk.Button(parent, text=title, command=action, bg=TEAL if primary else "white",
                             fg="white" if primary else INK, relief="flat", cursor="hand2",
                             activebackground="#cfece8", activeforeground=INK, padx=13, pady=8)

        label(0, "UNI-VERSE     /     COURSE BUILDER", 10, TEAL, True, 0)
        self.manager = button(box, "My courses", self.open_manager)
        self.manager.grid(row=0, column=0, sticky="e")
        label(1, "Prepare a course for ChatGPT", 20, INK, True)
        label(2, "Choose your original PDF, PPTX or DOCX folder. Reuse it to update the course.", 10, MUTED)
        picker = tk.Frame(box, bg=PAPER)
        picker.grid(row=3, column=0, sticky="ew", pady=(17, 7))
        self.choose = button(picker, "Choose folder…", self.pick)
        self.choose.pack(side="right", padx=(10, 0))
        self.path = tk.Label(picker, text="No course selected", anchor="w", bg="white",
                             fg=MUTED, width=45, padx=12)
        self.path.pack(fill="both", expand=True)
        self.saved = tk.BooleanVar()
        self.cache = tk.Checkbutton(box, text="Use saved text only — never parse documents",
                                    bg=PAPER, fg=INK, activebackground=PAPER, variable=self.saved)
        self.cache.grid(row=4, column=0, sticky="w")
        self.go = button(box, "Prepare or update course", lambda: self.begin(False), True)
        self.go.grid(row=5, column=0, sticky="ew", pady=(13, 8))
        self.bar = ttk.Progressbar(box, maximum=100)
        self.bar.grid(row=6, column=0, sticky="ew", pady=6)
        self.status = label(7, "First use may download course tools and models. Your files stay local.", 10, MUTED)
        self.caption = label(8, "After verification", 12, INK, True, 17)
        strip = tk.Frame(box, bg=PAPER)
        strip.grid(row=9, column=0, sticky="ew", pady=7)
        self.outputs = []
        for title, key in [("Project setup", "setup"), ("Quality report", "report"), ("Open upload folder", "folder"),
                           ("Copy instructions", "copy")]:
            b = button(strip, title, lambda k=key: self.open_result(k))
            b.pack(side="left", padx=(0, 8))
            self.outputs.append(b)
        label(10, "Review flagged pages. Upload the folder contents to Project Sources and paste the copied text in Project Instructions.", 10, MUTED)
        bottom = tk.Frame(box, bg=PAPER)
        bottom.grid(row=11, column=0, sticky="ew", pady=(17, 0))
        self.repair = button(bottom, "Install / repair", lambda: self.begin(True))
        self.repair.pack(side="left")
        self.log = button(bottom, "Open log", lambda: self.open_result("log"))
        self.log.pack(side="right")
        self.study = button(bottom, "Study", self.open_study)
        self.study.pack(side="left", padx=(8, 0))
        self.refresh = button(bottom, "Refresh saved courses", self.refresh_saved)
        self.refresh.pack(side="left", padx=(8, 0))
        self.update_button = button(box, "Updates", self.updates)
        self.update_button.grid(row=12, column=0, sticky="e", pady=(6, 0))
        self.version_label = label(12, "Checking for updates…", 9, MUTED)
        self.version_label.grid_configure(sticky="w")
        self.version_label.configure(wraplength=460)
        self.update_detail = "Checking saved courses…"
        self.checking = False
        self.controls()

    def startup(self):
        self.check_version()
        if DATA.is_dir():
            self.maintain()
        else:
            self.update_detail = "No saved courses yet. Prepare a course, then choose Project setup."

    def check_version(self):
        if self.checking:
            return
        from course_pipeline import __version__, app_updates
        self.checking = True
        output = Queue()

        def worker():
            try:
                output.put(app_updates.check(HOME))
            except Exception as exc:
                output.put(f"Could not update. {str(exc)[:100]}")

        def poll():
            try:
                msg = output.get_nowait()
            except Empty:
                self.root.after(150, poll)
                return
            self.checking = False
            self.version_label.config(text=f"UNI-VERSE {__version__}   /   {msg}")
        threading.Thread(target=worker, daemon=True).start()
        poll()

    def maintain(self):
        from course_pipeline.course_updates import maintain
        self.busy = True
        self.controls()
        def worker():
            try:
                result = maintain(DATA, lambda msg: self.queue.put(("progress", None, msg)))
                self.queue.put(("maintained", result, ""))
            except Exception as exc:
                self.queue.put(("error", 0, str(exc)))
        threading.Thread(target=worker, daemon=True).start()
        self.root.after(120, self.poll)

    def updates(self):
        import tkinter as tk
        w = tk.Toplevel(self.root)
        w.title("UNI-VERSE  |  Updates")
        w.transient(self.root)
        w.grab_set()
        tk.Label(w, text=self.version_label["text"] + "\n\n" + self.update_detail,
                 wraplength=510, justify="left", padx=18, pady=12).pack(anchor="w")
        tk.Label(w, wraplength=510, justify="left", padx=18, text=(
            "Portable editions download stable GitHub releases on launch. Restart to apply. "
            "Saved courses refresh locally. Use My courses to link a dedicated Drive folder "
            "or to review Project settings. Folder copies do not confirm a ChatGPT upload.")).pack()
        def retry():
            w.destroy()
            self.check_version()
            self.maintain()
        tk.Button(w, text="Check app and all courses", command=retry).pack(pady=12)
        flag = HOME / ".releases/paused"
        def toggle():
            try:
                if flag.parent.resolve() != flag.parent:
                    raise ValueError("Use an unlinked application folder.")
                if flag.exists():
                    flag.unlink()
                else:
                    flag.parent.mkdir(exist_ok=True)
                    flag.touch()
                w.destroy()
                self.check_version()
            except (OSError, ValueError) as exc:
                self.alert.showerror("Update settings", str(exc), parent=w)
        tk.Button(w, text="Resume updates on restart" if flag.exists() else
                  "Pause and use original version on restart", command=toggle).pack(pady=(0, 14))

    def refresh_saved(self):
        value = self.dialog.askdirectory(title="Choose saved courses to refresh now and on future upgrades", mustexist=True)
        if not value:
            return
        # Results and upload actions from a different course must not stay active.
        self.result = self.source = self.refreshed = None
        self.saved.set(False)
        self.path.config(text="No course selected", fg=MUTED)
        self.caption.config(text="After verification")
        self.busy = True
        self.controls()
        self.bar.config(mode="indeterminate")
        self.bar.start()
        self.status.config(text="Reading saved courses only. No parsing or downloads.", fg=MUTED)
        threading.Thread(target=self.refresh_worker, args=(value,), daemon=True).start()
        self.root.after(120, self.poll)

    def refresh_worker(self, folder):
        try:
            from course_pipeline.saved_courses import refresh_all
            from course_pipeline.course_updates import remember, linked, publish_link
            from course_pipeline.project_updates import compare
            ready, errors = refresh_all(folder, lambda msg: self.queue.put(("progress", None, msg)))
            remember(DATA, ready)
            for course in list(ready):
                try:
                    if linked(DATA, course):
                        publish_link(DATA, compare(course))
                except Exception as exc:
                    errors[course] = str(exc)
                    del ready[course]
            self.queue.put(("refreshed", ready, errors))
        except Exception as exc:
            self.queue.put(("error", 0, str(exc)))

    def open_manager(self):
        from course_pipeline.course_manager import Manager
        from course_pipeline.course_updates import library
        try:
            saved = library(DATA)
        except (OSError, ValueError, TypeError) as exc:
            self.alert.showerror("Could not read saved locations", str(exc))
            saved = []
        return Manager(self, folder=DATA / "courses", batch=(saved, {}) if saved else None)

    def show_saved(self, courses, errors):
        from course_pipeline.course_manager import Manager
        return Manager(self, batch=(courses, errors))

    def desk(self, course, revision):
        from course_pipeline.study_window import Desk
        try:
            Desk(self.root, course, revision)
        except (OSError, ValueError, KeyError, sqlite3.Error) as exc:
            self.alert.showerror("Cannot open study data", str(exc))

    def open_study(self):
        from course_pipeline.saved_courses import recent_study
        if self.refreshed:
            self.show_saved(*self.refreshed)
            return
        if self.result:
            course = self.result
        else:
            value = self.dialog.askdirectory(title="Select one saved course under data/courses", mustexist=True)
            if not value:
                return
            course = Path(value).resolve()
        try:
            self.desk(course, recent_study(course))
        except (OSError, ValueError) as exc:
            self.alert.showinfo("Saved course", str(exc))

    def controls(self):
        for b in [self.choose, self.repair, self.cache, self.study, self.refresh, self.manager, self.update_button]:
            b.configure(state="disabled" if self.busy else "normal")
        self.go.configure(state="normal" if self.source and not self.busy else "disabled")
        for b in self.outputs:
            b.configure(state="normal" if self.result and not self.busy else "disabled")
        self.log.configure(state="normal" if LOG.exists() else "disabled")

    def pick(self):
        value = self.dialog.askdirectory(title="Choose one course folder", mustexist=True)
        if not value:
            return
        try:
            target = destination(value)
        except (OSError, ValueError, sqlite3.Error) as exc:
            self.alert.showerror("Cannot select this course", str(exc))
            return
        self.source, self.result = Path(value), None
        self.refreshed = None
        self.saved.set((target / "INTERNAL/course.sqlite3").is_file())
        self.path.config(text=value if len(value) <= 46 else "…" + value[-45:], fg=INK)
        self.bar["value"] = 0
        self.status.config(text="Existing course. Saved-text mode enabled." if self.saved.get() else
                           "No saved database here. Prepare will process documents. For an older "
                           "installation, use Refresh saved courses first.", fg=MUTED)
        self.caption.config(text="After verification")
        self.controls()

    def begin(self, repair):
        if self.busy or not (self.source or repair):
            return
        saved = self.saved.get() and not repair
        if saved:
            try:
                if not (destination(self.source) / "INTERNAL/course.sqlite3").is_file():
                    raise ValueError("Select a previously processed course or turn off saved-text mode.")
            except (OSError, ValueError, sqlite3.Error) as exc:
                self.alert.showinfo("Cannot use saved text", str(exc))
                return
        self.busy, self.result = True, None
        self.refreshed = None
        self.controls()
        self.caption.config(text="After verification")
        self.bar.config(mode="indeterminate")
        self.bar.start()
        threading.Thread(target=start_worker, args=(None if repair else self.source, saved, repair, self.queue),
                         daemon=True).start()
        self.root.after(120, self.poll)

    def poll(self):
        try:
            while True:
                kind, value, msg = self.queue.get_nowait()
                if kind == "progress":
                    if value:
                        self.bar.stop()
                        self.bar.config(mode="determinate", value=value)
                    self.status.config(text=msg[:200], fg=MUTED)
                    continue
                self.busy = False
                self.bar.stop()
                self.bar.config(mode="determinate", value=0 if kind == "error" else 100)
                if kind == "maintained":
                    updated, copied, review, errors = value
                    summary = (f"{updated} courses upgraded   /   {copied} linked files updated   /   "
                               f"{len(review)} Projects to review   /   {len(errors)} issues")
                    self.update_detail = "\n".join([summary, *review, *(f"{c.name} — {e}" for c,e in errors.items())])
                    self.status.config(text=summary + ". See Updates for details.", fg="#a22b24" if errors else TEAL)
                elif kind == "refreshed":
                    self.refreshed = (value, msg) if value else None
                    self.status.config(text=f"{len(value)} ready   /   {len(msg)} skipped   /   0 parsed",
                                       fg="#a22b24" if msg else TEAL)
                    self.show_saved(value, msg)
                elif kind == "error":
                    self.status.config(text=msg[:280], fg="#a22b24")
                    self.caption.config(text="Check the issue and retry")
                elif value:
                    self.result = value
                    self.saved.set(True)
                    self.caption.config(text="Verified. Choose Project setup or Study.", fg=TEAL)
                else:
                    self.status.config(text="Setup complete. Choose a course to begin.", fg=TEAL)
                if kind == "done" and msg:
                    self.status.config(text=msg[:280], fg="#a22b24")
                self.controls()
                return
        except Empty:
            self.root.after(120, self.poll)

    def open_result(self, key):
        try:
            if key == "setup":
                manager = self.open_manager()
                manager.grid.selection_set(str(manager.paths.index(self.result)))
                manager.check()
            elif key == "copy":
                data = (self.result / "INTERNAL/PROJECT_INSTRUCTIONS.md").read_text(encoding="utf-8")
                self.root.clipboard_clear()
                self.root.clipboard_append(data)
                self.caption.config(text="Copied. Paste into Project Instructions.")
            else:
                path = LOG if key == "log" else self.result / (
                    "UPLOAD_TO_CHATGPT" if key == "folder" else "INTERNAL/QUALITY_REPORT.html")
                os.startfile(path)
        except OSError as exc:
            self.alert.showerror("Could not open the result", str(exc))

    def close(self):
        if self.busy:
            self.alert.showinfo("Still working", "Please wait until this run finishes before closing.")
        else:
            self.root.destroy()


if __name__ == "__main__":
    import tkinter as tk
    import ctypes
    sys.path.insert(0, str(ROOT / "src"))
    if HOME == ROOT and (ROOT / "runtime/pythonw.exe").is_file():
        from course_pipeline.app_updates import selected
        active = selected(HOME)
        if active != HOME:
            try:
                subprocess.Popen([active / "runtime/pythonw.exe", "-I", "-X", "utf8",
                                  active / "scripts/desktop.py"], cwd=active)
            except OSError:
                pass
            else:
                sys.exit(0)
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
    # Two independent windows must not publish to the same course at once.
    mutex = ctypes.windll.kernel32.CreateMutexW(None, False, r"Local\UNI-VERSE-Course-Builder")
    if ctypes.windll.kernel32.GetLastError() == 183:
        ctypes.windll.user32.MessageBoxW(None, "UNI-VERSE is already open.", "UNI-VERSE", 64)
    else:
        window = tk.Tk()
        Window(window).startup()
        window.mainloop()
