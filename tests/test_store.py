import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import dirtree

class StoreTest(unittest.TestCase):
    def test_save_and_latest_scan(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'tree'
            root.mkdir()
            (root / 'a.txt').write_text('abc', encoding='utf-8')
            config = dirtree.ScanConfig(depth=2, ignore=(), min_size=0)
            entries = dirtree.scan_tree(root, config)
            db = Path(tmp) / 'scan.sqlite3'
            scan_id = dirtree.save_scan(db, root, config, entries)
            latest = dirtree.latest_scan(db)
            self.assertIsNotNone(latest)
            assert latest is not None
            self.assertEqual(latest['id'], scan_id)
            self.assertEqual(latest['entry_count'], len(entries))
            self.assertEqual(latest['ignore'], [])
            with sqlite3.connect(db) as conn:
                count = conn.execute(
                    'SELECT COUNT(*) FROM entries WHERE scan_id = ?',
                    (scan_id,),
                ).fetchone()[0]
            self.assertEqual(count, len(entries))

    def test_latest_scan_missing_database(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / 'missing.sqlite3'
            self.assertIsNone(dirtree.latest_scan(db))

if __name__ == '__main__':
    unittest.main()
