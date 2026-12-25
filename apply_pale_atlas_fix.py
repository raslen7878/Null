#!/usr/bin/env python3
"""PALE_ATLAS_FIX: the Pale Garden pictures were put at the END of BLOCK_TILES (atlas tiles 280-290), but the
game's TextureTile enum has these tiles at 429-439 (after the glazed terracotta). So the game read EMPTY cells
(transparent ground!) and the cells 280-290 showed pale pictures instead of their real blocks.
This moves the 11 entries into PATCHED_BLOCK_TILES with the tile number the enum really has (computed by
compiling the enum, not guessed). Run from the project root, then regenerate the atlas:
    python3 apply_pale_atlas_fix.py [--dry-run]
    python3 assets/textures/generate_atlas.py --source-dir assets/textures --output-dir assets/textures
Idempotent (marker PALE_ATLAS_FIX). Backup generate_atlas.py.before_pale_atlas_fix. No C++ file changes.
"""
import math, re, subprocess, sys, tempfile
from pathlib import Path

MARK = "PALE_ATLAS_FIX"
dry = "--dry-run" in sys.argv
root = Path.cwd()

PALE = [("pale_oak_log.png", "PaleOakLogSide"), ("pale_oak_log_top.png", "PaleOakLogTop"),
        ("stripped_pale_oak_log.png", "StrippedPaleOakLogSide"),
        ("stripped_pale_oak_log_top.png", "StrippedPaleOakLogTop"),
        ("pale_oak_leaves.png", "PaleOakLeaves"), ("pale_moss_block.png", "PaleMossBlock"),
        ("pale_moss_carpet.png", "PaleMossCarpet"), ("pale_hanging_moss.png", "PaleHangingMoss"),
        ("pale_hanging_moss_tip.png", "PaleHangingMossTip"),
        ("closed_eyeblossom.png", "ClosedEyeblossom"), ("open_eyeblossom.png", "OpenEyeblossom")]
LABELS = {"PaleOakLogSide": "Pale oak log side", "PaleOakLogTop": "Pale oak log top",
          "StrippedPaleOakLogSide": "Stripped pale oak log side",
          "StrippedPaleOakLogTop": "Stripped pale oak log top", "PaleOakLeaves": "Pale oak leaves",
          "PaleMossBlock": "Pale moss block", "PaleMossCarpet": "Pale moss carpet",
          "PaleHangingMoss": "Pale hanging moss", "PaleHangingMossTip": "Pale hanging moss tip",
          "ClosedEyeblossom": "Closed eyeblossom", "OpenEyeblossom": "Open eyeblossom"}


def die(message):
    sys.exit(f"{MARK}: {message} Nothing changed.")


chunk = next((p for p in [root / "src/Chunk.hpp", *root.rglob("Chunk.hpp")]
              if p.exists() and ".before" not in p.name
              and "enum class TextureTile" in p.read_text(encoding="utf-8", errors="ignore")), None)
if chunk is None:
    die("Chunk.hpp (with enum class TextureTile) not found - run from the project root.")
text = chunk.read_text(encoding="utf-8")
m = re.search(r"^enum class TextureTile[^{]*\{.*?^\};", text, re.S | re.M)
if m is None:
    die("could not cut the TextureTile enum out of Chunk.hpp.")
names = [n for _, n in PALE]
program = "#include <cstdio>\n" + m.group(0) + "\nint main() {\n"
for n in names:
    if f"{n}" not in m.group(0):
        die(f"TextureTile has no entry {n} (apply_pale_garden.py first).")
    program += f'    std::printf("{n} %d\\n", static_cast<int>(TextureTile::{n}));\n'
program += f'    std::printf("TOTAL %d\\n", static_cast<int>(TextureTile::{names[-1]}) + 1);\n}}\n'
with tempfile.TemporaryDirectory() as tmp:
    src = Path(tmp) / "tiles.cpp"
    src.write_text(program)
    exe = Path(tmp) / "tiles"
    build = subprocess.run(["g++", "-std=c++17", str(src), "-o", str(exe)], capture_output=True, text=True)
    if build.returncode != 0:
        die("could not compile the enum with g++:\n" + build.stderr[:600])
    out = subprocess.run([str(exe)], capture_output=True, text=True).stdout
index = {}
for line in out.splitlines():
    key, value = line.split()
    index[key] = int(value)
total = index.pop("TOTAL")
print(f"{MARK}: tile numbers in the enum: " + ", ".join(f"{k}={v}" for k, v in index.items()))

gens = [p for p in root.rglob("generate_atlas.py")
        if ".before" not in p.name and "/." not in str(p)
        and not any(part.startswith(("build", "cmake-build")) for part in p.relative_to(root).parts)]
plan = []
for gen in sorted(gens, key=lambda p: len(p.parts)):
    t = gen.read_text(encoding="utf-8")
    if (t.count("\nBLOCK_TILES = (") != 1 or t.count("\nPATCHED_BLOCK_TILES = (") != 1
            or re.search(r"^BLOCK_ROWS = \d+", t, re.M) is None
            or re.search(r"^BLOCK_COLUMNS = \d+", t, re.M) is None):
        print(f"  {gen.relative_to(root)}: skipped (not the current generator)")
        continue
    if MARK in t:
        print(f"  {gen.relative_to(root)}: already fixed")
        continue
    b0 = t.index("\nBLOCK_TILES = (")
    b1 = t.index("\n)\n", b0)
    p0 = t.index("\nPATCHED_BLOCK_TILES = (")
    p1 = t.index("\n)\n", p0)
    block = t[b0:b1]
    removed = 0
    for filename, _ in PALE:
        pattern = re.compile(rf'^[ \t]*\("blocks/{re.escape(filename)}",[^\n]*\n', re.M)
        found = pattern.findall(block + "\n")
        if len(found) > 1:
            die(f"{gen}: {filename} appears {len(found)} times in BLOCK_TILES.")
        if found:
            block = pattern.sub("", block + "\n", count=1).rstrip("\n")
            removed += 1
    if removed != len(PALE):
        print(f"  {gen.relative_to(root)}: only {removed}/{len(PALE)} pale entries found in BLOCK_TILES")
        if removed == 0:
            if all(f'"blocks/{f}"' in t[p0:p1] for f, _ in PALE):
                print("    (they are already in PATCHED_BLOCK_TILES)")
                continue
            print(f"  {gen.relative_to(root)}: skipped (no pale entries in BLOCK_TILES - another project?)")
            continue
    used = {int(x) for x in re.findall(r"^\s*\((\d+),", t[p0:p1], re.M)}
    clash = [index[n] for _, n in PALE if index[n] in used]
    if clash:
        die(f"{gen}: tile numbers {clash} are already used in PATCHED_BLOCK_TILES.")
    add = "".join(f'\n    ({index[n]}, "blocks/{f}", "{LABELS[n]}"),   # {MARK}' for f, n in PALE)
    # the part after BLOCK_TILES up to PATCHED_BLOCK_TILES' end is rebuilt around the edited block
    new = t[:b0] + block + t[b1:p1] + add + t[p1:]
    rows = re.search(r"^BLOCK_ROWS = (\d+)([^\n]*)$", new, re.M)
    cols = int(re.search(r"^BLOCK_COLUMNS = (\d+)", new, re.M).group(1))
    need = math.ceil(total / cols)
    if int(rows.group(1)) < need:
        new = new.replace(rows.group(0), f"BLOCK_ROWS = {need}   # {MARK}{rows.group(2)}", 1)
        print(f"  BLOCK_ROWS raised to {need}: TextureAtlasLayout::BlockRows must be {need} too.")
    plan.append((gen, t, new))
if not plan:
    print(f"{MARK}: nothing to do.")
    sys.exit(0)
if dry:
    print(f"{MARK}: dry run OK - {len(plan)} generate_atlas.py would be patched.")
    sys.exit(0)
for gen, old, new in plan:
    backup = gen.with_name(gen.name + ".before_pale_atlas_fix")
    if not backup.exists():
        backup.write_text(old, encoding="utf-8")
    gen.write_text(new, encoding="utf-8")
    print(f"  {gen.relative_to(root)}: fixed")
print(f"{MARK}: done. Now regenerate the atlas:\n"
      "  python3 assets/textures/generate_atlas.py --source-dir assets/textures --output-dir assets/textures")
