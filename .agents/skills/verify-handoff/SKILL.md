---
name: verify-handoff
description: Run UNI-VERSE verification and prepare an evidence-based handoff before reviewing or transferring a repository change to another agent.
---

Read `AGENTS.md`, `STATUS.md`, `NEXT.md`; identify current branch, revision and changes. For a proposed change identify an observable acceptance check and the relevant existing test. Run `python scripts/verify.py` from the repo with the dev extras installed; `--smoke-only` is a quick diagnostic, not the full suite. Inspect the JSON/log in `outputs/verification/`. If changing the real parsing or Windows path, exercise those existing gates too, and state any unavailable checks.

For review, compare the branch to its actual base; check whether tests can fail on the bug, data stays within the correct course, and the evidence matches claims. Never equate synthetic package integrity with real OCR fidelity. Don't merge into main. Record a compact handoff with exact branch/commit, scope, commands/outcomes, failures/skips, data/access limits and unresolved decisions. Update STATUS/NEXT only where changed; share code via a commit/PR, not chat memory.
