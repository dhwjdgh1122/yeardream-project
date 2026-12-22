"""Check current documentation links, sample schema and excluded local artifacts."""

from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.app.result import ResultDocument


def run():
    names = subprocess.check_output(
        ['git', 'ls-files', '--cached', '--others', '--exclude-standard', '-z'], cwd=ROOT,
    ).decode('utf-8').split('\0')
    errors = []
    checked = 0
    for name in sorted(set(filter(None, names))):
        path = ROOT / name
        if not path.is_file():  # Locally staged/unstaged removals are valid.
            continue
        parts = Path(name).parts
        if (path.suffix.lower() in {'.sqlite', '.sqlite3', '.db', '.pem', '.key'}
                or (path.name.startswith('.env') and path.name != '.env.example')
                or parts[0] in {'.validation', '.venv', 'dist', 'build'}
                or name in {'result.json', 'result_extra.json', 'content-candidates.json'}):
            errors.append(f'Local/private artifact is tracked: {name}')
        # Archived records intentionally refer to historical, unshipped evidence.
        if path.suffix.lower() != '.md' or name.startswith('docs/history/'):
            continue
        body = re.sub(r'(?ms)^\s*```.*?^\s*```[^\n]*$', '', path.read_text(encoding='utf-8'))
        for match in re.finditer(r'!?\[[^\]\n]*\]\((<[^>\n]+>|[^)\n]+)\)', body):
            target = match.group(1).strip()
            if target.startswith('<'):
                target = target[1:-1]
            else:
                target = target.split(' "', 1)[0]
            parsed = urlsplit(target)
            if parsed.scheme or parsed.netloc or not parsed.path:
                continue
            destination = ((ROOT if parsed.path.startswith('/') else path.parent)
                           / unquote(parsed.path).lstrip('/')).resolve()
            checked += 1
            if not destination.is_relative_to(ROOT) or not destination.exists():
                errors.append(f'{name}: missing local link: {target}')
    try:
        ResultDocument.model_validate_json((ROOT / 'examples/result-empty.json').read_text(encoding='utf-8'))
    except (ValueError, OSError) as error:
        errors.append(f'Example does not match the current result schema: {error}')
    if errors:
        print('\n'.join(errors), file=sys.stderr)
        return 1
    print(f'Repository checks passed: {checked} current local links, result example, tracked artifact paths')
    return 0


if __name__ == '__main__':
    raise SystemExit(run())
