"""No network, cloud writes or API calls in these tests."""
import hashlib
import io
import zipfile

import pytest

from course_pipeline import app_updates as app, course_updates as courses, __version__
from course_pipeline import advanced_study, semantic
from course_pipeline.learner import MODES
from course_pipeline.project_updates import compare, confirm_uploaded, INDEX, INSTRUCTIONS
from course_pipeline.saved_courses import recent_study
from test_saved_study import course


def test_upgrade_once_without_reparse_and_isolate_errors(tmp_path, monkeypatch):
    data = tmp_path / "data"
    a, b = course(tmp_path, "A"), course(tmp_path, "B")
    (a / "UPLOAD_TO_CHATGPT/manifest.json").write_text("broken")
    private = b / "INTERNAL"
    (private / "learning.sqlite3").write_bytes(b"private")
    before = {p: p.read_bytes() for p in b.rglob("*") if p.is_file()}
    monkeypatch.setattr("course_pipeline.core.Store.scan", lambda *a: pytest.fail("originals scanned"))
    revised, copied, review, errors = courses.maintain(data)
    assert (revised, copied, review, list(errors)) == (1, 0, ["B"], [a])
    assert all(path.read_bytes() == contents for path, contents in before.items())
    plan = compare(b)
    text = plan.path(INDEX).read_text(encoding="utf-8")
    assert __version__ in text and all(mode in text for mode in MODES)
    confirm_uploaded(plan)
    assert courses.maintain(data)[:3] == (0, 0, [])
    assert recent_study(b) == plan.revision


def test_link_public_files_only_upgrade_and_stop_on_conflict(tmp_path, monkeypatch):
    root = tmp_path / "install"
    data = root / "data"
    a, b = course(root, "A"), course(root, "B")
    folder = tmp_path / "Drive"
    folder.mkdir()
    assert courses.maintain(data)[0] == 2
    confirm_uploaded(compare(a))
    assert courses.connect(data, a, folder) == 4
    assert {p.name for p in folder.iterdir()} == compare(a).files.keys() - {INSTRUCTIONS}
    assert (folder / INDEX).read_bytes() == (recent_study(a) / INDEX).read_bytes()
    with pytest.raises(ValueError):
        courses.connect(data, b, folder)
    assert courses.maintain(data)[:3] == (0, 0, ["B"])
    monkeypatch.setattr("course_pipeline.project_instructions.__version__", "2.0.0")
    monkeypatch.setattr(courses, "__version__", "2.0.0")
    monkeypatch.setattr("course_pipeline.saved_courses.__version__", "2.0.0")
    assert courses.maintain(data)[:2] == (2, 1)
    assert "2.0.0" in (folder / INDEX).read_text(encoding="utf-8")
    assert compare(a).upload == [INDEX]  # local copy never implies a confirmed cloud upload
    (folder / INDEX).write_text("external edit")
    assert a in courses.maintain(data)[-1]
    assert (folder / INDEX).read_text() == "external edit"
    courses.disconnect(data, a)
    assert not courses.maintain(data)[-1]
    assert (folder / INDEX).exists()


def test_semantic_search_supports_archived_courses_and_no_implicit_cloud(tmp_path, monkeypatch):
    a = course(tmp_path)
    (a / "INTERNAL/course.sqlite3").unlink()
    courses.upgrade(a)
    revision = recent_study(a)
    def search(store, query, output, limit):
        assert store.sources() and query == "deadlock"
        return {"hits": [{"page": 2, "source": "test.pdf", "excerpt": "evidence"}]}
    monkeypatch.setattr(semantic, "semantic_search", search)
    assert "test.pdf · page 2" in advanced_study.run_tool(a, revision, "semantic", "deadlock")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(ValueError, match="key"):
        advanced_study.run_tool(a, revision, "recover", source=str(tmp_path))


def release_fixture(extra=None):
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as z:
        for path in app.REQUIRED:
            z.writestr(path, '[project]\nversion="2.0.0"\n' if path == "pyproject.toml" else "fixture")
        if extra:
            z.writestr(extra, "unexpected")
    payload = data.getvalue()
    if extra and "\\" in extra:
        # Windows ZipFile normalizes separators on write. Simulate a foreign archive.
        payload = payload.replace(extra.replace("\\", "/").encode(), extra.encode())
    return dict(tag_name="v2.0.0", prerelease=False, draft=False, assets=[
        dict(name=app.ASSET, size=len(payload), digest="sha256:" + hashlib.sha256(payload).hexdigest(),
             browser_download_url=f"https://github.com/{app.REPO}/releases/download/v2.0.0/{app.ASSET}")
    ]), payload


def test_only_newer_verified_releases_stage_side_by_side(tmp_path, monkeypatch):
    info, payload = release_fixture()
    assert app.version("2.0.0rc2") < app.version("2.0.0")
    assert app.release(info, "2.0.0") is None
    assert app.release(dict(info, prerelease=True), __version__) is None
    tag, asset = app.release(info, __version__)
    monkeypatch.setattr(app.subprocess, "run", lambda *a, **kw: None)
    with pytest.raises(ValueError):
        app.stage(tmp_path, tag, asset, io.BytesIO(b"x" + payload[1:]))
    assert app.selected(tmp_path) == tmp_path
    data = tmp_path / "data"
    data.mkdir()
    (data / "notes").write_text("keep")
    app.stage(tmp_path, tag, asset, io.BytesIO(payload))
    assert app.selected(tmp_path) == tmp_path / ".releases" / tag
    assert (data / "notes").read_text() == "keep"
    (tmp_path / ".releases/paused").touch()
    assert app.selected(tmp_path) == tmp_path
    asset["browser_download_url"] = "https://example.org/download"
    with pytest.raises(ValueError):
        app.release(info, __version__)


@pytest.mark.parametrize("path", ["src/../../outside", "data/courses/sample", "src/a:b", "src/CON", "src/a\\b"])
def test_invalid_archives_never_activate(tmp_path, path):
    info, payload = release_fixture(path)
    with pytest.raises(ValueError):
        app.stage(tmp_path, *app.release(info, __version__), io.BytesIO(payload))
    assert app.selected(tmp_path) == tmp_path
