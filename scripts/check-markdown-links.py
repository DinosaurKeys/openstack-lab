"""Check relative Markdown file links, not remote URLs or heading anchors."""

import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit


def check_links(root):
    errors = []
    for document in root.rglob('*.md'):
        if any(part in {'.git', '.terraform', '__pycache__'} for part in document.parts):
            continue
        for target in re.findall(r'!?\[[^\]]*\]\(([^\s)]+)', document.read_text(encoding='utf-8')):
            parsed = urlsplit(target)
            if parsed.scheme or parsed.netloc or not parsed.path or parsed.path.startswith('/'):
                continue
            if not (document.parent / unquote(parsed.path)).exists():
                errors.append(f'{document.relative_to(root)}: {target}')
    return errors


if __name__ == '__main__':
    failures = check_links(Path(__file__).resolve().parent.parent)
    if failures:
        print('\n'.join(failures), file=sys.stderr)
        sys.exit(1)
    print('Relative Markdown file links: OK')
