#!/usr/bin/env python3
"""ATLAS_ENUM_FIX: block pictures that sit in the wrong atlas cell (they show as EMPTY = see-through blocks).

generate_atlas.py puts every BLOCK_TILES entry at the cell = its position in the list, but the game reads the
cell = the TextureTile enum value in Chunk.hpp, and the enum grew in the middle since (doors, shaped blocks...).
This script finds the enum value of each listed block picture by COMPILING the enum (no guessing) and moves
the picture to PATCHED_BLOCK_TILES with that number. Covers the Pale Garden (11 pictures) and the Mangrove
wood (10 pictures: logs, leaves, roots, muddy roots, propagule - their leaves and roots were see-through).
Safe to run again (each picture is handled on its own); it also completes an earlier apply_pale_atlas_fix.py.

Run from the project root, then regenerate the atlas and copy it where the game reads it:
    python3 apply_atlas_enum_fix.py [--dry-run]
    python3 assets/textures/generate_atlas.py --source-dir assets/textures --output-dir assets/textures
Backup: generate_atlas.py.before_atlas_enum_fix.  No C++ file is changed (so nothing needs rebuilding).
"""
import math, re, subprocess, sys, tempfile
from pathlib import Path

MARK = "ATLAS_ENUM_FIX"
dry = "--dry-run" in sys.argv
root = Path.cwd()

# (picture path in the generator, TextureTile name, label)
PICTURES = [
    ("blocks/mangrove_log.png", "MangroveLogSide", "Mangrove log side"),
    ("blocks/mangrove_log_top.png", "MangroveLogTop", "Mangrove log top"),
    ("blocks/stripped_mangrove_log.png", "StrippedMangroveLogSide", "Stripped mangrove log side"),
    ("blocks/stripped_mangrove_log_top.png", "StrippedMangroveLogTop", "Stripped mangrove log top"),
    ("blocks/mangrove_leaves.png", "MangroveLeaves", "Mangrove leaves"),
    ("blocks/mangrove_roots_side.png", "MangroveRootsSide", "Mangrove roots side"),
    ("blocks/mangrove_roots_top.png", "MangroveRootsTop", "Mangrove roots top"),
    ("blocks/muddy_mangrove_roots_side.png", "MuddyMangroveRootsSide", "Muddy mangrove roots side"),
    ("blocks/muddy_mangrove_roots_top.png", "MuddyMangroveRootsTop", "Muddy mangrove roots top"),
    ("blocks/mangrove_propagule_hanging.png", "MangrovePropaguleHanging", "Mangrove propagule"),
    ("blocks/pale_oak_log.png", "PaleOakLogSide", "Pale oak log side"),
    ("blocks/pale_oak_log_top.png", "PaleOakLogTop", "Pale oak log top"),
    ("blocks/stripped_pale_oak_log.png", "StrippedPaleOakLogSide", "Stripped pale oak log side"),
    ("blocks/stripped_pale_oak_log_top.png", "StrippedPaleOakLogTop", "Stripped pale oak log top"),
    ("blocks/pale_oak_leaves.png", "PaleOakLeaves", "Pale oak leaves"),
    ("blocks/pale_moss_block.png", "PaleMossBlock", "Pale moss block"),
    ("blocks/pale_moss_carpet.png", "PaleMossCarpet", "Pale moss carpet"),
    ("blocks/pale_hanging_moss.png", "PaleHangingMoss", "Pale hanging moss"),
    ("blocks/pale_hanging_moss_tip.png", "PaleHangingMossTip", "Pale hanging moss tip"),
    ("blocks/closed_eyeblossom.png", "ClosedEyeblossom", "Closed eyeblossom"),
    ("blocks/open_eyeblossom.png", "OpenEyeblossom", "Open eyeblossom"),
]


def die(message):
    sys.exit(f"{MARK}: {message} Nothing changed.")


chunk = next((p for p in [root / "src/Chunk.hpp", *root.rglob("Chunk.hpp")]
              if p.exists() and ".before" not in p.name and "build" not in p.relative_to(root).parts[0]
              and "enum class TextureTile" in p.read_text(encoding="utf-8", errors="ignore")), None)
if chunk is None:
    die("Chunk.hpp (with enum class TextureTile) not found - run from the project root.")
m = re.search(r"^enum class TextureTile[^{]*\{.*?^\};", chunk.read_text(encoding="utf-8"), re.S | re.M)
if m is None:
    die("could not cut the TextureTile enum out of Chunk.hpp.")
present = [(p, n, l) for p, n, l in PICTURES if re.search(rf"\b{n}\b", m.group(0))]
program = "#include <cstdio>\n" + m.group(0) + "\nint main() {\n"
for _, n, _ in present:
    program += f'    std::printf("{n} %d\\n", static_cast<int>(TextureTile::{n}));\n'
program += "    return 0;\n}\n"
with tempfile.TemporaryDirectory() as tmp:
    src = Path(tmp) / "tiles.cpp"
    src.write_text(program)
    exe = Path(tmp) / "tiles"
    build = subprocess.run(["g++", "-std=c++17", str(src), "-o", str(exe)], capture_output=True, text=True)
    if build.returncode != 0:
        die("could not compile the enum with g++:\n" + build.stderr[:600])
    out = subprocess.run([str(exe)], capture_output=True, text=True).stdout
index = {k: int(v) for k, v in (line.split() for line in out.splitlines())}
total = max(index.values()) + 1
print(f"{MARK}: {len(index)} tile numbers read from the enum (e.g. "
      + ", ".join(f"{k}={v}" for k, v in list(index.items())[:3]) + ")")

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
    b0 = t.index("\nBLOCK_TILES = (")
    b1 = t.index("\n)\n", b0)
    block = t[b0:b1] + "\n"
    removed = added = 0
    additions = ""
    for path, name, label in present:
        pattern = re.compile(rf'^[ \t]*\("{re.escape(path)}",[^\n]*\n', re.M)
        hits = pattern.findall(block)
        if len(hits) > 1:
            die(f"{gen}: {path} appears {len(hits)} times in BLOCK_TILES.")
        if hits:
            block = pattern.sub("", block, count=1)
            removed += 1
    # PATCHED_BLOCK_TILES of the text with the plain block already cut
    new_t = t[:b0] + block.rstrip("\n") + t[b1:]
    p0 = new_t.index("\nPATCHED_BLOCK_TILES = (")
    p1 = new_t.index("\n)\n", p0)
    patched = new_t[p0:p1]
    for path, name, label in present:
        existing = re.search(rf'^\s*\((\d+),\s*"{re.escape(path)}"', patched, re.M)
        if existing:
            if int(existing.group(1)) != index[name]:
                die(f"{gen}: {path} is in PATCHED_BLOCK_TILES as tile {existing.group(1)} "
                    f"but the enum says {index[name]}.")
            continue
        if re.search(rf"^\s*\({index[name]},", patched, re.M):
            die(f"{gen}: tile number {index[name]} ({name}) is already used by another picture.")
        additions += f'\n    ({index[name]}, "{path}", "{label}"),   # {MARK}'
        added += 1
    if added == 0 and removed == 0:
        print(f"  {gen.relative_to(root)}: already correct")
        continue
    new_t = new_t[:p1] + additions + new_t[p1:]
    rows = re.search(r"^BLOCK_ROWS = (\d+)([^\n]*)$", new_t, re.M)
    cols = int(re.search(r"^BLOCK_COLUMNS = (\d+)", new_t, re.M).group(1))
    need = math.ceil(total / cols)
    if int(rows.group(1)) < need:
        new_t = new_t.replace(rows.group(0), f"BLOCK_ROWS = {need}   # {MARK}{rows.group(2)}", 1)
        print(f"  BLOCK_ROWS raised to {need}: TextureAtlasLayout::BlockRows must be {need} too.")
    print(f"  {gen.relative_to(root)}: {removed} picture(s) taken out of BLOCK_TILES, {added} placed at their enum tile")
    plan.append((gen, t, new_t))
if not plan:
    print(f"{MARK}: nothing to do.")
    sys.exit(0)
if dry:
    print(f"{MARK}: dry run OK - {len(plan)} generate_atlas.py would be patched.")
    sys.exit(0)
for gen, old, new in plan:
    backup = gen.with_name(gen.name + ".before_atlas_enum_fix")
    if not backup.exists():
        backup.write_text(old, encoding="utf-8")
    gen.write_text(new, encoding="utf-8")
print(f"{MARK}: done. Now regenerate the atlas and copy it to build/assets/textures if the game reads it there:\n"
      "  python3 assets/textures/generate_atlas.py --source-dir assets/textures --output-dir assets/textures")
