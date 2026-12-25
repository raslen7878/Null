#!/usr/bin/env python3
"""apply_mangrove_teleport.py  (MANGROVE_TELEPORT)

A key that takes you to the nearest Mangrove Swamp. Press it again to hop to the NEXT one
(every press goes to the nearest swamp that is at least 300 blocks away from you AND from the
ones it already took you to; when it runs out of new ones it starts the cycle again).
The key is Y: J is already taken in main.cpp (it spawns a drowned zombie and a baby chicken).
Change `MangroveTeleportKey` in the patched code if you prefer another key.

Usage: python3 apply_mangrove_teleport.py [project_root]       Backup: main.cpp.before_mangrove_tp
"""
import re
import sys
from pathlib import Path

TAG = "MANGROVE_TELEPORT"
ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path.cwd()
hits = [p for p in ROOT.rglob("main.cpp")
        if ".before_" not in p.name and not any(part.startswith("build") for part in p.relative_to(ROOT).parts)
        and "teleportToLargeBiome" in p.read_text(encoding="utf-8", errors="ignore")]
if len(hits) != 1:
    sys.exit(f"main.cpp (with teleportToLargeBiome): expected 1 file, found {len(hits)}")
path = hits[0]
text = path.read_text(encoding="utf-8")
if TAG in text:
    print("main.cpp: already patched")
    sys.exit(0)


def sub_once(pattern, replacement, label):
    global text
    text, count = re.subn(pattern, replacement, text, count=1, flags=re.S)
    if count != 1:
        sys.exit(f"ERROR: anchor not found for: {label}")


sub_once(r"(    bool largeSwampKeyWasDown = false;\n)",
         lambda m: m.group(1) + "    bool mangroveKeyWasDown = false;   // " + TAG + "\n"
         "    std::vector<std::pair<int, int>> mangroveVisited;   // swamps already visited by the key\n", "key state")

LAMBDA = """    // MANGROVE_TELEPORT: the nearest spot of a biome that is at least `minDistance` blocks away,
    // searched ring by ring so the closest one wins. A spot only counts when most of the points
    // around it are the same biome (not a single lone column).
    const auto teleportToNearestBiome = [&](BiomeType targetBiome, int minDistance, int searchRadius,
                                            std::vector<std::pair<int, int>>& visited) {
        constexpr int SearchStep = 48;
        const Vec3 current = player.position();
        const int originX = static_cast<int>(std::floor(current.x));
        const int originZ = static_cast<int>(std::floor(current.z));
        const auto surroundedBySame = [&](int x, int z) {
            int same = 0;
            for (int dz = -16; dz <= 16; dz += 16) {
                for (int dx = -16; dx <= 16; dx += 16) {
                    if (world.biomeAtWorld(x + dx, z + dz) == targetBiome) ++same;
                }
            }
            return same >= 6;
        };
        const auto tryPoint = [&](int x, int z) {
            const int dx = x - originX;
            const int dz = z - originZ;
            if (dx * dx + dz * dz < minDistance * minDistance) return false;
            for (const std::pair<int, int>& old : visited) {
                const int ox = x - old.first;
                const int oz = z - old.second;
                if (ox * ox + oz * oz < minDistance * minDistance) return false;
            }
            if (world.biomeAtWorld(x, z) != targetBiome || !surroundedBySame(x, z)) return false;
            visited.emplace_back(x, z);
            const int surface = world.terrainHeightAt(x, z);
            player.teleport({static_cast<float>(x) + 0.5f,
                             static_cast<float>(surface + 1),
                             static_cast<float>(z) + 0.5f});
            player.syncCamera(camera);
            return true;
        };
        for (int radius = 0; radius <= searchRadius; radius += SearchStep) {
            for (int offset = -radius; offset <= radius; offset += SearchStep) {
                if (tryPoint(originX + offset, originZ - radius)) return true;
                if (radius != 0 && tryPoint(originX + offset, originZ + radius)) return true;
            }
            for (int offset = -radius + SearchStep; offset < radius; offset += SearchStep) {
                if (tryPoint(originX - radius, originZ + offset)) return true;
                if (tryPoint(originX + radius, originZ + offset)) return true;
            }
        }
        return false;
    };
"""
sub_once(r"(\n)(    struct PreviewBlock \{\n)", lambda m: m.group(1) + LAMBDA + m.group(2), "teleport helper")

KEY = """        // MANGROVE_TELEPORT: Y = the nearest Mangrove Swamp, press again for the next one.
        constexpr int MangroveTeleportKey = GLFW_KEY_Y;
        const bool mangroveKeyDown = glfwGetKey(window, MangroveTeleportKey) == GLFW_PRESS;
        if (mangroveKeyDown && !mangroveKeyWasDown
            && !inventoryOpen && !craftingOpen && sleepTimer < 0.0f) {
            clearBiomePreview();
            bool found = teleportToNearestBiome(BiomeType::MangroveSwamp, 300, 6144, mangroveVisited);
            if (!found && !mangroveVisited.empty()) {   // all of them visited: start the cycle again
                mangroveVisited.clear();
                found = teleportToNearestBiome(BiomeType::MangroveSwamp, 300, 6144, mangroveVisited);
            }
            if (found) {
                std::cout << "Teleported to a Mangrove Swamp\\n";
            } else {
                std::cerr << "Could not find another Mangrove Swamp within 6144 blocks\\n";
            }
        }
        mangroveKeyWasDown = mangroveKeyDown;
"""
sub_once(r"(        largeSwampKeyWasDown = largeSwampKeyDown;\n)", lambda m: m.group(1) + KEY, "key handling")

backup = path.with_name(path.name + ".before_mangrove_tp")
if not backup.exists():
    backup.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
path.write_text(text, encoding="utf-8")
print("main.cpp: patched (Y teleports to the nearest Mangrove Swamp)")
