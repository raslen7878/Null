#!/usr/bin/env python3
"""apply_structure_teleport.py  (STRUCTURE_TELEPORT) - keys that take you to the new structures.

    Shift + F11   the nearest desert well       (press again for the next one)
    Shift + F12   the nearest pillager outpost  (press again for the next one)

Every F key is already used by main.cpp (F1 enderman, F2 lush cave, F3 debug ... F11 axolotl,
F12 phantom), so these two need Shift, and the F11 / F12 spawn keys are changed to ignore Shift:
(hold Shift and F11 teleports; F11 alone still spawns the axolotl, F12 alone the phantom).
Like the lush cave key (F2): you are moved to the structure, the game waits until its chunks are
loaded, then you land next to it on solid ground.

Run it after apply_structures_v1.py (from the project root):    python3 apply_structure_teleport.py
Patches src/World.hpp, src/World.cpp, src/main.cpp.   Backups: <file>.before_structure_teleport
Undo: python3 apply_structure_teleport.py --undo        Nothing is written unless every edit applies.
"""
import shutil
import sys
from pathlib import Path

TAG = "STRUCTURE_TELEPORT"
SUFFIX = ".before_structure_teleport"
ROOT = Path(__file__).resolve().parent
ROOT = ROOT if (ROOT / "src").is_dir() else ROOT.parent


def fail(message):
    print("ERROR:", message)
    sys.exit(1)


def replace_once(text, old, new, label):
    count = text.count(old)
    if count != 1:
        fail(f"[{label}] expected exactly 1 match, found {count}. Nothing was written.")
    return text.replace(old, new)


# ------------------------------------------------------------------ World.hpp
HPP_OLD = "    bool findNearestLushCave(int fromX, int fromZ, int minDistance, int searchRadius,"
HPP_NEW = '''    // STRUCTURE_TELEPORT: the nearest site of a structure ("desert_well" or "pillager_outpost").
    // outX / outZ = the middle of the structure, outY = the ground there.
    bool findNearestStructure(const char* kind, int fromX, int fromZ, int minDistance, int searchRadius,
                              const std::vector<std::pair<int, int>>& visited, int& outX, int& outY,
                              int& outZ) const;
''' + HPP_OLD

# ------------------------------------------------------------------ World.cpp
CPP_ANCHOR = "void World::generateChunkData(Chunk& chunk, std::uint64_t seed, std::uint32_t generatorVersion) {"
CPP_FUNCTION = '''// STRUCTURE_TELEPORT: the nearest site of a structure, looked for ring by ring around `from`.
bool World::findNearestStructure(const char* kindName, int fromX, int fromZ, int minDistance,
                                 int searchRadius, const std::vector<std::pair<int, int>>& visited,
                                 int& outX, int& outY, int& outZ) const {
    if (worldGeneratorVersion < WorldSave::StructuresGeneratorVersion)
        return false; // a world made before the structures patch has none
    const StructureRule* rule = nullptr;
    for (const StructureRule& candidate : StructureRules) {
        if (std::strcmp(candidate.kind, kindName) == 0)
            rule = &candidate;
    }
    const structures::Kind* kind = structures::findKind(kindName);
    if (rule == nullptr || kind == nullptr || kind->variantCount <= 0)
        return false;
    const int originCellX = floorDiv(fromX, rule->cellSize);
    const int originCellZ = floorDiv(fromZ, rule->cellSize);
    const int maxRing = searchRadius / rule->cellSize + 1;
    long long bestDistance = -1;
    int bestRing = 0;
    for (int ring = 0; ring <= maxRing; ++ring) {
        if (bestDistance >= 0 && ring > bestRing + 1)
            break; // a site two rings further out cannot be closer
        for (int dz = -ring; dz <= ring; ++dz) {
            for (int dx = -ring; dx <= ring; ++dx) {
                if (std::max(std::abs(dx), std::abs(dz)) != ring)
                    continue;
                StructureSite site;
                if (!findStructureSite(worldSeed, worldGeneratorVersion, *rule, *kind,
                                       originCellX + dx, originCellZ + dz, site)) {
                    continue;
                }
                const int centerX =
                    site.minX + structures::footprintWidth(*site.variant, site.turn) / 2;
                const int centerZ =
                    site.minZ + structures::footprintDepth(*site.variant, site.turn) / 2;
                const long long distX = centerX - fromX;
                const long long distZ = centerZ - fromZ;
                const long long distance = distX * distX + distZ * distZ;
                if (distance < static_cast<long long>(minDistance) * minDistance)
                    continue;
                if (distance > static_cast<long long>(searchRadius) * searchRadius)
                    continue;
                bool seen = false;
                for (const auto& entry : visited) {
                    if (entry.first == centerX && entry.second == centerZ)
                        seen = true;
                }
                if (seen)
                    continue;
                if (bestDistance < 0 || distance < bestDistance) {
                    bestDistance = distance;
                    bestRing = ring;
                    outX = centerX;
                    outZ = centerZ;
                    outY = site.y0 + site.variant->embed - 1; // the ground at the middle
                }
            }
        }
    }
    return bestDistance >= 0;
}

'''

# ------------------------------------------------------------------ main.cpp
MAIN_STATE_ANCHOR = "    LushTeleportTarget lushTeleport;\n"
MAIN_STATE = MAIN_STATE_ANCHOR + '''    // STRUCTURE_TELEPORT: Shift+F11 = nearest desert well, Shift+F12 = nearest pillager outpost
    bool structureWellKeyWasDown = false;
    bool structureOutpostKeyWasDown = false;
    std::vector<std::pair<int, int>> structureWellVisited;
    std::vector<std::pair<int, int>> structureOutpostVisited;
    struct StructureTeleportTarget {
        bool active{false};
        int x{0};
        int y{0};
        int z{0};
        int distance{8};       // how far from the middle you want to stand
        const char* name{""};
        float waited{0.0f};
    };
    StructureTeleportTarget structureTeleport;
'''

MAIN_KEY_ANCHOR = "        lushCaveKeyWasDown = lushCaveKeyDown;\n"
MAIN_KEY = MAIN_KEY_ANCHOR + '''        // STRUCTURE_TELEPORT: Shift+F11 = the nearest desert well, Shift+F12 = the nearest pillager
        // outpost. Press again for the next one. (Every plain F key is taken, so these need Shift.)
        {
            const bool structureShiftDown = glfwGetKey(window, GLFW_KEY_LEFT_SHIFT) == GLFW_PRESS ||
                                            glfwGetKey(window, GLFW_KEY_RIGHT_SHIFT) == GLFW_PRESS;
            struct StructureKey {
                int key;
                bool* wasDown;
                std::vector<std::pair<int, int>>* visited;
                const char* kind;
                const char* label;
                int distance;
            };
            const StructureKey structureKeys[] = {
                {GLFW_KEY_F11, &structureWellKeyWasDown, &structureWellVisited,
                 "desert_well", "desert well", 8},
                {GLFW_KEY_F12, &structureOutpostKeyWasDown, &structureOutpostVisited,
                 "pillager_outpost", "pillager outpost", 24},
            };
            for (const StructureKey& entry : structureKeys) {
                const bool keyDown = structureShiftDown && glfwGetKey(window, entry.key) == GLFW_PRESS;
                if (keyDown && !*entry.wasDown && !inventoryOpen && !craftingOpen &&
                    !signEditorOpen && sleepTimer < 0.0f) {
                    clearBiomePreview();
                    const Vec3 here = player.position();
                    const int hereX = static_cast<int>(std::floor(here.x));
                    const int hereZ = static_cast<int>(std::floor(here.z));
                    int targetX = 0;
                    int targetY = 0;
                    int targetZ = 0;
                    bool found = world.findNearestStructure(entry.kind, hereX, hereZ, 24, 8192,
                                                            *entry.visited, targetX, targetY, targetZ);
                    if (!found && !entry.visited->empty()) { // all of them visited: start again
                        entry.visited->clear();
                        found = world.findNearestStructure(entry.kind, hereX, hereZ, 24, 8192,
                                                           *entry.visited, targetX, targetY, targetZ);
                    }
                    if (found) {
                        entry.visited->emplace_back(targetX, targetZ);
                        structureTeleport = StructureTeleportTarget{true,         targetX, targetY,
                                                                    targetZ,      entry.distance,
                                                                    entry.label, 0.0f};
                        // Go there now so the chunks load; the player stays still until they have,
                        // then lands next to the structure (see the chunk check below).
                        player.teleport({static_cast<float>(targetX) + 0.5f,
                                         static_cast<float>(targetY + 30),
                                         static_cast<float>(targetZ) + 0.5f});
                        player.syncCamera(camera);
                        std::cout << "Teleporting to a " << entry.label << "...\\n";
                    } else {
                        std::cerr << "No " << entry.label
                                  << " found within 8192 blocks (structures only exist in worlds made "
                                     "after the structures patch)\\n";
                    }
                }
                *entry.wasDown = keyDown;
            }
        }
'''

MAIN_ARRIVE_ANCHOR = "        player.releaseSneak(); // SNEAK_SPRINT"
MAIN_ARRIVE = '''        // STRUCTURE_TELEPORT: when the chunks around the structure are loaded, stand next to it.
        if (structureTeleport.active) {
            structureTeleport.waited += deltaTime;
            if (structureTeleport.waited > 30.0f) {
                structureTeleport.active = false; // the chunks never loaded: give up
            } else if (world.isChunkLoadedAt(structureTeleport.x, structureTeleport.z)) {
                const int wanted = structureTeleport.distance;
                int bestX = structureTeleport.x;
                int bestY = -1;
                int bestZ = structureTeleport.z;
                int bestScore = 1 << 30;
                for (int dz = -wanted - 6; dz <= wanted + 6; ++dz) {
                    for (int dx = -wanted - 6; dx <= wanted + 6; ++dx) {
                        const int wx = structureTeleport.x + dx;
                        const int wz = structureTeleport.z + dz;
                        if (!world.isChunkLoadedAt(wx, wz))
                            continue;
                        for (int y = structureTeleport.y + 14; y >= structureTeleport.y - 6; --y) {
                            Block floor = Block::Air;
                            Block above = Block::Air;
                            Block head = Block::Air;
                            if (!world.tryGetBlockAtWorld(wx, y, wz, floor) ||
                                !world.tryGetBlockAtWorld(wx, y + 1, wz, above) ||
                                !world.tryGetBlockAtWorld(wx, y + 2, wz, head)) {
                                continue;
                            }
                            if (!world.isSolidAtBlock(wx, y, wz) || isAnyWater(floor) ||
                                world.isSolidAtBlock(wx, y + 1, wz) ||
                                world.isSolidAtBlock(wx, y + 2, wz) || isAnyWater(above) ||
                                isAnyWater(head)) {
                                continue;
                            }
                            const int score = std::abs(dx * dx + dz * dz - wanted * wanted);
                            if (score < bestScore) {
                                bestScore = score;
                                bestX = wx;
                                bestY = y;
                                bestZ = wz;
                            }
                            break; // the highest floor of this column is enough
                        }
                    }
                }
                if (bestY >= 0) {
                    player.teleport({static_cast<float>(bestX) + 0.5f, static_cast<float>(bestY + 1),
                                     static_cast<float>(bestZ) + 0.5f});
                    player.syncCamera(camera);
                    std::cout << "Arrived at a " << structureTeleport.name << "\\n";
                } else {
                    std::cerr << "The " << structureTeleport.name
                              << " was reached, but no safe place to stand was found near it\\n";
                }
                structureTeleport.active = false;
            }
        }
''' + MAIN_ARRIVE_ANCHOR


AXOLOTL_OLD = "const bool spawnAxolotlKeyDown = glfwGetKey(window, GLFW_KEY_F11) == GLFW_PRESS;"
AXOLOTL_NEW = ("const bool spawnAxolotlKeyDown = glfwGetKey(window, GLFW_KEY_F11) == GLFW_PRESS &&\n"
               "                glfwGetKey(window, GLFW_KEY_LEFT_SHIFT) != GLFW_PRESS &&\n"
               "                glfwGetKey(window, GLFW_KEY_RIGHT_SHIFT) != GLFW_PRESS; // STRUCTURE_TELEPORT: Shift+F11")
PHANTOM_OLD = "const bool spawnPhantomKeyDown = glfwGetKey(window, GLFW_KEY_F12) == GLFW_PRESS;"
PHANTOM_NEW = ("const bool spawnPhantomKeyDown = glfwGetKey(window, GLFW_KEY_F12) == GLFW_PRESS &&\n"
               "                glfwGetKey(window, GLFW_KEY_LEFT_SHIFT) != GLFW_PRESS &&\n"
               "                glfwGetKey(window, GLFW_KEY_RIGHT_SHIFT) != GLFW_PRESS; // STRUCTURE_TELEPORT: Shift+F12")


def find(relative):
    path = ROOT / relative
    if not path.is_file():
        fail("cannot find " + relative)
    return path


def main():
    if "--undo" in sys.argv:
        restored = 0
        for backup in ROOT.rglob("*" + SUFFIX):
            original = backup.with_name(backup.name[: -len(SUFFIX)])
            shutil.copy2(backup, original)
            backup.unlink()
            restored += 1
            print("restored", original)
        print(f"{restored} file(s) restored.")
        return

    hpp, cpp, main_cpp = find("src/World.hpp"), find("src/World.cpp"), find("src/main.cpp")
    staged = {}
    text = hpp.read_text(encoding="utf-8")
    if TAG in text or "findNearestStructure" in text:
        print("Already applied. Nothing to do.")
        return
    staged[hpp] = replace_once(text, HPP_OLD, HPP_NEW, "World.hpp")

    text = cpp.read_text(encoding="utf-8")
    if "STRUCTURES_V1: desert wells" not in text:
        fail("run apply_structures_v1.py first (the structure code is not in World.cpp).")
    staged[cpp] = replace_once(text, CPP_ANCHOR, CPP_FUNCTION + CPP_ANCHOR, "World.cpp")

    text = main_cpp.read_text(encoding="utf-8")
    text = replace_once(text, MAIN_STATE_ANCHOR, MAIN_STATE, "main.cpp state")
    text = replace_once(text, MAIN_KEY_ANCHOR, MAIN_KEY, "main.cpp keys")
    text = replace_once(text, MAIN_ARRIVE_ANCHOR, MAIN_ARRIVE, "main.cpp arrival")
    text = replace_once(text, AXOLOTL_OLD, AXOLOTL_NEW, "main.cpp axolotl key (F11)")
    text = replace_once(text, PHANTOM_OLD, PHANTOM_NEW, "main.cpp phantom key (F12)")
    staged[main_cpp] = text

    for path in staged:
        backup = path.with_name(path.name + SUFFIX)
        if not backup.exists():
            shutil.copy2(path, backup)
    for path, content in staged.items():
        path.write_text(content, encoding="utf-8")
        print("patched", path.relative_to(ROOT))
    print("\nDone. Rebuild, make a NEW world (or use one made after apply_structures_v1):")
    print("  Shift+F11  the nearest desert well        Shift+F12  the nearest pillager outpost")
    print("  Press again for the next one. (F11 / F12 alone still spawn the axolotl / phantom.)")


if __name__ == "__main__":
    main()
