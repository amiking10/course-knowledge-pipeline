# Next work

1. Review the agent-workflow branch and CI run before merging. Repeat the checks on the actual Windows launcher/GUI if modifying them; this change does not alter the launcher.
2. Publish a dedicated Codex Cloud environment using `docs/CODEX_CLOUD.md` if not already configured. Start from the approved repository branch and synthetic smoke test; keep private source documents local.
3. For product release, follow `docs/RELEASE_CHECKLIST.md`: real approved course run, fidelity review against original pages, manual ChatGPT Project check. Don't represent a green CI as a release certificate.
4. For new projects, use `templates/agent-workflow/` and `scripts/bootstrap_agent_workflow.py`. Fill the project-specific placeholders from actual evidence rather than copying UNI-VERSE constraints blindly.
