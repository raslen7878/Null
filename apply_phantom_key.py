#!/usr/bin/env python3
"""REDSTONE_PHANTOM_KEY: the phantom debug key moves from F2 (the villager uses F2) to F12.

Run from the project root:   python3 apply_phantom_key.py [--dry-run]
Only the two phantom lines in main.cpp change. Backup: main.cpp.before_phantom_key.
"""
import sys
from pathlib import Path

MARK = "REDSTONE_PHANTOM_KEY"
DRY = "--dry-run" in sys.argv


def die(msg):
    print(f"{MARK}: nothing changed. {msg}")
    sys.exit(1)


hits = [h for h in Path(".").rglob("main.cpp") if ".before" not in h.name and "build" not in h.parts]
main_p = Path("src/main.cpp") if Path("src/main.cpp").is_file() else (hits[0] if len(hits) == 1 else None)
if main_p is None:
    die("main.cpp not found exactly once. Run from the project root.")
text = main_p.read_text(encoding="utf-8")
if "// REDSTONE_PHANTOM: F12 puts a phantom" in text:
    print(f"{MARK}: already applied.")
    sys.exit(0)
old_comment = "        // REDSTONE_PHANTOM: F2 puts a phantom 8 blocks above where you look.\n"
old_key = "            const bool spawnPhantomKeyDown = glfwGetKey(window, GLFW_KEY_F2) == GLFW_PRESS;\n"
if text.count(old_comment) != 1 or text.count(old_key) != 1:
    die("the phantom key lines were not found exactly once in main.cpp (apply_phantom.py first?).")
text = text.replace(old_comment, "        // REDSTONE_PHANTOM: F12 puts a phantom 8 blocks above where you look.\n", 1)
text = text.replace(old_key, old_key.replace("GLFW_KEY_F2)", "GLFW_KEY_F12)"), 1)
if DRY:
    print(f"{MARK}: would change the phantom key to F12 in {main_p}.")
    sys.exit(0)
bk = main_p.with_name(main_p.name + ".before_phantom_key")
if not bk.exists():
    bk.write_bytes(main_p.read_bytes())
main_p.write_text(text, encoding="utf-8")
print(f"{MARK}: done. F12 now spawns the phantom; F2 is only the villager. Run cbuild.")
