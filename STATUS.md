# UNI-VERSE status

- Product version: `0.12.0` (from `pyproject.toml` at the audited main baseline `334de44`). Local Windows/Python prototype that exports page-linked source Markdown, study indexes, visual PDFs and project instructions. No hosted chatbot or automatic Project upload.
- Existing verification: pytest on Linux/Windows (Python 3.11/3.12), Windows PowerShell checks, and real Docling smoke stages on Linux/Windows in `.github/workflows/ci.yml`.
- Data boundary: source folders and generated course data remain local; `UPLOAD_TO_CHATGPT` and `INTERNAL` serve distinct purposes. Passing export validation is package integrity, not verified semantic content quality.
- Read `NEXT.md` for open work and `docs/RELEASE_CHECKLIST.md` for product release gates. The main branch is the baseline for this change; preserve any separate feature branch changes.
