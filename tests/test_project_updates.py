"""No remote Project or real academic content is used in these tests."""
import json
import os
import sys
import time
from types import SimpleNamespace

import pytest

from course_pipeline import desktop_runner, parsers
from course_pipeline.core import Store
from course_pipeline.project_updates import (INDEX, INSTRUCTIONS, RECEIPT, compare,
                                              confirm_uploaded, overview, stage_files)
from course_pipeline.saved_courses import refresh
from test_launcher import pdf
from test_saved_study import course


def test_first_check_is_explicit_and_keeps_private_material_out(tmp_path, monkeypatch):
    root = course(tmp_path)
    private, public = root / "INTERNAL", root / "UPLOAD_TO_CHATGPT"
    assert overview(root) == (3, 6, "Refresh saved text")
    for path in (private / "learning.sqlite3", public / "notes.txt", public / "desktop.log",
                 public / "course_sources_private.txt", public / INSTRUCTIONS):
        path.write_bytes(b"personal notes")
    before = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
    def blocked(*args, **kwargs):
        pytest.fail("unexpected parsing or original scan")
    monkeypatch.setattr(Store, "scan", blocked)
    monkeypatch.setattr(parsers, "parse", blocked)
    revision, report = refresh(root)
    assert report["parsed"] == 0
    assert overview(root)[2] == "No upload record"
    first = compare(root)
    assert first.previous is None and set(first.changes.values()) == {"Check"}
    assert set(first.upload) == {INDEX, "INDEX.md", "manifest.json", "course_sources_001.md"}
    plan = compare(root, original=True)
    assert plan.upload == [INDEX] and INSTRUCTIONS in plan.changes
    output = stage_files(plan)
    assert [p.name for p in output.iterdir()] == [INDEX]
    assert (output / INDEX).read_bytes() == (revision / INDEX).read_bytes()
    assert not (private / RECEIPT).exists()
    confirm_uploaded(plan)
    assert overview(root)[2] == "Matches record"
    assert not compare(root).changes
    with pytest.raises(ValueError):
        stage_files(compare(root))
    with pytest.raises(ValueError):
        compare(root, original=True)
    refresh(root)
    assert not compare(root).changes
    assert all(p.read_bytes() == original for p, original in before.items())
    assert "personal notes" not in (private / RECEIPT).read_text(encoding="utf-8")


def test_dashboard_keeps_courses_and_manual_records_separate(tmp_path):
    a, b = course(tmp_path, "A"), course(tmp_path, "B")
    for c in (a, b):
        refresh(c)
    confirm_uploaded(compare(a))
    assert not compare(a).changes and compare(b).previous is None
    (b / "INTERNAL" / RECEIPT).write_bytes((a / "INTERNAL" / RECEIPT).read_bytes())
    with pytest.raises(ValueError, match="record"):
        compare(b)


def test_full_update_detects_only_changed_files_and_reviews_removals(tmp_path):
    source, root = tmp_path / "signals", tmp_path / "course"
    source.mkdir()
    pdf(source / "a.pdf", "Sampling theorem")
    desktop_runner.prepare(source, root, backend="pymupdf-diagnostic")
    confirm_uploaded(compare(root))
    assert "0 parsed" in desktop_runner.prepare(source, root, cache_only=True)
    assert compare(root).changes == {}
    pdf(source / "b.pdf", "Fourier transform")
    assert "1 parsed   /   1 reused" in desktop_runner.prepare(source, root)
    plan = compare(root)
    assert plan.changes["course_original_visuals.pdf"] == "Replace"
    assert plan.changes["course_sources_001.md"] == "Replace"
    assert INSTRUCTIONS not in plan.changes
    confirm_uploaded(plan)
    extra = root / "UPLOAD_TO_CHATGPT/COURSE_KNOWLEDGE.md"
    extra.write_bytes((root / "INTERNAL/COURSE_KNOWLEDGE.md").read_bytes())
    refresh(root)
    assert compare(root).changes[extra.name] == "Add"
    confirm_uploaded(compare(root))
    extra.unlink()
    refresh(root)
    removed = compare(root)
    assert removed.changes == {extra.name: "Review removal"}
    assert not removed.upload
    with pytest.raises(ValueError):
        stage_files(removed)


@pytest.mark.parametrize("file", ["course_sources_001.md", "manifest.json", INDEX, INSTRUCTIONS])
def test_stale_plan_cannot_be_staged_or_confirmed(tmp_path, file):
    root = course(tmp_path)
    revision, _ = refresh(root)
    plan = compare(root)
    target = (revision if file in (INDEX, INSTRUCTIONS) else root / "UPLOAD_TO_CHATGPT") / file
    target.write_bytes(b"modified")
    for action in (stage_files, confirm_uploaded):
        with pytest.raises(ValueError, match="changed"):
            action(plan)
    assert not list((root / "INTERNAL").glob("project-update-*"))
    assert not (root / "INTERNAL" / RECEIPT).exists()


def test_earlier_saved_revision_needs_one_offline_refresh(tmp_path):
    root = course(tmp_path)
    revision, _ = refresh(root)
    path = revision / "refresh.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data.pop("project_package")
    path.write_text(json.dumps(data), encoding="utf-8")
    assert overview(root)[2] == "Refresh saved text"
    with pytest.raises(ValueError, match="Refresh saved text"):
        compare(root)
    refresh(root)
    assert compare(root).previous is None


@pytest.mark.skipif(sys.platform != "win32" and not os.getenv("DISPLAY"), reason="Needs a desktop")
def test_manager_ui_checks_and_confirms_without_network(tk_session, tmp_path, monkeypatch):
    import tkinter as tk
    from course_pipeline import course_manager
    a, b = course(tmp_path, "A"), course(tmp_path, "B")
    refresh(a)
    refresh(b)
    window = tk.Toplevel(tk_session)
    window.withdraw()
    try:
        manager = course_manager.Manager(SimpleNamespace(root=window), tmp_path)
        window.update()
        assert manager.paths == [a, b]
        def drain():
            deadline = time.monotonic() + 15
            while manager.busy and time.monotonic() < deadline:
                window.update()
                time.sleep(.01)
            assert not manager.busy
        monkeypatch.setattr(course_manager.messagebox, "askyesno", lambda *a, **kw: True)
        manager.check_files.invoke()
        drain()
        assert manager.plan.upload == [INDEX]
        manager.instructions.invoke()
        assert "UNI-VERSE" in window.clipboard_get()
        monkeypatch.setattr(course_manager.messagebox, "askyesno", lambda *a, **kw: False)
        manager.confirm.invoke()
        assert compare(a).previous is None
        monkeypatch.setattr(course_manager.messagebox, "askyesno", lambda *a, **kw: True)
        manager.confirm.invoke()
        drain()
        assert manager.plan.changes == {}
        manager.grid.selection_set("1")
        window.update()
        assert manager.plan is None and manager.stage.instate(["disabled"])
        assert compare(b).previous is None
    finally:
        window.destroy()
