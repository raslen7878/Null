#!/usr/bin/env python3
"""REDSTONE_ENCHANT_IDS: EnchantingTable.cpp uses EnchantmentId::FeatherFalling / Flame / Infinity / Punch,
but the enum EnchantmentId does not have them. This adds the missing names at the END of the enum (before its
Count-like sentinel, if there is one) so the numbers of the existing enchantments - and your saved worlds - do not
change. If the extraEnchantments array has a fixed numeric size that is too small, it is enlarged.
It prints the enum before and after. Nothing is written if the enum is not found or looks unusual.
Run from the project root:  python3 apply_fix_enchant_ids.py [--dry-run]
Backups: *.before_enchantids."""
import re
import sys
from pathlib import Path

MARK = "REDSTONE_ENCHANT_IDS"
DRY = "--dry-run" in sys.argv
WANTED = ["FeatherFalling", "Flame", "Infinity", "Punch"]
SENTINELS = {"Count", "COUNT", "Total", "Size", "Max", "End", "TypeCount", "EnchantmentCount"}


def die(msg):
    print(f"{MARK}: nothing changed. {msg}")
    sys.exit(1)


src = Path.cwd() / "src"
if not src.is_dir():
    die("src/ not found. Run from the project root.")
files = [p for p in src.rglob("*") if p.suffix in (".hpp", ".h", ".cpp") and ".before" not in p.name]
texts = {p: p.read_text(encoding="utf-8", errors="replace") for p in files}
enum_re = re.compile(r"(enum class EnchantmentId\b[^{;]*\{)(.*?)(\n?[ \t]*\};)", re.S)
holders = [p for p, t in texts.items() if enum_re.search(t)]
if len(holders) != 1:
    die(f"'enum class EnchantmentId' found in {len(holders)} files (expected 1).")
path = holders[0]
text = texts[path]
m = enum_re.search(text)
body = m.group(2)
if all(re.search(rf"\b{n}\b", body) for n in WANTED):
    print(f"{MARK}: already applied (the enum already has all four).")
    sys.exit(0)
print(f"{path.relative_to(Path.cwd())}: enum before:\n  enum class EnchantmentId {{{body.rstrip()}\n  }};")

# split into enumerators (keep comments on their lines)
lines = body.split("\n")
entries = []  # (line index, name)
for i, ln in enumerate(lines):
    code = ln.split("//")[0]
    for part in re.finditer(r"\b([A-Za-z_]\w*)\b(\s*=\s*[^,]+)?", code):
        entries.append((i, part.group(1), part))
        break  # one enumerator per line is the normal style
if any(re.search(r",\s*[A-Za-z_]", ln.split("//")[0]) for ln in lines):
    die("the enum has several enumerators on one line; send me the file instead.")
names = [e[1] for e in entries]
if not names:
    die("could not read the enumerators.")
sentinel = next((e for e in reversed(entries) if e[1] in SENTINELS), None)
missing = [n for n in WANTED if n not in names]
indent = re.match(r"[ \t]*", lines[entries[0][0]]).group(0)
real = [n for n in names if n not in SENTINELS]
needed = len(real) + len(missing)

new_lines = list(lines)
if sentinel is not None:
    idx = sentinel[0]
    add = [f"{indent}{n},   // {MARK}" for n in missing]
    new_lines[idx:idx] = add
    # a sentinel with an explicit number must grow too
    sidx = idx + len(add)
    new_lines[sidx] = re.sub(r"=\s*(\d+)", lambda mm: f"= {int(mm.group(1)) + len(missing)}", new_lines[sidx], count=1)
else:
    last = entries[-1][0]
    if not new_lines[last].rstrip().endswith(","):
        new_lines[last] = re.sub(r"(\S)(\s*(//.*)?)$", lambda mm: mm.group(1) + "," + mm.group(2), new_lines[last], count=1)
    add = [f"{indent}{n}{',' if k < len(missing) - 1 else ''}   // {MARK}" for k, n in enumerate(missing)]
    new_lines[last + 1:last + 1] = add
new_text = text[:m.start(2)] + "\n".join(new_lines) + text[m.end(2):]
print(f"enum after:\n  enum class EnchantmentId {{{chr(10).join(new_lines).rstrip()}\n  }};")
if sentinel is None:
    print("note: the enum has no Count-like last entry; check that nothing sizes an array from it.")

# fixed-size extraEnchantments array?
changes = {path: new_text}
arr_re = re.compile(r"(std::array<[^;>]*?,\s*)(\d+)(\s*>\s*extraEnchantments\b)")
for p, t in texts.items():
    t = changes.get(p, t)
    a = arr_re.search(t)
    if a:
        size = int(a.group(2))
        print(f"{p.relative_to(Path.cwd())}: extraEnchantments array size {size}, needs {needed}.")
        if size < needed:
            changes[p] = t[:a.start(2)] + str(needed) + t[a.end(2):]
            print(f"  -> enlarged to {needed}.")
        else:
            print("  -> big enough, left alone.")
    elif "extraEnchantments" in t and re.search(r"\bextraEnchantments\s*[\{;=]", t) and p.suffix in (".hpp", ".h"):
        d = re.search(r"[^\n]*\bextraEnchantments\b[^\n]*", t)
        print(f"{p.relative_to(Path.cwd())}: extraEnchantments declared as: {d.group(0).strip()}  (not changed; check its size)")

if DRY:
    print(f"{MARK}: dry-run OK.")
    sys.exit(0)
for p, t in changes.items():
    (p.parent / (p.name + ".before_enchantids")).write_text(texts[p], encoding="utf-8")
    p.write_text(t, encoding="utf-8")
print(f"{MARK}: done. Next: cbuild")
