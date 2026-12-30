"""Opt-in OCR of one flagged page into an isolated review proposal."""
from __future__ import annotations

from contextlib import closing
from pathlib import Path
import argparse
import json
import sqlite3
import tempfile

from .core import hash_file


def _recognize(image):
    try:
        from docling.datamodel.base_models import InputFormat
        from docling.datamodel.pipeline_options import OcrMode, PdfPipelineOptions
        from docling.document_converter import DocumentConverter, ImageFormatOption
        from docling_hebrew_ocr import HebrewOcrOptions
    except ImportError as exc:
        raise RuntimeError("Install the optional hebrew-review extra in a separate environment.") from exc
    opts = PdfPipelineOptions()
    opts.allow_external_plugins = True
    opts.do_ocr = True
    opts.ocr_options = HebrewOcrOptions(mode=OcrMode.FULL_PAGE)
    engine = DocumentConverter(format_options={InputFormat.IMAGE: ImageFormatOption(pipeline_options=opts)})
    return engine.convert(str(image)).document.export_to_markdown()


def propose(course, relative_path, number, *, recognize=_recognize):
    """No automatic replacement, reindexing or upload. One PNG is passed to the engine."""
    import pymupdf
    private = Path(course).resolve() / "INTERNAL"
    db = private / "course.sqlite3"
    if db.resolve() != db or not db.is_file():
        raise ValueError("Select a saved course with a local database.")
    with closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)) as conn:
        bound = conn.execute("SELECT value FROM course_metadata WHERE key='source_root'").fetchone()
        row = conn.execute("""SELECT s.sha256,p.flags,s.source_id FROM sources s JOIN pages p
                           ON s.source_id=p.source_id WHERE s.state='active' AND s.relative_path=?
                           AND s.last_parsed_hash=s.sha256 AND p.page_no=?""",
                           (relative_path, number)).fetchone()
    if not bound or not row or number < 1 or not json.loads(row[1]):
        raise ValueError("Choose one flagged PDF page in a bound course.")
    root = Path(bound[0]).resolve()
    source = (root / relative_path).resolve()
    if (not source.is_relative_to(root) or source.suffix.lower() != ".pdf"
            or not source.is_file() or hash_file(source) != row[0]):
        raise ValueError("The original PDF is missing or changed.")
    with tempfile.TemporaryDirectory(dir=private) as temp:
        image = Path(temp) / "page.png"
        with pymupdf.open(source) as doc:
            if number > len(doc):
                raise ValueError("Page number exceeds the original PDF.")
            doc[number-1].get_pixmap(dpi=180, alpha=False).save(str(image))
        result = recognize(image)
        if not result.strip() or hash_file(source) != row[0]:
            raise ValueError("Empty OCR result or original PDF changed during review.")
    proposal = {"status": "unverified_hebrew_ocr", "source": relative_path, "page": number,
                "source_id": row[2], "source_sha256": row[0], "flags": json.loads(row[1]),
                "text": result}
    with tempfile.NamedTemporaryFile("w", dir=private, prefix="ocr-proposal-", suffix=".json",
                                     encoding="utf-8", delete=False) as out:
        json.dump(proposal, out, ensure_ascii=False, indent=2)
    return Path(out.name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("course", type=Path)
    parser.add_argument("source", help="Exact PDF path from the course manifest")
    parser.add_argument("page", type=int)
    args = parser.parse_args()
    print(propose(args.course, args.source, args.page))
