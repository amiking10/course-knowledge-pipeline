---
name: course-export-review
description: Prepare or audit a UNI-VERSE course export for a ChatGPT Project using its local source folder, provenance and quality gates.
---

Read `README.md` and `docs/AI_INTEGRATION.md`. Confirm the exact course and authorized source directory; keep it outside the repo and other courses. On Windows use the documented PowerShell runner `./scripts/run_pipeline.ps1 -SourceDir <authorized course folder> -Backend hybrid -WithVisualPDF`. Do not silently fall back to the diagnostic parser or upload local course materials to cloud for testing. For a cloud coding check use the synthetic CLI smoke instead (`python scripts/verify.py --smoke-only`), not a private course export. Keep API recovery opt-in.

Review the runner outcome, source/page counts, `verify-export` report, and `INTERNAL/QUALITY_REPORT.html` against original pages as needed. Confirm the upload directory contains only permitted artifacts and matches the current course. Distinguish package integrity from extraction/content accuracy, warn about unresolved flags. Do not upload the INTERNAL folder or replace Project sources unless the user asks and approves that specific destination. Explain which files go into Sources, where to copy Project Instructions, and any remaining review needed.
