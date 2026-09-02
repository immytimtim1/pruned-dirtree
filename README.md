# pruned-dirtree

`dirtree` scans a directory without descending past a configured depth. Files below a size threshold are omitted, and ignore patterns prune named subtrees before they are read. Each run can be saved to SQLite as a timestamped snapshot for later comparison.

## Motivation

- Large working trees contain generated and vendored directories that hide useful structure.
- A bounded scan keeps terminal output readable and avoids walking irrelevant branches.
- Storing snapshots in SQLite makes repeated scans cheap to inspect with ordinary SQL.

## Behavior

- Depth is counted from the scan root; `--depth 0` prints only the root entry.
- Ignore values are comma-separated shell globs matched against the basename and relative path.
- Ignored directories are pruned before their children are visited.
- `--min-size` filters files only; directories remain visible so empty branches still appear.
- Symbolic links are skipped, and unreadable entries are ignored rather than aborting the scan.
- Entries are sorted with directories first, then by name.

## Usage

```sh
python src/dirtree.py . --depth 3 --ignore .git,node_modules --min-size 64 --db .dirtree.sqlite3
```

The command prints a tree to stdout and records the scan in the SQLite file. Use `--no-store` to skip the database write.

```text
project/
  src/
    dirtree.py  18.4 KiB
  tests/
    test_dirtree.py  4.2 KiB
```

## Caveats

- The scanner does not follow symbolic links or cross filesystem boundaries.
- Ignore patterns are shell-style, not full regular expressions.
- The SQLite file grows with each stored scan; remove it when snapshots are no longer useful.

## Tests

```sh
python -m unittest discover -s tests
```
