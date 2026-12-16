import importlib.util
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location('linkcheck', Path(__file__).with_name('check-markdown-links.py'))
linkcheck = importlib.util.module_from_spec(spec)
spec.loader.exec_module(linkcheck)


class MarkdownLinksTest(unittest.TestCase):
    def test_detects_missing_relative_file(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'README.md').write_text('[missing](absent.md)\n')
            self.assertEqual(len(linkcheck.check_links(root)), 1)

    def test_accepts_existing_file_and_ignores_external_and_anchor(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'target.md').write_text('ok')
            (root / 'README.md').write_text('[file](target.md#section) [web](https://example.com) [here](#top)')
            self.assertEqual(linkcheck.check_links(root), [])


if __name__ == '__main__':
    unittest.main()
