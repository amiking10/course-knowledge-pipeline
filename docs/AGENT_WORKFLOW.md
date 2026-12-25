# Agent workflow: UNI-VERSE and subsequent projects

This is a lightweight source-controlled workflow for Codex and Claude Code, not a replacement for the product's instructions.

| Piece | Where | What to do |
|---|---|---|
| Durable context | `AGENTS.md`, `CLAUDE.md`, `STATUS.md`, `NEXT.md` | Read the same Git revision; save decisions and verified status there; don't duplicate instructions or keep secrets. |
| Live context | GitHub; approved OneDrive, Gmail/Calendar, iGUM access when needed | Prefer a narrowly scoped, approved connector or API; verify access read-only first. Only connect what the current task needs. No course or employer data in personal cloud/CI by default. |
| Repeatable workflow | `.agents/skills/verify-handoff/SKILL.md`; Claude adapter in `.claude/skills/` | Invoke `verify-handoff` when reviewing or transferring changes, `course-export-review` for course packages, and `bootstrap-project` for retrofit/setup. Once a recurring process is proven, capture its minimal steps, inputs, output, checks and stop conditions as a skill. Test the skill on a representative case before adopting it. |
| Verification loop | `python scripts/verify.py`, `.github/workflows/ci.yml` | Define success, reproduce failure, change code, rerun the same check, inspect exit status/logs, then review. Use `--smoke-only` for rapid diagnostics. Full suite keeps separate Docling/Windows gates. |
| Cloud | `docs/CODEX_CLOUD.md` | Publish a reusable environment. Select branch, run isolated tasks, commit approved changes; no dependence on a sleeping laptop. |
| Independent review | Pull request or a separate fresh agent context | Ask reviewer to look for reproducible bugs and incorrect assumptions, not validate the author's narrative. Reviewer reads diff, acceptance criteria and runs independent tests. Human decides merge. |

## Handoff example (replace facts with observed values)

- Branch / commit: `<SHA>`; base: `<SHA>`
- Goal / acceptance test: `<observable output>`
- What changed / evidence: `<files, checks, outcomes>`
- Unverified / failures: `<explicitly say none only if checked>`
- Next required action / decision: `<specific>`

Do not use context memory or a successful build as evidence for claims not tested. Two agents agreeing is not independent ground truth. Use small, separate branches for independent changes to reduce conflicts; complete review and reconcile before merging. For multi-hour work, do bounded milestones with saved commits rather than assuming an indefinite run or shared files between cloud tasks.

## Reuse in a future project

From a checkout of UNI-VERSE:

```bash
python scripts/bootstrap_agent_workflow.py /path/to/your-project
python scripts/bootstrap_agent_workflow.py /path/to/your-project --apply
```

The first command previews; the second creates only missing template files. Existing files are skipped, never overwritten. It works with an existing or new directory. Review conflicts, fill the project-specific placeholders in AGENTS/STATUS/NEXT, document the actual test command, and test one fresh clone/Cloud Session before treating the template as ready. Do not copy private project details. This template intentionally does not choose a language, install providers, add secrets, enable automation or push a repository. The future workflow is explicit opt-in per project, not a background process that edits all repositories.
