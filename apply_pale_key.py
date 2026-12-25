#!/usr/bin/env python3
"""PALE_GARDEN_KEY: the Pale Garden teleport on J (instead of [).

  * J is free for the teleport: the "spawn baby chicken" key (a second use of J: pressing J spawned
    a drowned AND a baby chicken) is removed. Baby chickens still come from breeding (the . key).
  * the "spawn drowned" key moves from J to [ so it is not lost.

    python3 apply_pale_key.py [project_root] [--key=J] [--drowned=LEFT_BRACKET]    Undo: --undo
Backup: main.cpp.before_pale_key
"""
import re
import sys
from pathlib import Path

args = [a for a in sys.argv[1:] if not a.startswith("--")]
options = dict(a[2:].split("=", 1) for a in sys.argv[1:] if a.startswith("--") and "=" in a)
ROOT = Path(args[0]).resolve() if args else Path.cwd()
KEY = "GLFW_KEY_" + options.get("key", "J").upper()
DROWNED = "GLFW_KEY_" + options.get("drowned", "LEFT_BRACKET").upper()
SUFFIX = ".before_pale_key"

found = [p for p in ROOT.rglob("main.cpp")
         if "PALE_GARDEN_TELEPORT" in p.read_text(encoding="utf-8", errors="ignore")
         and not any(part.startswith(("build", "cmake-build")) for part in p.relative_to(ROOT).parts)]
if len(found) != 1:
    sys.exit("main.cpp with the Pale Garden teleport not found (run apply_pale_garden.py first)")
main = found[0]
backup = main.with_name(main.name + SUFFIX)

if "--undo" in sys.argv:
    if backup.exists():
        main.write_text(backup.read_text(encoding="utf-8"), encoding="utf-8")
        backup.unlink()
        print("restored", main)
    sys.exit(0)

text = main.read_text(encoding="utf-8")
original = text

text, count = re.subn(r"(constexpr int PaleGardenTeleportKey = )GLFW_KEY_\w+;", rf"\1{KEY};", text)
if count != 1:
    sys.exit("PaleGardenTeleportKey not found")
text = re.sub(r"(// PALE_GARDEN_TELEPORT: )\S+( = the nearest Pale Garden)",
              lambda m: m.group(1) + options.get("key", "J").upper() + m.group(2), text)

baby = ("        const bool spawnBabyChickenKeyDown = glfwGetKey(window, GLFW_KEY_J) == GLFW_PRESS;\n"
        "        if (spawnBabyChickenKeyDown && !spawnBabyChickenKeyWasDown && hasTarget\n"
        "            && !inventoryOpen && !craftingOpen) {\n"
        "            entityManager.spawn(std::make_unique<Chicken>(spawnPoint(), true));\n"
        "        }\n"
        "        spawnBabyChickenKeyWasDown = spawnBabyChickenKeyDown;\n")
declaration = "        static bool spawnBabyChickenKeyWasDown = false;\n"
if KEY == "GLFW_KEY_J":
    if baby in text:
        text = text.replace(baby, "        // PALE_GARDEN_KEY: the baby chicken key (J) was removed; breed chickens with the . key.\n")
        text = text.replace(declaration, "", 1)
    drowned = "const bool spawnDrownedKeyDown = glfwGetKey(window, GLFW_KEY_J) == GLFW_PRESS;"
    if drowned in text:
        text = text.replace(drowned, f"const bool spawnDrownedKeyDown = glfwGetKey(window, {DROWNED}) == GLFW_PRESS;"
                            "   // PALE_GARDEN_KEY")
if text == original:
    print("Already done.")
    sys.exit(0)
if not backup.exists():
    backup.write_text(original, encoding="utf-8")
main.write_text(text, encoding="utf-8")
print(f"patched {main}: Pale Garden teleport = {KEY}; drowned spawn = {DROWNED}")
