# UNI-VERSE agent instructions

## Start here
- Read `README.md`, `STATUS.md`, `NEXT.md`; consult `docs/ARCHITECTURE.md` and `docs/RELEASE_CHECKLIST.md` when relevant. Use the actual checked-out branch and commit, not remembered conversation state.
- UNI-VERSE is a local Python/Windows course-preparation pipeline. Preserve the documented PowerShell workflow and existing architecture unless explicitly asked to change them.
- Use separate source folders, SQLite databases and exports per course. Never upload or commit private lectures, derived course content, credentials, SQLite files or internal QA reports. Only use synthetic or appropriately authorized data in cloud/CI. Live API recovery is opt-in; do not enable it during ordinary verification.

## Change and verify
- Define an observable success condition before a change. Use a separate branch; don't merge or rewrite existing work without explicit approval. Consider alternatives for substantive design decisions and explain the trade-off, not generic lists.
- Install `python -m pip install -e ".[inspect,retrieval,dev]"` in an isolated Python 3.11/3.12 environment. Run `python scripts/verify.py` for the standard local checks. Use `--smoke-only` for quick CLI package verification. CI keeps the separate real Docling smoke and Windows script checks.
- Preserve tests, don't loosen assertions or silently switch parsers to make a failure green. Add a regression appropriate to each changed behavior. For UI changes, test the real entry point; for new parser/quality claims, use source-grounded validation, not only package integrity.
- Use the `verify-handoff` skill at review time. Record code revision, commands executed, outcomes, limitations, and follow-on work; don't claim skipped/unavailable checks passed. Update STATUS/NEXT only on meaningful change.

## Cloud and integrations
- See `docs/AGENT_WORKFLOW.md` and `docs/CODEX_CLOUD.md`. GitHub is authoritative for code; OneDrive/MD course inputs stay outside the repo. Do not assume a local GUI, OneDrive, iGUM, or private API is accessible from a cloud task.
- Inspect existing approved connections only as needed. Never expose tokens in prompts, Git, logs, or CI; use scoped workspace credentials where approved. Do not send restricted employer or participant data to a personal environment.
