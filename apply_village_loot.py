#!/usr/bin/env python3
"""VILLAGE_LOOT: chest tables from the .nbt files, and the processors (moss, crops, zombie).

    python3 apply_village_loot.py
    python3 tools/extract_village_processors.py ~/Minecraft
    python3 tools/make_villages.py && cmake --build build --target mini_voxel
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent
files = {}


def edit(name, old, new):
    text = files.setdefault(name, (ROOT / name).read_text(encoding="utf-8"))
    if text.count(old) != 1:
        raise SystemExit(f"ERROR: {name}: expected once: {old!r}. Nothing written.")
    files[name] = text.replace(old, new)


if (ROOT / "tools/extract_village_processors.py").exists():
    raise SystemExit("already applied")

EXTRACT = r'''#!/usr/bin/env python3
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
'''

J = "tools/village_jigsaw.py"
edit(J, "        root.anchor = (0, 0)\n", "        root.anchor = (0, 0)\n        root.element = element\n")
edit(J, "                    space.taken.append(node.bbox)\n",
        "                    space.taken.append(node.bbox)\n                    node.element = element\n")

M = "tools/make_villages.py"
edit(M, "import json\n", "import copy\nimport json\n")
edit(M, "    return piece\n\n\nCACHE = {}\n",
'''    piece.loot = {}
    for block in cs.load_nbt(path).get("blocks", []):
        table = (block.get("nbt") or {}).get("LootTable")
        if table:
            piece.loot[tuple(block["pos"])] = table.replace("minecraft:", "").removeprefix("chests/")
    return piece


def process(placed, lists, rng):
    """Apply each piece's processor list to its own copy of the cells."""
    for node in placed:
        rules = lists.get(node.element.get("processors"), [])
        if not rules:
            continue
        piece = copy.copy(node.piece)
        piece.cells = {}
        for pos, (name, props) in node.piece.cells.items():
            for source, chance, result in rules:
                hit = (name.endswith("_door") if source == "#door" else name == source)
                if hit and rng.random() < chance:
                    same = name.rsplit("_", 1)[-1] == result.rsplit("_", 1)[-1]
                    name, props = result, (props if same else {})
                    break
            piece.cells[pos] = (name, props)
        node.piece = piece


CACHE = {}
''')
edit(M, "            cells, size, mins = cs.flatten(\n",
        "            process(placed, processors, random.Random(f\"p{style}{number}\"))\n"
        "            cells, size, mins = cs.flatten(\n")
edit(M, "    kinds = []\n    tables = []\n",
        "    rules_file = ROOT / \"tools\" / \"village_processors.json\"\n"
        "    if not rules_file.exists():\n"
        "        raise SystemExit(\"ERROR: run tools/extract_village_processors.py first\")\n"
        "    processors = json.loads(rules_file.read_text(encoding=\"utf-8\"))\n"
        "    kinds = []\n    tables = []\n    chests = []\n")
edit(M, "            variants.append(data)\n",
        "            variants.append(data)\n"
        "            for node in placed:\n"
        "                for pos, table in getattr(node.piece, \"loot\", {}).items():\n"
        "                    x, y, z = (a - b for a, b in zip(node.world(pos), mins))\n"
        "                    chests.append((f\"village_{style}Variants[{number}]\", x, y, z, table))\n")
edit(M, "encoding=\"utf-8\")\n    print(\"wrote src/VillageData.cpp\")\n",
        "encoding=\"utf-8\")\n"
        "    with open(ROOT / \"src\" / \"VillageData.cpp\", \"a\", encoding=\"utf-8\") as out:\n"
        "        out.write(chest_code(chests))\n"
        "    print(\"wrote src/VillageData.cpp\")\n"
        "    print(f\"chests with a loot table: {len(chests)}\")\n")
edit(M, "def main():\n",
'''def chest_code(chests):
    lines = ["", "namespace structures {",
             "const char* villageChestTable(const Variant& v, int x, int y, int z) {"]
    for ref, x, y, z, table in chests:
        lines.append(f"    if (&v == &{ref} && x == {x} && y == {y} && z == {z}) return \\"{table}\\";")
    lines += ["    return nullptr;", "}", "}  // namespace structures", ""]
    return "\\n".join(lines)


def main():
''')

edit("src/VillageStructure.hpp", "bool villageGroundAnchor(const Variant& v, int lx, int lz, int& anchorX, int& anchorZ);\n",
     "bool villageGroundAnchor(const Variant& v, int lx, int lz, int& anchorX, int& anchorZ);\n"
     "// VILLAGE_LOOT: the table of the chest at this cell of a variant, or nullptr.\n"
     "const char* villageChestTable(const Variant& v, int lx, int ly, int lz);\n")
edit("src/VillageDataStub.cpp", "bool villageGroundAnchor(const Variant&, int, int, int&, int&) { return false; }\n",
     "bool villageGroundAnchor(const Variant&, int, int, int&, int&) { return false; }\n"
     "const char* villageChestTable(const Variant&, int, int, int) { return nullptr; }\n")

W = "src/World.cpp"
# a village column moves with the ground, so the chest has to be looked up at the moved height
edit(W, "                const int layer = y - site.y0;\n                if (dx < 0 || dz < 0 || layer < 0 || layer >= v.sizeY ||\n",
        "                int layer = y - site.y0;\n                if (dx < 0 || dz < 0 ||\n")
edit(W, "                structures::toLocal(v, site.turn, dx, dz, localX, localZ);\n"
        "                if (structures::blockAt(",
        "                structures::toLocal(v, site.turn, dx, dz, localX, localZ);\n"
        "                int anchorX = 0;\n"
        "                int anchorZ = 0;\n"
        "                if (structures::villageGroundAnchor(v, localX, localZ, anchorX, anchorZ)) { // VILLAGE_LOOT\n"
        "                    int turnedX = 0;\n"
        "                    int turnedZ = 0;\n"
        "                    structures::toTurned(v, site.turn, anchorX, anchorZ, turnedX, turnedZ);\n"
        "                    const int surface = sampleColumn(worldSeed, site.minX + turnedX, site.minZ + turnedZ,\n"
        "                                                     worldGeneratorVersion).height;\n"
        "                    layer -= std::clamp(std::max(surface, SeaY) - site.centerHeight, -10, 10);\n"
        "                }\n"
        "                if (layer < 0 || layer >= v.sizeY)\n"
        "                    continue;\n"
        "                if (structures::blockAt(")
edit(W, "                if (name == \"village\") {\n",
        "                if (name == \"village\") {\n"
        "                    if (const char* table = structures::villageChestTable(v, localX, layer, localZ))\n"
        "                        return table;\n")

for name, text in files.items():
    (ROOT / name).write_text(text, encoding="utf-8")
(ROOT / "tools/extract_village_processors.py").write_text(EXTRACT, encoding="utf-8")
ignore = ROOT / ".gitignore"
old = ignore.read_text(encoding="utf-8") if ignore.exists() else ""
if "village_processors.json" not in old:
    ignore.write_text(old + "\ntools/village_processors.json\n", encoding="utf-8")
print("VILLAGE_LOOT applied")
