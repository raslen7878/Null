#!/usr/bin/env python3
"""
fix_lush_build.py - fixes the two build errors that come from the lush caves code.

Run it from the project root (the folder that contains src/):
    python3 fix_lush_build.py             # fix
    python3 fix_lush_build.py --dry-run   # only show what would change
    python3 fix_lush_build.py --undo      # restore the .lushfix.bak files

1) src/main.cpp   "missing terminating \\" character"
   A string like  "Teleporting to a lush cave...\\n"  was written with a REAL line break
   instead of the two characters \\n, so it is split in two lines:
        std::cout << "Teleporting to a lush cave...
        ";
   -> the two lines are joined back with a proper \\n.

2) src/World.cpp  "'hash01' was not declared in this scope"
   hash01 lives in the namespace geode_detail but the lush cave functions call it
   without the prefix.  -> adds  using geode_detail::hash01;  right before decorateLushFloor().
"""
import re
import sys
from pathlib import Path

TAG = "lushfix"


def odd_quotes(line):
    """True when the line ends inside a string literal (odd number of unescaped quotes)."""
    count = 0
    i = 0
    while i < len(line):
        c = line[i]
        if c == "\\":
            i += 2
            continue
        if c == "'" and line[i:i + 3] == "'\"'":
            i += 3
            continue
        if c == '"':
            count += 1
        i += 1
    return count % 2 == 1


def fix_main(text):
    lines = text.split("\n")
    out, fixed, i = [], 0, 0
    while i < len(lines):
        line = lines[i]
        if i + 1 < len(lines) and lines[i + 1].strip() == '";' and odd_quotes(line):
            out.append(line + '\\n";')
            fixed += 1
            i += 2
            continue
        out.append(line)
        i += 1
    return "\n".join(out), fixed


def fix_world(text):
    if re.search(r"^\s*using\s+geode_detail::hash01\s*;", text, flags=re.M):
        return text, 0
    matches = list(re.finditer(r"^void decorateLushFloor\(", text, flags=re.M))
    if len(matches) != 1:
        raise SystemExit(f"World.cpp: expected exactly 1 'void decorateLushFloor(' definition, found {len(matches)}")
    pos = matches[0].start()
    if "hash01(" not in text[:pos]:
        raise SystemExit("World.cpp: hash01 is not defined before decorateLushFloor()")
    note = "using geode_detail::hash01;   // lush caves call hash01 without the geode_detail prefix\n\n"
    return text[:pos] + note + text[pos:], 1


def main():
    args = sys.argv[1:]
    dry = "--dry-run" in args
    src = Path("src")
    targets = [src / "main.cpp", src / "World.cpp"]
    if not src.is_dir():
        print("Run this from the project root (the folder that contains src/).")
        return 1

    if "--undo" in args:
        restored = 0
        for path in targets:
            backup = path.with_name(path.name + f".{TAG}.bak")
            if backup.exists():
                path.write_bytes(backup.read_bytes())
                backup.unlink()
                restored += 1
                print(f"restored {path}")
        print(f"{restored} file(s) restored." if restored else f"No .{TAG}.bak files found.")
        return 0

    for path in targets:
        if not path.is_file():
            print(f"{path} not found")
            return 1
    main_text = targets[0].read_text(encoding="utf-8")
    world_text = targets[1].read_text(encoding="utf-8")
    new_main, main_fixed = fix_main(main_text)
    new_world, world_fixed = fix_world(world_text)
    print(f"main.cpp : {main_fixed} broken string literal(s) to join")
    print(f"World.cpp: {'using geode_detail::hash01; to add' if world_fixed else 'nothing to change'}")
    if dry:
        print("Nothing written (--dry-run).")
        return 0
    for path, new_text, changed in ((targets[0], new_main, main_fixed), (targets[1], new_world, world_fixed)):
        if not changed:
            continue
        backup = path.with_name(path.name + f".{TAG}.bak")
        if not backup.exists():
            backup.write_bytes(path.read_bytes())
        path.write_text(new_text, encoding="utf-8")
        print(f"patched {path}   (backup: {backup.name})")
    print("Done. Run cbuild again; if new errors show up, send them.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
