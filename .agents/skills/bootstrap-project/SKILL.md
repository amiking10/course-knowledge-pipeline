---
name: bootstrap-project
description: Initialize or retrofit a user's coding project with shared Codex and Claude context, a status and next-step record, and reusable verification/handoff instructions.
---

When asked to set up a new project or retrofit an existing one, inspect the target's current instructions and code/configuration first. From the UNI-VERSE checkout, preview `python scripts/bootstrap_agent_workflow.py <target>`; then apply `--apply` to create only missing files. Preserve existing rules and reconcile rather than overwrite. If using an independent project, copy the files from `templates/agent-workflow/` with the same no-overwrite behavior. Replace placeholders with verified project-specific purpose, entry point, setup/test commands, acceptance criteria and access boundaries. Confirm a clean-environment test and note any unavailable checks. Don't assume project-specific tools or connect new services/enable automation just because the template mentions them. The project owner reviews before merging/publishing.
