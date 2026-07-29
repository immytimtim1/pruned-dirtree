'''Depth- and size-pruned directory tree scanner with SQLite snapshots.'''

import argparse
import fnmatch
import json
import sqlite3
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Sequence

DEFAULT_DB = '.dirtree.sqlite3'

SCHEMA = '''
CREATE TABLE IF NOT EXISTS scans (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    root TEXT NOT NULL,
    depth INTEGER NOT NULL,
    ignore_json TEXT NOT NULL,
    min_size INTEGER NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS entries (
    scan_id INTEGER NOT NULL REFERENCES scans(id) ON DELETE CASCADE,
    rel_path TEXT NOT NULL,
    depth INTEGER NOT NULL,
    is_dir INTEGER NOT NULL,
    size INTEGER NOT NULL,
    PRIMARY KEY (scan_id, rel_path)
);
'''

@dataclass(frozen=True)
class ScanConfig:
    depth: int = 3
    ignore: tuple[str, ...] = ()
    min_size: int = 0

@dataclass(frozen=True)
class Entry:
    rel_path: str
    depth: int
    is_dir: bool
    size: int

def parse_ignore(values: Sequence[str]) -> tuple[str, ...]:
    patterns: list[str] = []
    for value in values:
        for part in value.split(','):
            part = part.strip()
            if part.startswith('./'):
                part = part[2:]
            part = part.rstrip('/')
            if part:
                patterns.append(part)
    return tuple(dict.fromkeys(patterns))

def _matches(rel_path: str, patterns: Sequence[str]) -> bool:
    name = rel_path.rsplit('/', 1)[-1]
    for pattern in patterns:
        if fnmatch.fnmatchcase(name, pattern):
            return True
        if fnmatch.fnmatchcase(rel_path, pattern):
            return True
    return False

def scan_tree(root: Path, config: ScanConfig) -> list[Entry]:
    base = Path(root).expanduser().resolve()
    if not base.exists():
        raise FileNotFoundError(f'path does not exist: {base}')
    if not base.is_dir():
        raise NotADirectoryError(f'path is not a directory: {base}')
    entries: list[Entry] = []

    def visit(path: Path, rel_path: str, depth: int) -> None:
        try:
            path.stat()
        except OSError:
            return
        entries.append(Entry(rel_path, depth, True, 0))
        if depth >= config.depth:
            return
        try:
            children = sorted(
                path.iterdir(),
                key=lambda item: (not item.is_dir(), item.name.lower()),
            )
        except OSError:
            return
        for child in children:
            if child.is_symlink():
                continue
            child_rel = child.name if rel_path == '.' else f'{rel_path}/{child.name}'
            if _matches(child_rel, config.ignore):
                continue
            try:
                if child.is_dir():
                    visit(child, child_rel, depth + 1)
                    continue
                size = child.stat().st_size
            except OSError:
                continue
            if size >= config.min_size:
                entries.append(Entry(child_rel, depth + 1, False, size))

    visit(base, '.', 0)
    return entries

def format_size(size: int) -> str:
    if size < 1024:
        return f'{size} B'
    value = float(size)
    for unit in ('KiB', 'MiB', 'GiB', 'TiB'):
        value /= 1024.0
        if value < 1024.0:
            return f'{value:.1f} {unit}'
    return f'{value:.1f} PiB'

def render(entries: Sequence[Entry], root_name: str) -> str:
    lines = [f'{root_name}/']
    for entry in entries:
        if entry.rel_path == '.':
            continue
        indent = '  ' * entry.depth
        name = entry.rel_path.rsplit('/', 1)[-1]
        if entry.is_dir:
            lines.append(f'{indent}{name}/')
        else:
            lines.append(f'{indent}{name}  {format_size(entry.size)}')
    return '\n'.join(lines)

def save_scan(db_path: Path | str, root: Path, config: ScanConfig, entries: Sequence[Entry]) -> int:
    db = Path(db_path).expanduser()
    if db.parent != Path('.'):
        db.parent.mkdir(parents=True, exist_ok=True)
    created_at = datetime.now(timezone.utc).isoformat(timespec='seconds')
    with sqlite3.connect(db) as conn:
        conn.executescript(SCHEMA)
        cursor = conn.execute(
            'INSERT INTO scans (root, depth, ignore_json, min_size, created_at) VALUES (?, ?, ?, ?, ?)',
            (str(root), config.depth, json.dumps(list(config.ignore)), config.min_size, created_at),
        )
        scan_id = int(cursor.lastrowid)
        conn.executemany(
            'INSERT INTO entries (scan_id, rel_path, depth, is_dir, size) VALUES (?, ?, ?, ?, ?)',
            [(scan_id, e.rel_path, e.depth, int(e.is_dir), e.size) for e in entries],
        )
    return scan_id

def latest_scan(db_path: Path | str) -> dict[str, object] | None:
    db = Path(db_path).expanduser()
    if not db.exists():
        return None
    with sqlite3.connect(db) as conn:
        conn.executescript(SCHEMA)
        conn.row_factory = sqlite3.Row
        row = conn.execute('SELECT * FROM scans ORDER BY id DESC LIMIT 1').fetchone()
        if row is None:
            return None
        count = conn.execute('SELECT COUNT(*) FROM entries WHERE scan_id = ?', (row['id'],)).fetchone()[0]
    return {
        'id': int(row['id']),
        'root': str(row['root']),
        'depth': int(row['depth']),
        'ignore': json.loads(str(row['ignore_json'])),
        'min_size': int(row['min_size']),
        'created_at': str(row['created_at']),
        'entry_count': int(count),
    }

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog='dirtree', description='Print a depth- and size-pruned directory tree.')
    parser.add_argument('root', nargs='?', default='.')
    parser.add_argument('--depth', type=int, default=3)
    parser.add_argument('--ignore', action='append', default=[], metavar='PATTERN')
    parser.add_argument('--min-size', type=int, default=0)
    parser.add_argument('--db', default=DEFAULT_DB)
    parser.add_argument('--no-store', action='store_true')
    return parser

def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.depth < 0:
        print('dirtree: depth must be zero or greater', file=sys.stderr)
        return 2
    if args.min_size < 0:
        print('dirtree: min-size must be zero or greater', file=sys.stderr)
        return 2
    config = ScanConfig(depth=args.depth, ignore=parse_ignore(args.ignore), min_size=args.min_size)
    try:
        base = Path(args.root).expanduser().resolve()
        entries = scan_tree(base, config)
    except (OSError, ValueError) as exc:
        print(f'dirtree: {exc}', file=sys.stderr)
        return 2
    print(render(entries, base.name or str(base)))
    if not args.no_store:
        try:
            scan_id = save_scan(args.db, base, config, entries)
        except sqlite3.Error as exc:
            print(f'dirtree: could not store scan: {exc}', file=sys.stderr)
            return 1
        print(f'stored scan {scan_id} in {args.db}', file=sys.stderr)
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
