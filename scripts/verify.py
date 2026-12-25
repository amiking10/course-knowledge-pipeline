"""Run standard verification or a quick synthetic CLI package smoke; retain evidence."""
from argparse import ArgumentParser
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import time


ROOT = Path(__file__).resolve().parents[1]


def git_value(*args: str) -> str | None:
    try:
        return subprocess.check_output(['git', *args], cwd=ROOT, text=True,
                                       stderr=subprocess.DEVNULL).strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def main() -> int:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--smoke-only', action='store_true', help='Only the generated-PDF CLI smoke')
    parser.add_argument('--report-dir', type=Path, default=ROOT / 'outputs' / 'verification')
    args = parser.parse_args()
    report_dir = args.report_dir.resolve()
    report_dir.mkdir(parents=True, exist_ok=True)
    # Do not leave a previous successful summary behind if the new run is interrupted.
    (report_dir / 'summary.json').unlink(missing_ok=True)
    (report_dir / 'summary.json.tmp').unlink(missing_ok=True)
    command = [sys.executable, '-m', 'pytest', '-q']
    if args.smoke_only:
        command.append('tests/test_cli_export_smoke.py')
    started = time.monotonic()
    timestamp = datetime.now(timezone.utc).isoformat()
    commit = git_value('rev-parse', 'HEAD')
    changed = git_value('status', '--porcelain')
    print('Running:', ' '.join(command), flush=True)
    with (report_dir / 'pytest.log').open('w', encoding='utf-8') as log:
        with subprocess.Popen(command, cwd=ROOT, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, text=True,
                              encoding='utf-8', errors='replace',
                              env={**os.environ, 'PYTHONUTF8': '1'}) as proc:
            assert proc.stdout is not None
            for line in proc.stdout:
                log.write(line)
                log.flush()
                print(line, end='', flush=True)
            code = proc.wait()
    report = {'started_at_utc': timestamp, 'commit': commit,
              'working_tree_dirty': None if changed is None else bool(changed),
              'command': command, 'python': sys.version.split()[0],
              'scope': 'synthetic CLI smoke' if args.smoke_only else 'standard pytest suite',
              'exit_code': code, 'elapsed_seconds': round(time.monotonic()-started, 2),
              'note': 'See pytest.log for failures and skips. Package integrity is not OCR fidelity; separate Windows and Docling CI steps remain required.'}
    temp = report_dir / 'summary.json.tmp'
    temp.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    temp.replace(report_dir / 'summary.json')
    print(f'Verification exit={code}; evidence: {report_dir}', flush=True)
    return code


if __name__ == '__main__':
    raise SystemExit(main())
