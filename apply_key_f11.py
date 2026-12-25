#!/usr/bin/env python3
"""apply_key_f11.py

Run from the project root:
    python3 apply_key_f11.py

  * removes the teleports / showcases of the snow biomes on the F keys
    (F9 Snowy Plains, F10 Ice Spikes, F11 Grove, F12 Snowy Slopes, F2 Frozen Peaks,
     F1 Jagged Peaks, Shift+F2 Frozen River). O (Frozen Ocean), P (Deep Frozen Ocean) and
    M (Swamp teleport) stay.
  * the axolotl test key moves from ' to F11.

Only src/main.cpp changes (backup: src/main.cpp.before_key_f11). Nothing is written unless ALL
anchors are found. Running it twice is safe.
"""
import os
import shutil
import sys

ROOT = os.getcwd()
PATH = "src/main.cpp"

OLD_ARRAYS = '''        constexpr int BiomePreviewKeys[] = {
            GLFW_KEY_F9, GLFW_KEY_F10, GLFW_KEY_F11, GLFW_KEY_F12,
            GLFW_KEY_F2, GLFW_KEY_F1, GLFW_KEY_F2, GLFW_KEY_O, GLFW_KEY_P,
            GLFW_KEY_M
        };
        constexpr bool BiomePreviewNeedsShift[] = {
            false, false, false, false, false, false, true, false, false, false
        };
        constexpr BiomeType BiomePreviewTypes[] = {
            BiomeType::SnowyPlains, BiomeType::IceSpikes,
            BiomeType::Grove, BiomeType::SnowySlopes,
            BiomeType::FrozenPeaks, BiomeType::JaggedPeaks,
            BiomeType::FrozenRiver, BiomeType::FrozenOcean, BiomeType::DeepFrozenOcean,
            BiomeType::Swamp
        };
        constexpr const char* BiomePreviewNames[] = {
            "Snowy Plains", "Ice Spikes", "Grove", "Snowy Slopes",
            "Frozen Peaks", "Jagged Peaks", "Frozen River",
            "Frozen Ocean", "Deep Frozen Ocean", "Swamp"
        };
        for (std::size_t index = 0; index < biomePreviewKeyWasDown.size(); ++index) {'''

NEW_ARRAYS = '''        // KEY_F11: the snow biome keys on F1 / F2 / F9 / F10 / F11 / F12 are gone.
        constexpr int BiomePreviewKeys[] = {
            GLFW_KEY_O, GLFW_KEY_P, GLFW_KEY_M
        };
        constexpr bool BiomePreviewNeedsShift[] = {
            false, false, false
        };
        constexpr BiomeType BiomePreviewTypes[] = {
            BiomeType::FrozenOcean, BiomeType::DeepFrozenOcean, BiomeType::Swamp
        };
        constexpr const char* BiomePreviewNames[] = {
            "Frozen Ocean", "Deep Frozen Ocean", "Swamp"
        };
        for (std::size_t index = 0; index < std::size(BiomePreviewKeys); ++index) {'''

PATCHES = [
    (OLD_ARRAYS, NEW_ARRAYS),

    ('''                const bool takesYouThere =
                    index == 0 || index == 4 || index == 5 || index == 9;
                const int teleportRadius = index == 0 ? 2048 : 4096;''',
     '''                const bool takesYouThere = index == 2;   // KEY_F11: only the swamp (M)
                const int teleportRadius = 4096;'''),

    ('''                if (teleported || (takesYouThere && (index == 0 || index == 9))) {''',
     '''                if (teleported || takesYouThere) {'''),

    ('''    std::cout << "Biome preview: F9 Snowy Plains, F10 Ice Spikes, "
                 "F11 Grove, F12 Snowy Slopes, F2 Frozen Peaks (teleport), F1 Jagged Peaks (teleport), "
                 "Shift+F2 Frozen River, O Frozen Ocean, P Deep Frozen Ocean, "
                 "M Swamp (teleport)\\n";''',
     '''    std::cout << "Biome preview: O Frozen Ocean, P Deep Frozen Ocean, "
                 "M Swamp (teleport)\\n";'''),

    ('''        // AXOLOTL: ' (apostrophe) puts an axolotl 2.5 blocks in front of the player. Every press''',
     '''        // AXOLOTL: F11 puts an axolotl 2.5 blocks in front of the player. Every press'''),

    ('''                glfwGetKey(window, GLFW_KEY_APOSTROPHE) == GLFW_PRESS;''',
     '''                glfwGetKey(window, GLFW_KEY_F11) == GLFW_PRESS;'''),
]


def read(path):
    with open(path, "r", encoding="utf-8", newline="") as handle:
        return handle.read()


def write(path, text):
    with open(path, "w", encoding="utf-8", newline="") as handle:
        handle.write(text)


def main():
    full = os.path.join(ROOT, PATH)
    if not os.path.exists(full):
        print("Run this script from the project root (src/main.cpp not found).")
        return 1
    text = read(full)
    errors = []
    for old, new in PATCHES:
        if new in text:
            continue   # already applied
        count = text.count(old)
        if count != 1:
            errors.append("anchor found %d times (expected 1): %r" % (count, old[:70]))
            continue
        text = text.replace(old, new, 1)
    if errors:
        print("Nothing was changed. Problems:")
        for error in errors:
            print("  - " + error)
        return 1
    if read(full) == text:
        print("Already applied.")
        return 0
    backup = full + ".before_key_f11"
    if not os.path.exists(backup):
        shutil.copy2(full, backup)
    write(full, text)
    print("Done. Axolotl test key: F11. Snow biome F keys removed (O, P, M stay).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
