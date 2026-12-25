#!/usr/bin/env python3
"""EXPLOSION_FX: adds Minecraft-style explosion, flash and big-smoke particles.

Edits src/AmbientParticles.hpp and src/main.cpp (backups: *.before_explosion_particles).
Optionally copies the PNGs into assets/textures/particle.

Usage (from the project root):
    python3 apply_explosion_particles.py
    python3 apply_explosion_particles.py --textures-from /path/to/minecraft/textures/particle
"""

import argparse
import shutil
import sys
from pathlib import Path

TAG = "before_explosion_particles"
MARKER = "EXPLOSION_FX"

NEW_SPRITES = (
    [f"explosion_{i}.png" for i in range(16)]
    + ["flash.png"]
    + [f"big_smoke_{i}.png" for i in range(12)]
)
OLD_SPRITES = (
    ["bubble.png"] + [f"bubble_pop_{i}.png" for i in range(5)]
    + [f"splash_{i}.png" for i in range(4)] + ["flame.png"]
    + [f"generic_{i}.png" for i in range(8)] + ["heart.png"]
)


def replace_once(text, old, new, label):
    count = text.count(old)
    if count != 1:
        sys.exit(f"[{label}] expected exactly 1 match, found {count}. Nothing was written.")
    return text.replace(old, new)


def sprite_names_cpp():
    lines = []
    for start in range(0, len(NEW_SPRITES), 4):
        chunk = NEW_SPRITES[start:start + 4]
        lines.append("            " + ", ".join(f'"{name}"' for name in chunk) + ",")
    lines[-1] = lines[-1].rstrip(",")
    return "\n".join(lines)


SPAWN_EXPLOSION = '''    // EXPLOSION_FX: a Minecraft-style blast (creeper / TNT): big explosion frames that start
    // one after another, a quick flash, dark smoke puffs and flying sparks.
    void spawnExplosion(Vec3 center, float power = 3.0f) {
        const float spread = std::max(0.5f, power * 0.45f);
        const float scale = std::max(0.4f, power / 3.0f);
        const auto around = [this](float radius) {
            return Vec3{(random01() - 0.5f) * 2.0f * radius,
                        (random01() - 0.5f) * 2.0f * radius,
                        (random01() - 0.5f) * 2.0f * radius};
        };
        const Vec3 still{0.0f, 0.0f, 0.0f};
        spawn(AmbientParticleKind::ExplosionFlash, center, still,
              1.0f, 1.0f, 1.0f, 3.2f * scale, 0.16f);
        const int blasts = 5 + static_cast<int>(power);
        for (int i = 0; i < blasts; ++i) {
            spawn(AmbientParticleKind::Explosion, center + around(spread), still,
                  1.0f, 1.0f, 1.0f, (2.4f + random01() * 1.6f) * scale,
                  0.45f + random01() * 0.15f, -random01() * 0.25f);
        }
        const int puffs = 8 + static_cast<int>(power * 2.0f);
        for (int i = 0; i < puffs; ++i) {
            spawn(AmbientParticleKind::BigSmoke, center + around(spread),
                  Vec3{(random01() - 0.5f) * 0.8f, 0.4f + random01() * 0.8f,
                       (random01() - 0.5f) * 0.8f},
                  0.55f, 0.55f, 0.55f, (0.9f + random01() * 0.9f) * scale,
                  1.0f + random01() * 0.8f, -random01() * 0.2f);
        }
        const int sparks = 6 + static_cast<int>(power * 1.5f);
        for (int i = 0; i < sparks; ++i) {
            const float angle = random01() * 6.28318530718f;
            const float speed = 2.0f + random01() * 3.0f;
            spawn(AmbientParticleKind::Spark, center + around(spread * 0.4f),
                  Vec3{std::cos(angle) * speed, 1.5f + random01() * 3.0f,
                       std::sin(angle) * speed},
                  1.0f, 0.6f, 0.2f, 0.08f + random01() * 0.05f, 0.5f + random01() * 0.5f);
        }
    }

'''

DRAW_CASES = '''            case AmbientParticleKind::Explosion:   // EXPLOSION_FX
                alpha = 1.0f;
                sprite = ExplosionSprite + std::min(15, static_cast<int>(t * 16.0f));
                break;
            case AmbientParticleKind::ExplosionFlash:
                alpha = 1.0f - t;
                sprite = FlashSprite;
                break;
            case AmbientParticleKind::BigSmoke:
                alpha = 0.85f * (1.0f - smooth(0.55f, 1.0f, t));
                size *= 1.0f + 0.8f * t;
                sprite = BigSmokeSprite + std::min(11, static_cast<int>(t * 12.0f));
                break;
'''


def patch_ambient(text):
    if MARKER in text:
        return None
    text = replace_once(
        text, "    Heart = 8   // BREEDING\n};",
        "    Heart = 8,   // BREEDING\n"
        "    Explosion = 9, ExplosionFlash = 10, BigSmoke = 11   // EXPLOSION_FX\n};",
        "enum")
    text = replace_once(
        text, "float red, float green, float blue, float size, float lifetime) {",
        "float red, float green, float blue, float size, float lifetime,\n"
        "               float startAge = 0.0f) {   // EXPLOSION_FX: negative = delayed start",
        "spawn signature")
    text = replace_once(
        text, "        particle.lifetime = lifetime;\n        particle.seed = random01();",
        "        particle.lifetime = lifetime;\n        particle.age = startAge;\n"
        "        particle.seed = random01();",
        "spawn body")
    text = replace_once(
        text, "    // isWater / isSolid take integer block coordinates.",
        SPAWN_EXPLOSION + "    // isWater / isSolid take integer block coordinates.",
        "spawnExplosion")
    text = replace_once(
        text, '"generic_4.png", "generic_5.png", "generic_6.png", "generic_7.png", "heart.png"   // BREEDING\n        };',
        '"generic_4.png", "generic_5.png", "generic_6.png", "generic_7.png", "heart.png",   // BREEDING\n'
        "            // EXPLOSION_FX: explosion_0..15, flash, big_smoke_0..11\n"
        + sprite_names_cpp() + "\n        };",
        "sprite names")
    text = replace_once(
        text, "    static constexpr int SpriteCount = 20;  // BREEDING: heart is the last sprite",
        "    static constexpr int SpriteCount = 49;  // EXPLOSION_FX: 20 + 16 + 1 + 12\n"
        "    static constexpr int ExplosionSprite = 20;\n"
        "    static constexpr int FlashSprite = 36;\n"
        "    static constexpr int BigSmokeSprite = 37;",
        "sprite count")
    text = replace_once(
        text, "            particle.age += dt;\n            const float phase",
        "            particle.age += dt;\n"
        "            if (particle.age < 0.0f) continue;   // EXPLOSION_FX: delayed start\n"
        "            const float phase",
        "update delay")
    text = replace_once(
        text,
        "            case AmbientParticleKind::Heart:\n"
        "                particle.velocity.x = std::sin(particle.age * 3.0f + phase) * 0.2f;\n"
        "                break;\n            }",
        "            case AmbientParticleKind::Heart:\n"
        "                particle.velocity.x = std::sin(particle.age * 3.0f + phase) * 0.2f;\n"
        "                break;\n"
        "            case AmbientParticleKind::Explosion:   // EXPLOSION_FX\n"
        "            case AmbientParticleKind::ExplosionFlash:\n"
        "                break;\n"
        "            case AmbientParticleKind::BigSmoke:\n"
        "                particle.velocity.x += std::sin(particle.age * 2.0f + phase) * 0.2f * dt;\n"
        "                particle.velocity.y *= 1.0f - 0.6f * dt;\n"
        "                break;\n            }",
        "update cases")
    text = replace_once(
        text,
        "        for (const AmbientParticle& particle : particles) {\n"
        "            const float t = std::clamp(particle.age / particle.lifetime, 0.0f, 1.0f);",
        "        for (const AmbientParticle& particle : particles) {\n"
        "            if (particle.age < 0.0f) continue;   // EXPLOSION_FX: not started yet\n"
        "            const float t = std::clamp(particle.age / particle.lifetime, 0.0f, 1.0f);",
        "draw delay")
    text = replace_once(
        text,
        "            case AmbientParticleKind::Smoke:\n"
        "                alpha = 0.55f * (1.0f - t);\n"
        "                size *= 1.0f + 1.5f * t;\n"
        "                break;\n",
        "            case AmbientParticleKind::Smoke:\n"
        "                alpha = 0.55f * (1.0f - t);\n"
        "                size *= 1.0f + 1.5f * t;\n"
        "                break;\n" + DRAW_CASES,
        "draw cases")
    text = replace_once(
        text,
        "            if (sprite >= 0 && sprites[sprite] == 0) sprite = -1;\n"
        "            const bool textured = sprite >= 0;",
        "            if (sprite >= 0 && sprites[sprite] == 0) sprite = -1;\n"
        "            // EXPLOSION_FX: without their PNGs the blast frames are simply not drawn.\n"
        "            if (sprite < 0 && (particle.kind == AmbientParticleKind::Explosion\n"
        "                               || particle.kind == AmbientParticleKind::ExplosionFlash)) continue;\n"
        "            const bool textured = sprite >= 0;\n"
        "            const bool useTint = !textured || particle.kind == AmbientParticleKind::BigSmoke;",
        "draw skip")
    text = replace_once(
        text,
        "                    textured ? 1.0f : particle.red, textured ? 1.0f : particle.green,\n"
        "                    textured ? 1.0f : particle.blue, alpha,",
        "                    useTint ? particle.red : 1.0f, useTint ? particle.green : 1.0f,\n"
        "                    useTint ? particle.blue : 1.0f, alpha,",
        "tint")
    text = replace_once(
        text, "fragmentColor = vec4(texel.rgb, texel.a * particleTint.a);",
        "fragmentColor = vec4(texel.rgb * particleTint.rgb, texel.a * particleTint.a);",
        "shader tint")
    return text


def patch_main(text):
    if MARKER in text:
        return None
    text = replace_once(
        text, "soundManager.playMobSound(MobSound::CreeperExplode, blastCenter,",
        "ambientParticles.spawnExplosion(blastCenter, 3.0f);   // EXPLOSION_FX\n"
        "            soundManager.playMobSound(MobSound::CreeperExplode, blastCenter,",
        "creeper explosion")
    text = replace_once(
        text, "ambientParticles.spawn(AmbientParticleKind::Smoke,",
        "ambientParticles.spawn(AmbientParticleKind::BigSmoke,   // EXPLOSION_FX",
        "fire smoke kind")
    text = replace_once(
        text, "0.30f, 0.30f, 0.30f, 0.14f + unit() * 0.08f, 1.2f + unit() * 0.8f);",
        "0.60f, 0.60f, 0.60f, 0.22f + unit() * 0.10f, 1.2f + unit() * 0.8f);",
        "fire smoke look")
    return text


def edit_file(path, patcher):
    text = path.read_text(encoding="utf-8")
    result = patcher(text)
    if result is None:
        print(f"{path}: already patched, skipped")
        return
    backup = path.with_name(path.name + "." + TAG)
    if not backup.exists():
        shutil.copy2(path, backup)
    path.write_text(result, encoding="utf-8")
    print(f"{path}: patched (backup {backup.name})")


def copy_textures(source, destination):
    destination.mkdir(parents=True, exist_ok=True)
    missing = []
    for name in OLD_SPRITES + NEW_SPRITES:
        file = source / name
        if file.is_file():
            shutil.copy2(file, destination / name)
        else:
            missing.append(name)
    print(f"textures copied to {destination} ({len(OLD_SPRITES) + len(NEW_SPRITES) - len(missing)} files)")
    if missing:
        print("missing:", ", ".join(missing))


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--src", type=Path, default=Path("src"))
    parser.add_argument("--textures-from", type=Path, default=None,
                        help="vanilla textures/particle folder to copy the PNGs from")
    parser.add_argument("--textures-to", type=Path,
                        default=Path("assets/textures/particle"))
    args = parser.parse_args()

    ambient = args.src / "AmbientParticles.hpp"
    main_cpp = args.src / "main.cpp"
    for file in (ambient, main_cpp):
        if not file.is_file():
            sys.exit(f"Not found: {file} (run this from the project root or pass --src)")
    # Patch in memory first so a failed anchor leaves both files untouched.
    ambient_new = patch_ambient(ambient.read_text(encoding="utf-8"))
    main_new = patch_main(main_cpp.read_text(encoding="utf-8"))
    edit_file(ambient, patch_ambient)
    edit_file(main_cpp, patch_main)
    if args.textures_from:
        copy_textures(args.textures_from, args.textures_to)


if __name__ == "__main__":
    main()
