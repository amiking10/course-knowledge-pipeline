import json
import os
import sys
from datetime import date, timedelta

import pytest

from course_pipeline.learner import MODES, history, links, plan, prompt, settings
from course_pipeline.practice import current_events, exercise_key, next_practice, practice_request, unresolved
from course_pipeline.saved_courses import refresh
from course_pipeline.study_graph import neighborhood
from course_pipeline.study_map import paper_key
from test_saved_study import course


def materials(tmp_path):
    root = course(tmp_path, documents={
        "מבחן_2025_א_שאלות.pdf": ["שאלה מס׳ 1 (20 נקודות)\nא. (8 נקודות) Deadlock\nב. (12 נקודות) Scheduling",
                                     "שאלה מספר 2\n(10 נקודות)\nDeadlock"],
        "מבחן_2025_א_פתרונות.pdf": ["פתרון לשאלה מספר 1\nפתרון", "פתרון 2"],
        "מבחן_2025_ב_פתרונות.pdf": ["פתרון 1"],
        "Lecture.pdf": ["Deadlock requires Scheduling\nScheduling implies קיפאון"]})
    revision, report = refresh(root)
    assert report["parsed"] == 0
    return root, revision, json.loads((revision / "STUDY_MAP.json").read_text(encoding="utf-8"))


def test_session_and_point_analysis(tmp_path):
    root, revision, data = materials(tmp_path)
    paper = "מבחן_2025_א_שאלות.pdf"
    assert data["papers"][paper] == dict(questions=2, scored=2, points=30, linked=2)
    q1, q2 = [q for q in data["questions"] if q["role"] == "question"]
    assert q1["part_points"] == [["א", 1, 8], ["ב", 1, 12]]
    assert q2["answer_candidate"] == ["מבחן_2025_א_פתרונות.pdf", 2, 2]
    assert paper_key("2026/Questions/Exam A.pdf") == paper_key("2026/Solutions/Exam A.pdf")
    assert paper_key("2025/Exam A.pdf") != paper_key("2026/Solutions/Exam A.pdf")
    assert paper_key("Exam A.pdf") != paper_key("Exam B answers.pdf")
    prompts = [prompt(data["topics"][0], mode) for mode in MODES]
    assert len(set(prompts)) == 7 and all("p." in p for p in prompts)


def test_question_specific_retry_does_not_leak_notes_or_use_stale_questions(tmp_path):
    root, revision, data = materials(tmp_path)
    private = root / "INTERNAL"
    today = date(2026, 12, 30)
    q1, q2 = [q for q in data["questions"] if q["role"] == "question"]
    for q, outcome in [(q1, "Incorrect"), (q2, "Independent")]:
        events = history(private, ("deadlock", outcome, "2026-12-29", "confidential"), exercise=exercise_key(data, q))
    assert [r["number"] for r in unresolved(events)] == [1]
    days, missed = plan(data["topics"], events, today, today+timedelta(days=2), 10)
    assert days[today] == ["deadlock"]
    retry = next_practice(data, history(private), [], today)
    assert retry["question"] == q1 and retry["level"] == "Guided"
    req = practice_request(retry, events)
    assert "question 1" in req and "confidential" not in req and "פתרונות" not in req
    result = history(private, ("deadlock", "Independent", today.isoformat(), ""), exercise=exercise_key(data, q1))
    assert not unresolved(result)
    with pytest.raises(ValueError):
        history(private, undo_id=events[0]["id"])
    assert history(private, undo_id=result[-1]["id"]) == events
    next(d for d in data["documents"] if d["path"] == q1["source"])["sha256"] = "changed"
    assert not current_events(data, events)
    assert next_practice(data, events, [], today)["reason"] != "Retry a previous difficulty"


def test_typed_graph_prerequisites_and_persistent_plan(tmp_path):
    root, revision, data = materials(tmp_path)
    private = root / "INTERNAL"
    rows = neighborhood(data, [], "deadlock")
    assert {r["relation"] for r in rows if r["other"] == "scheduling"} >= {"Requires", "Implied by"}
    assert all(r["status"] != "Checked" for r in rows)
    edges = links(private, data, ("scheduling", "deadlock", "Lecture.pdf", 1))
    assert neighborhood(data, edges, "deadlock")[0]["status"] == "Checked"
    today = date(2026, 12, 30)
    subset = dict(data, topics=[t for t in data["topics"] if t["name"] in ("scheduling", "deadlock")])
    first = next_practice(subset, [], edges, today)
    assert first["topic"]["name"] == "scheduling"
    events = history(private, ("scheduling", "Hint", today.isoformat(), ""))
    assert next_practice(subset, events, edges, today) is None
    days, missed = plan(subset["topics"], events, today, today+timedelta(days=3), 10, edges=edges)
    assert list(days.values()) == [["scheduling"], ["deadlock"]] and not missed
    settings(private, ("2027-01-22", 40))
    refresh(root)
    assert settings(private) == ("2027-01-22", 40)
    assert not links(private, data, remove=edges[0])


@pytest.mark.skipif(sys.platform != "win32" and not os.getenv("DISPLAY"), reason="Needs a desktop")
def test_learning_desk(tk_session, tmp_path):
    import tkinter as tk
    from course_pipeline.study_window import Desk
    root, revision, _ = materials(tmp_path)
    ui = tk.Toplevel(tk_session)
    ui.withdraw()
    try:
        desk = Desk(ui, root, revision)
        ui.update()
        desk.exam_filter.set("Q2")
        assert desk.question()["number"] == 2
        desk.track.set("deadlock")
        desk.track_question()
        ui.update()
        desk.record("Hint")
        assert desk.events[-1]["number"] == 2
        desk.retry()
        assert "question 2" in ui.clipboard_get()
        desk.center.set("deadlock")
        desk.map_topic()
        assert desk.network.get_children()
        desk.schedule(save=True)
        assert settings(root / "INTERNAL")[1] == 40
    finally:
        ui.destroy()

def test_search_expands_acronyms_only_in_the_saved_course(tmp_path):
    from course_pipeline.study_search import PageFinder, phrases
    root = course(tmp_path, documents={"Lecture.pdf": [
        "Shortest Remaining Time First", "Shortest Job First", "First Come First Served"]})
    revision, _ = refresh(root)
    data = json.loads((revision / "STUDY_MAP.json").read_text(encoding="utf-8"))
    finder = PageFinder(root, revision, data)
    assert finder.search("מה התכונה של SRTF?")[0]["page"] == 1
    assert finder.search("SJF")[0]["page"] == 2
    assert finder.search("FCFS")[0]["page"] == 3
    assert phrases("SRTF", {}) == ["srtf"]
    finder.close()


def test_archived_layout_discrepancies_reach_the_index_and_citation(tmp_path):
    from course_pipeline.study_search import PageFinder, citation
    marker = "\n[SECONDARY PYMUPDF EXTRACTION — UNVERIFIED; CHECK ORIGINAL PAGE]\n"
    root = course(tmp_path, documents={"Demo.pdf": [
        "Example timing" + marker + "0 1 3 4 8 12 16 20",
        "Same words" + marker + "Same words",
        "Unclear diagram" + marker + ("flowchart " * 18)]})
    (root / "INTERNAL/course.sqlite3").unlink()
    revision, report = refresh(root)
    data = json.loads((revision / "STUDY_MAP.json").read_text(encoding="utf-8"))
    assert data["documents"][0]["review_pages"] == [1, 3] and report["parsed"] == 0
    assert "Check original visuals on pages 1, 3" in (revision / "COURSE_INDEX.md").read_text(encoding="utf-8")
    finder = PageFinder(root, revision, data)
    assert "check_original_visual" in citation(finder.search("timing")[0])
    assert "check_original_visual" not in citation(finder.search("words")[0])
    finder.close()
