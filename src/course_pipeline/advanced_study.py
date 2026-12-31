"""Lazily install the optional study engines. Never send pages from a background update."""
from contextlib import closing
import json
import os
from pathlib import Path
from queue import Empty, Queue
import subprocess
import sys
import threading
from tkinter import filedialog, messagebox, simpledialog, ttk
from tkinter.scrolledtext import ScrolledText

from .core import Store
from .ocr_window import ROOT, execute
from .project_updates import read
from .study_search import PageFinder

ACTIONS = {"semantic": "semantic", "recover": "gemini,inspect", "audit": "gemini,inspect"}


def run_tool(course, revision, action, query="", source=None, model="gemini-2.5-flash"):
    from .semantic import semantic_search
    from .ai_recovery import recover_pages
    from .gemini_audit import audit_pages
    if action not in ACTIONS:
        raise ValueError("Unknown study tool.")
    private = course / "INTERNAL"
    output = private / ("tools-" + action)
    if output.resolve() != output or (output / "cache").resolve() != output / "cache":
        raise ValueError("Choose a course without redirected folders.")
    study = read(revision / "STUDY_MAP.json")
    with closing(PageFinder(course, revision, study)) as finder, Store(":memory:") as store:
        with finder.connection() as conn:
            conn.backup(store.conn)
        if action == "semantic":
            result = semantic_search(store, query, output, limit=8)
            return "\n\n".join(f"{h['source']} · page {h['page']}\n{h['excerpt']}"
                               for h in result["hits"]) or "No matching pages."
        if not source or not os.environ.get("GEMINI_API_KEY"):
            raise ValueError("Choose the original folder and provide a Gemini key.")
        tool = recover_pages if action == "recover" else audit_pages
        report = tool(store, Path(source), output, limit=3, live=True, max_requests=3, model=model)
        name = "AI_RECOVERY.md" if action == "recover" else "GEMINI_QA_REPORT.html"
        errors = report.get("errors", report.get("counts", {}).get("error", 0))
        return (f"{report['actual_api_attempts']} API attempts · {errors} errors. "
                f"Verify proposals against original pages.\nPrivate report\n{output / name}")


def launch(course, revision, action, query, source, model, key):
    extra = ACTIONS[action]
    env = ROOT / (".tool-" + extra.split(",")[0])
    python = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if python.resolve() != python.absolute() and os.name == "nt":
        raise ValueError("Use an unlinked installation.")
    if not python.is_file():
        base = Path(sys.executable).with_name("python.exe") if os.name == "nt" else sys.executable
        execute(base, "-m", "venv", env)
    if not (env / "ready").is_file():
        execute(python, "-m", "pip", "install", "-e", f"{ROOT}[{extra}]", timeout=1800)
        (env / "ready").touch()
    # The key travels only over stdin to the requested worker. No CLI arguments or log files.
    script = ("import runpy,sys;sys.path.insert(0,sys.argv.pop(1));"
              "runpy.run_module('course_pipeline.advanced_study',run_name='__main__')")
    result = subprocess.run([python, "-I", "-X", "utf8", "-c", script, ROOT / "src"],
                            input=json.dumps([str(course), str(revision), action, query, source, model, key]),
                            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1800,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if result.returncode:
        raise RuntimeError("Tool failed. Check model availability, selected originals and connectivity."
                           if key else result.stderr[-320:])
    return result.stdout.strip()


class ToolsPanel(ttk.Frame):
    def __init__(self, parent, course, revision):
        super().__init__(parent, padding=12)
        self.course, self.revision = course, revision
        ttk.Label(self, text="Semantic search runs locally. First use downloads a multilingual model "
                  "and its dependencies, which can take several minutes.", wraplength=670).pack(anchor="w")
        self.query = ttk.Entry(self)
        self.query.pack(fill="x", pady=8)
        self.buttons = []
        def button(parent, text, action):
            widget = ttk.Button(parent, text=text, command=lambda: self.start(action))
            widget.pack(side="left", padx=(0, 8))
            self.buttons.append(widget)
        row = ttk.Frame(self)
        row.pack(fill="x")
        button(row, "Search by meaning", "semantic")
        ttk.Label(self, text="Gemini requires original PDFs and a personal API key. Results stay separate "
                  "from verified material. Choose a model available to your account.", wraplength=670).pack(anchor="w", pady=8)
        row = ttk.Frame(self)
        row.pack(fill="x")
        self.model = ttk.Entry(row, width=24)
        self.model.insert(0, "gemini-2.5-flash")
        self.model.pack(side="left", padx=(0, 8))
        button(row, "Recover formulas…", "recover")
        button(row, "Audit PDF pages…", "audit")
        self.result = ScrolledText(self, height=11, width=70, wrap="word")
        self.result.pack(fill="both", expand=True, pady=8)

    def show(self, text):
        self.result.delete("1.0", "end")
        self.result.insert("1.0", text)

    def start(self, action):
        query, model = self.query.get().strip(), self.model.get().strip()
        key = source = None
        if action == "semantic":
            if not query:
                self.show("Enter a question or topic first.")
                return
        else:
            source = filedialog.askdirectory(parent=self, title="Select the original course folder", mustexist=True)
            if not source or not messagebox.askyesno("Send course pages to Google Gemini?",
                    f"Send up to three automatically selected PDF page images and extracted text from "
                    f"{self.course.name} to Gemini ({model}) for this {action} request? "
                    "API charges may apply. Only proceed with permission to share these pages.",
                    parent=self, default="no"):
                return
            key = simpledialog.askstring("Gemini", "API key for this run only", show="*", parent=self)
            if not key:
                return
        messages = Queue()
        def worker():
            try:
                messages.put(launch(self.course, self.revision, action, query, source, model, key))
            except Exception as exc:
                messages.put(str(exc))
        def poll():
            try:
                self.show(messages.get_nowait())
            except Empty:
                self.after(150, poll)
                return
            for b in self.buttons:
                b.state(["!disabled"])
        for b in self.buttons:
            b.state(["disabled"])
        self.show("Preparing tools and running your request…")
        threading.Thread(target=worker, daemon=True).start()
        self.after(150, poll)


if __name__ == "__main__":
    course, revision, action, query, source, model, key = json.load(sys.stdin)
    if key:
        os.environ["GEMINI_API_KEY"] = key
    print(run_tool(Path(course), Path(revision), action, query, source, model))
