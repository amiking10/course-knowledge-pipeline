# Project agent instructions

Fill in project-specific facts from the actual repository. Keep this concise and remove instructions that don't change agent decisions.

- Purpose / current entry point: [verify from repo or user]
- Supported environment / setup: [verified commands]
- Canonical test/build command: [verified command, or explicitly unavailable]
- Acceptance checks: [what a correct output looks like, relevant regression tests]
- Data and access boundaries: [approved inputs, secrets handling, external actions]
- Documentation: read `STATUS.md` and `NEXT.md`; update only facts that changed. Keep source code and decisions in version control. Check branch and actual revision before acting.
- For substantive changes: state a measurable goal, consider relevant alternatives, preserve existing work, make focused changes, run tests, inspect failures/skips and report limitations. Use a separate branch; no unapproved merges, secret exposure or unsupported claims. Ask for independent review at a real boundary; use the shared `verify-handoff` skill.
