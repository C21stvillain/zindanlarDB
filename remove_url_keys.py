from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Iterable


URL_KEY_RE = re.compile(r'^\s*"url"\s*:\s*')


def strip_trailing_comma(line: str) -> str:
    """
    Remove a trailing comma at end-of-line, preserving whitespace/newlines.

    Examples:
      '  "name": "Acid",\\n' -> '  "name": "Acid"\\n'
      '  },\\r\\n'           -> '  }\\r\\n'
    """

    match = re.search(r",(?=\s*(\r?\n)?$)", line)
    if not match:
        return line
    index = match.start()
    return line[:index] + line[index + 1 :]


def iter_json_files(paths: Iterable[Path], recursive: bool) -> list[Path]:
    files: list[Path] = []
    for path in paths:
        if path.is_dir():
            pattern = "**/*.json" if recursive else "*.json"
            files.extend(sorted(path.glob(pattern)))
        else:
            files.append(path)
    return files


def remove_url_keys_from_text(text: str) -> tuple[str, int]:
    lines = text.splitlines(keepends=True)
    out: list[str] = []
    removed = 0

    for line in lines:
        if not URL_KEY_RE.match(line):
            out.append(line)
            continue

        removed += 1
        had_trailing_comma = line.rstrip().endswith(",")

        # If `"url": ...` was the last property in its object, the previous line
        # currently ends with a comma and needs to be “de-comma’d”.
        if not had_trailing_comma:
            for i in range(len(out) - 1, -1, -1):
                if out[i].strip() == "":
                    continue
                out[i] = strip_trailing_comma(out[i])
                break

        # Skip the url line itself.

    return ("".join(out), removed)


def process_file(path: Path, *, dry_run: bool) -> tuple[int, bool]:
    if path.suffix.lower() != ".json":
        raise ValueError(f"Not a .json file: {path}")

    with path.open("r", encoding="utf-8", newline="") as handle:
        original = handle.read()

    updated, removed = remove_url_keys_from_text(original)
    changed = updated != original

    if dry_run or not changed:
        return removed, changed

    with path.open("w", encoding="utf-8", newline="") as handle:
        handle.write(updated)

    return removed, changed


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        description='Remove all JSON object keys named "url" (format-preserving).',
    )
    parser.add_argument(
        "paths",
        nargs="+",
        help="JSON file(s) or directory(ies) containing .json files",
    )
    parser.add_argument(
        "--recursive",
        action="store_true",
        help="When a path is a directory, also process nested subdirectories",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Do not write changes; just report what would change",
    )
    args = parser.parse_args(argv)

    paths = [Path(p) for p in args.paths]
    files = iter_json_files(paths, recursive=args.recursive)
    if not files:
        print("No .json files found.", file=sys.stderr)
        return 2

    total_removed = 0
    changed_files = 0
    for file_path in files:
        removed, changed = process_file(file_path, dry_run=args.dry_run)
        total_removed += removed
        if changed:
            changed_files += 1
        action = "would update" if args.dry_run else ("updated" if changed else "ok")
        print(f"{action}: {file_path} (removed {removed} url key(s))")

    print(f"Done. Files changed: {changed_files}. url keys removed: {total_removed}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

