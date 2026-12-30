"""A real, opt-in OCR smoke test on a synthetic image-only PDF."""
import os
from pathlib import Path
import sys

import pymupdf
import pytest

from course_pipeline import ocr_window
from course_pipeline.core import Store, Page
from course_pipeline.exporter import export_project
from course_pipeline.local_ocr import models, review
from course_pipeline.pdf_bundle import export_pdf_bundle
from course_pipeline.saved_courses import refresh


def sample(tmp_path, font=None):
    course = tmp_path / "Demo"
    source = tmp_path / "originals"
    source.mkdir()
    path = source / "הרצאה 1.pdf"
    with pymupdf.open() as img, pymupdf.open() as pdf:
        page = img.new_page(width=590, height=160)
        if font:
            page.insert_text((25, 76), "שלום עולם מבחן מערכות הפעלה"[::-1], fontsize=30,
                             fontname="demo", fontfile=str(font))
        pdf.new_page(width=590, height=160)
        scan = pdf.new_page(width=590, height=160)
        scan.insert_image(scan.rect, pixmap=page.get_pixmap(matrix=pymupdf.Matrix(3, 3)))
        assert not scan.get_text().strip()
        pdf.save(path)
    upload = course / "UPLOAD_TO_CHATGPT"
    with Store(course / "INTERNAL/course.sqlite3") as store:
        store.scan(source)
        doc = store.sources()[0]
        store.save_pages(doc["source_id"], [Page(1, "Saved first page", [], [], "hybrid"),
                         Page(2, "", [], ["empty_text"], "hybrid")], "hybrid", doc["sha256"])
        export_project(store, upload)
        export_pdf_bundle(store, source, upload / "course_original_visuals.pdf")
    return course, path, refresh(course)[0]


def test_review_refuses_unflagged_missing_and_modified_models(tmp_path, monkeypatch):
    root, original, revision = sample(tmp_path)
    monkeypatch.setattr("course_pipeline.local_ocr.urlopen", lambda *a, **kw: pytest.fail("network access"))
    with pytest.raises(ValueError, match="flagged"):
        review(root, revision, original.name, 1, tmp_path)
    with pytest.raises(ValueError, match="models"):
        review(root, revision, original.name, 2, tmp_path)
    (tmp_path / "heb.traineddata").write_bytes(b"changed")
    with pytest.raises(ValueError, match="changed"):
        models(tmp_path)
    assert not list((root / "INTERNAL").glob("ocr-proposal-*"))


@pytest.mark.skipif(not os.getenv("UNI_OCR_MODELS"), reason="Requires pinned Hebrew OCR weights")
def test_local_hebrew_image_only_page(tmp_path, monkeypatch):
    modeldir = Path(os.environ["UNI_OCR_MODELS"]).resolve()
    font = Path(os.environ.get("UNI_OCR_FONT", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"))
    root, original, revision = sample(tmp_path, font)
    before = {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    monkeypatch.setattr(ocr_window, "PYTHON", Path(sys.executable))
    monkeypatch.setattr(ocr_window, "DATA", modeldir)
    result = ocr_window.run_page(root, revision, original.name, 2, False)
    assert "שלום עולם מבחן מערכות הפעלה" in result, result
    assert "original page 2" in result and "Unverified OCR" in result
    assert len(list((root / "INTERNAL").glob("ocr-proposal-*"))) == 1
    assert all(p.read_bytes() == data for p, data in before.items())
    pdf = root / "UPLOAD_TO_CHATGPT/course_original_visuals.pdf"
    pdf.write_bytes(b"changed")
    with pytest.raises(ValueError, match="changed"):
        review(root, revision, original.name, 2, modeldir)


@pytest.mark.skipif(not os.getenv("UNI_OCR_MODELS"), reason="Requires pinned Hebrew OCR weights")
def test_explicit_manual_review_with_only_the_bound_original(tmp_path, monkeypatch):
    modeldir = Path(os.environ["UNI_OCR_MODELS"]).resolve()
    font = Path(os.environ.get("UNI_OCR_FONT", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"))
    root, original, _ = sample(tmp_path, font)
    for path in (root / "UPLOAD_TO_CHATGPT").glob("course_original_visuals.*"):
        path.unlink()
    revision, _ = refresh(root)
    monkeypatch.setattr(ocr_window, "PYTHON", Path(sys.executable))
    monkeypatch.setattr(ocr_window, "DATA", modeldir)
    result = ocr_window.run_page(root, revision, original.name, 2, True)
    assert "שלום עולם מבחן מערכות הפעלה" in result
    original.write_bytes(b"replaced")
    with pytest.raises(ValueError, match="PDF changed"):
        review(root, revision, original.name, 2, modeldir, manual=True)
