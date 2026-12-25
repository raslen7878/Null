#!/usr/bin/env python3
"""NETHER_DROPS: dropping items and blocks inside the Nether, like in the main game.
 * With the inventory open: click OUTSIDE the panel while carrying a stack -> throws it (right click throws one);
   Q over a slot throws one item, Ctrl+Q throws the whole stack.
 * Thrown stacks fly in the look direction, can be picked up again after 1.2 s, and live in the Nether dimension.
Adds one more optional callback to nether::runGame (works with or without apply_nether_hand.py, any order).
Run from the project root. Options: --dry-run. Idempotent (marker NETHER_DROPS), backups *.before_nether_drops."""
import sys
from pathlib import Path

MARK = "NETHER_DROPS"
BACKUP = ".before_nether_drops"
PARAM_TYPE = "const std::function<void(double, double, int, ::Vec3, ::Vec3)>&"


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


def add_param(key, start_marker, end_marker, param):
    t = text[key]
    if t.count(start_marker) != 1:
        die(f"{key}: {start_marker!r} found {t.count(start_marker)} times (expected 1).")
    s = t.index(start_marker)
    e = t.find(end_marker, s)
    if e < 0:
        die(f"{key}: end of the runGame parameter list not found.")
    text[key] = t[:e] + param + t[e:]


add_param("NetherGame.hpp", "int runGame(", ");",
          f",\n            {PARAM_TYPE} dropSharedStack = {{}}")
add_param("NetherGame.cpp", "int nether::runGame(", ") {",
          f",\n                    {PARAM_TYPE} dropSharedStack")
edit("NetherGame.cpp", "        previousInventoryLeft = inventoryLeft;\n",
     f"        // {MARK}: throwing stacks out of the inventory.\n"
     "        {\n"
     "            const bool dropKeyDown = glfwGetKey(window, GLFW_KEY_Q) == GLFW_PRESS;\n"
     "            static bool previousDropKey = false;\n"
     "            if (inventoryOpen && dropSharedStack) {\n"
     "                double dropCursorX = 0.0;\n"
     "                double dropCursorY = 0.0;\n"
     "                glfwGetCursorPos(window, &dropCursorX, &dropCursorY);\n"
     "                const float dropYaw = application.yaw * Pi / 180.0f;\n"
     "                const float dropPitch = application.pitch * Pi / 180.0f;\n"
     "                const float lookX = std::cos(dropYaw) * std::cos(dropPitch);\n"
     "                const float lookY = std::sin(dropPitch);\n"
     "                const float lookZ = std::sin(dropYaw) * std::cos(dropPitch);\n"
     "                const nether::Vec3 body = player.position();\n"
     "                const ::Vec3 dropOrigin{body.x + lookX * 0.6f,\n"
     "                                        body.y + nether::Player::EyeHeight - 0.25f + lookY * 0.6f,\n"
     "                                        body.z + lookZ * 0.6f};\n"
     "                const ::Vec3 dropDirection{lookX, lookY, lookZ};\n"
     "                if (inventoryLeft && !previousInventoryLeft)\n"
     "                    dropSharedStack(dropCursorX, dropCursorY, 0, dropOrigin, dropDirection);\n"
     "                if (inventoryRight && !previousInventoryRight)\n"
     "                    dropSharedStack(dropCursorX, dropCursorY, 1, dropOrigin, dropDirection);\n"
     "                if (dropKeyDown && !previousDropKey) {\n"
     "                    const bool ctrl = glfwGetKey(window, GLFW_KEY_LEFT_CONTROL) == GLFW_PRESS\n"
     "                        || glfwGetKey(window, GLFW_KEY_RIGHT_CONTROL) == GLFW_PRESS;\n"
     "                    dropSharedStack(dropCursorX, dropCursorY, ctrl ? 3 : 2, dropOrigin, dropDirection);\n"
     "                }\n"
     "            }\n"
     "            previousDropKey = dropKeyDown;\n"
     "        }\n"
     "        previousInventoryLeft = inventoryLeft;\n")

edit("main.cpp", "                const int netherResult = nether::runGame(\n",
     f"                const auto dropSharedStack = [&](double cursorX, double cursorY, int action,\n"
     f"                                                 Vec3 origin, Vec3 direction) {{   // {MARK}\n"
     "                    int framebufferWidth = 0;\n"
     "                    int framebufferHeight = 0;\n"
     "                    int windowWidth = 0;\n"
     "                    int windowHeight = 0;\n"
     "                    glfwGetFramebufferSize(window, &framebufferWidth, &framebufferHeight);\n"
     "                    glfwGetWindowSize(window, &windowWidth, &windowHeight);\n"
     "                    if (framebufferWidth <= 0 || framebufferHeight <= 0\n"
     "                        || windowWidth <= 0 || windowHeight <= 0) return;\n"
     "                    cursorX *= static_cast<double>(framebufferWidth) / windowWidth;\n"
     "                    cursorY *= static_cast<double>(framebufferHeight) / windowHeight;\n"
     "                    const int slot = inventoryUI.slotAt(framebufferWidth, framebufferHeight,\n"
     "                                                        cursorX, cursorY, true, recipeBook.open);\n"
     "                    ItemStack thrown{};\n"
     "                    if (action <= 1) {   // click outside the panel with a carried stack\n"
     "                        if (slot >= 0 || carried.empty()) return;\n"
     "                        if (inventoryUI.panelContains(framebufferWidth, framebufferHeight,\n"
     "                                                      cursorX, cursorY, false)) return;\n"
     "                        thrown = carried;\n"
     "                        if (action == 1 && thrown.count > 1) thrown.count = 1;\n"
     "                    } else {   // Q (one item) or Ctrl+Q (the stack) over a slot\n"
     "                        if (slot < 0 || inventory.slot(static_cast<std::size_t>(slot)).empty()) return;\n"
     "                        if (!inventory.takeFromSlot(static_cast<std::size_t>(slot), action == 3, thrown)) return;\n"
     "                    }\n"
     "                    if (thrown.empty()) return;\n"
     "                    const Vec3 velocity{direction.x * 4.0f, direction.y * 4.0f + 1.5f, direction.z * 4.0f};\n"
     "                    const bool spawned = thrown.isCraftItem()\n"
     "                        ? droppedItems.spawnCraftStack(thrown.craftItem, thrown.count, origin, velocity,\n"
     "                                                       false, 0.0f, 1.2f)\n"
     "                        : droppedItems.spawnStack(thrown, origin, velocity, false, 0.0f, 1.2f);\n"
     "                    if (spawned) {\n"
     "                        droppedItems.markLastAsNether(true);\n"
     "                        if (action <= 1) {\n"
     "                            carried.count -= thrown.count;\n"
     "                            if (carried.count <= 0) carried = {};\n"
     "                        }\n"
     "                    } else if (action >= 2) {\n"
     "                        insertStack(inventory, thrown);\n"
     "                    }\n"
     "                };\n"
     "                const int netherResult = nether::runGame(\n")
add_param("main.cpp", "nether::runGame(", ");", ", dropSharedStack")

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
