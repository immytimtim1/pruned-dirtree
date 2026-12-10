import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import dirtree

class IgnoreGlobTest(unittest.TestCase):
    def test_comma_separated_ignore_prunes_directories(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'keep').mkdir()
            (root / 'keep' / 'note.md').write_text('k', encoding='utf-8')
            (root / '.git').mkdir()
            (root / '.git' / 'config').write_text('g', encoding='utf-8')
            (root / 'node_modules').mkdir()
            (root / 'node_modules' / 'pkg.js').write_text('n', encoding='utf-8')
            config = dirtree.ScanConfig(depth=2, ignore=dirtree.parse_ignore(['.git,node_modules']))
            paths = [entry.rel_path for entry in dirtree.scan_tree(root, config)]
            self.assertIn('keep/note.md', paths)
            self.assertNotIn('.git', paths)
            self.assertNotIn('node_modules', paths)

if __name__ == '__main__':
    unittest.main()
