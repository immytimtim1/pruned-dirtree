import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import dirtree

class ScanTreeTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / 'src').mkdir()
        (self.root / 'src' / 'a.py').write_text('x' * 10, encoding='utf-8')
        (self.root / 'src' / 'deep').mkdir()
        (self.root / 'src' / 'deep' / 'b.txt').write_text('y' * 100, encoding='utf-8')
        (self.root / '.git').mkdir()
        (self.root / '.git' / 'config').write_text('z', encoding='utf-8')
        (self.root / 'node_modules').mkdir()
        (self.root / 'node_modules' / 'pkg.js').write_text('q', encoding='utf-8')
        (self.root / 'small.txt').write_text('s', encoding='utf-8')

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_depth_limit_prunes_children(self) -> None:
        config = dirtree.ScanConfig(depth=1, ignore=('.git', 'node_modules'))
        paths = [entry.rel_path for entry in dirtree.scan_tree(self.root, config)]
        self.assertIn('.', paths)
        self.assertIn('src', paths)
        self.assertIn('small.txt', paths)
        self.assertNotIn('src/a.py', paths)
        self.assertNotIn('.git', paths)
        self.assertNotIn('node_modules', paths)

    def test_min_size_skips_files_only(self) -> None:
        config = dirtree.ScanConfig(depth=3, ignore=(), min_size=50)
        paths = [entry.rel_path for entry in dirtree.scan_tree(self.root, config)]
        self.assertIn('src', paths)
        self.assertIn('src/deep', paths)
        self.assertIn('src/deep/b.txt', paths)
        self.assertNotIn('src/a.py', paths)
        self.assertNotIn('small.txt', paths)

    def test_ignore_globs_match_basename(self) -> None:
        config = dirtree.ScanConfig(depth=3, ignore=('*.txt',))
        paths = [entry.rel_path for entry in dirtree.scan_tree(self.root, config)]
        self.assertNotIn('small.txt', paths)
        self.assertNotIn('src/deep/b.txt', paths)

    def test_parse_ignore_splits_and_deduplicates(self) -> None:
        patterns = dirtree.parse_ignore(['.git,node_modules', './.git', 'build/'])
        self.assertEqual(patterns, ('.git', 'node_modules', 'build'))

    def test_render_marks_directories(self) -> None:
        entries = [
            dirtree.Entry('.', 0, True, 0),
            dirtree.Entry('src', 1, True, 0),
            dirtree.Entry('src/a.py', 2, False, 2048),
        ]
        output = dirtree.render(entries, 'project')
        self.assertIn('project/', output)
        self.assertIn('  src/', output)
        self.assertIn('    a.py  2.0 KiB', output)

if __name__ == '__main__':
    unittest.main()
