#!/usr/bin/env python3
# Netherite items float in lava instead of burning. Run from the project root.
import pathlib, re, sys

path = pathlib.Path("src/DroppedItems.cpp")
source = path.read_text()
if "floatsInLava" in source:
    sys.exit("Already applied.")

def enum_names(header, enum):
    text = pathlib.Path(header).read_text()
    match = re.search(r"enum class " + enum + r"\b[^{]*\{(.*?)\n\};", text, re.S)
    if not match:
        sys.exit(f"{header}: enum {enum} not found. Nothing was changed.")
    body = re.sub(r"//.*", "", match.group(1))
    return [n for n in re.findall(r"\b(\w*(?:Netherite|AncientDebris)\w*)\b", body)]

checks = []
for field, enum, header in (("craftItem", "CraftItem", "src/Inventory.hpp"),
                            ("type", "Block", "src/Chunk.hpp"),
                            ("tool", "ToolType", None),
                            ("armor", "ArmorType", None)):
    if header is None:
        header = next((str(p) for p in pathlib.Path("src").rglob("*.hpp")
                       if re.search(r"enum class " + enum + r"\b[^;{]*\{", p.read_text())), None)
        if header is None:
            sys.exit(f"enum {enum} not found. Nothing was changed.")
    names = enum_names(header, enum)
    checks += [f"item.{field} == {enum}::{name}" for name in names]
    print(f"{enum}: {', '.join(names) or '-'}")

helper = ("// NETHERITE_FIREPROOF: these items do not burn, they rise to the lava surface.\n"
          "bool floatsInLava(const DroppedItem& item) {\n    return "
          + " ||\n           ".join(checks) + ";\n}\n\n"
          "void floatUp(DroppedItem& item) {\n"
          "    item.velocity.x *= 0.9f;\n"
          "    item.velocity.z *= 0.9f;\n"
          "    item.velocity.y = 1.5f;\n"
          "    item.grounded = false;\n}\n\n")

def replace(old, new):
    global source
    if source.count(old) != 1:
        sys.exit(f"src/DroppedItems.cpp: expected 1 match:\n{old}\nNothing was changed.")
    source = source.replace(old, new)

replace("void DroppedItems::burnInLava(const World& world) {\n",
        "namespace {\n\n" + helper + "} // namespace\n\n"
        "void DroppedItems::burnInLava(const World& world) {\n")
replace("        const DroppedItem& item = dropped[index];\n        Block cell = Block::Air;\n",
        "        DroppedItem& item = dropped[index];\n        Block cell = Block::Air;\n")
replace("            isAnyLava(cell)) {\n            dropped.erase(",
        "            isAnyLava(cell)) {\n"
        "            if (floatsInLava(item)) {\n"
        "                floatUp(item);\n"
        "                ++index;\n"
        "                continue;\n"
        "            }\n"
        "            dropped.erase(")
replace("        const DroppedItem& item = dropped[index];\n        if (item.netherDimension && !item.projectile && inLava(item.position)) {\n",
        "        DroppedItem& item = dropped[index];\n"
        "        if (item.netherDimension && !item.projectile && inLava(item.position)) {\n"
        "            if (floatsInLava(item)) {\n"
        "                floatUp(item);\n"
        "                ++index;\n"
        "                continue;\n"
        "            }\n")
path.with_name("DroppedItems.cpp.before_fireproof").write_text(path.read_text())
path.write_text(source)
print("patched src/DroppedItems.cpp")
