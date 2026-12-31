"""On-demand, single-page OCR. Installation is separate from running a review."""
import json
import os
from pathlib import Path
from queue import Empty, Queue
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import messagebox, ttk
from tkinter.scrolledtext import ScrolledText

from .local_ocr import models

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "ocr-models"
ENV = ROOT / ".ocr-env"
PYTHON = ENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def execute(executable, *args, timeout=180):
    result = subprocess.run([str(executable), "-I", "-X", "utf8", *map(str, args)],
                            capture_output=True, text=True, encoding="utf-8", errors="replace",
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), timeout=timeout)
    if result.returncode:
        raise RuntimeError((result.stderr or result.stdout or "OCR failed.").strip()[-350:])
    return result.stdout


def setup():
    if ENV.resolve() != ENV:
        raise ValueError("Use an unlinked app folder.")
    if not PYTHON.is_file():
        python = Path(sys.executable).with_name("python.exe") if os.name == "nt" else sys.executable
        execute(python, "-m", "venv", ENV)
    execute(PYTHON, "-m", "pip", "install", "--only-binary=:all:", "PyMuPDF==1.26.6", timeout=480)
    models(DATA, download=True)
    return "Ready for local OCR. Choose one page and click Review page."


def run_page(course, revision, source, number, manual):
    engine = PYTHON if PYTHON.is_file() else ROOT / ".venv" / PYTHON.relative_to(ENV)
    if not engine.is_file():
        raise ValueError("Select Set up OCR once before reviewing a page.")
    # The worker uses only the local engine and verified models.
    bootstrap = ("import runpy,sys;sys.path.insert(0,sys.argv.pop(1));"
                 "runpy.run_module('course_pipeline.local_ocr',run_name='__main__')")
    args = [ROOT / "src", course, revision, DATA, number]
    if manual:
        args.append("--manual")
    args.extend(["--", source])
    result = json.loads(execute(engine, "-c", bootstrap, *args))
    return (f'{source} • original page {number}\n\nSaved extraction\n{result["previous"]}'
            f'\n\nUnverified OCR proposal\n{result["text"]}\n\nLocal copy\n{result["file"]}')


class PageReview(ttk.Frame):
    def __init__(self, tabs, course, revision, study):
        super().__init__(tabs, padding=10)
        self.course, self.revision = course, revision
        self.docs = {d["path"]: d for d in study["documents"] if d["path"].lower().endswith(".pdf")}
        ttk.Label(self, text="Select one PDF page. Compare the proposal to the original before using it. "
                  "The saved extraction and upload stay unchanged.", wraplength=680).pack(anchor="w")
        row = ttk.Frame(self)
        row.pack(fill="x", pady=6)
        self.source = ttk.Combobox(row, state="readonly", width=40, values=list(self.docs))
        self.source.pack(side="left")
        self.source.bind("<<ComboboxSelected>>", self.choose)
        ttk.Label(row, text="  Page ").pack(side="left")
        self.page = ttk.Combobox(row, width=6)
        self.page.pack(side="left")
        self.run = ttk.Button(row, text="Review page", command=self.review)
        self.run.pack(side="left", padx=5)
        self.install = ttk.Button(row, text="Set up OCR", command=self.install_ocr)
        self.install.pack(side="left")
        self.info = tk.StringVar(master=self)
        ttk.Label(self, textvariable=self.info, wraplength=660).pack(anchor="w")
        self.result = ScrolledText(self, width=76, height=13, wrap="word", font=("Segoe UI", 10))
        self.result.pack(fill="both", expand=True, pady=6)
        self.result.configure(state="disabled")
        if self.docs:
            self.source.set(next((s for s,d in self.docs.items() if d.get("review_pages")), next(iter(self.docs))))
            self.choose()
        else:
            self.run.configure(state="disabled")
            self.info.set("No PDF in this course.")

    def choose(self, event=None):
        doc = self.docs[self.source.get()]
        flagged = doc.get("review_pages", [])
        self.page.configure(values=flagged)
        self.page.set(str(flagged[0]) if flagged else "")
        self.info.set(f'{doc["pages"]} pages • {len(flagged)} flagged. Select a suggestion or enter a page for manual review.')

    def install_ocr(self):
        if messagebox.askyesno("Optional OCR setup", "Download PyMuPDF from PyPI and the Hebrew and English "
                               "Tesseract models from GitHub? Only software and models are downloaded. "
                               "No course files are sent.", parent=self, default="no"):
            self.background(setup)

    def review(self):
        src = self.source.get()
        if not self.page.get().isdecimal() or not 1 <= int(self.page.get()) <= self.docs[src]["pages"]:
            self.info.set("Choose an original page number within this document.")
            return
        number = int(self.page.get())
        manual = number not in self.docs[src].get("review_pages", [])
        if manual and not messagebox.askyesno("Manual review", f"Mark page {number} of {src} for one OCR pass?",
                                               parent=self, default="no"):
            return
        def review_page():
            if not PYTHON.is_file() and not (ROOT / ".venv" / PYTHON.relative_to(ENV)).is_file():
                setup()
            else:
                models(DATA, download=True)
            return run_page(self.course, self.revision, src, number, manual)
        self.background(review_page)

    def background(self, action):
        output = Queue()
        def worker():
            try:
                output.put(action())
            except Exception as exc:
                output.put(f"Could not finish. {exc}")
        def done():
            try:
                text = output.get_nowait()
            except Empty:
                self.after(130, done)
                return
            self.run.configure(state="normal" if self.docs else "disabled")
            self.install.configure(state="normal")
            self.result.configure(state="normal")
            self.result.delete("1.0", "end")
            self.result.insert("1.0", text)
            self.result.configure(state="disabled")
        self.run.configure(state="disabled")
        self.install.configure(state="disabled")
        self.result.configure(state="normal")
        self.result.delete("1.0", "end")
        self.result.insert("1.0", "Checking local tools and downloading any missing OCR models…")
        self.result.configure(state="disabled")
        threading.Thread(target=worker, daemon=True).start()
        self.after(130, done)
