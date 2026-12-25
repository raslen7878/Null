#!/usr/bin/env python3
"""SNOWFALL: falling snow in cold biomes, built on the AmbientParticles system.

 - AmbientParticles.hpp: new particle kind Snow (sprites generic_0..7 from
   assets/textures/particle, a plain white pixel when the textures are missing).
   Flakes sway while falling and vanish when they touch a block or water.
 - main.cpp: while the player stands in a cold biome (snowy plains, ice spikes, peaks,
   slopes, grove, frozen oceans) flakes are spawned above and around the camera; a flake
   is not spawned when a block is above it (no snow indoors / under trees).

Run from the project root: python3 apply_snowfall.py   (--dry-run to only check)
Backups: <file>.before_snowfall
"""
import sys
from pathlib import Path

MARK = "SNOWFALL"


def find(root, name):
    for p in (root / "src" / name, root / name):
        if p.exists():
            return p
    hits = [h for h in root.rglob(name) if "build" not in h.parts]
    return hits[0] if hits else None


def once(t, old, new, what):
    n = t.count(old)
    if n != 1:
        raise ValueError(f"{what}: anchor found {n} times (expected 1)")
    return t.replace(old, new, 1)


def t_particles(t):
    t = once(t, "Smoke = 4, Pop = 5\n};", "Smoke = 4, Pop = 5,\n    Snow = 6   // SNOWFALL\n};", "enum")
    t = once(t, "    } else {\n        // Smoke: a soft pixelated blob.",
             "    } else if (kind == 6) {\n        // SNOWFALL: a white flake (used when generic_*.png are missing).\n"
             "        color = vec4(1.0, 1.0, 1.0, particleTint.a);\n"
             "    } else {\n        // Smoke: a soft pixelated blob.", "shader")
    t = once(t, '"splash_2.png", "splash_3.png", "flame.png"\n        };',
             '"splash_2.png", "splash_3.png", "flame.png",\n'
             '            "generic_0.png", "generic_1.png", "generic_2.png", "generic_3.png",   // SNOWFALL\n'
             '            "generic_4.png", "generic_5.png", "generic_6.png", "generic_7.png"\n        };', "names")
    t = once(t, "            case AmbientParticleKind::Pop:\n                break;\n            }\n            particle.position = particle.position + particle.velocity * dt;",
             "            case AmbientParticleKind::Snow:   // SNOWFALL: slow fall with a gentle sway\n"
             "                particle.velocity.x = std::sin(particle.age * 1.1f + phase) * 0.35f;\n"
             "                particle.velocity.z = std::cos(particle.age * 0.9f + phase * 1.7f) * 0.30f;\n"
             "                particle.velocity.y = -(1.1f + particle.seed * 0.7f);\n"
             "                break;\n"
             "            case AmbientParticleKind::Pop:\n                break;\n            }\n            particle.position = particle.position + particle.velocity * dt;",
             "update")
    t = once(t, "            case AmbientParticleKind::Leaf:\n                if (isSolid(x, y, z) || isWater(x, y, z)) particle.age = particle.lifetime;",
             "            case AmbientParticleKind::Snow:   // SNOWFALL\n"
             "            case AmbientParticleKind::Leaf:\n                if (isSolid(x, y, z) || isWater(x, y, z)) particle.age = particle.lifetime;",
             "collision")
    t = once(t, "            case AmbientParticleKind::Smoke:\n                alpha = 0.55f * (1.0f - t);",
             "            case AmbientParticleKind::Snow:   // SNOWFALL: generic_0..7, one per flake\n"
             "                alpha = 1.0f - smooth(0.9f, 1.0f, t);\n"
             "                sprite = 11 + std::min(7, static_cast<int>(particle.seed * 8.0f));\n"
             "                break;\n"
             "            case AmbientParticleKind::Smoke:\n                alpha = 0.55f * (1.0f - t);", "draw")
    t = once(t, "static constexpr int SpriteCount = 11;  // bubble, 5 pop frames, 4 splash frames, flame",
             "static constexpr int SpriteCount = 19;  // bubble, 5 pop, 4 splash, flame, 8 generic (SNOWFALL)",
             "sprite count")
    return t


SNOW_MAIN = '''            // SNOWFALL: flakes drift down around the player in cold biomes.
            {
                static float snowTimer = 0.0f;
                snowTimer -= deltaTime;
                if (snowTimer <= 0.0f) {
                    snowTimer = 0.05f;
                    const auto coldBiome = [&](int x, int z) {
                        const BiomeType biome = world.biomeAtWorld(x, z);
                        return biome == BiomeType::SnowyPlains || biome == BiomeType::IceSpikes
                            || biome == BiomeType::SnowySlopes || biome == BiomeType::Grove
                            || biome == BiomeType::FrozenPeaks || biome == BiomeType::JaggedPeaks
                            || biome == BiomeType::FrozenOcean || biome == BiomeType::DeepFrozenOcean;
                    };
                    if (ambientParticles.particleCount() < 380
                        && coldBiome(static_cast<int>(std::floor(eye.x)),
                                     static_cast<int>(std::floor(eye.z)))) {
                        for (int flake = 0; flake < 2; ++flake) {
                            const float x = eye.x + (unit() - 0.5f) * 24.0f;
                            const float z = eye.z + (unit() - 0.5f) * 24.0f;
                            const float y = eye.y + 3.0f + unit() * 7.0f;
                            const int bx = static_cast<int>(std::floor(x));
                            const int bz = static_cast<int>(std::floor(z));
                            if (!coldBiome(bx, bz)) continue;
                            bool covered = false;   // a block above: no snow under roofs and trees
                            for (int up = 0; up < 18 && !covered; ++up) {
                                covered = isSolidAt(bx, static_cast<int>(std::floor(y)) + up, bz);
                            }
                            if (covered) continue;
                            ambientParticles.spawn(AmbientParticleKind::Snow, Vec3{x, y, z},
                                Vec3{0.0f, -1.4f, 0.0f}, 1.0f, 1.0f, 1.0f,
                                0.07f + unit() * 0.05f, 9.0f);
                        }
                    }
                }
            }
'''


def t_main(t):
    return once(t, "            ambientParticles.update(deltaTime, isWaterAt, isSolidAt);\n",
                SNOW_MAIN + "            ambientParticles.update(deltaTime, isWaterAt, isSolidAt);\n", "main")


FILES = [("AmbientParticles.hpp", t_particles), ("main.cpp", t_main)]


def main():
    dry = "--dry-run" in sys.argv
    root = Path.cwd()
    plan = []
    for name, fn in FILES:
        path = find(root, name)
        if path is None:
            sys.exit(f"{MARK}: {name} not found - run from the project root.")
        old = path.read_text(encoding="utf-8")
        if MARK in old:
            print(f"  {path.relative_to(root)}: already patched")
            continue
        try:
            new = fn(old)
        except ValueError as error:
            sys.exit(f"{MARK}: nothing changed. {name}: {error}\nThe file was edited? Send it to me.")
        plan.append((path, old, new))
    if dry:
        print(f"{MARK}: dry run OK - {len(plan)} file(s) would be patched.")
        return
    for path, old, new in plan:
        backup = path.with_name(path.name + ".before_snowfall")
        if not backup.exists():
            backup.write_text(old, encoding="utf-8")
        path.write_text(new, encoding="utf-8")
        print(f"  {path.relative_to(root)}: patched")
    print(f"{MARK}: done. Rebuild: cmake --build build")


if __name__ == "__main__":
    main()
