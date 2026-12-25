#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
delete_before_files.py

Deletes files matching:
    before*
    *.bak

Case-insensitive matching.

Safe by default: only lists matching files.
Use --yes to actually delete them.

Usage:
    python3 delete_before_files.py
    python3 delete_before_files.py --yes
    python3 delete_before_files.py --dir src
    python3 delete_before_files.py --pattern "*.tmp"
    python3 delete_before_files.py --pattern "*.old" --yes

Never traverses:
    .git, node_modules, build, cmake-build-debug,
    cmake-build-release, out, .cache, __pycache__
"""

import argparse
import fnmatch
import os
import sys
from pathlib import Path


SKIP_DIRS = {
    ".git",
    "node_modules",
    "build",
    "cmake-build-debug",
    "cmake-build-release",
    "out",
    ".cache",
    "__pycache__",
}

PROTECTED_EXTENSIONS = (".cpp", ".hpp", ".h", ".py", ".md", ".txt", ".cmake")

DEFAULT_PATTERNS = [
    "*.before_*",
    "*.before-*",
    "*.bak",
    "*.backup-*",
    "*.armor-backup",
]

def main():
    ap = argparse.ArgumentParser(
        description="Clean before* and *.bak files."
    )

    ap.add_argument(
        "--dir",
        default=".",
        help="folder to clean (default: current folder)",
    )

    ap.add_argument(
        "--pattern",
        action="append",
        help="additional file pattern (can be repeated)",
    )

    ap.add_argument(
        "--yes",
        action="store_true",
        help="actually delete matching files",
    )

    args = ap.parse_args()

    root = Path(args.dir).resolve()

    if not root.is_dir():
        print(f"ERROR: {root} is not a folder")
        return 2

    patterns = DEFAULT_PATTERNS.copy()

    if args.pattern:
        patterns.extend(p.lower() for p in args.pattern)

    matches = []

    for folder, dirs, files in os.walk(root):

        # Exclude protected directories.
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]

        for name in files:
            lowered = name.lower()

            # Never touch real source files.
            if lowered.endswith(PROTECTED_EXTENSIONS):
                continue

            if any(fnmatch.fnmatch(lowered, p) for p in patterns):
                matches.append(Path(folder) / name)
    if not matches:
        print(f"No matching files under {root}")
        return 0

    total = 0

    for path in sorted(matches):

        try:
            size = path.stat().st_size
        except OSError as error:
            print(f"Could not inspect {path}: {error}")
            continue

        total += size

        print(
            ("delete  " if args.yes else "found   ")
            + str(path.relative_to(root))
        )

    print(
        f"\n{len(matches)} file(s), "
        f"{total / 1024:.1f} KiB"
    )

    if not args.yes:
        print(
            "\nNothing deleted (list only). "
            "Re-run with --yes to delete them."
        )
        return 0

    failed = 0
    deleted = 0

    for path in matches:

        try:
            path.unlink()
            deleted += 1

        except OSError as error:
            failed += 1
            print(f"Could not delete {path}: {error}")

    print(f"\nDeleted: {deleted} file(s).")

    if failed:
        print(f"Failed: {failed} file(s).")

    print("Done." if not failed else "Done with errors.")

    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
