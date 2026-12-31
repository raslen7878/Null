#!/usr/bin/env python3
"""VILLAGE_JIGSAW: make_villages.py uses the real pools and jigsaw rules.

    python3 apply_village_jigsaw.py              (project root; needs tools/village_jigsaw.py)
    python3 tools/make_villages.py
    cmake -S . -B build && cmake --build build --target mini_voxel
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent
files = {}


def edit(name, old, new):
    text = files.setdefault(name, (ROOT / name).read_text(encoding="utf-8"))
    if text.count(old) != 1:
        raise SystemExit(f"ERROR: {name}: expected once: {old!r}. Nothing written.")
    files[name] = text.replace(old, new)


def cut(name, start, end, new):
    """Replace everything from `start` up to (not including) `end`."""
    text = files.setdefault(name, (ROOT / name).read_text(encoding="utf-8"))
    a, b = text.find(start), text.find(end)
    if a < 0 or b < a:
        raise SystemExit(f"ERROR: {name}: {start!r} .. {end!r} not found. Nothing written.")
    files[name] = text[:a] + new + text[b:]


if not (ROOT / "tools/village_jigsaw.py").exists():
    raise SystemExit("copy village_jigsaw.py to tools/ first")

M = "tools/make_villages.py"
edit(M, "import random\n", "import json\nimport random\n")
edit(M, "import convert_structures as cs\n", "import convert_structures as cs\nimport village_jigsaw\n")
edit(M, "VARIANTS = 4\n", "VARIANTS = 8\nPOOLS = ROOT / \"tools\" / \"village_pools.json\"\n")
# the guessed weights are replaced by the pools
cut(M, "def read_weights():", "class VillageMapper", "")
NEW = '''def read_piece(path):
    """A Piece whose jigsaws also carry the joint and the two priorities."""
    piece = cs.Piece(path)
    extra = {tuple(b["pos"]): b.get("nbt") or {} for b in cs.load_nbt(path).get("blocks", [])}
    for jigsaw in piece.jigsaws:
        nbt = extra.get(tuple(jigsaw["pos"]), {})
        jigsaw["joint"] = nbt.get("joint")
        jigsaw["selection"] = nbt.get("selection_priority", 0)
        jigsaw["placement"] = nbt.get("placement_priority", 0)
    return piece


CACHE = {}


def load_template(template):
    """'village/plains/streets/corner_01' -> Piece, or None."""
    if template not in CACHE:
        path = SOURCE / (template.replace("minecraft:", "").removeprefix("village/") + ".nbt")
        CACHE[template] = read_piece(path) if path.exists() else None
    return CACHE[template]


'''
cut(M, "def box(item):", "def keep_roads(", NEW)
edit(M, "        if not item.piece.follows_ground:\n", "        if item.rigid:\n")
edit(M, "        lo, hi = box(item)\n", "        lo, hi = item.bbox\n")
edit(M, "    game = cs.Game(", "    if not POOLS.exists():\n"
     "        raise SystemExit(f\"ERROR: {POOLS} not found: run tools/extract_village_pools.py first\")\n"
     "    assembler = village_jigsaw.Assembler(json.loads(POOLS.read_text(encoding=\"utf-8\")), load_template)\n"
     "    game = cs.Game(")
cut(M, "    print(f\"piece weights", "    kinds = []\n    tables = []\n", "")
edit(M, "            placed = max((assemble(style, random.Random(f\"{style}{number}{t}\")) for t in range(6)), key=len)\n",
     "            placed = assembler.assemble(f\"village/{style}/town_centers\",\n"
     "                                        random.Random(f\"{style}{number}\"))\n")
edit(M, "    print(\"wrote src/VillageData.cpp\")\n",
     "    print(\"wrote src/VillageData.cpp\")\n"
     "    print(f\"features skipped (trees, piles): {assembler.features}\")\n"
     "    if assembler.missing:\n"
     "        print(f\"missing .nbt files ({len(assembler.missing)}):\", sorted(assembler.missing)[:10])\n")

W = "src/World.cpp"
# 80 blocks from the start piece: chunks up to 96 blocks away must see the village
edit(W, "    {\"village\", 6301, placement::VillageSpacing * ChunkSize, 0, 1.0f, 0, 8, 48,\n",
     "    {\"village\", 6301, placement::VillageSpacing * ChunkSize, 0, 1.0f, 0, 8, 96,\n")
# the ground test stays around the town centre, however far the streets go
edit(W, "    const int quarterX = std::max(1, width / 4);\n    const int quarterZ = std::max(1, depth / 4);\n",
     "    const int limit = rule.javaSpread ? 12 : 1 << 20; // VILLAGE_JIGSAW\n"
     "    const int quarterX = std::clamp(width / 4, 1, limit);\n"
     "    const int quarterZ = std::clamp(depth / 4, 1, limit);\n")

for name, text in files.items():
    (ROOT / name).write_text(text, encoding="utf-8")
print("VILLAGE_JIGSAW applied: now run  python3 tools/make_villages.py")
