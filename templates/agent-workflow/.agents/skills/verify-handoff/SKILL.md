---
name: verify-handoff
description: Verify a project change and prepare an evidence-based handoff or independent review using the project's actual test commands.
---

Read the project instructions/status and inspect the current revision and diff. Identify the task's measurable acceptance criterion and relevant tests. Run the documented setup/test/build command and an appropriate real-entry-point smoke or regression test. If commands are missing, discover them from repository configuration; do not invent successful results. Check failures, skips, artifacts, and whether the regressions would detect the defect. Keep private inputs/secrets out of logs and transfers; use approved fixtures. Review against actual base and acceptance criteria, not just claimed completion. No unauthorized publishing or merges.

Return a concise handoff: branch/commit and base; goal; changed files; commands and observed results; limitations and needed decisions. Update project status/next steps when materially changed. If an independent reviewer is requested, use this evidence as inputs and allow it to challenge the implementation; human review decides integration.
