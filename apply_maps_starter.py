#!/usr/bin/env python3
"""apply_maps_starter.py

Run from the project root:
    python3 apply_maps_starter.py

Once per world (a marker file <world>/maps/starter_given is written) the player gets
  * a Map of the start area (already made, hold it to see it)
  * a Cartography Table, 16 Paper, 1 Compass and 2 Empty Maps to try the recipes and the table
Works for new and for existing saves. Delete <world>/maps/starter_given to get the kit again.

main.cpp gets a copy named main.cpp.before_maps_starter. Nothing is written unless the anchor is
found. Running it twice is safe.
"""
import os
import shutil
import sys

ANCHOR = "    player.syncCamera(camera);\n    std::cout << \"Biome preview:"
NEW = '''    // MAPS_STARTER: once per world a ready map and the cartography table kit
    {
        const std::filesystem::path starterMarker = worldDirectory / "maps" / "starter_given";
        std::error_code starterError;
        if (!std::filesystem::exists(starterMarker, starterError)) {
            const int starterMapId = MapSystem::createMap(
                static_cast<int>(std::floor(player.position().x)),
                static_cast<int>(std::floor(player.position().z)));
            if (starterMapId > 0) {
                Inventory starterInventory = inventory;
                bool mapPlaced = false;
                for (std::size_t index = 0; index < Inventory::SlotCount && !mapPlaced; ++index) {
                    if (starterInventory.slot(index).empty()) {
                        mapPlaced = starterInventory.setSlot(index, ItemStack{
                            Block::Air, 1, ToolType::None, starterMapId, CraftItem::FilledMap});
                    }
                }
                (void)starterInventory.add(Block::CartographyTable, 1);
                (void)starterInventory.add(CraftItem::Paper, 16);
                (void)starterInventory.add(CraftItem::Compass, 1);
                (void)starterInventory.add(CraftItem::EmptyMap, 2);
                if (mapPlaced) {
                    inventory = starterInventory;
                    std::ofstream marker(starterMarker, std::ios::trunc);
                    if (marker) marker << "1\\n";
                }
            }
        }
    }
'''


def main():
    path = os.path.join(os.getcwd(), "src", "main.cpp")
    if not os.path.exists(path):
        print("Run this script from the project root (src/main.cpp not found).")
        return 1
    with open(path, "r", encoding="utf-8", newline="") as handle:
        text = handle.read()
    if "MAPS_STARTER" in text:
        print("Already applied.")
        return 0
    if "MapSystem::createMap" not in text or "FilledMap" not in text:
        print("Run apply_maps_items.py and apply_maps_system.py first.")
        return 1
    if text.count(ANCHOR) != 1:
        print("Nothing was changed. Anchor 'player.syncCamera(camera);' + 'Biome preview' found %d "
              "times (expected 1)." % text.count(ANCHOR))
        return 1
    text = text.replace(ANCHOR, NEW + ANCHOR, 1)
    if "#include <fstream>" not in text:
        first = text.find("#include <")
        text = text[:first] + "#include <fstream>\n" + text[first:]
    backup = path + ".before_maps_starter"
    if not os.path.exists(backup):
        shutil.copy2(path, backup)
    with open(path, "w", encoding="utf-8", newline="") as handle:
        handle.write(text)
    print("Starter map kit applied: src/main.cpp")
    return 0


if __name__ == "__main__":
    sys.exit(main())
