#!/usr/bin/env python3
"""SNOW_WEATHER: intermittent snowfall + snow layers that pile up while it snows.
Needs apply_snowfall.py to have been applied first (it extends its SNOWFALL block).

 - Weather alternates: snowing 60-150 s, clear 90-240 s (it starts snowing, so you can see
   it at once). The flakes fade in and out over a few seconds.
 - After 20 s of snowfall, snow layers start to pile up on the ground near the player (cold
   biomes only, only on open-sky tops of natural blocks and leaves, never where a block is
   above, never on plants or water). About 4 layers per second within 20 blocks.
Run from the project root: python3 apply_snow_weather.py   Backup: main.cpp.before_snow_weather
"""
import sys
from pathlib import Path

MARK = "SNOW_WEATHER"


def once(t, old, new, what):
    n = t.count(old)
    if n != 1:
        raise ValueError(f"{what}: anchor found {n} times (expected 1)")
    return t.replace(old, new, 1)


WEATHER = '''            // SNOW_WEATHER: snow comes and goes; it fades in and out.
            static bool snowing = true;
            static float weatherTimer = 90.0f;
            static float snowIntensity = 0.0f;
            static float snowAge = 0.0f;   // seconds the current snowfall has lasted
            weatherTimer -= deltaTime;
            if (weatherTimer <= 0.0f) {
                snowing = !snowing;
                weatherTimer = snowing ? 60.0f + unit() * 90.0f : 90.0f + unit() * 150.0f;
                if (!snowing) snowAge = 0.0f;
            }
            snowIntensity += ((snowing ? 1.0f : 0.0f) - snowIntensity)
                * std::min(1.0f, deltaTime * 0.4f);
            if (snowing) snowAge += deltaTime;
'''

LAYERS = '''            // SNOW_WEATHER: after a while of snowfall, layers of snow pile up near the player.
            {
                static float layerTimer = 0.0f;
                layerTimer -= deltaTime;
                if (snowing && snowAge > 20.0f && layerTimer <= 0.0f) {
                    layerTimer = 0.25f;
                    const int x = static_cast<int>(std::floor(eye.x + (unit() - 0.5f) * 40.0f));
                    const int z = static_cast<int>(std::floor(eye.z + (unit() - 0.5f) * 40.0f));
                    const BiomeType layerBiome = world.biomeAtWorld(x, z);
                    const bool layerCold = layerBiome == BiomeType::SnowyPlains
                        || layerBiome == BiomeType::IceSpikes || layerBiome == BiomeType::SnowySlopes
                        || layerBiome == BiomeType::Grove || layerBiome == BiomeType::FrozenPeaks
                        || layerBiome == BiomeType::JaggedPeaks
                        || layerBiome == BiomeType::FrozenOcean
                        || layerBiome == BiomeType::DeepFrozenOcean;
                    if (layerCold) {
                        const int top = static_cast<int>(std::floor(eye.y)) + 14;
                        const int bottom = std::max(1, static_cast<int>(std::floor(eye.y)) - 24);
                        for (int y = top; y >= bottom; --y) {
                            Block block = Block::Air;
                            if (!blockAt(x, y, z, block)) break;   // chunk not loaded
                            if (block == Block::Air) continue;
                            // the first thing below the sky: snow can rest on it?
                            const bool restsOn = y < top
                                && (block == Block::Snow || block == Block::SnowyGrass
                                    || block == Block::Ice || block == Block::Stone
                                    || block == Block::Dirt || block == Block::Grass
                                    || block == Block::Cobblestone || block == Block::Gravel
                                    || isLeavesBlock(block));
                            if (restsOn) world.setBlockAtWorld(x, y + 1, z, Block::SnowLayer);
                            break;
                        }
                    }
                }
            }
'''


def patch(t):
    if "SNOWFALL: flakes drift down" not in t:
        raise ValueError("run apply_snowfall.py first (SNOWFALL block not found)")
    t = once(t, "            // SNOWFALL: flakes drift down around the player in cold biomes.\n",
             WEATHER + "            // SNOWFALL: flakes drift down around the player in cold biomes.\n", "weather")
    t = once(t, "                    if (ambientParticles.particleCount() < 380\n",
             "                    if (snowIntensity > 0.02f && ambientParticles.particleCount() < 380\n", "intensity gate")
    t = once(t, "                        for (int flake = 0; flake < 2; ++flake) {\n",
             "                        for (int flake = 0; flake < 2; ++flake) {\n"
             "                            if (unit() > snowIntensity) continue;   // SNOW_WEATHER: fade\n", "fade")
    t = once(t, "            ambientParticles.update(deltaTime, isWaterAt, isSolidAt);\n",
             LAYERS + "            ambientParticles.update(deltaTime, isWaterAt, isSolidAt);\n", "layers")
    return t


def main():
    dry = "--dry-run" in sys.argv
    root = Path.cwd()
    path = next((p for p in (root / "src" / "main.cpp", root / "main.cpp") if p.exists()), None)
    if path is None:
        sys.exit(f"{MARK}: main.cpp not found - run from the project root.")
    old = path.read_text(encoding="utf-8")
    if MARK in old:
        print(f"{MARK}: already patched"); return
    try:
        new = patch(old)
    except ValueError as error:
        sys.exit(f"{MARK}: nothing changed. {error}")
    if dry:
        print(f"{MARK}: dry run OK"); return
    backup = path.with_name(path.name + ".before_snow_weather")
    if not backup.exists():
        backup.write_text(old, encoding="utf-8")
    path.write_text(new, encoding="utf-8")
    print(f"{MARK}: done. Rebuild: cmake --build build")


if __name__ == "__main__":
    main()
