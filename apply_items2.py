#!/usr/bin/env python3
"""apply_items2.py - batch 2: shearing sheep with Shears.

  * Right click a sheep while holding Shears -> 1-3 Wool, costs 1 durability.
  * The sheep becomes bare (wool layer is not drawn) and cannot be sheared again.
  * Wool grows back after 150-240 s (6x faster while the sheep grazes).
  * A bare sheep drops no wool when killed.
  * The right click does not also place a block / open something.
Needs batch 1 (ToolType::Shears). Edits: Sheep.hpp, Sheep.cpp, main.cpp.

Run from the project root:
    python3 apply_items2.py --dry-run
    python3 apply_items2.py
Backups: <name>.before_items2. Nothing is written unless ALL anchors are found.
"""
import argparse
import shutil
import sys
from pathlib import Path

TAG = "before_items2"


class Edit:
    def __init__(self, label, find, replace, marker):
        self.label, self.find, self.replace, self.marker = label, find, replace, marker


SHEEP_HPP = "src/entities/mobs/passive/sheep/Sheep.hpp"
SHEEP_CPP = "src/entities/mobs/passive/sheep/Sheep.cpp"

EDITS = {
    SHEEP_HPP: [
        Edit("declare shear()", "void onHurt(bool died) override;",
             "void onHurt(bool died) override;\n"
             "    // Returns true (and queues 1-3 wool drops) when the sheep was shorn.\n"
             "    bool shear();\n"
             "    bool isSheared() const { return sheared; }",
             "bool shear();"),
        Edit("sheared state", "int lastStepIndex{0};",
             "int lastStepIndex{0};\n"
             "    bool sheared{false};\n"
             "    float woolRegrowTimer{0.0f};",
             "bool sheared{false};"),
    ],
    SHEEP_CPP: [
        Edit("no wool drop when bare",
             "pendingDrops.push_back({Block::Air, 1, ToolType::None, 0, CraftItem::Wool});",
             "if (!sheared) {\n"
             "            pendingDrops.push_back({Block::Air, 1, ToolType::None, 0, CraftItem::Wool});\n"
             "        }",
             "if (!sheared) {"),
        Edit("shear() definition",
             "void Sheep::update(World& world, Vec3, float deltaTime) {",
             "bool Sheep::shear() {\n"
             "    if (dying || sheared) return false;\n"
             "    static std::mt19937 shearRandom{std::random_device{}()};\n"
             "    sheared = true;\n"
             "    woolRegrowTimer = randomRange(150.0f, 240.0f);\n"
             "    const int count = std::uniform_int_distribution<int>(1, 3)(shearRandom);\n"
             "    pendingDrops.push_back({Block::Air, count, ToolType::None, 0, CraftItem::Wool});\n"
             "    pendingSounds.push_back(MobSound::SheepSay);\n"
             "    return true;\n"
             "}\n\n"
             "void Sheep::update(World& world, Vec3, float deltaTime) {",
             "bool Sheep::shear() {"),
        Edit("wool regrows",
             "    Vec3 direction{0.0f, 0.0f, 0.0f};\n    float speed = WanderSpeed;",
             "    if (sheared) {\n"
             "        // Grazing (head down) makes the wool grow back much faster.\n"
             "        woolRegrowTimer -= deltaTime * (grazing ? 6.0f : 1.0f);\n"
             "        if (woolRegrowTimer <= 0.0f) sheared = false;\n"
             "    }\n\n"
             "    Vec3 direction{0.0f, 0.0f, 0.0f};\n    float speed = WanderSpeed;",
             "woolRegrowTimer -="),
        Edit("hide wool layer", "if (wool != nullptr) {",
             "if (wool != nullptr && !sheared) {", "wool != nullptr && !sheared"),
    ],
    "src/main.cpp": [
        Edit("shear on right click", "        bool ateFood = false;",
             "        bool shearedSheep = false;\n"
             "        if (mobInFront && rightClicked && !inventoryOpen && !craftingOpen\n"
             "            && !worldMouseBlockedUntilRelease && meleeTarget != nullptr\n"
             "            && meleeTarget->mobType() == MobType::Sheep) {\n"
             "            const std::size_t shearSlot =\n"
             "                Inventory::MainSlotCount + inventory.selectedHotbar();\n"
             "            const ItemStack& shearHeld = inventory.slot(shearSlot);\n"
             "            if (shearHeld.isTool() && shearHeld.tool == ToolType::Shears\n"
             "                && static_cast<Sheep*>(meleeTarget)->shear()) {\n"
             "                inventory.damageTool(shearSlot, ToolType::Shears);\n"
             "                shearedSheep = true;\n"
             "            }\n"
             "        }\n"
             "        bool ateFood = false;",
             "bool shearedSheep = false;"),
        Edit("do not place a block while shearing",
             "if (!ateFood && !inventoryOpen && !craftingOpen",
             "if (!ateFood && !shearedSheep && !inventoryOpen && !craftingOpen",
             "!ateFood && !shearedSheep"),
    ],
}


def apply_edit(text, edit):
    if edit.marker in text:
        return text, "skipped"
    if text.count(edit.find) != 1:
        return text, "missing"
    return text.replace(edit.find, edit.replace), "applied"


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    root = args.root.resolve()

    new_contents, problems = {}, []
    print("Checking anchors...")
    for relative, edits in EDITS.items():
        path = root / relative
        if not path.exists():
            problems.append(f"{relative}: file not found")
            continue
        text = original = path.read_text(encoding="utf-8")
        for edit in edits:
            text, status = apply_edit(text, edit)
            print(f"  {status:8} {relative}: {edit.label}")
            if status == "missing":
                problems.append(f"{relative}: anchor '{edit.label}' not found exactly once")
        if text != original:
            new_contents[path] = text

    tools_hpp = root / "src/Tools.hpp"
    if tools_hpp.exists() and "Shears" not in tools_hpp.read_text(encoding="utf-8"):
        problems.append("src/Tools.hpp has no ToolType::Shears - run apply_items1.py first")

    if problems:
        print("\nNOTHING WAS CHANGED. Problems:")
        for p in problems:
            print("  - " + p)
        return 1
    if args.dry_run:
        print(f"\nDry run OK: {len(new_contents)} file(s) would be changed.")
        return 0
    for path, text in new_contents.items():
        backup = path.with_name(path.name + "." + TAG)
        if not backup.exists():
            shutil.copy2(path, backup)
        path.write_text(text, encoding="utf-8")
        print(f"  wrote {path.relative_to(root)}")
    print("\nDone. Rebuild:  cmake --build build")
    print("Test: hold Shears, right click a sheep (spawn one with H). Wool drops, the sheep")
    print("      turns bare, and the wool grows back after a few minutes.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
