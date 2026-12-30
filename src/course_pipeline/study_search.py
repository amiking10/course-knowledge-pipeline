"""Local source excerpts for the study desk, independent of optional ML packages."""
from contextlib import closing, contextmanager
import json
import re
import sqlite3

from .core import Store, search_rows
from .glossary import BY_WORD, PREFIXED, matches
from .pdf_bundle import page_offsets
from .prepared_retrieval import _excerpt
from .retrieval import search_terms
from .saved_courses import archive_identity, import_saved_text


def phrases(query, glossary):
    query = search_terms(query.strip()).casefold()
    if not re.search(r"\w", query):
        return []
    if len(query) > 500:
        raise ValueError("Search with a few keywords or a shorter question.")
    found = matches(query) | {m[1].casefold() for m in PREFIXED.finditer(query)}
    phrases = [query]
    for term in sorted(found):
        phrases.extend(v.casefold() for v in glossary.get(BY_WORD[term][0], []))
    phrases.extend(re.findall(r"\w+", query))
    return list(dict.fromkeys(phrases))


class PageFinder:
    """Read a closed snapshot on demand. Index export-only text in memory once."""
    def __init__(self, course, revision, study):
        self.course, self.revision = course, revision
        self.documents = {d["path"]: d for d in study["documents"]}
        self.glossary = study["glossary"]
        self.archive = None

    def close(self):
        if self.archive is not None:
            self.archive.conn.close()
            self.archive = None

    def _offsets(self):
        # An older desk can stay open while a newer upload is being built.
        # Never reuse its offsets with a different combined PDF.
        pdf = self.course / "UPLOAD_TO_CHATGPT/course_original_visuals.pdf"
        mapping = pdf.with_suffix(".manifest.json")
        if not all("source_id" in doc for doc in self.documents.values()):
            return {}
        try:
            if all(f.is_file() and f.resolve() == f for f in (pdf, mapping)):
                return page_offsets(json.loads(mapping.read_text(encoding="utf-8")), self.documents.values())
        except (OSError, ValueError):
            pass  # The saved text still has original-page citations.
        return {}

    @contextmanager
    def connection(self):
        if self.revision == self.course / "INTERNAL":
            db = self.revision / "course.sqlite3"
        else:
            db = self.revision / "backup/course.sqlite3"
            report = json.loads((self.revision / "refresh.json").read_text(encoding="utf-8"))
            if report["source"] == "archived Markdown":
                if self.archive is None:
                    upload = self.course / "UPLOAD_TO_CHATGPT"
                    if report.get("archive_sha256") != archive_identity(upload):
                        raise ValueError("The export changed or needs a new saved-course refresh.")
                    cache = Store(":memory:")
                    try:
                        import_saved_text(upload, cache)
                        if report["archive_sha256"] != archive_identity(upload):
                            raise ValueError("The export changed during search. Refresh saved courses.")
                    except Exception:
                        cache.conn.close()
                        raise
                    self.archive = cache
                yield self.archive.conn
                return
        if not db.is_file() or db.resolve() != db or db.is_symlink():
            raise ValueError("Missing saved database. Refresh saved courses and reopen Study.")
        with closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)) as conn:
            conn.row_factory = sqlite3.Row
            yield conn

    def search(self, query, limit=12):
        terms = phrases(query, self.glossary)
        if not terms or limit < 1:
            return []
        with self.connection() as conn:
            rows = search_rows(conn, terms, limit)
        offsets = self._offsets()
        hits = []
        for row in rows:
            source = row["relative_path"]
            doc = self.documents.get(source)
            if (not doc or doc["sha256"] != row["sha256"]
                    or doc.get("source_id", row["source_id"]) != row["source_id"]
                    or not 1 <= row["page_no"] <= doc["pages"]):
                raise ValueError("Page belongs to a different course revision. Reopen Study.")
            body = row["body"]
            folded = body.casefold()
            focus = next((t for t in terms if t in folded), query)
            flags = json.loads(row["flags"])
            if row["page_no"] in doc.get("review_pages", []):
                flags.insert(0, "check_original_visual")
            hits.append(dict(source=source, page=row["page_no"], excerpt=_excerpt(body, focus),
                             merged_page=offsets[source] + row["page_no"] if source in offsets else None,
                             flags=flags))
        return hits


def citation(hit):
    lines = [f'{hit["source"]} • original page {hit["page"]}',
             "Unverified extracted text. Check formulas and figures in the original."]
    if hit.get("merged_page"):
        lines.insert(1, f'course_original_visuals.pdf • mapped page {hit["merged_page"]}')
    if hit["flags"]:
        lines.append("Review flags: " + ", ".join(hit["flags"]))
    return "\n".join(lines) + "\n\n" + hit["excerpt"]
