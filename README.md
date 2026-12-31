# UNI-VERSE

**Prepare course materials for a ChatGPT Project.** UNI-VERSE builds searchable, page-attributed text, a study guide and a PDF archive on Windows. Use the local study desk or connect a course to a private Project.

**Status** — 1.0.0rc2 desktop release candidate. Live Project validation is pending. Review formulas, figures, tables and mixed Hebrew/English text. Share only materials you have permission to share.

## Set up once per course

1. Extract the Windows ZIP into a short writable path. Open **START_UNIVERSE.cmd**, choose your course folder and click **Prepare or update course**. Internet access is needed for the first parser and OCR model downloads. Check the quality report.
2. Choose **Project setup**. To keep a folder current, choose **Linked folder…** and select a separate empty Google Drive for desktop folder for this course. Confirm copying the public sources, including the PDF archive. The sync provider can upload those files. Never link the program folder or INTERNAL.
3. In a private ChatGPT Project, choose **Add sources → Google Drive** and add that folder link. Allow access if prompted. Alternatively, upload the contents of **Prepare update folder** manually. Check for duplicate older sources before relying on the new files.
4. Choose **Copy instructions** and paste into **Project settings**, preserving any personal preferences. Try asking for a study plan with sources or a practice question. ChatGPT can access linked content on demand. [OpenAI's Project guide](https://help.openai.com/en/articles/10169521-projects-in-chatgpt) explains why linked Drive content is not synced in advance. Confirm that ChatGPT sees the expected guide version in COURSE_INDEX.md.
5. Open **Study** for bilingual search, practice, the topic map, exam planning, progress and OCR. **Advanced** downloads dependencies on first use. Semantic search runs locally. Gemini audit and formula recovery require original PDFs, an API key and confirmation before sending up to three selected pages. Charges may apply. Review the private results before using them.

## Automatic updates

The portable app checks GitHub Releases at launch. A newer stable Windows release is checked against the asset digest, unpacked separately and tested before activation on the next launch. No course paths or content are sent to GitHub. Choose **Updates** to retry, pause updates or return to the original installation. To recover if startup fails, create an empty file named `.releases/paused` in the original installation. Keep starting the original launcher. The shared data folder stays in place.

Each version refreshes the saved study maps, course indexes and proposed instructions once, using saved text. Existing course uploads, notes, history and manual confirmations remain intact. **Refresh saved courses** also remembers earlier locations for future upgrades. Keep the old folders in place. Recheck Project settings when prompted. The app cannot read or overwrite them. Linked folders receive verified changes on launch and after course preparation. External edits and removals require review. Choose **Linked folder…** again to disconnect without deleting any files. Files in a Drive folder are not proof that ChatGPT has read them.

## Get the Windows x64 app

If you already extracted the portable ZIP, double-click **START_UNIVERSE.cmd**. The included runtime opens saved courses without installing Python. After a stable release, get **UNI-VERSE-Windows-x64.zip** from [Releases](https://github.com/amiking10/course-knowledge-pipeline/releases).

For preview builds, sign in to GitHub and open [Portable Windows desktop](https://github.com/amiking10/course-knowledge-pipeline/actions/workflows/windows-portable.yml). Choose a successful run and download **UNI-VERSE-Windows-x64** under **Artifacts**. Extract the enclosed app ZIP too. Artifacts are retained for 30 days. **Code → Download ZIP** contains source files and needs Python.

## Already processed courses?

1. Extract this version into its own folder. Keep the previous installation and close its windows.
2. Double-click **START_UNIVERSE.cmd**. Click **Refresh saved courses** and select the old UNI-VERSE program folder. Selecting its `data/courses` directory or a single saved course also works.
3. In **My courses**, review the file and page counts. Choose **Study selected course** to learn, or **Check Project updates** to compare files. This route uses a saved database or complete export. It never parses originals, looks for new lectures or changes your upload.
4. On first comparison, confirm the original package only if every file in its upload folder already matches the Project. Otherwise review all sources. **Prepare update folder** copies the relevant sources to a new folder. Upload the contents manually and review any old sources listed for removal. Use **Copy instructions** for Project settings and retain personal preferences.
5. Choose **Record as uploaded** only after checking the Project. Future comparisons use that local record. UNI-VERSE has no visibility into changes made inside ChatGPT.

Open **My courses** directly to browse the current installation. **Choose courses folder…** also accepts an older installation. For older packages, use **Refresh saved text** once to enable comparison without parsing. Read the [manual handoff guide](docs/STUDY.md#manage-project-updates) before changing sources.

Use **Study** to reopen the latest batch in the same session. After restarting, select one saved course. Open **Search pages** or double-click a topic to search Hebrew and English keywords locally. **Copy cited excerpt** includes the filename, original page number and extraction warnings. Personal notes are excluded from prompts and progress by default. Read the [study and recovery guide](docs/STUDY.md) for backups and skipped courses.

For a study session, choose **Next practice** or filter **Questions** and select **Practice & track**. Paste the copied request into your course Project and record the outcome locally. **History** lists unresolved work. **Exam plan** saves your daily budget. **Map** shows checked prerequisites separately from suggestions. Under **OCR**, you can opt in to compare one Hebrew or English page with the saved extraction. Results remain private.

## Start here — double-click on Windows

1. Extract the whole portable app as described above. Keep the previous working installation and its data. See [upgrades](#upgrading).
2. Double-click **START_UNIVERSE.cmd** in the extracted folder. Windows may hide the extension. If using a source checkout without the runtime, the launcher can offer to install Python 3.11. You can also install x64 Python 3.11 or 3.12 with Tcl/Tk from [Python.org](https://www.python.org/downloads/windows/).
3. Click **Choose folder…**. Select one course folder outside the Git repository or extracted app. Keep different courses in different folders with distinct names. PDF, DOCX and PPTX files are supported. Only PDFs contribute pages to the original visual archive.
4. Click **Prepare or update course**. Setup and model downloads run automatically on first use. Allow time and disk space for the initial installation. No Git, console input or API key is needed. Keep the window open and avoid running another update simultaneously.
5. Once verified, open **Quality report**, review flagged pages, then **Open upload folder**. Upload its contents to the matching ChatGPT Project. Click **Copy instructions** and paste into that Project's Instructions. ChatGPT upload and replacement are manual.

To add lectures, select the same folder, clear **Use saved text only** and run again. Existing databases default to saved text in the desktop app. Normal mode checks for changes and reuses cached documents. **Use saved text only** explicitly prevents parsing. This mode requires the local database and unchanged originals. Missing, changed or removed files stop the refresh. It can still rebuild the visual PDF from original files.

Use **Install / repair** for setup problems and **Open log** for local details. Keep the log private. Wait for verification before uploading. If a file is locked, close it and retry. The desktop app stages database changes privately. A failed check keeps the last verified course usable. Retry with the same source folder and normal update mode to reuse successful conversions. Previous outputs and database backups consume disk space.

### Upgrading

For a ZIP installation, extract the new version separately. Close both versions and copy the old `data` folder into the fresh installation before opening it. Keep the originals in place. Leave `.venv`, `.ocr-env` and `runtime` behind. Never replace original course materials. For a Git installation, update the existing checkout as described below and double-click the launcher there.

## Advanced installation — Windows PowerShell

The following commands use the main branch of the full source repository. Before the candidate is merged, main can have an earlier feature set. Use Windows PowerShell for the commands below. Linux, WSL and Bash use different paths and command syntax. The graphical route above requires none of these commands.

**You need:** Windows 10/11, PowerShell, Git, **64-bit Python 3.11 or 3.12** (with the `py` launcher), internet access for first-time Python dependencies, and access to ChatGPT Projects for the later study step. The first installation may download large AI/Docling model packages. No API key is required for normal use.

### 1. Install Git and Python

Install [Git for Windows](https://git-scm.com/download/win) and [Python for Windows](https://www.python.org/downloads/windows/). Choose Python **3.11** when possible; ensure the Python launcher is installed. Close and reopen PowerShell after installation.

Check they work:

```powershell
git --version
py -3.11 --version
```

If you installed Python 3.12, use `py -3.12 --version` instead. If the `py` command is missing, fix the Python installation before continuing.

### 2. Clone UNI-VERSE — one time

Open **PowerShell** and run:

```powershell
cd "$HOME\Documents"
git clone https://github.com/amiking10/course-knowledge-pipeline.git
cd course-knowledge-pipeline
```

**Upgrading an existing checkout** — keep your current checkout and its local `data` directory. Check `git status --short` first. Save any local edits before switching branches. From the repository directory run

```powershell
git switch main
git pull --ff-only
```

If you already used the editable Windows setup, continue at [step 8](#8-add-a-lecture-or-refresh-a-course). Keep your SQLite database to reuse previous extractions.

### 3. Install UNI-VERSE — one time

From inside the cloned repository:

```powershell
.\scripts\setup_windows.ps1
```

The setup script creates `.venv`, installs the supported parser and test dependencies, checks the Docling import, and executes a real PDF parsing smoke test. It stops on installation or validation errors rather than silently switching to a weaker parser.

If PowerShell refuses to execute the script because of an organization-managed policy, follow your organization's approved procedure. Do not bypass managed security controls. For Docling DLL/import failures, consult [Windows troubleshooting](docs/WINDOWS_DOCLING_TROUBLESHOOTING.md).

### 4. Put your courses in folders **outside the Git repository**

Example (change the name to your actual course):

```text
C:\Users\YOUR_USERNAME\Documents\University\
  RX_TX\
    Lecture_1.pdf
    Lecture_2.pdf
    Tutorial_1.pdf
  OperatingSystems\
    Week1.pdf
    Week2.pdf
```

You may use nested folders inside each course. Supported source types: **PDF, PPTX, DOCX**. For the most reliable visual preservation, use PDFs. The original PDFs must **not** go inside `course-knowledge-pipeline`, `.venv`, `data`, or the generated `UPLOAD_TO_CHATGPT` folder. Do not upload your private lectures to GitHub. The script does not need any special filenames.

For a new course, simply create a new folder outside the repository and place its PDFs inside. You do **not** need to edit Python code, create a database or copy a template.

### 5. Generate your course package

While PowerShell is in `course-knowledge-pipeline`, run this command, replacing the path with your real course location:

```powershell
.\scripts\run_pipeline.ps1 -SourceDir "$HOME\Documents\University\RX_TX" -Backend hybrid -WithVisualPDF
```

If your files are elsewhere, use an absolute path:

```powershell
.\scripts\run_pipeline.ps1 -SourceDir "D:\University\Signals" -Backend hybrid -WithVisualPDF
```

The recommended `hybrid` backend compares Docling extraction with native PDF text when available. The script shows stage progress and document completion, creates course-scoped files, and runs a strict **package integrity** check. On a repeat run, unchanged documents are usually reused. **Do not confuse completed stage percentages with elapsed time or extraction accuracy.**

If parsing fails, read the terminal error and the troubleshooting section below. Do not upload an incomplete package.

### 6. Locate the two output folders

For a course directory named `RX_TX`:

```text
course-knowledge-pipeline/
  data/
    courses/
      RX_TX/
        UPLOAD_TO_CHATGPT/
          course_sources_001.md
          course_sources_002.md         (if needed)
          INDEX.md
          COURSE_INDEX.md
          COURSE_KNOWLEDGE.md           (only with -WithKnowledge)
          manifest.json
          course_original_visuals.pdf   (with -WithVisualPDF)
          course_original_visuals.manifest.json
        INTERNAL/
          COURSE_KNOWLEDGE.md           (full evidence excerpts)
          COURSE_INDEX.json             (individual page matches)
          PROJECT_INSTRUCTIONS.md       <-- COPY its text to ChatGPT instructions
          QUALITY_REPORT.html           <-- CHECK this before uploading
          course.sqlite3                <-- KEEP LOCAL
          content_audit/
            REVIEW.html
            CONTENT_AUDIT.zip
          stage_reports/
```

**The folder names are deliberate:**

- `UPLOAD_TO_CHATGPT` contains **Project source files**. Upload the generated bundles, indexes and the original visual PDF. The manifest files preserve provenance.
- The Windows course runner keeps repeated evidence excerpts in `INTERNAL` by default. Remove the old `COURSE_KNOWLEDGE.md` from Project sources when refreshing a compact upload. Add `-WithKnowledge` for the previous full upload layout. When switching to compact mode, the runner moves the previous generated copy into `INTERNAL` before verification.
- `COURSE_INDEX.md` groups consecutive pages by source and matching terms. Up to 24 recurring acronyms and function names supplement the general terms. Use the source bundles for evidence even if a term has no index entry.
- `INTERNAL/PROJECT_INSTRUCTIONS.md` is **one copy-ready instruction document**. Open it with Notepad, copy the full text and paste it into the ChatGPT Project's **Instructions** field. **Do not upload it as another source file.**
- `INTERNAL/QUALITY_REPORT.html` identifies suspicious pages. Review formula/diagram issues with the original PDFs before relying on them. `INTERNAL` also holds private caches, the database and logs; never upload the entire folder.

### 7. Create or update your ChatGPT Project

1. In ChatGPT, create a **Project** for your course (e.g., “RX_TX”).
2. Open the Project's **Instructions** setting. Paste the entire content of `INTERNAL/PROJECT_INSTRUCTIONS.md`; replace older instructions rather than appending duplicates.
3. Under Project **Sources/Files**, upload the generated files from `UPLOAD_TO_CHATGPT` (especially **every** `course_sources_*.md` and `course_original_visuals.pdf`). Use the upload limits shown in your account; if you hit a limit, prioritize source bundles and visual PDF, and split/adjust your package if needed.
4. Ask course questions normally, e.g. “Explain Friis noise factor from Lecture 2 and show which terms come from the lecture versus outside knowledge.”

**Important:** ChatGPT may not be able to inspect every visual page automatically. The instructions tell it to distinguish source evidence from AI-reconstructed explanations rather than pretending to have read a missing equation.

### 8. Add a lecture or refresh a course

**The 0.14.0 upgrade does not require a full parse.** Keep the same source folder, backend, course name and database. The default database is `data/courses/<course>/INTERNAL/course.sqlite3`. If you used a custom output or database path, keep that setting too.

1. Put any new lectures in the original course folder and repeat the command from step 5 with the same options. Omit `-WithKnowledge` for the compact package.
2. Check the parse summary. For six cached documents, `Parsed 0 document(s), reused 6, failures 0` means the runner checked file hashes and reused every extraction. It still rebuilds indexes, exports and reports.
3. Review `QUALITY_REPORT.html`, then **replace the previous UNI-VERSE-generated files in that ChatGPT Project** and paste the new `INTERNAL/PROJECT_INSTRUCTIONS.md`. Remove the old `COURSE_KNOWLEDGE.md` from Project sources if absent from the new upload. Keep the originals and local database.

New or modified files and documents with missing extraction data are parsed as needed. A missing database, a different backend or a new parser revision can require processing the entire course. A database bound to a different source directory is rejected. For scheduled updates, use the same `-Backend` as manual runs.

## Quick checks and common problems

| Symptom | What to do |
|---|---|
| `git` or `py` is not recognized | Install Git/Python as in step 1; reopen PowerShell |
| `run_pipeline.ps1` or `.venv` missing | `cd` into the cloned `course-knowledge-pipeline` directory and run setup |
| The course source folder cannot be found | Use its real absolute Windows path, surrounded by quotes |
| Docling import / Windows Application Control error | See [Windows Docling troubleshooting](docs/WINDOWS_DOCLING_TROUBLESHOOTING.md); do not bypass policies |
| `RapidOCR returned empty result!` | Not necessarily fatal: check final parse failures and the quality report |
| Lots of QA warnings on formulas and figures | Open original pages; warnings are review requests, not measured error counts |
| Text-based AI misses a diagram or formula | Supply/check the original PDF page; source evidence outranks a guessed formula |
| ChatGPT still sees older lectures | Remove previous Project uploads and replace them with the refreshed package |
| Course topics or pages appear from another course | Verify each course uses its own input folder, output folder and SQLite database |
| CI passes but a lecture looks wrong | CI tests code and package integrity; it cannot certify extraction accuracy on your lectures |

For optional diagnosis, run:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Your local full course build and a real ChatGPT Project test are **additional** acceptance gates. CI alone is not a release certificate.

## Advanced options — not required for beginners

- **Troubleshoot OCR:** `-Backend hybrid-no-ocr` is an explicit diagnostic choice only for PDFs with selectable text; it can lose text inside pictures or scans. Normal users should keep `-Backend hybrid`.
- **Skip the human-review sample on refresh:** `-SkipContentAudit` reduces optional review rendering, but it does not improve extraction.
- **Optional AI formula recovery:** `-WithAIRecovery` separately sends selected original PDF pages to a Gemini API and needs `GEMINI_API_KEY`; it can incur charges. **Not needed** when you want GPT to reconstruct missing formulas interactively in your ChatGPT Project. [Technical integration details](docs/AI_INTEGRATION.md).
- **Verification:** For the Windows default layout, use `verify-export UPLOAD_TO_CHATGPT --strict-indexes --compact-upload` with the matching database and quality report. Omit `--compact-upload` for full exports. Strict verification still rebuilds and compares the index and all source bundles.
- **Local retrieval:** `benchmark cases.json --k 5` reports hit rate, mean reciprocal rank, index build time and median search time for a reused local index. Cases are a JSON array of objects such as `{"question":"How does sampling work?","expected":[{"source":"lecture.pdf","page":4}]}`. Check expected pages manually. The local search handles mixed Hebrew/English questions and returns contiguous excerpts around matches. A single `grounded-search` invocation still builds its own index.
- **Evaluating a Project:** Compare full and compact uploads in separate Projects with the same questions, model and instructions. Check correct answers, source pages, missing equations and end-to-end response times. Local search timings and Markdown size alone cannot establish ChatGPT latency, answer accuracy or token usage.
- **Advanced CLI:** `python -m course_pipeline.cli --help` describes search, benchmarks and experimental recovery tools. They are not part of the standard student workflow.

## For maintainers and release reviewers

- [Architecture and trust boundaries](docs/ARCHITECTURE.md)
- [Data model](docs/DATA_MODEL.md)
- [AI integration and optional recovery](docs/AI_INTEGRATION.md)
- [Windows troubleshooting](docs/WINDOWS_DOCLING_TROUBLESHOOTING.md)
- [Release checklist and remaining gates](docs/RELEASE_CHECKLIST.md)
- [Release notes](docs/RELEASE_NOTES.md)
- [Historical experimental documentation](docs/HISTORY.md)
- [Repository audit](docs/REPOSITORY_REVIEW_2026-11-20.md)

The public repository does not include private course PDFs, trained models, licensing grants for uploaded materials, or an independently validated accuracy benchmark. It does not currently provide a hosted multi-user app, automatic ChatGPT synchronization, user authentication or guaranteed visual extraction accuracy. Research and historic validation documents are intentionally separated from this onboarding guide; do not treat their old metrics as current release claims.
