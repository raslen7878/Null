#!/usr/bin/env python3
"""VILLAGE_FEATURES: hay and other piles, trees, flowers, cactus in villages.

    python3 apply_village_features.py && python3 tools/make_villages.py
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent
files = {}


def edit(name, old, new):
    text = files.setdefault(name, (ROOT / name).read_text(encoding="utf-8"))
    if text.count(old) != 1:
        raise SystemExit(f"ERROR: {name}: expected once: {old!r}. Nothing written.")
    files[name] = text.replace(old, new)


if (ROOT / "tools/village_features.py").exists():
    raise SystemExit("already applied")

FEATURES = r'''"""Stand-ins for the village placed features: small random pieces with one jigsaw facing down."""


class FeaturePiece:
    size = (1, 1, 1)
    feature = True

    def __init__(self, name, rng):
        self.name = name
        self.jigsaws = [{"pos": (0, 0, 0), "front": "down", "top": "south", "pool": "empty",
                         "name": None, "target": "", "final": "structure_void"}]
        self.cells = {}
        build(self.cells, name.removesuffix("_village"), rng)


def put(cells, x, y, z, name, **props):
    cells[(x, y, z)] = (name, props)


def build(cells, kind, rng):
    if kind.startswith("pile_"):
        block = {"pile_hay": "hay_block", "pile_melon": "melon", "pile_pumpkin": "pumpkin",
                 "pile_snow": "snow_block", "pile_ice": "packed_ice"}[kind]
        props = {"axis": "y"} if block == "hay_block" else {}
        for x in range(-2, 3):
            for z in range(-2, 3):
                far = abs(x) + abs(z)
                if far == 0 or (far <= 2 and rng.random() < 0.5 / far):
                    put(cells, x, 0, z, block, **props)
        if rng.random() < 0.5:
            put(cells, 0, 1, 0, block, **props)
    elif kind in ("oak", "acacia"):
        height = rng.randint(4, 6)
        for y in range(height - 2, height + 2):
            radius = 2 if y < height else 1
            for x in range(-radius, radius + 1):
                for z in range(-radius, radius + 1):
                    if not (abs(x) == radius and abs(z) == radius):
                        put(cells, x, y, z, kind + "_leaves")
        for y in range(height):
            put(cells, 0, y, 0, kind + "_log", axis="y")
    elif kind in ("spruce", "pine"):
        height = rng.randint(6, 8)
        for y in range(2, height + 1):
            radius = 0 if y == height else 1 + (y % 2 == 0 and y < height - 2)
            for x in range(-radius, radius + 1):
                for z in range(-radius, radius + 1):
                    if abs(x) + abs(z) <= radius:
                        put(cells, x, y, z, "spruce_leaves")
        for y in range(height):
            put(cells, 0, y, 0, "spruce_log", axis="y")
    elif kind == "patch_cactus":
        for _ in range(3):
            x, z = rng.randint(-4, 4), rng.randint(-4, 4)
            for y in range(rng.randint(1, 3)):
                put(cells, x, y, z, "cactus")
    else:
        choices = {"flower_plain": ["dandelion", "poppy", "oxeye_daisy", "cornflower"],
                   "patch_taiga_grass": ["short_grass", "fern"],
                   "patch_berry_bush": ["sweet_berry_bush"]}.get(kind, [])
        for _ in range(12 if choices else 0):
            x, z = rng.randint(-4, 4), rng.randint(-4, 4)
            name = rng.choice(choices)
            put(cells, x, 0, z, name, **({"age": "3"} if name == "sweet_berry_bush" else {}))
'''

J = "tools/village_jigsaw.py"
edit(J, "import convert_structures as cs\n", "import convert_structures as cs\nfrom village_features import FeaturePiece\n")
edit(J, '    return jigsaw["target"] == key["name"]\n', '    return key["name"] is None or jigsaw["target"] == key["name"]\n')
edit(J, '            if element["type"] == "feature":  # trees, hay piles: not built yet\n'
        '                self.features += 1\n'
        '                return None\n'
        '            piece = self.piece(element)\n',
        '            if element["type"] == "feature":\n'
        '                piece, rigid = FeaturePiece(element["feature"], rng), True\n'
        '            else:\n'
        '                piece = self.piece(element)\n')
edit(J, "                    space.taken.append(node.bbox)\n",
        "                    space.taken.append(node.bbox)\n"
        "                    if element[\"type\"] == \"feature\":\n"
        "                        self.features += 1\n")

M = "tools/make_villages.py"
# pieces are stamped over the features, never the other way round
edit(M, "            cells, size, mins = cs.flatten(placed)\n",
        "            cells, size, mins = cs.flatten(\n"
        "                sorted(placed, key=lambda n: not getattr(n.piece, \"feature\", False)))\n")
# a whole tree or pile moves with the ground of one column
edit(M, "    return columns, anchors\n",
        "    for item in placed:\n"
        "        if item.anchor is None or not getattr(item.piece, \"feature\", False):\n"
        "            continue\n"
        "        group = anchors.index((item.anchor[0] - mins[0], item.anchor[1] - mins[2]))\n"
        "        for pos in item.piece.cells:\n"
        "            x, _, z = item.world(pos)\n"
        "            i = (z - mins[2]) * size[0] + x - mins[0]\n"
        "            if columns[i] < 0:\n"
        "                columns[i] = group\n"
        "    return columns, anchors\n")
edit(M, "features skipped (trees, piles)", "features placed")

for name, text in files.items():
    (ROOT / name).write_text(text, encoding="utf-8")
(ROOT / "tools/village_features.py").write_text(FEATURES, encoding="utf-8")
print("VILLAGE_FEATURES applied: run  python3 tools/make_villages.py")
