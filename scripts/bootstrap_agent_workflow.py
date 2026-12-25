"""Preview or install the cross-agent starter files without overwriting user work."""
from argparse import ArgumentParser
from pathlib import Path
import shutil


TEMPLATE = Path(__file__).resolve().parents[1] / 'templates' / 'agent-workflow'


def bootstrap(target: Path, *, apply: bool = False) -> dict[str, list[str]]:
    target = target.resolve()
    if target.exists() and not target.is_dir():
        raise ValueError(f'Not a directory: {target}')
    result: dict[str, list[str]] = {'create': [], 'skip': []}
    plan = []
    for src in sorted(TEMPLATE.rglob('*')):
        if not src.is_file():
            continue
        rel = src.relative_to(TEMPLATE)
        dest = target / rel
        # Refuse symlink redirects outside target and file/dir collisions.
        if not dest.resolve().is_relative_to(target):
            raise ValueError(f'Unsafe target path: {rel}')
        if dest.exists() or dest.is_symlink():
            result['skip'].append(rel.as_posix())
        else:
            for parent in dest.parents:
                if parent == target:
                    break
                if parent.is_symlink() or (parent.exists() and not parent.is_dir()):
                    raise ValueError(f'Unsafe or non-directory parent: {parent}')
            result['create'].append(rel.as_posix())
            plan.append((src, dest))
    if apply:
        for src, dest in plan:
            dest.parent.mkdir(parents=True, exist_ok=True)
            # Exclusive create protects against accidental overwrites even between preview and copy.
            with src.open('rb') as inp, dest.open('xb') as out:
                shutil.copyfileobj(inp, out)
    return result


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('target', type=Path)
    parser.add_argument('--apply', action='store_true', help='Create missing files; default previews only')
    args = parser.parse_args()
    result = bootstrap(args.target, apply=args.apply)
    action = 'created' if args.apply else 'would create'
    for file in result['create']:
        print(f'{action}: {file}')
    for file in result['skip']:
        print(f'skip existing: {file}')
    print('Fill project-specific placeholders and verify the real setup/test command.')


if __name__ == '__main__':
    main()
