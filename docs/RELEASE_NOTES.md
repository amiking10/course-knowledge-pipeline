# 1.0.0rc2 — updates for the app and saved courses

Open **Updates** for the installed version, course refresh results and outstanding Project checks. **Project setup** connects a dedicated folder or prepares a manual handoff. All seven study modes and the current study guide travel in COURSE_INDEX.md. **Study → Advanced** adds semantic search, formula recovery and PDF audit. OCR models download automatically with first processing.

## Publishing a stable build

Keep the version in pyproject.toml and src/course_pipeline/__init__.py identical. Update the catalogue in learner.MODES or project_instructions.study_guide when adding study activities. Run the tests. A maintainer can publish a reviewed commit by pushing its matching stable vMAJOR.MINOR.PATCH tag. The Windows workflow tests the tag, runtime, archive, OCR and synthetic course before creating a GitHub release. Only stable release assets go to installed clients. Branch pushes and release candidates do not roll out.

# 1.0.0rc1 — portable Windows desktop candidate

The following milestones are grouped in one candidate. They are not separate release tags.

| Milestone | Available in this build |
|---|---|
| 0.17 | Seven study modes with page references and a local clipboard handoff |
| 0.18 | Exam and homework filters, point values, subparts and candidate solution locations |
| 0.19 | Local topic and exercise history, unresolved items and undo |
| 0.20 | Adaptive practice, checked prerequisite order and saved review budgets |
| 0.21 | Interactive topic map with cited relationships, separate suggestions and reversible checked links |
| 0.22 | Opt-in Hebrew and English OCR on a single page with a private proposal |

The x64 ZIP includes a Python runtime and Tk. Saved-course refresh and study need no system Python or model downloads. Use [the saved-course guide](STUDY.md) to upgrade without parsing. The course parser revision and source database schema remain unchanged. The separate private learning database gains additional tables when used.

The index flags potential omissions in alternative saved extractions. Search recognizes additional scheduling acronyms. Search and question matching remain fallible. No automatic grading, chat history access, Project sync or public release is implied. The optional Docling Hebrew plugin is separate from the tested desktop OCR engine.

# 0.16.0 — My courses and manual Project updates

- Browse saved packages, study one course or refresh its saved text. Compare public files with the last manually confirmed upload. Prepare a separate folder of source changes and review removals and settings separately.
- Verify the local package again before staging or recording an upload. Avoid random PDF trailer IDs on repeat builds. No external calls, automatic deletions, parser revision changes or database migrations.
- Earlier installations can use **Refresh saved courses** without reprocessing documents. See [Manage Project updates](STUDY.md#manage-project-updates).

# 0.15.1 — saved-page search and recoverable desktop updates

- Find page excerpts in English or Hebrew with local SQLite search. Copy one excerpt with its source, original page and review flags. Private notes require a one-time opt-in for copying.
- Keep the active database and upload together when a desktop update fails. Retry completed work against the same database, source root and backend. Clear unrelated upload controls when switching to a saved course.
- Reassemble long pages split across complete native Markdown bundles. Validate piece order and identity. Check archive fingerprints on first search.
- Validate each PDF's identity, original length and exact range in the combined archive. Show both page numbers in local search when a matching map is available.
- The parser revision and database schema remain unchanged. See [Study and recovery](STUDY.md).

# 0.15.0 — saved courses and study desk

- Refresh multiple saved courses without running PDF, Office or OCR parsers. Keep backups and stage separate outputs. No change to the source database schema or parser revision.
- Find topics using course-backed bilingual hints, headings, possible exam links and page references.
- Record self-assessments and checked prerequisites locally, build a capacity-limited plan and copy mode-specific requests to ChatGPT.
- Measure evidence coverage alongside Hit@K and MRR. The semantic benchmark and flagged-page Hebrew OCR proposal require separate opt-in extras.
- See [Study and recovery](STUDY.md) for upgrade options and limits.

# 0.14.0 — Windows course builder

- Open `START_UNIVERSE.cmd` from a complete extracted ZIP or Git checkout. Select a folder, run initial setup, prepare or refresh a course, inspect the quality report, open the upload folder and copy the Project instructions.
- Added a saved-text mode that checks a temporary database snapshot without running document conversion. A cache mismatch stops publication.
- The GUI stages output privately and runs the same strict export verification as the CLI. A failed check leaves the previous upload in place. The active parser revision and database schema are unchanged.
- Existing PowerShell commands remain available for advanced options. The desktop workflow never starts external AI recovery or synchronizes ChatGPT Projects.
- Automated checks include a real Tk window on Windows and a generated PDF workflow. A first-time user test on a clean Windows installation remains a separate release check.

# 0.13.0 — development update, 2026-12-30

- Compact uploads retain source bundles and group index matches by page range. Use `-WithKnowledge` for the previous full layout. Review updated citation instructions before replacing Project sources.
- Local search handles mixed Hebrew and English terms, selects excerpts around matches and shares ranking code across callers. Local timings and file sizes do not establish ChatGPT token or latency savings.
- The Windows runner removes a redundant scan. Parse reports count reused documents and scans avoid rewriting unchanged records. Missing parser metadata or absent cached pages trigger processing.
- Existing databases work without migration. Follow [the refresh instructions](../README.md#8-add-a-lecture-or-refresh-a-course) with the same backend. Scheduled tasks can now specify their backend. New registrations default to hybrid. Existing tasks are unchanged.
- Production release approval remains subject to the [release checklist](RELEASE_CHECKLIST.md).

# Pre-freeze repository cleanup — 2026-11-21

**Target:** reliable first-time Windows onboarding for a local UNI-VERSE CLI + manual ChatGPT Projects export; not a hosted product. Freeze status: pending exact-commit CI and a clean-machine, real-course acceptance test.

- Replaced a sprawling README with a single beginner path from Git/Python installation through cloning, parser setup, source-file placement, package generation, ChatGPT Project instructions and refresh.
- Added `scripts/setup_windows.ps1` to create the virtual environment, install Docling and dependencies, check the import and run a real parser smoke test; it fails visibly on errors.
- Added a guard against using this Git checkout itself as the source folder, preventing accidental inclusion of private course data in the repository.
- Standardized **one** generated per-course `INTERNAL/PROJECT_INSTRUCTIONS.md` as the only supported ChatGPT Project Instructions content, and removed the superseded static `docs/CHATGPT_PROJECT_INSTRUCTIONS.md`.
- Moved 29 historic validation/release/phase files into `docs/history/` without changing their content; see `docs/HISTORY.md`. The current architecture, setup, troubleshooting and release checklist remain at the top of `docs/`.
- Updated the architecture, AI integration guide, Windows CI PowerShell syntax checks and onboarding regression tests.
- Maintained a non-destructive approach to executable experimental modules, migration tools and database formats. The public release remains unapproved pending validation; do not conflate the passing package gate with correctness of PDF formulas/diagrams.

---

# UNI-VERSE v0.12.0 — Local alpha release hardening

**Scope:** Local-first CLI and AI-ready course export. Not a hosted web application or certified AI tutoring product.

- Rewrote README as a product overview, quickstart, real workflow, exported-file upload guide, architecture and honest limitations.
- Added a copy-ready set of ChatGPT Project instructions and expanded AI integration / architecture / data model guides.
- Added a non-mutating **verify-export** CLI gate that checks the local manifest against active parsed SQLite sources, original-page Markdown headings, visual PDF archive and mapping, and reports unresolved QA warnings.
- The end-to-end PowerShell script now runs export validation and exits on an incomplete package.
- Added automated regression coverage for valid packages, missing source-page text, stale sources, corrupted manifests, missing visual archive and incorrect archive page mapping.
- Updated Git ignore rules for course documents, credentials and SQLite journal files.
- Added a P0 demo / P1 private alpha / P2 public launch readiness checklist.

**Validation status:** Synthetic and CI tests verify code behavior. External student UX, ChatGPT Project end-to-end answer accuracy and visual formula/diagram fidelity remain unverified. This release is not production-certified.

**Repository:** The proposed consolidated integration into main is PR #18. The older sections below are archived historical records; they do not describe the current implementation accurately.

---

# v0.3 local diagnostic release

## Functionality
- Register and track PDF/PPTX/DOCX originals locally, detect changes with SHA-256.
- Parse with Docling when installed; PyMuPDF is an explicitly labelled PDF-only diagnostic fallback.
- Flag potential extraction issues, render visual pages for review.
- Create manually reviewable page-linked enrichment records and optional vision drafts; only reviewed notes can enter exports.
- Find text using FTS5, character n-gram TF-IDF ranking, or optional cached multilingual embeddings.
- Export compact Markdown bundles and a source manifest for ChatGPT Projects.
- Benchmark page retrieval using an independently curated expected-source/page dataset.
- Incrementally reparse new/modified/changed-backend files, exclude stale pages from exports.
- Optional Windows Task Scheduler registration for a daily local incremental run (requires an explicit user command).

## Validated results on six uploaded PDFs
- Six PDF documents, 214 total pages (diagnostic parser only).
- Seven heuristically flagged events; their presence is not a measured error rate.
- 18 tests passed, one real-Docling smoke test skipped locally including the actual six-PDF integration test.
- 22 unreviewed retrieval candidates: hit@5 12/22, MRR 0.333 on final test.
- Two Markdown bundles plus an inventory, JSON manifest and 214-page bookmarked original PDF archive.

## Unresolved production blockers
- Docling installation/execution unavailable in current runtime.
- Hebrew RTL extraction from the diagnostic backend demonstrably mishandles ordering.
- Visual understanding, equation transcription and semantic grounding require human validation.
- Vision calls not run; only the validated adapter and manual review schema are shipped.
- Real ChatGPT Project Q&A not evaluated, only the export format.
- GitHub branch currently contains earlier scaffolding; this local release archive must be synchronized to complete the PR.

## Remote validation
GitHub CI matrix runs on Windows/Linux with Python 3.11/3.12; a dedicated Docling smoke job checks synthetic page provenance. Do not equate synthetic parser validation with the six real lecture PDFs.
