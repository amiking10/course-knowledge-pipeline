"""Local study desk. No external packages, provider keys, or background uploads."""
from datetime import date, timedelta
import json
import os
import sqlite3
import tkinter as tk
from tkinter import ttk, messagebox
from tkinter.scrolledtext import ScrolledText

from .learner import MODES, OUTCOMES, history, progress, priority, plan, prompt, profile, links, prerequisites
from .learner import settings
from .ocr_window import PageReview
from .practice import current_events, next_practice, practice_request, exercise_key, event_key, unresolved
from .study_graph import neighborhood
from .study_search import PageFinder, citation


def tree(parent, columns, height=11):
    box = ttk.Frame(parent)
    box.pack(fill="both", expand=True, pady=8)
    grid = ttk.Treeview(box, columns=list(columns), show="headings", selectmode="browse", height=height)
    for key, width in columns.items():
        grid.heading(key, text=key)
        grid.column(key, width=width, minwidth=55)
    scroll = ttk.Scrollbar(box, command=grid.yview)
    grid.configure(yscrollcommand=scroll.set)
    scroll.pack(side="right", fill="y")
    grid.pack(fill="both", expand=True)
    return grid


def button(parent, title, action):
    b = ttk.Button(parent, text=title, command=action)
    b.pack(side="left", padx=(0, 6), pady=4)
    return b


def bar(parent):
    box = ttk.Frame(parent)
    box.pack(fill="x", pady=2)
    return box


def show_text(widget, text):
    widget.configure(state="normal")
    widget.delete("1.0", "end")
    widget.insert("1.0", text)
    widget.configure(state="disabled")
    widget.yview_moveto(0)


class SearchPanel(ttk.Frame):
    def __init__(self, tabs, finder, copy):
        super().__init__(tabs, padding=10)
        self.finder, self.copy = finder, copy
        self.bind("<Destroy>", lambda event: finder.close() if event.widget is self else None)
        self.hits = []
        row = bar(self)
        self.query = ttk.Entry(row)
        self.query.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.query.bind("<Return>", lambda event: self.search())
        button(row, "Search pages", self.search)
        self.copy_button = button(row, "Copy cited excerpt", self.copy_selection)
        self.copy_button.configure(state="disabled")
        self.results = tree(self, {"Source": 385, "Page": 60, "Review flags": 170}, height=6)
        self.results.bind("<<TreeviewSelect>>", self.preview)
        self.text = ScrolledText(self, width=80, height=9, wrap="word", font=("Segoe UI", 10))
        self.text.pack(fill="both", expand=True)
        show_text(self.text, "Search saved pages with English or Hebrew keywords. "
                  "Select a result to read an excerpt. No model or internet connection is needed.")

    def search(self):
        self.results.delete(*self.results.get_children())
        self.copy_button.configure(state="disabled")
        self.hits = []
        try:
            self.hits = self.finder.search(self.query.get())
        except (OSError, KeyError, TypeError, ValueError, sqlite3.Error) as exc:
            show_text(self.text, f"Could not search the saved course. {exc}")
            return
        for i, hit in enumerate(self.hits):
            self.results.insert("", "end", iid=str(i), values=(
                hit["source"], hit["page"], ", ".join(hit["flags"]) or "—"))
        if self.hits:
            self.results.selection_set("0")
            self.preview()
        else:
            show_text(self.text, "No matching saved text. Try another term or inspect the original pages.")

    def preview(self, event=None):
        selection = self.results.selection()
        self.copy_button.configure(state="normal" if selection else "disabled")
        if selection:
            show_text(self.text, citation(self.hits[int(selection[0])]))

    def copy_selection(self):
        selection = self.results.selection()
        if selection:
            self.copy(citation(self.hits[int(selection[0])]))


class Desk:
    def __init__(self, root, course, revision):
        self.private, self.revision = course / "INTERNAL", revision
        self.data = json.loads((revision / "STUDY_MAP.json").read_text(encoding="utf-8"))
        self.events = history(self.private)
        self.edges = links(self.private, self.data)
        self.win = w = tk.Toplevel(root)
        w.title(f"UNI-VERSE  /  {course.name}")
        w.minsize(750, 545)
        box = ttk.Frame(w, padding=14)
        box.pack(fill="both", expand=True)
        top = bar(box)
        ttk.Label(top, text=course.name[:30], font=("Segoe UI", 15, "bold")).pack(side="left", padx=(0, 20))
        button(top, "Show index", self.open_folder)
        button(top, "Copy instructions", self.copy_instructions)
        button(top, "Copy progress", self.copy_progress)
        self.status = tk.StringVar(value="Local only. Verify all page links. Record your own results after practice.")
        ttk.Label(box, textvariable=self.status, wraplength=740, foreground="#006e60").pack(fill="x")
        self.active_question = None
        self.tabs = tabs = ttk.Notebook(box)
        tabs.pack(fill="both", expand=True, pady=8)
        topics, exams, outline, calendar = [ttk.Frame(tabs, padding=10) for _ in range(4)]
        for panel, title in zip((topics, exams, outline, calendar),
                                ("Study", "Questions", "Outline & links", "Exam plan")):
            tabs.add(panel, text=title)
        self.search_panel = SearchPanel(tabs, PageFinder(course, revision, self.data), self.copy)
        tabs.insert(1, self.search_panel, text="Search pages")
        self.topics_panel = topics
        self.names = sorted(t["name"] for t in self.data["topics"])

        tools = bar(topics)
        self.mode = ttk.Combobox(tools, values=list(MODES), state="readonly", width=12)
        self.mode.set("Practice")
        self.mode.pack(side="left", padx=(0, 8))
        button(tools, "Copy study prompt", self.copy_prompt)
        button(tools, "Next practice", self.next)
        ttk.Label(tools, text="Filter").pack(side="left", padx=(12, 4))
        self.filter = tk.StringVar()
        ttk.Entry(tools, textvariable=self.filter, width=19).pack(side="left")
        self.table = tree(topics, {"Topic": 240, "Exam files": 88, "Solo / total": 90, "Last result": 105, "Due": 100})
        self.table.bind("<<TreeviewSelect>>", self.detail)
        def search_topic(event):
            topic = self.selected()
            if topic:
                tabs.select(self.search_panel)
                self.search_panel.query.delete(0, "end")
                self.search_panel.query.insert(0, topic["name"])
                self.search_panel.search()
        self.table.bind("<Double-1>", search_topic)
        self.table.bind("<Return>", search_topic)
        self.detail_text = tk.StringVar()
        ttk.Label(topics, textvariable=self.detail_text, wraplength=700).pack(fill="x")
        row = bar(topics)
        ttk.Label(row, text="Private note").pack(side="left", padx=(0, 8))
        self.note = ttk.Entry(row)
        self.note.pack(side="left", expand=True, fill="x")
        self.share_notes = tk.BooleanVar(master=w, value=False)
        ttk.Checkbutton(row, text="Include notes in next copy", variable=self.share_notes).pack(side="left", padx=6)
        row = bar(topics)
        ttk.Label(row, text="Record result").pack(side="left", padx=(0, 8))
        for outcome in OUTCOMES:
            button(row, outcome, lambda value=outcome: self.record(value))
        self.filter.trace_add("write", lambda *_: self.draw())
        self.draw()

        row = bar(exams)
        ttk.Label(row, text="Paper, question or topic  ").pack(side="left")
        self.exam_filter = tk.StringVar(master=w)
        ttk.Entry(row, textvariable=self.exam_filter, width=26).pack(side="left")
        self.exam_info = tk.StringVar(master=w)
        ttk.Label(exams, textvariable=self.exam_info, wraplength=690).pack(anchor="w")
        self.questions = [q for q in self.data["questions"] if q["role"] == "question"]
        self.exam_table = tree(exams, {"Source": 235, "Q": 55, "Pages": 70, "Points": 65, "Parts": 80, "Solution": 95}, 8)
        self.exam_table.bind("<<TreeviewSelect>>", self.exam_detail)
        self.exam_filter.trace_add("write", self.show_questions)
        row = bar(exams)
        ttk.Label(row, text="Track this question under  ").pack(side="left")
        self.track = ttk.Combobox(row, state="readonly", width=29)
        self.track.pack(side="left", padx=(0, 6))
        button(row, "Practice & track", self.track_question)
        self.show_questions()
        row = bar(exams)
        button(row, "Copy practice request", self.copy_question)
        button(row, "Show possible solution location", self.reveal)

        ttk.Label(outline, text="Record a prerequisite only after checking both topics on the cited original page.").pack(anchor="w")
        row = bar(outline)
        names = self.names
        self.prior = ttk.Combobox(row, values=names, state="readonly", width=26)
        self.target = ttk.Combobox(row, values=names, state="readonly", width=26)
        self.prior.pack(side="left")
        ttk.Label(row, text="  before  ").pack(side="left")
        self.target.pack(side="left")
        row = bar(outline)
        self.evidence = ttk.Combobox(row, values=[d["path"] for d in self.data["documents"]],
                                     state="readonly", width=37)
        self.evidence.pack(side="left")
        ttk.Label(row, text="  Page ").pack(side="left")
        self.page = ttk.Entry(row, width=5)
        self.page.pack(side="left", padx=(0, 6))
        button(row, "Save checked link", self.add_link)
        view = ScrolledText(outline, width=82, height=12, wrap="word", font=("Segoe UI", 10))
        view.pack(expand=True, fill="both")
        lines = ["Textual links to check in the source"]
        for r in self.data["relations"]:
            lines.append(f'{r["left"]} → {r["relation"]} → {r["right"]}  |  {r["source"]} p.{r["page"]}')
        if not self.data["relations"]:
            lines.append("No explicit links detected. Nearby terms alone do not establish a prerequisite.")
        for d in self.data["documents"]:
            lines.append(f'\n{d["path"]}   /   {d["kind"]}   /   {d["pages"]} pages')
            lines.extend("   " * level + f"p.{n}  {title}" for level, title, n in d["sections"])
        self.outline, self.lines = view, lines
        self.render_links()

        row = bar(calendar)
        ttk.Label(row, text="Exam date").pack(side="left")
        self.exam = ttk.Entry(row, width=13)
        saved = settings(self.private) or ((date.today() + timedelta(days=14)).isoformat(), 40)
        self.exam.insert(0, saved[0])
        self.exam.pack(side="left", padx=8)
        ttk.Label(row, text="Minutes/day").pack(side="left")
        self.minutes = ttk.Entry(row, width=6)
        self.minutes.insert(0, str(saved[1]))
        self.minutes.pack(side="left", padx=8)
        button(row, "Plan reviews", self.schedule)
        button(row, "Save", lambda: self.schedule(save=True))
        button(row, "Copy plan", lambda: self.copy(self.schedule_text.get("1.0", "end").strip()))
        self.schedule_text = ScrolledText(calendar, width=82, height=16, wrap="word", font=("Segoe UI", 10))
        self.schedule_text.pack(fill="both", expand=True)
        self.journal = journal = ttk.Frame(tabs, padding=10)
        tabs.add(journal, text="History")
        row = bar(journal)
        self.errors_only = tk.BooleanVar(master=w)
        ttk.Checkbutton(row, text="Unresolved only", variable=self.errors_only,
                        command=self.show_history).pack(side="left", padx=5)
        button(row, "Practise again", self.retry)
        button(row, "Undo last attempt", self.undo)
        self.past = tree(journal, {"Date": 92, "Topic": 155, "Result": 90, "Exercise": 190, "Private note": 125})
        self.show_history()
        graph = ttk.Frame(tabs, padding=10)
        tabs.add(graph, text="Map")
        row = bar(graph)
        self.center = ttk.Combobox(row, values=names, state="readonly", width=28)
        self.center.pack(side="left", padx=(0, 8))
        self.center.bind("<<ComboboxSelected>>", self.map_topic)
        button(row, "Follow link", self.follow)
        button(row, "Remove checked link", self.remove)
        self.map_text = tk.StringVar(master=w)
        ttk.Label(graph, textvariable=self.map_text, wraplength=670).pack(fill="x")
        self.network = tree(graph, {"Relation": 90, "Topic": 175, "Evidence": 130, "Source": 190, "Page": 55})
        self.network.bind("<Double-1>", lambda e: self.follow())
        ttk.Label(graph, text="Shared pages suggest related topics. Only links checked under Outline affect the plan.").pack(anchor="w")
        if self.rows:
            self.center.set(self.rows[0]["name"])
        self.map_topic()
        self.ocr = PageReview(tabs, course, revision, self.data)
        tabs.add(self.ocr, text="OCR")
        from .advanced_study import ToolsPanel
        tabs.add(ToolsPanel(tabs, course, revision), text="Advanced")
        self.schedule()

    def render_links(self):
        checked = [f"{a} → {b}  |  {s} p.{p}" for a, b, s, p, _ in self.edges]
        show_text(self.outline, "\n".join(["Your checked links", *checked, "", *self.lines]))

    def add_link(self):
        try:
            edge = (self.prior.get(), self.target.get(), self.evidence.get(), int(self.page.get()))
            self.edges = links(self.private, self.data, edge)
            self.render_links()
            self.center.set(edge[1])
            self.map_topic()
            self.schedule()
            self.status.set("Saved a checked prerequisite. See Map to explore.")
        except (ValueError, sqlite3.Error) as exc:
            self.status.set(str(exc))

    def copy(self, text):
        self.win.clipboard_clear()
        self.win.clipboard_append(text)
        self.share_notes.set(False)
        self.status.set("Copied to the clipboard. Review before sharing.")

    def copy_instructions(self):
        self.copy((self.revision / "PROJECT_INSTRUCTIONS.md").read_text(encoding="utf-8"))

    def copy_progress(self):
        self.copy(profile(self.data["topics"], self.current, date.today(), include_notes=self.share_notes.get()))

    def open_folder(self):
        if os.name == "nt":
            import subprocess
            subprocess.Popen(["explorer.exe", "/select,", str(self.revision / "COURSE_INDEX.md")])
        else:
            self.status.set(str(self.revision))

    def draw(self, selected=None):
        self.current = current_events(self.data, self.events)
        self.state = progress(self.current)
        self.table.delete(*self.table.get_children())
        self.detail_text.set("")
        self.rows = []
        query = self.filter.get().casefold()
        for t in sorted(self.data["topics"], key=lambda x: priority(x, self.state, date.today())):
            name = t["name"]
            if query not in " ".join(self.data["glossary"].get(name, [name])).casefold():
                continue
            r = self.state.get(name, {})
            self.table.insert("", "end", iid=str(len(self.rows)), values=(
                name, f'{t["exam_count"]}/{self.data["exam_count"]}' if self.data["exam_count"] else "—",
                f'{r.get("independent", 0)}/{r.get("attempts", 0)}', r.get("outcome", "Untried"), r.get("due", "—")))
            self.rows.append(t)
        if self.rows:
            focus = str(next((i for i, t in enumerate(self.rows) if t["name"] == selected), 0))
            self.table.selection_set(focus)
            self.table.see(focus)
        else:
            self.detail_text.set("No matching terms. Try a shorter search or check the outline.")

    def selected(self):
        choice = self.table.selection()
        return self.rows[int(choice[0])] if choice else None

    def detail(self, _event):
        t = self.selected()
        if t:
            if self.active_question and self.active_question[0] != t["name"]:
                self.active_question = None
            refs = ", ".join(f"{s} p.{p}" for s, p in t["refs"][:3])
            if self.active_question:
                q = self.active_question[1]
                refs = f'Tracking {q["source"]} Q{q["number"]} • {refs}'
            self.detail_text.set((refs + "   " + self.state.get(t["name"], {}).get("note", ""))[:155])

    def copy_prompt(self):
        t = self.selected()
        if t:
            req = prompt(t, self.mode.get(), self.state.get(t["name"]), include_notes=self.share_notes.get())
            path = prerequisites(t["name"], self.edges)
            if path:
                req += "\nCheck my prerequisite notes first: " + ", ".join(path)
                for a, b, s, p, _ in self.edges:
                    if b in path or b == t["name"]:
                        req += f"\n{a} before {b}: {s} p.{p}"
            self.copy(req)

    def record(self, outcome):
        t = self.selected()
        if not t:
            return
        event = (t["name"], outcome, date.today().isoformat(), self.note.get())
        try:
            key = (exercise_key(self.data, self.active_question[1])
                   if self.active_question and self.active_question[0] == t["name"] else None)
            self.events = history(self.private, event, exercise=key)
        except (ValueError, OSError, sqlite3.Error) as exc:
            messagebox.showerror("Could not record result", str(exc), parent=self.win)
            return
        self.note.delete(0, "end")
        self.active_question = None
        self.draw(t["name"])
        self.show_history()
        self.status.set(f'Recorded {outcome} for {t["name"]}. No automatic sharing.')
        self.schedule()

    def question(self):
        choice = self.exam_table.selection()
        return self.questions[int(choice[0])] if choice else None

    def reveal(self):
        q = self.question()
        if q:
            link = q.get("answer_candidate")
            self.status.set(f"Check {link[0]} pp.{link[1]}–{link[2]}" if link else "No unique solution match. Check the original.")

    def copy_question(self):
        q = self.question()
        if q:
            self.copy(f'Practice: check {q["source"]}, question {q["number"]}, original pages '
                      f'{q["start"]}–{q["end"]}. Confirm all data and figures before asking. '
                      'Do not reveal the solution. Wait for my attempt.')

    def schedule(self, save=False):
        try:
            days, missed = plan(self.data["topics"], self.current, date.today(),
                                date.fromisoformat(self.exam.get()), int(self.minutes.get()), edges=self.edges)
            if save:
                settings(self.private, (self.exam.get(), int(self.minutes.get())))
                self.status.set("Saved exam date and daily budget for this course.")
            lines = [f"10-minute blocks • {len(missed)} topics outside available capacity"]
            if missed:
                lines.append("No slot: " + ", ".join(missed))
            for day, names in days.items():
                lines.append(f"{day}   ({len(names) * 10} min)   " + "  /  ".join(names))
            show_text(self.schedule_text, "\n\n".join(lines))
        except (ValueError, sqlite3.Error) as exc:
            show_text(self.schedule_text, f"Use YYYY-MM-DD and whole minutes. {exc}")

    def show_questions(self, *_):
        self.exam_table.delete(*self.exam_table.get_children())
        term = self.exam_filter.get().strip().casefold()
        for i, q in enumerate(self.questions):
            words = [q["source"], "Q" + str(q["number"])]
            for t in q["topics"]:
                words.extend(self.data["glossary"].get(t, [t]))
            if term not in " ".join(words).casefold():
                continue
            self.exam_table.insert("", "end", iid=str(i), values=(
                q["source"], q["number"], f'{q["start"]}–{q["end"]}', q["points"] or "—",
                ", ".join(p[0] for p in q["parts"]),
                "Candidate" if q.get("answer_candidate") else q.get("match", "—")))
        visible = self.exam_table.get_children()
        if visible:
            self.exam_table.selection_set(visible[0])
        self.exam_detail()

    def exam_detail(self, event=None):
        q = self.question()
        if not q:
            self.track.set("")
            self.exam_info.set("No question labels found. Check the original course documents.")
            return
        paper = self.data.get("papers", {}).get(q["source"])
        summary = (f'Paper • {paper["questions"]} questions, {paper["points"]} detected points '
                   f'across {paper["scored"]} labels, {paper["linked"]} possible solutions. ' if paper else "")
        parts = ", ".join(f'{label} ({points} pts)' for label, _, points in q.get("part_points", ()))
        self.exam_info.set(summary + parts + " Verify the year, labels and page ranges.")
        candidates = sorted(q["topics"], key=lambda t: t not in self.data["glossary"])
        options = candidates + [t for t in self.names if t not in candidates]
        self.track.configure(values=options)
        self.track.set(candidates[0] if candidates else "")

    def start_practice(self, item):
        name, q = item["topic"]["name"], item["question"]
        self.filter.set("")
        self.draw(name)
        self.active_question = (name, q) if q else None
        self.detail(None)
        self.tabs.select(self.topics_panel)
        self.copy(practice_request(item, self.current))
        self.status.set(f'{item["reason"]} • {item["level"]} • {name}. Request copied. Record the result after trying.')

    def track_question(self):
        topic = next((t for t in self.data["topics"] if t["name"] == self.track.get()), None)
        if topic and self.question():
            self.start_practice(dict(topic=topic, question=self.question(), level="Practice", reason="Selected question"))
        else:
            self.status.set("Select a question and confirm a topic to track.")

    def next(self):
        item = next_practice(self.data, self.events, self.edges, date.today())
        if item:
            self.start_practice(item)
        else:
            self.status.set("No reviews due today. Choose a topic to practise independently.")

    def show_history(self):
        rows = unresolved(self.current) if self.errors_only.get() else self.events
        self.past.delete(*self.past.get_children())
        for e in reversed(rows):
            label = f'{e["source"]} Q{e["number"]} p.{e["page"]}' if e.get("source") else "—"
            self.past.insert("", "end", iid=str(e["id"]), values=(e["day"], e["topic"], e["outcome"], label, e["note"]))
        if rows:
            self.past.selection_set(str(rows[-1]["id"]))

    def retry(self):
        if not self.past.selection():
            return
        row = next(e for e in self.events if str(e["id"]) == self.past.selection()[0])
        topic = next((t for t in self.data["topics"] if t["name"] == row["topic"]), None)
        q = next((q for q in self.questions if exercise_key(self.data, q) == event_key(row)), None)
        if not topic or (event_key(row) and not q):
            self.status.set("This item belongs to an earlier revision. Check the current source before practising.")
            return
        self.start_practice(dict(topic=topic, question=q, level="Guided" if row["outcome"] != "Independent"
                                 else "Practice", reason="History"))

    def undo(self):
        if not self.events:
            return
        last = max(self.events, key=lambda e: e["id"])
        if messagebox.askyesno("Undo last attempt", f'Exclude {last["topic"]} • {last["outcome"]} from progress?',
                               parent=self.win, default="no"):
            try:
                self.events = history(self.private, undo_id=last["id"])
                self.draw(last["topic"])
                self.show_history()
                self.schedule()
            except (ValueError, sqlite3.Error) as exc:
                self.status.set(str(exc))

    def map_topic(self, event=None):
        name = self.center.get()
        self.neighbors = neighborhood(self.data, self.edges, name)
        self.network.delete(*self.network.get_children())
        for i, item in enumerate(self.neighbors):
            self.network.insert("", "end", iid=str(i), values=(
                item["relation"], item["other"], item["status"], item["source"], item["page"]))
        self.map_text.set("Study order • " + "  /  ".join([*prerequisites(name, self.edges), name])
                          + "\n" + " / ".join(self.data["glossary"].get(name, [])))

    def follow(self):
        if self.network.selection():
            target = self.neighbors[int(self.network.selection()[0])]["other"]
            if target in self.names:
                self.center.set(target)
                self.map_topic()
            else:
                self.status.set("This phrase has no indexed topic. Check the cited text first.")

    def remove(self):
        if self.network.selection():
            edge = self.neighbors[int(self.network.selection()[0])]["edge"]
            if edge and messagebox.askyesno("Remove link", f"Remove {edge[0]} before {edge[1]}?",
                                            parent=self.win, default="no"):
                self.edges = links(self.private, self.data, remove=edge)
                self.render_links()
                self.map_topic()
                self.schedule()
