#!/usr/bin/env python3
"""REDSTONE_PHANTOM_KEY2: make the phantom debug key robust.
F12 (or F2 from the older script) -> spawns a phantom ~6 blocks above and ~6 ahead of the CAMERA.
No block target needed, works with any view. Prints a line to the console on spawn.
Run from project root: python3 apply_phantom_key2.py [--dry-run]   Backup: main.cpp.before_phantom_key2
"""
import re, sys
from pathlib import Path
MARK = "REDSTONE_PHANTOM_KEY2"
DRY = "--dry-run" in sys.argv
def die(m):
    print(f"{MARK}: nothing changed. {m}"); sys.exit(1)
hits = [h for h in Path(".").rglob("main.cpp") if ".before" not in h.name and "build" not in h.parts]
p = Path("src/main.cpp") if Path("src/main.cpp").is_file() else (hits[0] if len(hits) == 1 else None)
if p is None: die("main.cpp not found exactly once. Run from the project root.")
t = p.read_text(encoding="utf-8")
if MARK in t:
    print(f"{MARK}: already applied."); sys.exit(0)
pat = re.compile(r"        // REDSTONE_PHANTOM: F\d+ puts a phantom[^\n]*\n        \{\n"
                 r"            static bool spawnPhantomKeyWasDown = false;\n.*?"
                 r"            spawnPhantomKeyWasDown = spawnPhantomKeyDown;\n        \}\n", re.S)
ms = pat.findall(t)
if len(ms) != 1: die(f"phantom key block found {len(ms)} times (apply_phantom.py first?).")
new = (f"        // {MARK}: F12 spawns a phantom above and ahead of the camera (no block target needed).\n"
"        {\n"
"            static bool spawnPhantomKeyWasDown = false;\n"
"            const bool spawnPhantomKeyDown = glfwGetKey(window, GLFW_KEY_F12) == GLFW_PRESS;\n"
"            if (spawnPhantomKeyDown && !spawnPhantomKeyWasDown\n"
"                && !inventoryOpen && !craftingOpen && !signEditorOpen) {\n"
"                const Vec3 camFwd = camera.forward();\n"
"                Vec3 phantomPoint{camera.position.x + camFwd.x * 6.0f,\n"
"                                  camera.position.y + 6.0f,\n"
"                                  camera.position.z + camFwd.z * 6.0f};\n"
"                entityManager.spawn(std::make_unique<Phantom>(phantomPoint));\n"
"                std::cout << \"Phantom spawned at \" << phantomPoint.x << ' ' << phantomPoint.y\n"
"                          << ' ' << phantomPoint.z << std::endl;\n"
"            }\n"
"            spawnPhantomKeyWasDown = spawnPhantomKeyDown;\n"
"        }\n")
t2 = pat.sub(lambda m: new, t, count=1)
if DRY:
    print(f"{MARK}: would replace the phantom key block in {p}."); sys.exit(0)
bk = p.with_name(p.name + ".before_phantom_key2")
if not bk.exists(): bk.write_bytes(p.read_bytes())
p.write_text(t2, encoding="utf-8")
print(f"{MARK}: done. F12 spawns a phantom; the console prints 'Phantom spawned at ...'. Run cbuild.")
