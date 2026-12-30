# Study and recovery

## Pick the right action

| Desktop action | Reads | Result |
|---|---|---|
| Refresh saved courses | Saved database or complete prior export | Adds a private study revision per course. No parser, no network, no original document access. |
| Prepare with Use saved text only | Database plus unchanged originals | Rechecks hashes and can rebuild the original visual archive. Stops if the cache is incomplete. |
| Prepare with saved text off | Original course folder | Processes pending sources. Keep the previous installation and database. |
| Study | One saved course with a study map | Opens the latest local study revision. |

The saved-course action accepts a previous installation, data folder, courses folder, course folder or its UPLOAD_TO_CHATGPT folder. It works with standard Python 3.11/3.12 and Tk. The portable Windows ZIP includes Python. The source version can offer installation. Close other writers before updating. The previous upload should already match the ChatGPT Project.

## Manage Project updates

**My courses** lists saved courses in the selected folder. The counts and status use local reports. **Check Project updates** recalculates file fingerprints and stops if the package has changed since it was prepared. **Refresh saved text** creates a new study revision for one course. Use it for older versions or after an advanced build. A database without an upload folder supports studying only.

The first comparison has no knowledge of the remote Project. If the Project already contains all files from the unchanged original upload folder, confirm that when asked. The app then compares the refreshed index with the old index and lists the instructions separately. If unsure, review all managed files. After a manual upload, **Record as uploaded** stores the course name, time, file names and SHA-256 fingerprints in `INTERNAL/last-confirmed-upload.json`. This is a local assertion. It does not contact ChatGPT. Recheck the actual Project if someone changed its sources independently.

| Action | What to do |
|---|---|
| Check | Review against the Project. A full preparation includes every managed source. |
| Add or Replace | Upload the listed files from the new update folder and remove superseded versions manually. |
| Review removal | A previously confirmed source is absent from this package. Verify it belongs to this course before removing an outdated Project copy. |
| Check or Update settings | Copy the instructions into Project settings. Preserve personal preferences. |

**Prepare update folder** creates a fresh `INTERNAL/project-update-*` directory with only public source copies. Use only that directory's contents. Never upload its parent. The folder excludes private notes, databases, settings and backups. No files are deleted. A changed page can affect later bundles. Differences are measured by file bytes. A different PDF library or an older export may produce a one-time replacement even if the lecture text is unchanged.

### Safety and recovery

Each successful refresh adds an INTERNAL/study-<timestamp> folder to the selected course. The backup subfolder holds the previous public index, manifest and local Project instructions when available, plus a consistent SQLite backup when a database exists. Allow disk space for these copies. The original database, upload, source files and learning history stay in place. A failed course does not prevent another course from completing.

A database refresh checks SQLite integrity, source states, page continuity and, when an upload is present, the manifest and exported text. An export-only refresh checks the manifest, source IDs and page sequences. It can only check the archived text. It cannot validate that text against originals, restore missing content or prove visual accuracy. A manifest, index or knowledge summary alone is insufficient. If a course is skipped, keep both copies, locate its matching complete package or database and retry. A mismatch never triggers a fallback parse. Native multi-part pages can be reassembled when every numbered piece is present in order with matching IDs and totals. Missing, repeated or inconsistent pieces stop that course.

Only COURSE_INDEX.md from the new revision belongs in an existing Project's sources. Keep PROJECT_INSTRUCTIONS.md in the settings field. Copy custom course preferences separately. To revert, use the previous public index and saved instruction text. Refresh does not change ChatGPT automatically. To add new files later, use the old working data folder with the new application as described in the README.

The regular desktop update works on a separate database. If parsing or verification fails, the verified version stays in place. Retry with the same source folder and backend. The app checks the previous database fingerprint, rescans for changes and can reuse completed conversions in the private `retry-*.sqlite3` file. Never upload a retry file or rename it into the active database. A successful update moves the previous database into `INTERNAL/before-update-*` and previous outputs into `INTERNAL/previous-*`. The app rolls back failed file moves. These protections apply to the desktop workflow. They do not make a multi-file publication immune to a power failure. Close other writers, keep backups and allow enough space for both versions.

### Find an original page

In **Study**, double-click a topic or open **Search pages** and type a few English or Hebrew keywords. Press Enter to see up to 12 candidate pages. Select a row to preview up to 600 characters and use **Copy cited excerpt** to copy the displayed text and its source. Check the original page for equations, diagrams and context. No search hits can also mean that extraction missed the text.

Search uses local SQLite full-text search and course-specific vocabulary. It opens a saved database read-only. With only a Markdown export, it checks saved file fingerprints and builds an in-memory index on first use. If the export changed, or the study revision predates those fingerprints, refresh the saved course again. No model, internet connection or original document is required.

When the combined PDF and a matching page map are available, excerpts also show the mapped page in `course_original_visuals.pdf`. The saved-course refresh checks the map's source identities, order, lengths and contiguous ranges against the saved documents. It hashes the combined file for change detection without parsing it. If the map is inconsistent, retain the previous version and restore the matching map before refreshing. The full desktop builder also checks the combined PDF page count. These checks do not establish visual fidelity.

## Study

| Goal | Steps |
|---|---|
| Get an explanation or a task | Select a topic and one of Teach, Practice, Homework, Exam, Review, Quick or Explain. Use **Copy study prompt** and paste it into the corresponding Project. |
| Practise a specific item | Filter **Questions** by paper, number or topic. Check the suggested topic and click **Practice & track**. The clipboard receives a source reference and a request to withhold the solution. |
| Pick the next exercise | Click **Next practice**. The app considers unresolved exercises, review dates, checked prerequisites and exam appearances. If there is no matching question, the request asks for a clearly labelled new problem. |
| Review a mistake | In **History**, use **Unresolved only** and **Practise again**. **Undo last attempt** excludes the most recent record while keeping it locally. |
| Plan the week | Enter the exam date and daily minutes in **Exam plan**, then **Save**. The schedule prioritizes the earliest outstanding difficulties. |
| Inspect a topic link | Use **Map** and **Follow link**. Check the cited source before adding a prerequisite under **Outline & links**. Remove a checked connection from **Map** if needed. |

A successful attempt on a different paper cannot clear an outstanding exercise. File identity, page and question number tie the attempt to a particular version. If the paper changes, the previous attempt stays in History and is excluded from current practice and scheduling. A general topic report has no associated exercise. Hints and difficulty levels follow simple rules based on the recorded attempts.

Choose a topic and a mode, copy the request to the matching Project, then record the result yourself. Use Independent only if you could solve it without help. Hint, Incorrect and Viewed schedule a retry tomorrow. Correct independent attempts on distinct days extend the interval to 2, 5, 10, 21 and 45 days. These are simple scheduling rules. No mastery probability or automatic grading is inferred. No provider is contacted.

The plan uses ten-minute blocks, prioritizes due difficulty and exam appearances, schedules first reviews before additional repetitions, and reports topics outside capacity. It excludes exam day and topics due after the exam. Rebuild after a new attempt. Topic detection can be noisy, so review the plan. **Copy progress** shares self-reported results for up to twelve topics. Both progress and study prompts omit private notes by default. To include them once, check **Include notes in next copy**. It resets whenever you copy through a button. Review the clipboard before sharing. Keep INTERNAL/learning.sqlite3 private. No ChatGPT history is read.

Question labels, subparts, point values and question-to-solution links are automatic candidates. The engine uses page order, numbered labels and matching filenames within one folder or corresponding Questions and Solutions folders. It keeps years and sessions distinct. Repeated labels, missing figures and ambiguous OCR need review. Exam file counts measure mentions across files identified by name, not future exam odds. Last questions may include trailing material. Confirm against the original page before using a solution.

The outline uses Markdown levels and short first lines as page labels. Bilingual search hints come from a small built-in vocabulary, activated by occurrences in that course. Translation hints are navigation metadata. Topic co-occurrence does not establish a dependency. Only enter checked links after reading the cited page. Loops are rejected. Changed source hashes invalidate affected links. Copy study prompt includes the selected topic's checked prerequisites. The local map keeps the full result when the compact Markdown navigation is abbreviated.

## Evaluation

Use the existing benchmark command with a reviewed question dataset. Flat expected pages count individually for Recall@K and complete coverage. Hit@K and MRR still measure the first acceptable match. For alternative pages supply required_groups instead, for example

```json
[{"question":"Where are the assumptions and derivation?","required_groups":[[{"source":"lecture.pdf","page":3}],[{"source":"lecture.pdf","page":4},{"source":"tutorial.pdf","page":8}]]}]
```

This requires page 3 plus either page 4 or tutorial page 8. Recall is averaged across cases. Excerpt characters are a size diagnostic. They do not measure tokens billed or ChatGPT retrieval quality. The optional benchmark --semantic flag uses the semantic extra and may download the requested sentence-transformer model. Model loading and cache costs differ between engines. Compare page coverage before comparing timing.

## Optional single-page Hebrew OCR

1. Open **Study → OCR → Set up OCR**. Confirm the one-time download of PyMuPDF into a separate `.ocr-env` and Hebrew and English Tesseract models into `data/ocr-models`. The app verifies both model hashes. Setup sends no course files.
2. Select a PDF and a flagged original page, or type a page and confirm manual review. Click **Review page**. Only this page is rendered. The worker uses the fingerprinted visual archive and page map, or a matching original bound to the database if the saved package never contained an archive. Changes to a recorded PDF stop review.
3. Compare the saved extraction and proposal against the original. Check formulas, direction, tables and diagrams. The proposal is labelled unverified and saved separately in `INTERNAL/ocr-proposal-*.json`. It cannot change a source, the saved extraction or the upload.

A review flag can indicate missing text, an extraction warning or a substantially more detailed secondary extraction. The extra comparison uses saved text only. A visual check remains essential even on unflagged pages. OCR is intended for text and cannot reliably recover diagram structure. Keep all private files local.

### Experimental Docling plugin for developers

For an advanced, explicit review only, install the hebrew-review extra in a separate environment. Docling and its third-party OCR plugin can download model weights. This path never runs from the saved-text or study actions.

```powershell
python -m course_pipeline.hebrew_review data/courses/Demo "Lecture 1.pdf" 4
```

The command checks the source hash, binding and flagged page before rendering one PNG locally. It writes a separate unverified JSON proposal in INTERNAL. Check signs, formulas, table direction and reading order against the original. The proposal is never merged into the course or uploaded automatically.
