#!/usr/bin/env python3
"""apply_cave_spider_key.py - debug spawn key for the cave spider: press F6
while aiming at a block; the cave spider appears in the cell next to it, like the other
spawn keys (H chicken, N wolf ...).  Usage: python3 apply_cave_spider_key.py [project_root]
Independent of apply_cave_spider_main.py. Backup: main.cpp.bak_cave_spider_key"""
import os
import shutil
import sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else "."
path = os.path.join(ROOT, "src", "main.cpp")
if not os.path.exists(path):
    sys.exit(f"ERROR: {path} not found (run this from the project root)")
if os.path.exists(path + ".bak_cave_spider_key"):
    sys.exit("key already added (backup exists)")

text = open(path, encoding="utf-8").read()
ANCHOR = "        spawnWolfKeyWasDown = spawnWolfKeyDown;\n"
NEW = ANCHOR + """        // CAVE_SPIDER: F6 spawns a cave spider where you aim (debug key).
        static bool spawnCaveSpiderKeyWasDown = false;
        const bool spawnCaveSpiderKeyDown =
            glfwGetKey(window, GLFW_KEY_F6) == GLFW_PRESS;
        if (spawnCaveSpiderKeyDown && !spawnCaveSpiderKeyWasDown && hasTarget && !inventoryOpen &&
            !craftingOpen && !signEditorOpen) {
            entityManager.spawn(std::make_unique<Spider>(spawnPoint(), true));
        }
        spawnCaveSpiderKeyWasDown = spawnCaveSpiderKeyDown;
"""
if text.count(ANCHOR) != 1:
    sys.exit(f"ERROR: expected 1 anchor match, found {text.count(ANCHOR)}")
shutil.copy2(path, path + ".bak_cave_spider_key")
open(path, "w", encoding="utf-8", newline="\n").write(text.replace(ANCHOR, NEW))
print("patched", path, "- key F6 spawns a cave spider")
