"""Desktop overview and manual Project handoff. All file work stays local."""
import os
from queue import Queue, Empty
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from .core import hash_file
from .project_updates import INSTRUCTIONS, overview, compare, confirm_uploaded, stage_files
from .saved_courses import courses, recent_study, refresh
from .study_window import tree, bar, button
from .course_updates import connect, disconnect, linked, publish_link


class Manager:
    def __init__(self, app, folder=None, batch=None):
        self.app, self.plan, self.busy = app, None, False
        self.errors = {}
        self.win = w = tk.Toplevel(app.root)
        w.title("UNI-VERSE  |  My courses")
        w.protocol("WM_DELETE_WINDOW", self.close)
        box = ttk.Frame(w, padding=16)
        box.pack(fill="both", expand=True)
        row = bar(box)
        self.browse = button(row, "Choose courses folder…", self.choose)
        self.location = tk.StringVar(master=w)
        ttk.Label(row, textvariable=self.location, width=60).pack(side="left", padx=6)
        self.grid = tree(box, {"Course": 210, "Files": 60, "Pages": 65, "Saved status": 210}, height=5)
        self.grid.bind("<<TreeviewSelect>>", self.select)
        row = bar(box)
        self.study = button(row, "Study selected course", self.open_study)
        self.refresh = button(row, "Refresh saved text", lambda: self.check(True))
        self.check_files = button(row, "Check Project updates", self.check)
        self.link = button(row, "Linked folder…", self.link_folder)
        self.status = tk.StringVar(master=w)
        ttk.Label(box, textvariable=self.status, wraplength=650, foreground="#14536a").pack(fill="x", pady=4)
        self.files = tree(box, {"Action": 150, "Source or setting": 395}, height=6)
        row = bar(box)
        self.stage = button(row, "Prepare update folder", self.prepare)
        self.instructions = button(row, "Copy instructions", self.copy)
        self.confirm = button(row, "Record as uploaded", self.record)
        ttk.Label(box, text="For a private ChatGPT Project, link a dedicated Google Drive folder once "
                  "or upload prepared files manually. Paste instructions into Project settings and keep personal preferences.",
                  wraplength=650).pack(fill="x", pady=5)
        self.paths = []
        if batch is not None:
            ready, errors = batch
            self.errors = dict(errors)
            self.load(sorted([*ready, *errors]), f"{len(ready)} saved  /  {len(errors)} skipped")
        elif folder and folder.is_dir():
            self.open_folder(folder)
        else:
            self.select()
        w.grab_set()

    def close(self):
        if not self.busy:
            self.win.destroy()

    def choose(self):
        path = filedialog.askdirectory(parent=self.win, mustexist=True,
                                       title="Select UNI-VERSE, data/courses or one saved course")
        if path:
            self.open_folder(path)

    def open_folder(self, path):
        try:
            found = courses(path)
        except (OSError, ValueError) as exc:
            self.status.set(str(exc))
            self.controls()
            return
        self.errors = {}
        self.load(found, str(path)[-58:])

    def load(self, paths, label):
        self.location.set(label)
        self.grid.delete(*self.grid.get_children())
        self.paths = paths
        for i, course in enumerate(paths):
            self.grid.insert("", "end", iid=str(i), values=(course.name,))
            self.update_row(course)
        if paths:
            self.grid.selection_set("0")
        self.select()

    def update_row(self, course):
        try:
            info = overview(course)
        except (KeyError, TypeError, OSError, ValueError):
            info = ("—", "—", "Check saved package")
        if course in self.errors:
            info = (*info[:2], "Skipped — see below")
        self.grid.item(str(self.paths.index(course)), values=(course.name, *info))

    def selected(self):
        selected = self.grid.selection()
        return self.paths[int(selected[0])] if selected else None

    def select(self, event=None):
        if self.busy:
            return
        self.plan = None
        self.files.delete(*self.files.get_children())
        course = self.selected()
        self.status.set(self.errors.get(course, "Check Project updates to verify the saved files. "
                        "Refresh saved text for older packages. Neither action runs document parsing."
                        if course else "Choose a saved courses folder to get started."))
        self.controls()

    def controls(self):
        selected = self.selected() is not None
        self.grid.state(["disabled"] if self.busy else ["!disabled"])
        for key, active in [(self.browse, True), (self.refresh, selected),
                            (self.study, selected), (self.check_files, selected),
                            (self.link, selected and hasattr(self.app, "data")),
                            (self.stage, self.plan and self.plan.upload),
                            (self.instructions, self.plan),
                            (self.confirm, self.plan and self.plan.changes)]:
            key.configure(state="normal" if active and not self.busy else "disabled")

    def run(self, message, work, done):
        course = self.selected()
        self.busy = True
        self.controls()
        self.status.set(message)
        result = Queue()

        def worker():
            try:
                result.put((work(), None))
            except Exception as exc:
                result.put((None, str(exc) or type(exc).__name__))

        def poll():
            try:
                value, error = result.get_nowait()
            except Empty:
                self.win.after(90, poll)
                return
            self.busy = False
            self.select()
            if course != self.selected():
                return
            if error:
                self.status.set(error)
            else:
                self.errors.pop(course, None)
                self.update_row(course)
                done(value)
            self.controls()

        threading.Thread(target=worker, daemon=True).start()
        self.win.after(90, poll)

    def open_study(self):
        course = self.selected()
        try:
            revision = recent_study(course)
        except (ValueError, OSError) as exc:
            self.status.set(str(exc))
            return
        self.close()
        self.app.desk(course, revision)

    def link_folder(self):
        data, course = self.app.data, self.selected()
        try:
            if linked(data, course):
                if messagebox.askyesno("Stop linked copies?",
                        f"Disconnect {course.name}? Existing files will stay in the linked folder.",
                        parent=self.win, default="no"):
                    disconnect(data, course)
                    self.status.set("Disconnected. Existing copies remain in the previous folder.")
                return
            selected = filedialog.askdirectory(parent=self.win, mustexist=True,
                title=f"Choose an empty Google Drive folder only for {course.name}")
            if not selected:
                return
            from pathlib import Path
            folder = Path(selected)
            if not messagebox.askyesno("Enable automatic copies?",
                    f"Copy the verified Project sources for {course.name}, including any original PDF archive, "
                    f"into {folder} now and on future updates? Your sync provider may upload them. "
                    "Use a private folder and only share materials you have permission to share. "
                    "Private notes, progress and instructions stay local.",
                    parent=self.win, default="no"):
                return
            def work():
                return connect(data, course, folder), compare(course)
            def complete(result):
                count, plan = result
                self.status.set(f"{count} sources copied. In your private ChatGPT Project, add this "
                    "Google Drive folder under Add sources. Copy instructions to Project settings once.")
                self.plan = plan
            self.run("Copying verified Project sources…", work, complete)
        except (OSError, ValueError) as exc:
            self.status.set(str(exc))

    def check(self, rebuild=False):
        course = self.selected()

        def work():
            if rebuild:
                refresh(course)
            if not (course / "UPLOAD_TO_CHATGPT").is_dir():
                return None
            plan = compare(course)
            if rebuild and hasattr(self.app, "data"):
                publish_link(self.app.data, plan)
            return plan

        def checked(plan):
            if plan is None:
                self.status.set("Database only. Use Study for learning. No local upload package to compare.")
            elif (plan.previous is None and plan.revision != course / "INTERNAL"
                  and (course / "UPLOAD_TO_CHATGPT/COURSE_INDEX.md").is_file()
                  and messagebox.askyesno("First comparison",
                      f"Does the {course.name} Project already contain every file from this course's "
                      "unchanged UPLOAD_TO_CHATGPT folder? Choose No if unsure to review all files.",
                      default="no", parent=self.win)):
                self.run("Checking original package…", lambda: compare(course, original=True), self.display)
            else:
                self.display(plan)

        self.run("Refreshing saved text and checking files…" if rebuild else "Checking local files…", work, checked)

    def display(self, plan):
        self.plan = plan
        self.files.delete(*self.files.get_children())
        for name, action in plan.changes.items():
            if name == INSTRUCTIONS:
                action = "Check settings" if plan.previous is None or plan.original else "Update settings"
            self.files.insert("", "end", values=(action, name))
        if plan.previous is None:
            status = "No confirmed upload. Check every listed item. Only prepare all files for a full upload."
        elif not plan.changes:
            status = "All managed files and instructions match your last local upload record."
        else:
            label = "original folder" if plan.original else "last confirmed upload"
            status = f"Compared with {label}. {len(plan.upload)} source files to prepare. Review settings and removals separately."
        self.status.set(status)
        self.controls()

    def prepare(self):
        plan = self.plan

        def opened(folder):
            self.display(plan)
            self.status.set(f"Upload only the files in {folder}")
            if os.name == "nt":
                try:
                    os.startfile(folder)
                except OSError:
                    self.status.set(f"Open this folder manually: {folder}")

        self.run("Checking and copying public files…", lambda: stage_files(plan), opened)

    def copy(self):
        try:
            path = self.plan.path(INSTRUCTIONS)
            if hash_file(path) != self.plan.files[INSTRUCTIONS]:
                raise ValueError("Instructions changed. Check Project updates again.")
            text = path.read_text(encoding="utf-8")
            self.win.clipboard_clear()
            self.win.clipboard_append(text)
            self.status.set("Copied. Paste into Project Instructions. Keep personal preferences.")
        except (OSError, ValueError) as exc:
            self.status.set(str(exc))

    def record(self):
        plan = self.plan
        if messagebox.askyesno("Record a manual upload",
                f"Have you checked that {plan.course.name} in ChatGPT now matches all managed sources "
                "and instructions, including any removals? This saves a local record only.",
                default="no", parent=self.win):
            def work():
                confirm_uploaded(plan)
                return compare(plan.course)
            self.run("Verifying the local record…", work, self.display)
