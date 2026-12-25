#!/usr/bin/env python3
"""REDSTONE_TRIDENT_KEY: two reliable ways to get a trident when the starting kit finds the inventory full.
 * ' (apostrophe) key: adds one trident to your inventory (prints a message if there is no room).
 * The backslash kit (empty inventory + bow + arrows) also gives a trident now.
Needs apply_trident_item.py first. Only main.cpp changes.
Run from the project root:  python3 apply_trident_key.py [--dry-run]
Backup: main.cpp.before_tridentkey. Writes nothing unless every anchor is found."""
import re
import sys
from pathlib import Path

MARK = "REDSTONE_TRIDENT_KEY"
DRY = "--dry-run" in sys.argv


def die(msg):
    print(f"{MARK}: nothing changed. {msg}")
    sys.exit(1)


hits = [p for p in (Path.cwd() / "src").rglob("main.cpp") if ".before" not in p.name]
if len(hits) != 1:
    die(f"main.cpp found {len(hits)} times under src/ (expected 1). Run from the project root.")
p = hits[0]
t = p.read_text(encoding="utf-8")
if MARK in t:
    print(f"{MARK}: already applied.")
    sys.exit(0)
if "REDSTONE_TRIDENT_ITEM" not in t:
    die("run apply_trident_item.py first.")


def sub1(pattern, repl, label):
    global t
    found = list(re.finditer(pattern, t, re.M))
    if len(found) != 1:
        die(f"anchor '{label}' found {len(found)} times in main.cpp (expected 1).")
    m = found[0]
    t = t[:m.start()] + repl(m) + t[m.end():]


sub1(r"^([ \t]*)\(void\)inventory\.add\(CraftItem::Arrow, 64\);\n",
     lambda m: m.group(0) + f"{m.group(1)}(void)inventory.add(CraftItem::Trident, 1); // {MARK}\n", "bow kit")
sub1(r"^([ \t]*)bowKitKeyWasDown = bowKitKeyDown;\n",
     lambda m: m.group(0) +
     f"{m.group(1)}{{ // {MARK}: apostrophe key = one trident\n"
     f"{m.group(1)}    static bool tridentKeyWasDown = false;\n"
     f"{m.group(1)}    const bool tridentKeyDown = glfwGetKey(window, GLFW_KEY_APOSTROPHE) == GLFW_PRESS;\n"
     f"{m.group(1)}    if (tridentKeyDown && !tridentKeyWasDown && !inventoryOpen && !craftingOpen &&\n"
     f"{m.group(1)}        !chestOpen && !furnaceOpen && !brewingStandOpen && !signEditorOpen &&\n"
     f"{m.group(1)}        !typingSearch) {{\n"
     f"{m.group(1)}        if (inventory.add(CraftItem::Trident, 1) == 0)\n"
     f"{m.group(1)}            std::cout << \"Trident added to the inventory\\n\";\n"
     f"{m.group(1)}        else\n"
     f"{m.group(1)}            std::cout << \"Inventory full: free a slot, or press backslash for the kit\\n\";\n"
     f"{m.group(1)}    }}\n"
     f"{m.group(1)}    tridentKeyWasDown = tridentKeyDown;\n"
     f"{m.group(1)}}}\n", "bowKitKeyWasDown")
if DRY:
    print(f"{MARK}: dry-run OK.")
    sys.exit(0)
(p.parent / (p.name + ".before_tridentkey")).write_text(p.read_text(encoding="utf-8"), encoding="utf-8")
p.write_text(t, encoding="utf-8")
print(f"{MARK}: done. Next: cbuild. In game: ' gives a trident; backslash = kit (empties the inventory!).")
