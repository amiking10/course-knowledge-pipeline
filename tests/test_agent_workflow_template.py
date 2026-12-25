from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]


def test_bootstrap_preview_and_apply_preserve_existing(tmp_path):
    target = tmp_path / 'new-project'
    script = ROOT / 'scripts' / 'bootstrap_agent_workflow.py'
    first = subprocess.run([sys.executable, str(script), str(target)], check=True, capture_output=True, text=True)
    assert 'would create: AGENTS.md' in first.stdout
    assert not target.exists()
    target.mkdir()
    (target / 'AGENTS.md').write_text('Original rules', encoding='utf-8')
    applied = subprocess.run([sys.executable, str(script), str(target), '--apply'], check=True,
                             capture_output=True, text=True)
    assert 'skip existing: AGENTS.md' in applied.stdout
    assert (target / 'AGENTS.md').read_text(encoding='utf-8') == 'Original rules'
    assert (target / '.agents' / 'skills' / 'verify-handoff' / 'SKILL.md').is_file()
    assert (target / '.claude' / 'skills' / 'verify-handoff' / 'SKILL.md').is_file()
    assert (target / 'CLAUDE.md').is_file()
    again = subprocess.run([sys.executable, str(script), str(target), '--apply'], check=True,
                           capture_output=True, text=True)
    assert 'created:' not in again.stdout
