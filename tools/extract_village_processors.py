#!/usr/bin/env python3
"""Reads ProcessorLists.java (local reference) -> tools/village_processors.json (keep out of git).

    python3 tools/extract_village_processors.py <folder that holds ProcessorLists.java>
Rules that depend on the block already in the world (streets over water) are left out.
"""
import json
import re
import sys
from pathlib import Path

from extract_village_pools import arguments, calls


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    found = sorted(Path(sys.argv[1]).expanduser().rglob("ProcessorLists.java"))
    if not found:
        raise SystemExit("ERROR: ProcessorLists.java not found")
    text = found[0].read_text(encoding="utf-8")
    lists = {}
    for match in re.finditer(r"register\(context,\s*(\w+),", text):
        args = arguments(text, match.start() + len("register"))[0]
        rules = []
        for rule in calls(args[2], "new ProcessorRule"):
            if len(rule) != 3 or "AlwaysTrueTest" not in rule[1]:
                continue
            test, out = rule[0], re.search(r"Blocks\.(\w+)", rule[2])
            block = re.search(r"BlockMatchTest\(Blocks\.(\w+)(?:,\s*([\d.]+)f)?", test)
            if out is None:
                continue
            if "BlockTags.DOORS" in test:
                rules.append(["#door", 1.0, out.group(1).lower()])
            elif block:
                rules.append([block.group(1).lower(), float(block.group(2) or 1), out.group(1).lower()])
        lists[match.group(1).lower()] = rules
    target = Path(__file__).resolve().parent / "village_processors.json"
    target.write_text(json.dumps(lists, indent=1), encoding="utf-8")
    print(f"wrote {target}: {len(lists)} lists, {sum(map(len, lists.values()))} rules")


if __name__ == "__main__":
    main()
