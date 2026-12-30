"""Explicit Hebrew + English review for one PDF page. Never part of a course build."""
from contextlib import closing
import json
from pathlib import Path
import tempfile
from urllib.request import urlopen

from .core import hash_file
from .pdf_bundle import page_offsets
from .project_updates import regular, read
from .study_search import PageFinder

MODEL_REVISION = "88169441a5a6de8aa40939d709b3db1ab4270774"
MODELS = {
    "heb": "11f9e43ab227f786352a50f75c94c2e9906f1baba86d93276da19da7ce0904db",
    "eng": "7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2",
}


def models(directory, *, download=False):
    """Fixed public model URLs only. The request never includes course content."""
    for lang, expected in MODELS.items():
        path = directory / f"{lang}.traineddata"
        if path.exists() and hash_file(regular(path)) == expected:
            continue
        if not download:
            raise ValueError("OCR models are missing or changed. Use Set up OCR.")
        directory.mkdir(parents=True, exist_ok=True)
        if directory.resolve() != directory.absolute():
            raise ValueError("Choose a local, unlinked model directory.")
        url = f"https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/{MODEL_REVISION}/{path.name}"
        with tempfile.TemporaryDirectory(dir=directory) as tmp:
            staged = Path(tmp) / path.name
            with urlopen(url, timeout=45) as response:
                staged.write_bytes(response.read(5_000_000))
            if hash_file(staged) != expected:
                raise ValueError(f"Could not verify {path.name}. No model installed.")
            staged.replace(path)
    return str(directory.resolve())


def review(course, revision, source, number, directory, *, manual=False):
    import pymupdf
    private = course / "INTERNAL"
    if private.resolve() != private or (revision != private and revision.parent != private):
        raise ValueError("Choose a local study revision in this course.")
    study = read(revision / "STUDY_MAP.json")
    doc = next((d for d in study["documents"] if d["path"] == source), None)
    if not doc or not source.lower().endswith(".pdf") or not 1 <= number <= doc["pages"]:
        raise ValueError("Choose a PDF and a valid original page.")
    if not manual and number not in doc.get("review_pages", []):
        raise ValueError("Select a flagged page or mark this page for review.")
    tessdata = models(directory)
    with closing(PageFinder(course, revision, study)) as finder, finder.connection() as conn:
        row = conn.execute("""SELECT p.body,p.flags FROM pages p JOIN sources s ON s.source_id=p.source_id
             WHERE s.state='active' AND s.relative_path=? AND s.sha256=? AND s.last_parsed_hash=s.sha256
             AND p.page_no=?""", (source, doc["sha256"], number)).fetchone()
        if row is None:
            raise ValueError("Page has changed. Refresh the course.")
        package = read(revision / ("verification.json" if revision == private else "refresh.json")).get("project_package")
        archive = course / "UPLOAD_TO_CHATGPT/course_original_visuals.pdf"
        if package and archive.name in package["files"]:
            path = regular(archive)
            mapping = regular(path.with_suffix(".manifest.json"))
            fingerprints = package["files"]
            if hash_file(mapping) != fingerprints.get(mapping.name):
                raise ValueError("The visual map changed. Refresh the course.")
            index = read(mapping)
            at = page_offsets(index, study["documents"])[source] + number
            expected, count = fingerprints.get(path.name), index["total_pages"]
        else:
            bound = conn.execute("SELECT value FROM course_metadata WHERE key='source_root'").fetchone()
            if not bound:
                raise ValueError("No verified visual archive or original available.")
            root = Path(bound[0])
            if not root.is_absolute() or root.resolve() != root or ".." in Path(source).parts:
                raise ValueError("Invalid original directory.")
            path = root / source
            if not path.is_relative_to(root):
                raise ValueError("Invalid original path.")
            path = regular(path)
            at, expected, count = number, doc["sha256"], doc["pages"]
    if hash_file(path) != expected:
        raise ValueError("PDF changed. Review the matching saved revision.")
    with pymupdf.open(path) as pdf:
        if len(pdf) != count:
            raise ValueError("PDF page count mismatch.")
        page = pdf[at - 1]
        scale = min(3.0, 4200 / max(page.rect.width, page.rect.height))
        pix = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), colorspace=pymupdf.csRGB, alpha=False)
        raw = pix.pdfocr_tobytes(language="heb+eng", tessdata=tessdata)
        with pymupdf.open("pdf", raw) as ocr:
            result = ocr[0].get_text().strip()
    if not result or hash_file(path) != expected:
        raise ValueError("No readable text or the PDF changed. Check the original.")
    proposal = dict(status="unverified_hebrew_ocr", source=source, source_sha256=doc["sha256"],
                    page=number, flags=json.loads(row["flags"]), manual=manual, text=result,
                    model_revision=MODEL_REVISION)
    with tempfile.NamedTemporaryFile("w", dir=private, prefix="ocr-proposal-", suffix=".json",
                                     encoding="utf-8", delete=False) as out:
        json.dump(proposal, out, ensure_ascii=False, indent=2)
    return dict(proposal, file=out.name, previous=row["body"])


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("course", type=Path)
    ap.add_argument("revision", type=Path)
    ap.add_argument("models", type=Path)
    ap.add_argument("page", type=int)
    ap.add_argument("source")
    ap.add_argument("--manual", action="store_true")
    args = ap.parse_args()
    print(json.dumps(review(args.course, args.revision, args.source, args.page, args.models, manual=args.manual)))
