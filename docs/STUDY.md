# Study and recovery

## Pick the right action

| Desktop action | Reads | Result |
|---|---|---|
| Refresh saved courses | Saved database or complete prior export | Adds a private study revision per course. No parser, no network, no original document access. |
| Prepare with Use saved text only | Database plus unchanged originals | Rechecks hashes and can rebuild the original visual archive. Stops if the cache is incomplete. |
| Prepare with saved text off | Original course folder | Processes pending sources. Keep the previous installation and database. |
| Study | One saved course with a study map | Opens the latest local study revision. |

The saved-course action accepts a previous installation, data folder, courses folder, course folder or its UPLOAD_TO_CHATGPT folder. It works with standard Python 3.11/3.12 and Tk. If Python itself is missing, the Windows launcher offers installation. Close other writers before updating. The previous upload should already match the ChatGPT Project.

### Safety and recovery

Each successful refresh adds an INTERNAL/study-<timestamp> folder to the selected course. The backup subfolder holds the previous public index, manifest and local Project instructions when available, plus a consistent SQLite backup when a database exists. Allow disk space for these copies. The original database, upload, source files and learning history stay in place. A failed course does not prevent another course from completing.

A database refresh checks SQLite integrity, source states, page continuity and, when an upload is present, the manifest and exported text. An export-only refresh checks the manifest, source IDs and page sequences. It can only check the archived text. It cannot validate that text against originals, restore missing content or prove visual accuracy. A manifest, index or knowledge summary alone is insufficient. If a course is skipped, keep both copies, locate its matching complete package or database and retry. A mismatch never triggers a fallback parse. Custom or fragmented bundles may require the original compatible database and export.

Only COURSE_INDEX.md from the new revision belongs in an existing Project's sources. Keep PROJECT_INSTRUCTIONS.md in the settings field. Copy custom course preferences separately. To revert, use the previous public index and saved instruction text. Refresh does not change ChatGPT automatically. To add new files later, use the old working data folder with the new application as described in the README.

The regular desktop update keeps previous outputs in INTERNAL/previous-* and now saves a SQLite snapshot under INTERNAL/before-update-* before updating an existing database. Snapshots are separate from the working database. Repeated updates consume disk space. Do not copy a database while its application is running.

## Study

Choose a topic and a mode, copy the request to the matching Project, then record the result yourself. Use Independent only if you could solve it without help. Hint, Incorrect and Viewed schedule a retry tomorrow. Correct independent attempts on distinct days extend the interval to 2, 5, 10, 21 and 45 days. These are simple scheduling rules. No mastery probability or automatic grading is inferred. No provider is contacted.

The plan uses ten-minute blocks, prioritizes due difficulty and exam appearances, schedules first reviews before additional repetitions, and reports topics outside capacity. It excludes exam day and topics due after the exam. Rebuild after a new attempt. Topic detection can be noisy, so review the plan. Copy progress includes personal notes for up to twelve topics. Only share it deliberately. Keep INTERNAL/learning.sqlite3 private. No ChatGPT history is read.

Question labels, subparts, point values and question-to-solution links are automatic candidates. The engine uses page order, numbered labels and matching filenames within one folder. Repeated labels, missing figures and ambiguous OCR need review. Exam file counts measure mentions across files identified by name, not future exam odds. Last questions may include trailing material. Confirm against the original page before using a solution.

The outline uses Markdown levels and short first lines as page labels. Bilingual search hints come from a small built-in vocabulary, activated by occurrences in that course. Translation hints are navigation metadata. Topic co-occurrence does not establish a dependency. Only enter checked links after reading the cited page. Loops are rejected. Changed source hashes invalidate affected links. Copy study prompt includes the selected topic's checked prerequisites. The local map keeps the full result when the compact Markdown navigation is abbreviated.

## Evaluation

Use the existing benchmark command with a reviewed question dataset. Flat expected pages count individually for Recall@K and complete coverage. Hit@K and MRR still measure the first acceptable match. For alternative pages supply required_groups instead, for example

```json
[{"question":"Where are the assumptions and derivation?","required_groups":[[{"source":"lecture.pdf","page":3}],[{"source":"lecture.pdf","page":4},{"source":"tutorial.pdf","page":8}]]}]
```

This requires page 3 plus either page 4 or tutorial page 8. Recall is averaged across cases. Excerpt characters are a size diagnostic. They do not measure tokens billed or ChatGPT retrieval quality. The optional benchmark --semantic flag uses the semantic extra and may download the requested sentence-transformer model. Model loading and cache costs differ between engines. Compare page coverage before comparing timing.

## Optional single-page Hebrew OCR

For an advanced, explicit review only, install the hebrew-review extra in a separate environment. Docling and its third-party OCR plugin can download model weights. This path never runs from the saved-text or study actions.

```powershell
python -m course_pipeline.hebrew_review data/courses/Demo "Lecture 1.pdf" 4
```

The command checks the source hash, binding and flagged page before rendering one PNG locally. It writes a separate unverified JSON proposal in INTERNAL. Check signs, formulas, table direction and reading order against the original. The proposal is never merged into the course or uploaded automatically.
