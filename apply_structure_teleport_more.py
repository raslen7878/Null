#!/usr/bin/env python3
"""apply_structure_teleport_more.py  (STRUCTURE_TELEPORT_MORE) - keys for the new structures.

    Shift + F10   the NEXT kind of structure, and you go to the nearest one of it:
                  ruined portal -> shipwreck -> beached shipwreck -> warm ocean ruin -> ocean ruin -> igloo
                  (a kind with none within 8192 blocks is skipped)
    Shift + F9    ANOTHER one of the kind you are on (the next nearest)

For the structures on the sea floor you end up in the water next to them (swim down).
Every F key was already taken, so F9 and F10 (spawn villager / glow squid) now ignore Shift,
exactly like F11 / F12 did in apply_structure_teleport.py.

Needs apply_structure_teleport.py and apply_structures_pack2.py.     Run:   python3 apply_structure_teleport_more.py
Backup src/main.cpp.before_teleport_more         Undo: python3 apply_structure_teleport_more.py --undo
"""
import shutil
import sys
from pathlib import Path

TAG = "STRUCTURE_TELEPORT_MORE"
ROOT = Path(__file__).resolve().parent
ROOT = ROOT if (ROOT / "src").is_dir() else ROOT.parent
MAIN = ROOT / "src" / "main.cpp"
WORLD = ROOT / "src" / "World.cpp"
BACKUP = MAIN.with_name("main.cpp.before_teleport_more")


def fail(message):
    print("ERROR:", message)
    sys.exit(1)


def replace_once(text, old, new, label):
    if text.count(old) != 1:
        fail(f"[{label}] expected exactly 1 match, found {text.count(old)}. Nothing was written.")
    return text.replace(old, new)


if "--undo" in sys.argv:
    if BACKUP.exists():
        shutil.copy2(BACKUP, MAIN)
        BACKUP.unlink()
        print("restored src/main.cpp")
    else:
        print("no backup found")
    sys.exit(0)

text = MAIN.read_text(encoding="utf-8")
if TAG in text:
    print("Already applied.")
    sys.exit(0)
if "STRUCTURE_TELEPORT: when the chunks around the structure" not in text:
    fail("run apply_structure_teleport.py first.")
if "STRUCTURES_PACK2" not in WORLD.read_text(encoding="utf-8"):
    fail("run apply_structures_pack2.py first.")

# ---- the target remembers whether it is on the sea floor
text = replace_once(text, "        float waited{0.0f};\n    };\n    StructureTeleportTarget structureTeleport;",
                    "        float waited{0.0f};\n        bool underwater{false}; // STRUCTURE_TELEPORT_MORE\n    };\n    StructureTeleportTarget structureTeleport;",
                    "target struct")

# ---- arriving: on the sea floor you land in the water next to the structure
text = replace_once(
    text,
    "            } else if (world.isChunkLoadedAt(structureTeleport.x, structureTeleport.z)) {\n"
    "                const int wanted = structureTeleport.distance;\n",
    "            } else if (structureTeleport.underwater &&\n"
    "                       world.isChunkLoadedAt(structureTeleport.x + structureTeleport.distance, structureTeleport.z)) {\n"
    "                // STRUCTURE_TELEPORT_MORE: on the sea floor: a few blocks above it, next to the structure\n"
    "                player.teleport({static_cast<float>(structureTeleport.x + structureTeleport.distance) + 0.5f,\n"
    "                                 static_cast<float>(structureTeleport.y + 6),\n"
    "                                 static_cast<float>(structureTeleport.z) + 0.5f});\n"
    "                player.syncCamera(camera);\n"
    "                std::cout << \"Arrived at a \" << structureTeleport.name << \" (swim down)\\n\";\n"
    "                structureTeleport.active = false;\n"
    "            } else if (world.isChunkLoadedAt(structureTeleport.x, structureTeleport.z)) {\n"
    "                const int wanted = structureTeleport.distance;\n",
    "arrival")

# ---- the keys, before the arrival block
ARRIVE = "        // STRUCTURE_TELEPORT: when the chunks around the structure are loaded, stand next to it.\n"
KEYS = '''        // STRUCTURE_TELEPORT_MORE: Shift+F10 = the next kind of structure (ruined portal, shipwreck, beached
        // shipwreck, warm ocean ruin, ocean ruin, igloo) and the nearest one of it; Shift+F9 = another one of
        // the same kind. (Every plain F key is taken, so Shift.)
        {
            struct MoreKind {
                const char* kind;
                const char* label;
                int distance;     // how far from the middle you want to stand
                bool underwater;  // on the sea floor
            };
            static const MoreKind moreKinds[] = {
                {"ruined_portal", "ruined portal", 14, false},
                {"shipwreck", "shipwreck", 20, true},
                {"shipwreck_beached", "beached shipwreck", 20, false},
                {"underwater_ruin_warm", "warm ocean ruin", 12, true},
                {"underwater_ruin_cold", "ocean ruin", 12, true},
                {"igloo", "igloo", 12, false},
            };
            constexpr int MoreKindCount = static_cast<int>(sizeof(moreKinds) / sizeof(moreKinds[0]));
            static int moreKindIndex = -1;
            static bool moreNextWasDown = false;
            static bool moreSameWasDown = false;
            static std::vector<std::pair<int, int>> moreVisited[MoreKindCount];
            const bool moreShiftDown = glfwGetKey(window, GLFW_KEY_LEFT_SHIFT) == GLFW_PRESS ||
                                       glfwGetKey(window, GLFW_KEY_RIGHT_SHIFT) == GLFW_PRESS;
            const bool moreNextDown = moreShiftDown && glfwGetKey(window, GLFW_KEY_F10) == GLFW_PRESS;
            const bool moreSameDown = moreShiftDown && glfwGetKey(window, GLFW_KEY_F9) == GLFW_PRESS;
            const bool nextPressed = moreNextDown && !moreNextWasDown;
            const bool samePressed = moreSameDown && !moreSameWasDown;
            moreNextWasDown = moreNextDown;
            moreSameWasDown = moreSameDown;
            if ((nextPressed || samePressed) && !inventoryOpen && !craftingOpen && !signEditorOpen &&
                sleepTimer < 0.0f) {
                clearBiomePreview();
                const Vec3 here = player.position();
                const int hereX = static_cast<int>(std::floor(here.x));
                const int hereZ = static_cast<int>(std::floor(here.z));
                const int first = (nextPressed || moreKindIndex < 0) ? (moreKindIndex + 1) % MoreKindCount
                                                                    : moreKindIndex;
                const int attempts = nextPressed || moreKindIndex < 0 ? MoreKindCount : 1;
                bool teleported = false;
                for (int attempt = 0; attempt < attempts && !teleported; ++attempt) {
                    const int index = (first + attempt) % MoreKindCount;
                    const MoreKind& entry = moreKinds[index];
                    int targetX = 0;
                    int targetY = 0;
                    int targetZ = 0;
                    bool found = world.findNearestStructure(entry.kind, hereX, hereZ, 24, 8192,
                                                            moreVisited[index], targetX, targetY, targetZ);
                    if (!found && !moreVisited[index].empty()) { // all of them visited: start again
                        moreVisited[index].clear();
                        found = world.findNearestStructure(entry.kind, hereX, hereZ, 24, 8192,
                                                           moreVisited[index], targetX, targetY, targetZ);
                    }
                    if (!found)
                        continue;
                    moreKindIndex = index;
                    moreVisited[index].emplace_back(targetX, targetZ);
                    structureTeleport = StructureTeleportTarget{true,         targetX, targetY,
                                                                targetZ,      entry.distance,
                                                                entry.label, 0.0f,   entry.underwater};
                    player.teleport({static_cast<float>(targetX) + 0.5f, static_cast<float>(targetY + 30),
                                     static_cast<float>(targetZ) + 0.5f});
                    player.syncCamera(camera);
                    std::cout << "Teleporting to a " << entry.label << "...\\n";
                    teleported = true;
                }
                if (!teleported) {
                    std::cerr << "No structure of that kind found within 8192 blocks (structures only exist "
                                 "in worlds made after the structures patches)\\n";
                }
            }
        }
'''
text = replace_once(text, ARRIVE, KEYS + ARRIVE, "keys")

# ---- F9 and F10 spawn keys ignore Shift
text = replace_once(
    text,
    "const bool spawnVillagerKeyDown = glfwGetKey(window, GLFW_KEY_F9) == GLFW_PRESS;",
    "const bool spawnVillagerKeyDown = glfwGetKey(window, GLFW_KEY_F9) == GLFW_PRESS &&\n"
    "                glfwGetKey(window, GLFW_KEY_LEFT_SHIFT) != GLFW_PRESS &&\n"
    "                glfwGetKey(window, GLFW_KEY_RIGHT_SHIFT) != GLFW_PRESS; // STRUCTURE_TELEPORT_MORE: Shift+F9",
    "F9")
text = replace_once(
    text,
    "const bool spawnGlowSquidKeyDown = glfwGetKey(window, GLFW_KEY_F10) == GLFW_PRESS;",
    "const bool spawnGlowSquidKeyDown = glfwGetKey(window, GLFW_KEY_F10) == GLFW_PRESS &&\n"
    "                glfwGetKey(window, GLFW_KEY_LEFT_SHIFT) != GLFW_PRESS &&\n"
    "                glfwGetKey(window, GLFW_KEY_RIGHT_SHIFT) != GLFW_PRESS; // STRUCTURE_TELEPORT_MORE: Shift+F10",
    "F10")

shutil.copy2(MAIN, BACKUP)
MAIN.write_text(text, encoding="utf-8")
print("patched src/main.cpp")
print("Shift+F10: the next kind of structure (nearest one)   Shift+F9: another one of the same kind")
