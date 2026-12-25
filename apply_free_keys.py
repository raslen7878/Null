#!/usr/bin/env python3
"""apply_free_keys.py - frees debug keys in src/main.cpp and moves the new mobs to easy keys.

Usage: python3 apply_free_keys.py [project_root]

REMOVES the test keys of: zombie (F6), husk (F7, see REMOVE_HUSK), drowned ([),
skeleton (;), nautilus (V), the villager-trade goods ("`", emeralds + crops) and the
Pale Garden teleport (J).  (B - saddle / fish for the nautilus - is left alone.)

MOVES the keys of the mobs added earlier (only if their scripts were already applied):
cave spider (right bracket) -> F6    mule (apostrophe) -> F7    iron golem (backslash) -> V
The three apply_*.py spawn scripts already use the new keys, so they can be run before or after
this one.  Backup: main.cpp.bak_free_keys. Nothing is written unless every step matches.
"""
import os
import shutil
import sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else "."
REMOVE_HUSK = True  # set to False to keep the husk key (F7); then the mule keeps ' instead

NEW_KEYS = {"cave": "F6", "mule": "F7" if REMOVE_HUSK else "J", "golem": "V"}

PATH = os.path.join(ROOT, "src", "main.cpp")
if not os.path.exists(PATH):
    sys.exit(f"ERROR: {PATH} not found (run this from the project root)")
if os.path.exists(PATH + ".bak_free_keys"):
    sys.exit("Already applied (main.cpp.bak_free_keys exists). Nothing changed.")

BLOCKS = {
    'zombie': '        const bool spawnZombieKeyDown = glfwGetKey(window, GLFW_KEY_F6) == GLFW_PRESS;\n        if (spawnZombieKeyDown && !spawnZombieKeyWasDown && hasTarget && !inventoryOpen &&\n            !craftingOpen && !signEditorOpen) {\n            entityManager.spawn(std::make_unique<Zombie>(spawnPoint(), ZombieModel::Skin::Zombie));\n        }\n        spawnZombieKeyWasDown = spawnZombieKeyDown;\n',
    'husk': '        const bool spawnHuskKeyDown = glfwGetKey(window, GLFW_KEY_F7) == GLFW_PRESS;\n        if (spawnHuskKeyDown && !spawnHuskKeyWasDown && hasTarget && !inventoryOpen &&\n            !craftingOpen && !signEditorOpen) {\n            entityManager.spawn(std::make_unique<Zombie>(spawnPoint(), ZombieModel::Skin::Husk));\n        }\n        spawnHuskKeyWasDown = spawnHuskKeyDown;\n',
    'drowned': '        const bool spawnDrownedKeyDown =\n            glfwGetKey(window, GLFW_KEY_LEFT_BRACKET) == GLFW_PRESS; // PALE_GARDEN_KEY\n        if (spawnDrownedKeyDown && !spawnDrownedKeyWasDown && hasTarget && !inventoryOpen &&\n            !craftingOpen && !signEditorOpen) {\n            entityManager.spawn(std::make_unique<Zombie>(spawnPoint(), ZombieModel::Skin::Drowned));\n        }\n        spawnDrownedKeyWasDown = spawnDrownedKeyDown;\n',
    'skeleton': '        // SKELETON: ; (semicolon) puts a skeleton where you look.\n        {\n            static bool spawnSkeletonKeyWasDown = false;\n            const bool spawnSkeletonKeyDown = glfwGetKey(window, GLFW_KEY_SEMICOLON) == GLFW_PRESS;\n            if (spawnSkeletonKeyDown && !spawnSkeletonKeyWasDown && hasTarget && !inventoryOpen &&\n                !craftingOpen && !signEditorOpen) {\n                entityManager.spawn(std::make_unique<Skeleton>(spawnPoint()));\n            }\n            spawnSkeletonKeyWasDown = spawnSkeletonKeyDown;\n        }\n',
    'emerald': '        // VILLAGER_TRADES (debug): the ` key (left of 1) gives emeralds and crops to try trading.\n        {\n            static bool giveTradeGoodsKeyWasDown = false;\n            const bool giveTradeGoodsKeyDown =\n                glfwGetKey(window, GLFW_KEY_GRAVE_ACCENT) == GLFW_PRESS;\n            if (giveTradeGoodsKeyDown && !giveTradeGoodsKeyWasDown && !inventoryOpen\n                && !craftingOpen && !signEditorOpen) {\n                inventory.add(CraftItem::Emerald, 64);\n                inventory.add(CraftItem::Wheat, 64);\n                inventory.add(CraftItem::Carrot, 64);\n                inventory.add(CraftItem::Potato, 64);\n                inventory.add(CraftItem::Beetroot, 64);\n            }\n            giveTradeGoodsKeyWasDown = giveTradeGoodsKeyDown;\n        }\n',
    'nautilus': '        static bool spawnNautilusKeyWasDown = false;\n        const bool spawnNautilusKeyDown = glfwGetKey(window, GLFW_KEY_V) == GLFW_PRESS;\n        if (spawnNautilusKeyDown && !spawnNautilusKeyWasDown && !inventoryOpen && !craftingOpen &&\n            !signEditorOpen) {\n            // The nautilus appears 2.5 blocks in front of the player (it needs\n            // water).\n            const Vec3 f = camera.forward();\n            const float length = std::sqrt(f.x * f.x + f.z * f.z);\n            const float fx = length > 0.001f ? f.x / length : 1.0f;\n            const float fz = length > 0.001f ? f.z / length : 0.0f;\n            const Vec3 feet = player.position();\n            const bool babyNautilus = glfwGetKey(window, GLFW_KEY_LEFT_SHIFT) == GLFW_PRESS;\n            entityManager.spawn(std::make_unique<Nautilus>(\n                Vec3{feet.x + fx * 2.5f, feet.y + 0.5f, feet.z + fz * 2.5f}, babyNautilus));\n        }\n        spawnNautilusKeyWasDown = spawnNautilusKeyDown;\n',
    'pale': '        // PALE_GARDEN_TELEPORT: J = the nearest Pale Garden, press again for the\n        // next one.\n        constexpr int PaleGardenTeleportKey = GLFW_KEY_J;\n        const bool paleGardenKeyDown = glfwGetKey(window, PaleGardenTeleportKey) == GLFW_PRESS;\n        if (paleGardenKeyDown && !paleGardenKeyWasDown && !inventoryOpen && !craftingOpen &&\n            !signEditorOpen && sleepTimer < 0.0f) {\n            clearBiomePreview();\n            bool found =\n                teleportToNearestBiome(BiomeType::PaleGarden, 300, 6144, paleGardenVisited);\n            if (!found && !paleGardenVisited.empty()) { // all of them visited: start again\n                paleGardenVisited.clear();\n                found = teleportToNearestBiome(BiomeType::PaleGarden, 300, 6144, paleGardenVisited);\n            }\n            if (found) {\n                std::cout << "Teleported to a Pale Garden\\n";\n            } else {\n                std::cerr << "Could not find another Pale Garden within 6144 blocks\\n";\n            }\n        }\n        paleGardenKeyWasDown = paleGardenKeyDown;\n',
    'decl_zombie': '    bool spawnZombieKeyWasDown = false;\n',
    'decl_husk': '    bool spawnHuskKeyWasDown = false;\n',
    'decl_drowned': '    bool spawnDrownedKeyWasDown = false;\n',
    'decl_pale': '    bool paleGardenKeyWasDown = false;                  // PALE_GARDEN_TELEPORT\n    std::vector<std::pair<int, int>> paleGardenVisited; // pale gardens already visited by the key\n',
}

REMOVE = ["zombie", "drowned", "skeleton", "emerald", "nautilus", "pale",
          "decl_zombie", "decl_drowned", "decl_pale"]
if REMOVE_HUSK:
    REMOVE += ["husk", "decl_husk"]

text = open(PATH, encoding="utf-8").read()

for name in REMOVE:
    old = BLOCKS[name]
    count = text.count(old)
    if count != 1:
        sys.exit(f"ERROR: block '{name}' found {count} times (expected 1) - main.cpp differs from "
                 "the version I read. Nothing was changed.")
    text = text.replace(old, "")
    print("removed", name)

# ---- move the keys of the mobs added earlier (only when they exist)
def rename(label, pairs, new_key):
    global text
    if not all(text.count(old) == 1 for old, _ in pairs[:1]):
        print(f"skip   {label}: its spawn key is not in main.cpp (script not applied yet, or "
              "already moved)")
        return
    if text.count("GLFW_KEY_" + new_key + ")") + text.count("GLFW_KEY_" + new_key + ",") > 0:
        sys.exit(f"ERROR: GLFW_KEY_{new_key} is still used elsewhere in main.cpp. Nothing changed.")
    for old, new in pairs:
        if text.count(old) != 1:
            sys.exit(f"ERROR: expected 1 match for {old!r} ({label}). Nothing changed.")
        text = text.replace(old, new)
    print(f"moved  {label} -> {new_key}")

rename("cave spider", [
    ("glfwGetKey(window, GLFW_KEY_RIGHT_BRACKET)", f"glfwGetKey(window, GLFW_KEY_{NEW_KEYS['cave']})"),
    ("// CAVE_SPIDER: ] spawns a cave spider", f"// CAVE_SPIDER: {NEW_KEYS['cave']} spawns a cave spider"),
], NEW_KEYS["cave"])
rename("mule", [
    ("glfwGetKey(window, GLFW_KEY_APOSTROPHE)", f"glfwGetKey(window, GLFW_KEY_{NEW_KEYS['mule']})"),
    ("// MULE: ' (apostrophe) spawns a mule", f"// MULE: {NEW_KEYS['mule']} spawns a mule"),
], NEW_KEYS["mule"])
rename("iron golem", [
    ("glfwGetKey(window, GLFW_KEY_BACKSLASH)", f"glfwGetKey(window, GLFW_KEY_{NEW_KEYS['golem']})"),
    ("// IRON_GOLEM: \\ (backslash) spawns", f"// IRON_GOLEM: {NEW_KEYS['golem']} spawns"),
], NEW_KEYS["golem"])

shutil.copy2(PATH, PATH + ".bak_free_keys")
open(PATH, "w", encoding="utf-8", newline="\n").write(text)
print("patched", PATH)
print(f"\nSpawn keys now: cave spider = {NEW_KEYS['cave']}, mule = {NEW_KEYS['mule']}, "
      f"iron golem = {NEW_KEYS['golem']}")
