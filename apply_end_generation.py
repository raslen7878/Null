#!/usr/bin/env python3
"""apply_end_generation.py - more terrain, more land and a few more End Cities out on the islands.

    python3 apply_end_generation.py

end/EndWorld.cpp, the outer islands (past 1000 blocks):
  * more land: the big masses are a little larger and cover more of the sky (threshold 0.66 -> 0.63);
  * relief: broad hills and valleys, finer bumps and some ridges (they fade in from the coast);
  * small floating islets in the void around the big masses.
  The main island and the gateway islands are not changed.
end/EndCity.cpp: a cell tries to hold a city a bit more often (78% -> 83% of the cells).

Measured on a 25 x 25 cell area past 1100 blocks: land 25% -> 35%, cities 352 -> 428 (+22%).
The existing tests (end_world_tests, end_city_tests) pass with it.

The world changes shape out there, so the blocks you broke before (worlds/end/end_blocks.dat) are
moved to end_blocks.dat.before_end_generation: they would be stamped onto the new terrain. Chests
and everything else stay (a chest of a city that moved is simply never found).

Patches end/EndWorld.cpp and end/EndCity.cpp (backups: *.before_end_generation).
Then rebuild mini_end.
"""
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ROOT = ROOT if (ROOT / "end").is_dir() else ROOT.parent
END = ROOT / "end"

START = "    // Outer islands: floating land masses far from the centre.\n"
END_MARK = "    return column;\n}\n"
NEW_BLOCK = '''    // Outer islands: floating land masses far from the centre.
    if (distance > static_cast<float>(World::OuterIslandStart)) {
        constexpr float LandThreshold = 0.63f;    // lower = more land (was 0.66)
        constexpr float MassScale = 0.011f;       // lower = bigger masses (was 0.012)
        constexpr float ReliefHeight = 8.0f;      // how tall the broad hills and valleys are
        constexpr float IsletThreshold = 0.82f;   // lower = more small floating islets
        const float n = noise2(seed, fx * MassScale, fz * MassScale, 3U);
        if (n > LandThreshold) {
            const float k = (n - LandThreshold) / (1.0f - LandThreshold);
            int top = 52 + static_cast<int>(noise2(seed, fx * 0.004f, fz * 0.004f, 4U) * 28.0f);
            // Terrain: broad hills and valleys, finer bumps and ridges. They fade in from the coast.
            float relief = (noise2(seed, fx * 0.035f + 30.0f, fz * 0.035f + 30.0f, 11U) - 0.5f) * ReliefHeight
                + (noise2(seed, fx * 0.09f + 70.0f, fz * 0.09f + 70.0f, 12U) - 0.5f) * 3.5f;
            const float ridge = 1.0f - std::fabs(noise2(seed, fx * 0.025f, fz * 0.025f, 15U) * 2.0f - 1.0f);
            relief += ridge * ridge * 3.0f;
            relief *= smoothstep01(k * 5.0f);
            top += static_cast<int>(std::lround(relief));
            const int depth = 1 + static_cast<int>(
                k * 14.0f + noise2(seed, fx * 0.12f, fz * 0.12f, 5U) * 3.0f);
            column.solid = true;
            column.top = top;
            column.bottom = top - depth;
        } else {
            // Small floating islets in the void around the big masses.
            const float m = noise2(seed, fx * 0.045f, fz * 0.045f, 13U);
            if (m > IsletThreshold) {
                const float k = (m - IsletThreshold) / (1.0f - IsletThreshold);
                const int top = 48 + static_cast<int>(noise2(seed, fx * 0.011f, fz * 0.011f, 14U) * 32.0f);
                const int depth = 1 + static_cast<int>(k * 6.0f + noise2(seed, fx * 0.15f, fz * 0.15f, 16U) * 2.0f);
                column.solid = true;
                column.top = top;
                column.bottom = top - depth;
            }
        }
    }
'''


def backup(path):
    copy = path.with_name(path.name + ".before_end_generation")
    if not copy.exists():
        shutil.copy2(path, copy)


def patch_world():
    path = END / "EndWorld.cpp"
    text = path.read_text(encoding="utf-8")
    if "LandThreshold" in text:
        raise SystemExit("EndWorld.cpp already patched")
    if text.count(START) != 1:
        raise SystemExit("the outer island code was not found in EndWorld.cpp")
    start = text.index(START)
    end = text.index(END_MARK, start)
    if "n > 0.66f" not in text[start:end]:
        raise SystemExit("the outer island code is not the one this script expects - nothing written")
    backup(path)
    path.write_text(text[:start] + NEW_BLOCK + text[end:], encoding="utf-8")
    print(f"patched {path}")


def patch_city():
    path = END / "EndCity.cpp"
    text = path.read_text(encoding="utf-8")
    old = "    if ((h & 0xFFU) >= 200U) return nullptr;\n"
    if text.count(old) != 1:
        raise SystemExit("the per-cell city chance was not found in EndCity.cpp (already patched?)")
    backup(path)
    path.write_text(text.replace(old, "    if ((h & 0xFFU) >= 212U) return nullptr;   // was 200: a few more cities\n", 1), encoding="utf-8")
    print(f"patched {path}")


def archive_edits():
    edits = ROOT / "worlds" / "end" / "end_blocks.dat"
    if edits.is_file():
        target = edits.with_name("end_blocks.dat.before_end_generation")
        if not target.exists():
            edits.rename(target)
            print(f"moved {edits} -> {target.name} (the terrain changed)")


if __name__ == "__main__":
    patch_world()
    patch_city()
    archive_edits()
    print("done: rebuild mini_end")
