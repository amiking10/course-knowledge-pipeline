# Reproducible Codex Cloud setup

Create/publish a dedicated environment on ChatGPT desktop or web, then select it from web, mobile or desktop for isolated background coding tasks. This is distinct from remote access to a Windows computer. [Codex Cloud guide](https://help.openai.com/en/articles/20001545-using-codex-cloud).

1. Name it `UNI-VERSE`. Connect `amiking10/course-knowledge-pipeline` with only needed access; choose the ref containing the workflow. Before PR #22 is merged, use `codex/agent-workflow-template` explicitly; after merge use `main` if it contains the verifier. A task does not share uncommitted changes with another task.
2. Use Linux with Python 3.11 or 3.12. In setup, create a project-local venv and install the same dev dependencies as CI:

   ```bash
   git branch --show-current
   git rev-parse HEAD
   test -f scripts/verify.py || { echo 'Select a ref containing the verifier'; exit 1; }
   python3 -m venv .venv
   .venv/bin/python -m pip install -e '.[inspect,retrieval,dev]'
   .venv/bin/python scripts/verify.py --smoke-only
   ```

   Setup may require Python package access; restrict ongoing agent network to what the task needs. No API keys, course PDFs, SQLite databases or participant data needed for this test. Pin dependencies only after verifying the exact compatible versions; `pyproject.toml` currently specifies ranges.
3. Test that the environment starts from its declared repository and the command exits zero. Then publish it. From a new Cloud task, run `.venv/bin/python scripts/verify.py` again (reinstall within the task if not present). Record the branch and actual output. Existing tasks don't automatically pick up published environment changes.
4. Use for parser logic, synthetic tests, docs, benchmarks that are authorized and resource-appropriate, and code review. Windows GUI/PowerShell behavior still needs Windows CI or the real desktop; GPU/cluster runs use approved iGUM access separately. The diagnostic smoke does not claim Docling fidelity; separate CI jobs run Docling with the `[parse]` extra. Don't configure live AI keys for ordinary testing.
5. Keep work in branches; review the diff and CI, save changes in a commit and PR. The environment is not a substitute for Git; do not assume uncommitted task state persists indefinitely.

The setup recipe must be tested in the actual environment before calling it published or ready. Access to GitHub from an existing Dot does not itself prove that the dedicated environment has been created.
