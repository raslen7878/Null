#!/usr/bin/env python3
"""NETHER_HAND: shows the player's hand (and the held item) inside the Nether.
 * NetherGame.hpp/.cpp: runGame gets one more optional callback `drawSharedHand(deltaTime, aspect, swingHeld, swingNow)`
   (default empty, so NetherStandalone keeps compiling); called right after the drops are drawn.
   swingHeld = left mouse held, swingNow = right mouse just pressed (both false while the inventory is open).
 * main.cpp: passes a lambda that draws the normal HandRenderer with the selected inventory item.
Run from the project root. Options: --dry-run. Idempotent (marker NETHER_HAND), backups *.before_nether_hand.
Nothing is written unless every edit applies."""
import sys
from pathlib import Path

MARK = "NETHER_HAND"
BACKUP = ".before_nether_hand"


def die(msg):
    sys.exit(f"{MARK}: {msg} Nothing changed.")


root = next((c for c in (Path.cwd(), Path(__file__).resolve().parent) if (c / "src" / "main.cpp").exists()), None)
if root is None:
    die("src/main.cpp not found - run from the project root.")


def find(name, must):
    hits = [h for h in root.rglob(name) if not any(p.startswith("build") for p in h.parts)
            and ".before" not in h.name and must in h.read_text(encoding="utf-8", errors="ignore")]
    if len(hits) != 1:
        die(f"{name}: expected one file, found {len(hits)}.")
    return hits[0]


files = {"NetherGame.hpp": find("NetherGame.hpp", "damageSharedPlayer"),
         "NetherGame.cpp": find("NetherGame.cpp", "damageSharedPlayer"),
         "main.cpp": root / "src" / "main.cpp"}
text = {k: p.read_text(encoding="utf-8") for k, p in files.items()}
if any(MARK in t for t in text.values()):
    die("already applied.")


def edit(key, old, new):
    n = text[key].count(old)
    if n != 1:
        die(f"{key}: anchor found {n} times (expected 1): {old.strip()[:80]!r}")
    text[key] = text[key].replace(old, new)


edit("NetherGame.hpp", "const std::function<void(float, ::Vec3)>& damageSharedPlayer = {});",
     "const std::function<void(float, ::Vec3)>& damageSharedPlayer = {},\n"
     f"            const std::function<void(float, float, bool, bool)>& drawSharedHand = {{}});   // {MARK}")
edit("NetherGame.cpp", "const std::function<void(float, ::Vec3)>& damageSharedPlayer) {",
     "const std::function<void(float, ::Vec3)>& damageSharedPlayer,\n"
     f"                    const std::function<void(float, float, bool, bool)>& drawSharedHand) {{   // {MARK}")
edit("NetherGame.cpp", "        if (drawSharedDrops) drawSharedDrops(projection, view);\n",
     "        if (drawSharedDrops) drawSharedDrops(projection, view);\n"
     f"        if (drawSharedHand) {{   // {MARK}\n"
     "            static bool previousRightHand = false;\n"
     "            const bool rightDownHand = !inventoryOpen\n"
     "                && glfwGetMouseButton(window, GLFW_MOUSE_BUTTON_RIGHT) == GLFW_PRESS;\n"
     "            const bool leftDownHand = !inventoryOpen\n"
     "                && glfwGetMouseButton(window, GLFW_MOUSE_BUTTON_LEFT) == GLFW_PRESS;\n"
     "            drawSharedHand(deltaTime, height > 0 ? static_cast<float>(width) / height : 1.0f,\n"
     "                           leftDownHand, rightDownHand && !previousRightHand);\n"
     "            previousRightHand = rightDownHand;\n"
     "        }\n")
edit("main.cpp", "                const int netherResult = nether::runGame(\n",
     f"                const auto drawSharedHand = [&](float handDelta, float handAspect, bool swingHeld, bool swingNow) {{   // {MARK}\n"
     "                    HandRenderer::Frame handFrame;\n"
     "                    handFrame.deltaTime = handDelta;\n"
     "                    handFrame.aspect = handAspect;\n"
     "                    handFrame.fieldOfView = 70.0f * 3.14159265f / 180.0f;\n"
     "                    handFrame.light = 0.9f;\n"
     "                    handFrame.swingHeld = swingHeld;\n"
     "                    handFrame.swingNow = swingNow;\n"
     "                    handRenderer.draw(inventory.selectedStack(), textureAtlas, uiAtlas, handFrame);\n"
     "                };\n"
     "                const int netherResult = nether::runGame(\n")
edit("main.cpp", "                    sharedPlayerWearsGold, damageSharedPlayer);\n",
     "                    sharedPlayerWearsGold, damageSharedPlayer, drawSharedHand);\n")

if "--dry-run" in sys.argv:
    print(f"{MARK}: dry run OK ({len(files)} files)")
    sys.exit(0)
for key, path in files.items():
    backup = path.with_name(path.name + BACKUP)
    if not backup.exists():
        backup.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
    path.write_text(text[key], encoding="utf-8")
    print(f"  {path.relative_to(root)}: patched")
print(f"{MARK}: done. Rebuild: cbuild")
