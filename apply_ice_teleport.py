#!/usr/bin/env python3
"""ICE_TELEPORT: press F7 to teleport to the nearest Ice Spikes biome (src/main.cpp).

Same idea as the F6 snow teleport: growing square rings around you (a sample every 48 blocks,
up to ~6200 blocks) looking for IceSpikes land above sea level, then 2 blocks above the
surface there. Pressing F7 again while standing in Ice Spikes jumps to another one.
The result is printed in the terminal. The player waits until the chunk is loaded.
If you land inside an ice spike, press G (fly) and move out.

Works with or without apply_snow_teleport.py. Idempotent.
Backup: src/main.cpp.before_ice_teleport. Run from the project root, then rebuild.
"""
import sys
from pathlib import Path

MARK = "ICE_TELEPORT"

DECL_ANCHOR = "    bool debugKeyWasDown = false;\n"
DECL_NEW = DECL_ANCHOR + "    bool iceTeleportKeyWasDown = false;   // ICE_TELEPORT (F7)\n"

KEY_ANCHORS = ("        snowTeleportKeyWasDown = snowTeleportKeyDown;\n",
               "        scaleKeyWasDown = scaleKeyDown;\n")

KEY_CODE = """        // ICE_TELEPORT: F7 teleports to the nearest Ice Spikes biome.
        const bool iceTeleportKeyDown = glfwGetKey(window, GLFW_KEY_F7) == GLFW_PRESS;
        if (iceTeleportKeyDown && !iceTeleportKeyWasDown && !typingSearch) {
            const auto isIceSpikesLand = [&world](int x, int z) {
                return world.biomeAtWorld(x, z) == BiomeType::IceSpikes
                    && world.terrainHeightAt(x, z) >= 21;
            };
            const int iceOriginX = static_cast<int>(std::floor(player.position().x));
            const int iceOriginZ = static_cast<int>(std::floor(player.position().z));
            constexpr int IceSearchStep = 48;
            constexpr int IceMaxRing = 130;
            const int iceFirstRing = isIceSpikesLand(iceOriginX, iceOriginZ) ? 2 : 0;
            bool foundIce = false;
            int iceX = 0;
            int iceZ = 0;
            for (int ring = iceFirstRing; ring <= IceMaxRing && !foundIce; ++ring) {
                for (int a = -ring; a <= ring && !foundIce; ++a) {
                    const int bStep = std::abs(a) == ring ? 1 : std::max(1, 2 * ring);
                    for (int b = -ring; b <= ring; b += bStep) {
                        const int x = iceOriginX + a * IceSearchStep;
                        const int z = iceOriginZ + b * IceSearchStep;
                        if (isIceSpikesLand(x, z)) {
                            foundIce = true;
                            iceX = x;
                            iceZ = z;
                            break;
                        }
                    }
                }
            }
            if (foundIce) {
                const float iceY = static_cast<float>(world.terrainHeightAt(iceX, iceZ) + 2);
                player.teleport({static_cast<float>(iceX) + 0.5f, iceY,
                                 static_cast<float>(iceZ) + 0.5f});
                player.syncCamera(camera);
                std::cout << "Teleported to ice spikes biome at " << iceX << ", " << iceZ << '\\n';
            } else {
                std::cout << "No ice spikes biome found within "
                          << IceMaxRing * IceSearchStep << " blocks\\n";
            }
        }
        iceTeleportKeyWasDown = iceTeleportKeyDown;
"""


def find():
    here = Path(__file__).resolve().parent
    for c in (here, here.parent, Path.cwd()):
        if (c / "src" / "main.cpp").exists():
            return c / "src" / "main.cpp"
    sys.exit("src/main.cpp not found - run from the project root.")


def main():
    p = find()
    t = p.read_text(encoding="utf-8")
    if MARK in t:
        print(f"{MARK}: already applied.")
        return
    if t.count(DECL_ANCHOR) != 1:
        sys.exit(f"{MARK}: nothing changed. key variable anchor not found.")
    anchor = next((a for a in KEY_ANCHORS if t.count(a) == 1), None)
    if anchor is None:
        sys.exit(f"{MARK}: nothing changed. key handler anchor not found.")
    n = t.replace(DECL_ANCHOR, DECL_NEW, 1).replace(anchor, anchor + KEY_CODE, 1)
    b = p.with_name("main.cpp.before_ice_teleport")
    if not b.exists():
        b.write_text(t, encoding="utf-8")
    p.write_text(n, encoding="utf-8")
    print(f"{MARK}: patched src/main.cpp. Now: cmake --build build, then press F7 in game.")


main()
