#!/usr/bin/env python3
"""Adds the .cpp files that define the given symbols to every CMake target that already
compiles nether/NetherWorld.cpp (the cause of "undefined reference" link errors).

Usage:  python3 tools/fix_nether_sources.py generateFortresses startFortress
        python3 tools/fix_nether_sources.py NetherEntityManager::update
Idempotent. Makes CMakeLists.txt.before_nether_sources first.
It only edits CMakeLists.txt; it reports when it cannot find a definition.
"""
import re
import shutil
import sys
from pathlib import Path

CMAKE = Path("CMakeLists.txt")
ANCHOR = re.compile(r"^(\s*)nether/NetherWorld\.cpp\s*$", re.MULTILINE)


def is_definition(text, name):
    """True when `name(...)` is followed by a function body (a definition, not a call)."""
    for match in re.finditer(r"(?<![\w.>])" + re.escape(name) + r"\s*\(", text):
        depth, i = 1, match.end()
        while i < len(text) and depth:
            depth += {"(": 1, ")": -1}.get(text[i], 0)
            i += 1
        rest = re.match(r"\s*(?:const\s*|noexcept\s*|override\s*)*([{:])", text[i:])
        if depth == 0 and rest:
            return True
    return False


def main():
    symbols = sys.argv[1:]
    if not symbols:
        print(__doc__)
        return 1
    if not CMAKE.exists():
        print("ERROR: run from the project root")
        return 1
    cmake = CMAKE.read_text()
    files = sorted(p for p in Path("nether").rglob("*.cpp")
                   if "build" not in p.parts and not p.name.endswith("Game.cpp"))
    needed, missing = [], []
    for symbol in symbols:
        found = [p for p in files if is_definition(p.read_text(errors="ignore"), symbol)]
        if not found:
            missing.append(symbol)
        for path in found:
            if path.as_posix() not in needed:
                needed.append(path.as_posix())
    for symbol in missing:
        print("NOT FOUND: no .cpp under nether/ defines", symbol)
    def listed(path):
        # files under nether/entities/ are collected by a glob in CMakeLists.txt
        return path in cmake or (path.startswith("nether/entities/")
                                 and "nether/entities/*.cpp" in cmake)

    to_add = [p for p in needed if not listed(p)]
    for path in needed:
        print(("already listed: " if listed(path) else "will add:       ") + path)
    if not to_add:
        return 1 if missing else 0
    targets = len(ANCHOR.findall(cmake))
    if targets == 0:
        print("ERROR: no target lists nether/NetherWorld.cpp on its own line")
        return 1
    shutil.copy2(CMAKE, Path(str(CMAKE) + ".before_nether_sources"))
    text = ANCHOR.sub(lambda m: m.group(0) + "".join("\n%s%s" % (m.group(1), p) for p in to_add), cmake)
    CMAKE.write_text(text)
    print("Added %d file(s) to %d target(s). Re-run: cmake -S . -B build && cmake --build build" % (len(to_add), targets))
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
