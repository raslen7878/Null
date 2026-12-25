#!/usr/bin/env python3
"""SNOW_TELEPORT: press F6 to teleport to the nearest snowy biome (src/main.cpp).

Searches in growing square rings around you (a sample every 32 blocks, up to ~3200 blocks)
for Snowy Tundra / Snowy Taiga land (not sea level), then moves you 2 blocks above the
surface there. If you already stand in snow, the search starts ~96 blocks away, so pressing
F6 again takes you to another snowy spot. The player waits until the chunk is loaded.
The result is also printed in the terminal.

Idempotent. Backup: src/main.cpp.before_snow_teleport. Run from the project root, rebuild.
"""
import sys
from pathlib import Path

MARK = "SNOW_TELEPORT"

DECL_ANCHOR = "    bool debugKeyWasDown = false;\n"
DECL_NEW = DECL_ANCHOR + "    bool snowTeleportKeyWasDown = false;   // SNOW_TELEPORT (F6)\n"

KEY_ANCHOR = "        scaleKeyWasDown = scaleKeyDown;\n"
KEY_NEW = KEY_ANCHOR + """        // SNOW_TELEPORT: F6 teleports to the nearest snowy biome.
        const bool snowTeleportKeyDown = glfwGetKey(window, GLFW_KEY_F6) == GLFW_PRESS;
        if (snowTeleportKeyDown && !snowTeleportKeyWasDown && !typingSearch) {
            const auto isSnowyLand = [&world](int x, int z) {
                const BiomeType biome = world.biomeAtWorld(x, z);
                return (biome == BiomeType::SnowyTundra || biome == BiomeType::SnowyTaiga)
                    && world.terrainHeightAt(x, z) >= 21;
            };
            const int originX = static_cast<int>(std::floor(player.position().x));
            const int originZ = static_cast<int>(std::floor(player.position().z));
            constexpr int SearchStep = 32;
            constexpr int MaxRing = 100;
            const int firstRing = isSnowyLand(originX, originZ) ? 3 : 0;
            bool foundSnow = false;
            int snowX = 0;
            int snowZ = 0;
            for (int ring = firstRing; ring <= MaxRing && !foundSnow; ++ring) {
                for (int a = -ring; a <= ring && !foundSnow; ++a) {
                    const int bStep = std::abs(a) == ring ? 1 : std::max(1, 2 * ring);
                    for (int b = -ring; b <= ring; b += bStep) {
                        const int x = originX + a * SearchStep;
                        const int z = originZ + b * SearchStep;
                        if (isSnowyLand(x, z)) {
                            foundSnow = true;
                            snowX = x;
                            snowZ = z;
                            break;
                        }
                    }
                }
            }
            if (foundSnow) {
                const float targetY = static_cast<float>(world.terrainHeightAt(snowX, snowZ) + 2);
                player.teleport({static_cast<float>(snowX) + 0.5f, targetY,
                                 static_cast<float>(snowZ) + 0.5f});
                player.syncCamera(camera);
                std::cout << "Teleported to snowy biome at " << snowX << ", " << snowZ << '\\n';
            } else {
                std::cout << "No snowy biome found within " << MaxRing * SearchStep
                          << " blocks\\n";
            }
        }
        snowTeleportKeyWasDown = snowTeleportKeyDown;
"""


def find():
    here = Path(__file__).resolve().parent
    for c in (here, here.parent, Path.cwd()):
        if (c / "src" / "main.cpp").exists():
            return c / "src" / "main.cpp"
    sys.exit("src/main.cpp not found - run from the project root.")


def sub(t, old, new, what):
    if t.count(old) != 1:
        sys.exit(f"{MARK}: nothing changed. {what}: expected 1 match, found {t.count(old)}")
    return t.replace(old, new)


def main():
    p = find()
    t = p.read_text(encoding="utf-8")
    if MARK in t:
        print(f"{MARK}: already applied.")
        return
    n = sub(t, DECL_ANCHOR, DECL_NEW, "key state variable")
    n = sub(n, KEY_ANCHOR, KEY_NEW, "key handler")
    b = p.with_name("main.cpp.before_snow_teleport")
    if not b.exists():
        b.write_text(t, encoding="utf-8")
    p.write_text(n, encoding="utf-8")
    print(f"{MARK}: patched src/main.cpp. Now: cmake --build build, then press F6 in game.")


main()
