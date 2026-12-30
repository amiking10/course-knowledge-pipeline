import json
import os
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

from course_pipeline import parsers
from course_pipeline.benchmark import score
from course_pipeline.core import Store, Page
from course_pipeline.exporter import export_project
from course_pipeline.learner import history, progress, profile, prompt, plan
from course_pipeline.prepared_retrieval import PreparedRetrievalIndex
from course_pipeline.saved_courses import courses, refresh, refresh_all, recent_study


def course(tmp_path, name="Test", documents=None):
    root = tmp_path / "data/courses" / name
    originals = tmp_path / "originals" / name
    originals.mkdir(parents=True)
    if documents is None:
        documents = {
            "Exam 2025A.pdf": ["# Scheduling\nQuestion 1 (15 points)\n(a) Deadlock",
                               "(b) Explain deadlock\nQuestion 2\nContext switch"],
            "Exam 2025A solutions.pdf": ["Solution 1\nAnswer text", "Solution 2"],
            "Lecture 1.pptx": ["## Basics\nA requires B\nContext switch", "Deadlock"],
        }
    with Store(root / "INTERNAL/course.sqlite3") as s:
        for file in documents:
            (originals / file).write_text(file, encoding="utf-8")
        s.scan(originals)
        for row in s.sources():
            s.save_pages(row["source_id"], [
                Page(i, text, [], [], "hybrid")
                for i, text in enumerate(documents[row["relative_path"]], 1)
            ], "hybrid", row["sha256"])
        export_project(s, root / "UPLOAD_TO_CHATGPT")
    (root / "UPLOAD_TO_CHATGPT/COURSE_INDEX.md").write_text("old index")
    (root / "INTERNAL/PROJECT_INSTRUCTIONS.md").write_text("my own notes")
    return root


def test_offline_batch_is_non_destructive_and_reproducible(tmp_path, monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("no parser, scan or download on saved courses")
    roots = [course(tmp_path, name) for name in ("OS", "EE_LAB", "RX_TX")]
    for name in ("parse", "parse_docling", "parse_pymupdf_diagnostic"):
        monkeypatch.setattr(parsers, name, forbidden)
    monkeypatch.setattr(Store, "scan", forbidden)
    old = {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    assert courses(roots[0] / "UPLOAD_TO_CHATGPT") == [roots[0]]
    ready, errors = refresh_all(tmp_path)
    assert len(ready) == 3 and not errors
    for root in roots:
        stage, report = ready[root]
        assert report["parsed"] == 0 and report["pages"] == 6
        assert recent_study(root) == stage
        assert (stage / "backup/PROJECT_INSTRUCTIONS.md").read_text() == "my own notes"
        assert (stage / "backup/COURSE_INDEX.md").read_text() == "old index"
        with Store(stage / "backup/course.sqlite3") as db:
            assert len(db.sources()) == 3
        next_stage, _ = refresh(root)
        assert stage != next_stage
        assert (stage / "COURSE_INDEX.md").read_bytes() == (next_stage / "COURSE_INDEX.md").read_bytes()
    assert all(f.read_bytes() == data for f, data in old.items())


def test_export_only_without_database_or_originals(tmp_path):
    root = course(tmp_path)
    db = root / "INTERNAL/course.sqlite3"
    db.unlink()
    revision, result = refresh(root)
    assert result["source"] == "archived Markdown" and not db.exists()
    assert result["pages"] == 6 and result["parsed"] == 0
    assert "Study navigation" in (revision / "COURSE_INDEX.md").read_text(encoding="utf-8")
    bundle = root / "UPLOAD_TO_CHATGPT/course_sources_001.md"
    bundle.write_text(bundle.read_text(encoding="utf-8").replace("| id ", "| id x", 1), encoding="utf-8")
    with pytest.raises(ValueError, match="page ID"):
        refresh(root)
    assert recent_study(root) == revision


@pytest.mark.parametrize("damage", ["bundle", "hash", "missing", "corrupt"])
def test_bad_courses_do_not_stop_healthy_neighbors(tmp_path, damage):
    bad, good = course(tmp_path, "A"), course(tmp_path, "B")
    db = bad / "INTERNAL/course.sqlite3"
    if damage == "bundle":
        (bad / "UPLOAD_TO_CHATGPT/course_sources_001.md").write_text("bad")
    elif damage == "corrupt":
        db.write_bytes(b"invalid")
    else:
        with Store(db) as store, store.conn:
            store.conn.execute("UPDATE sources SET last_parsed_hash = NULL" if damage == "hash"
                               else "DELETE FROM pages WHERE page_no=1")
    ready, errors = refresh_all(tmp_path / "data")
    assert list(ready) == [good] and list(errors) == [bad]
    assert not list((bad / "INTERNAL").glob("study-*"))


def test_long_split_page_preserves_mixed_text_and_formula_boundaries(tmp_path):
    from course_pipeline.import_export import read_prior_export
    text = ("נוסחה  \n\nx(t) + Σ_{i=1}^{n} a_i  \n" * 130).strip()
    root = course(tmp_path, documents={"Signals.pdf": [text, "Final page"]})
    upload = root / "UPLOAD_TO_CHATGPT"
    db = root / "INTERNAL/course.sqlite3"
    with Store(db) as store:
        export_project(store, upload, max_chars=1000)
    assert len(list(upload.glob("course_sources_*.md"))) >= 4
    for bundle in upload.glob("course_sources_*.md"):
        bundle.write_bytes(bundle.read_text(encoding="utf-8").replace("\n", "\r\n").encode())
    assert read_prior_export(upload)[1] == {("Signals.pdf", 1): text, ("Signals.pdf", 2): "Final page"}
    assert refresh(root)[1]["pages"] == 2
    db.unlink()
    assert refresh(root)[1]["parsed"] == 0


@pytest.mark.parametrize("damage", ["missing", "duplicate", "total", "source", "truncated"])
def test_incomplete_or_mislabelled_fragments_block_publication(tmp_path, damage):
    root = course(tmp_path, documents={"Lecture.pdf": ["long formula  " * 260]})
    upload = root / "UPLOAD_TO_CHATGPT"
    db = root / "INTERNAL/course.sqlite3"
    with Store(db) as store:
        export_project(store, upload, max_chars=1000)
    db.unlink()
    bundles = sorted(upload.glob("course_sources_*.md"))
    second = bundles[1]
    if damage == "missing":
        second.unlink()
    elif damage == "duplicate":
        second.write_bytes(bundles[0].read_bytes())
    elif damage == "truncated":
        bundles[-1].unlink()
    else:
        raw = second.read_text(encoding="utf-8")
        old, new = ("fragment 2/", "fragment 2/8") if damage == "total" else ("| id ", "| id x")
        second.write_text(raw.replace(old, new, 1), encoding="utf-8")
    with pytest.raises(ValueError, match="fragment|page ID"):
        refresh(root)
    assert not list((root / "INTERNAL").glob("study-*"))


def test_structure_and_exam_links(tmp_path):
    root = course(tmp_path)
    rev, _ = refresh(root)
    data = json.loads((rev / "STUDY_MAP.json").read_text(encoding="utf-8"))
    q1, q2 = [q for q in data["questions"] if q["role"] == "question"]
    assert (q1["start"], q1["end"], q1["points"]) == (1, 2, 15)
    assert q1["parts"] == [["a", 1], ["b", 2]]
    assert q2["answer_candidate"] == ["Exam 2025A solutions.pdf", 2, 2]
    assert data["exam_count"] == 1 and data["relations"] == [
        dict(left="A", relation="requires", right="B", source="Lecture 1.pptx", page=1)]
    assert data["documents"][-1]["sections"][0] == [2, "Basics", 1]
    assert data["glossary"]["context switch"][2] == "החלפת הקשר"


def test_collision_and_inline_hebrew_answers(tmp_path):
    root = course(tmp_path, documents={"Exam_A.pdf": ["Question 1"],
        "Exam_A Solutions.pdf": ["Solution 1"], "Exam_A Answers.pdf": ["Answer 1"],
        "Lecture.pdf": ["שאלה 2 מתוך 3", "שאלה 2 מתוך 3 · תשובה", "New topic"]})
    data = json.loads((refresh(root)[0] / "STUDY_MAP.json").read_text(encoding="utf-8"))
    questions = [q for q in data["questions"] if q["role"] == "question"]
    assert "answer_candidate" not in questions[0]
    assert questions[-1]["answer_candidate"] == ["Lecture.pdf", 2, 2]


def test_bilingual_and_groups(tmp_path):
    root = course(tmp_path)
    with Store(root / "INTERNAL/course.sqlite3") as s:
        idx = PreparedRetrievalIndex(s)
        assert "Context switch" in idx.search("מה קורה בהחלפת הקשר?")[0]["excerpt"]
        assert idx.search("קיפאון")
        assert not idx.search("קיטוב")
    pages = [dict(source="a", page=i) for i in (1, 2, 3)]
    case = dict(question="q", required_groups=[[pages[0]], pages[1:]])
    partial = score(case, pages[:1])
    assert partial["hit"] and partial["recall"] == .5 and not partial["complete"]
    assert score(case, [pages[0], pages[2]])["complete"]
    assert not score(dict(question="q", expected=pages), pages[:2])["complete"]


@pytest.mark.parametrize("source", ["database", "archive", "live"])
def test_page_search_is_local_bilingual_and_scoped(tmp_path, monkeypatch, source):
    from course_pipeline.study_search import PageFinder, citation
    from course_pipeline.topic_index import make_index
    root = course(tmp_path, documents={
        "Lecture.pptx": ["Introduction\n" + "abc " * 225 + "Context switching on interrupt",
                         "תיאור של מעטפת מרוכבת עבור אות נתון"],
        "Other.pdf": ["Example"]})
    db = root / "INTERNAL/course.sqlite3"
    if source == "archive":
        db.unlink()
    if source == "live":
        revision = db.parent
        with Store(db) as s:
            make_index(s, revision)
    else:
        revision, _ = refresh(root)
    data = json.loads((revision / "STUDY_MAP.json").read_text(encoding="utf-8"))
    history(db.parent, ("Topic", "Hint", "2026-01-01", "confidential"))
    before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
    monkeypatch.setattr(parsers, "parse", lambda *a: pytest.fail("unexpected parsing"))
    monkeypatch.setitem(sys.modules, "sklearn", None)
    monkeypatch.setitem(sys.modules, "sentence_transformers", None)
    finder = PageFinder(root, revision, data)
    try:
        hit = finder.search("מה קורה בהחלפת הקשר?")[0]
        assert "Context switching" in hit["excerpt"] and len(hit["excerpt"]) <= 600
        assert "Lecture.pptx • original page 1" in citation(hit)
        assert "Unverified" in citation(hit)
        assert ("archived_text_unverified" in citation(hit)) == (source == "archive")
        assert finder.search("complex envelope")[0]["page"] == 2
        assert not finder.search("confidential") and not finder.search('""')
        assert not finder.search("unknown") and not finder.search(" ")
        data["documents"][0]["sha256"] = "wrong"
        with pytest.raises(ValueError, match="different course revision"):
            finder.search("context switch")
    finally:
        finder.close()
    assert {p: p.read_bytes() for p in root.rglob("*") if p.is_file()} == before


def test_search_declines_a_replaced_archive(tmp_path):
    from course_pipeline.study_search import PageFinder
    root = course(tmp_path)
    (root / "INTERNAL/course.sqlite3").unlink()
    revision, _ = refresh(root)
    data = json.loads((revision / "STUDY_MAP.json").read_text(encoding="utf-8"))
    bundle = root / "UPLOAD_TO_CHATGPT/course_sources_001.md"
    bundle.write_bytes(bundle.read_bytes().replace(b"Deadlock", b"altered"))
    with pytest.raises(ValueError, match="export changed"):
        PageFinder(root, revision, data).search("altered")


def test_private_schedule_and_history(tmp_path):
    today = date(2026, 12, 30)
    root = course(tmp_path)
    private = root / "INTERNAL"
    topics = [dict(name=str(i), exam_count=i, refs=[("a", 1)]) for i in range(12)]
    for outcome in ["Independent", "Independent", "Hint"]:
        events = history(private, ("0", outcome, today.isoformat(), "mistake"))
        r = progress(events)["0"]
        if outcome == "Independent":
            assert r["streak"] == 1
    assert r["streak"] == 0 and r["due"] == today + timedelta(days=1)
    assert "mistake" not in profile(topics, events, today)
    assert "mistake" not in prompt(topics[0], "Review", r)
    assert "mistake" in profile(topics, events, today, include_notes=True)
    assert "mistake" in prompt(topics[0], "Review", r, include_notes=True)
    days, missed = plan(topics, events, today, today + timedelta(days=2), 40)
    assert len(missed) == 4 and max(map(len, days.values())) == 4
    assert all(d < today + timedelta(days=2) for d in days)
    with pytest.raises(ValueError):
        plan(topics, events, today, today, 40)
    rev, _ = refresh(root)
    assert history(private) == events
    assert "mistake" not in (rev / "COURSE_INDEX.md").read_text(encoding="utf-8")
    assert not (root / "UPLOAD_TO_CHATGPT/learning.sqlite3").exists()
    assert not history(course(tmp_path, "other") / "INTERNAL")


@pytest.mark.skipif(sys.platform != "win32" and not os.getenv("DISPLAY"), reason="Needs a desktop")
def test_window_roundtrip(tk_session, tmp_path):
    import tkinter as tk
    from course_pipeline.study_window import Desk
    root = course(tmp_path)
    ui = tk.Toplevel(tk_session)
    ui.withdraw()
    try:
        desk = Desk(ui, root, refresh(root)[0])
        ui.update_idletasks()
        desk.filter.set("deadlock")
        desk.note.insert(0, "remember")
        desk.record("Hint")
        desk.copy_prompt()
        assert "remember" not in ui.clipboard_get()
        desk.share_notes.set(True)
        desk.copy_prompt()
        assert "remember" in ui.clipboard_get()
        desk.copy_progress()
        assert "remember" not in ui.clipboard_get()
        desk.share_notes.set(True)
        desk.copy_progress()
        assert "remember" in ui.clipboard_get() and not desk.share_notes.get()
        panel = desk.search_panel
        panel.query.insert(0, "קיפאון")
        panel.search()
        panel.copy_button.invoke()
        assert "Deadlock" in ui.clipboard_get() and "original page" in ui.clipboard_get()
        panel.query.delete(0, "end")
        panel.search()
        assert not panel.hits and panel.copy_button.instate(["disabled"])
        desk.copy_question()
        assert "question 1" in ui.clipboard_get()
        desk.reveal()
        assert "solutions" in desk.status.get()
        desk.schedule()
        assert "10-minute" in desk.schedule_text.get("1.0", "end")
    finally:
        ui.destroy()


def test_checked_prerequisites_and_invalidations(tmp_path):
    from course_pipeline.learner import links, prerequisites
    root = course(tmp_path)
    private = root / "INTERNAL"
    data = json.loads((refresh(root)[0] / "STUDY_MAP.json").read_text(encoding="utf-8"))
    a, b, c = [t["name"] for t in data["topics"][:3]]
    ref = ("Lecture 1.pptx", 2)
    links(private, data, (a, b, *ref))
    edges = links(private, data, (b, c, *ref))
    assert prerequisites(c, edges) == [a, b]
    with pytest.raises(ValueError, match="loop"):
        links(private, data, (c, a, *ref))
    with pytest.raises(ValueError, match="valid original page"):
        links(private, data, (a, c, ref[0], 50))
    data["documents"][-1]["sha256"] = "changed"
    assert not links(private, data)


def test_optional_ocr_is_one_flagged_page_and_private(tmp_path):
    import pymupdf
    from course_pipeline.hebrew_review import propose
    root = tmp_path / "course"
    db = root / "INTERNAL/course.sqlite3"
    source = tmp_path / "original"
    source.mkdir()
    path = source / "lecture.pdf"
    with pymupdf.open() as doc:
        doc.new_page()
        doc.new_page()
        doc.save(path)
    with Store(db) as s:
        s.scan(source)
        row = s.sources()[0]
        s.save_pages(row["source_id"], [Page(1, "abc", [], [], "hybrid"),
                     Page(2, "", [], ["empty_text"], "hybrid")], "hybrid", row["sha256"])
    original = db.read_bytes(), path.read_bytes()
    seen = []

    def recognize(p):
        assert p.is_file() and p.suffix == ".png"
        seen.append(p)
        return "טקסט לבדיקה"

    with pytest.raises(ValueError, match="flagged"):
        propose(root, path.name, 1, recognize=recognize)
    result = propose(root, path.name, 2, recognize=recognize)
    assert result.parent == db.parent and len(seen) == 1 and not seen[0].exists()
    assert json.loads(result.read_text(encoding="utf-8"))["page"] == 2
    assert original == (db.read_bytes(), path.read_bytes())


def test_offline_launcher_worker(tmp_path):
    from queue import Queue
    import runpy
    root = course(tmp_path)
    ui = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/desktop.py"))
    app = ui["Window"].__new__(ui["Window"])
    app.queue = Queue()
    app.refresh_worker(tmp_path)
    assert app.queue.get()[0] == "progress"
    kind, result, errors = app.queue.get()
    assert kind == "refreshed" and root in result and not errors


def test_semantic_benchmark_reuses_opt_in_model(tmp_path, monkeypatch):
    from course_pipeline.cli import main
    from types import SimpleNamespace
    root = course(tmp_path)
    calls = []

    class Fake:
        def __init__(self, model):
            calls.append(model)

        def encode(self, texts, **kwargs):
            return [[1., 0.] if "Deadlock" in s else [0., 1.] for s in texts]

    monkeypatch.setitem(sys.modules, "sentence_transformers", SimpleNamespace(SentenceTransformer=Fake))
    cases = tmp_path / "cases.json"
    cases.write_text(json.dumps([dict(question="Deadlock", expected=[dict(source="Exam 2025A.pdf", page=1)])] * 2))
    result = main(["--db", str(root / "INTERNAL/course.sqlite3"), "benchmark", str(cases),
                   "--semantic", "--cache", str(tmp_path / "cache")])
    assert len(calls) == 1 and result["complete_evidence_at_k"] == 1


def test_full_desktop_workflow_keeps_db_backup(tmp_path):
    import pymupdf
    from course_pipeline.desktop_runner import prepare
    root = tmp_path / "out"
    source = tmp_path / "input"
    source.mkdir()
    with pymupdf.open() as doc:
        doc.new_page().insert_text((60, 72), "Context switch and scheduling")
        doc.save(source / "a.pdf")
    prepare(source, root, backend="pymupdf-diagnostic")
    assert "0 parsed" in prepare(source, root)
    backups = list((root / "INTERNAL").glob("before-update-*/course.sqlite3"))
    with Store(backups[0]) as store:
        assert len(store.sources()) == 1


def test_page_search_translates_original_page_only_for_matching_visual_map(tmp_path):
    import pymupdf
    from course_pipeline.desktop_runner import prepare
    from course_pipeline.study_search import PageFinder, citation
    root, source = tmp_path / "out", tmp_path / "input"
    source.mkdir()
    for name, texts in [("A.pdf", ["Lecture one", "Continued"]),
                        ("B.pdf", ["Next lecture", "Sampling theorem"])]:
        with pymupdf.open() as doc:
            for text in texts:
                doc.new_page().insert_text((60, 72), text)
            doc.save(source / name)
    prepare(source, root, backend="pymupdf-diagnostic")
    revision, _ = refresh(root)
    data = json.loads((revision / "STUDY_MAP.json").read_text(encoding="utf-8"))
    finder = PageFinder(root, revision, data)
    result = citation(finder.search("sampling")[0])
    assert "B.pdf • original page 2" in result and "mapped page 4" in result
    mapping = root / "UPLOAD_TO_CHATGPT/course_original_visuals.manifest.json"
    records = json.loads(mapping.read_text(encoding="utf-8"))
    records["sources"].reverse()
    mapping.write_text(json.dumps(records), encoding="utf-8")
    assert "mapped page" not in citation(finder.search("sampling")[0])
    with pytest.raises(ValueError, match="range mismatch"):
        refresh(root)
    assert recent_study(root) == revision
