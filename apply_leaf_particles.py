#!/usr/bin/env python3
"""LEAF_FX: textured falling leaves (leaf_0..11) and cherry petals (cherry_0..11).

Run it AFTER apply_explosion_particles.py. Edits src/AmbientParticles.hpp and src/main.cpp
(backups: *.before_leaf_particles). Optionally copies the PNGs into assets/textures/particle.

Usage (from the project root):
    python3 apply_leaf_particles.py
    python3 apply_leaf_particles.py --textures-from /path/to/minecraft/textures/particle
"""

import argparse
import shutil
import sys
from pathlib import Path

TAG = "before_leaf_particles"
MARKER = "LEAF_FX"
REQUIRES = "EXPLOSION_FX"

NEW_SPRITES = ([f"leaf_{i}.png" for i in range(12)]
               + [f"cherry_{i}.png" for i in range(12)])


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


def patch_ambient(text):
    if MARKER in text:
        return None
    if REQUIRES not in text:
        sys.exit("AmbientParticles.hpp has no EXPLOSION_FX changes: "
                 "run apply_explosion_particles.py first.")
    text = replace_once(
        text,
        "Explosion = 9, ExplosionFlash = 10, BigSmoke = 11   // EXPLOSION_FX\n};",
        "Explosion = 9, ExplosionFlash = 10, BigSmoke = 11,   // EXPLOSION_FX\n"
        "    Petal = 12   // LEAF_FX: cherry petals\n};",
        "enum")
    text = replace_once(
        text, '            "big_smoke_11.png"\n        };',
        '            "big_smoke_11.png",\n'
        "            // LEAF_FX: leaf_0..11, cherry_0..11\n"
        + sprite_names_cpp() + "\n        };",
        "sprite names")
    text = replace_once(
        text, "    static constexpr int SpriteCount = 49;  // EXPLOSION_FX: 20 + 16 + 1 + 12",
        "    static constexpr int SpriteCount = 73;  // LEAF_FX: 49 + 12 leaf + 12 cherry",
        "sprite count")
    text = replace_once(
        text, "    static constexpr int BigSmokeSprite = 37;",
        "    static constexpr int BigSmokeSprite = 37;\n"
        "    static constexpr int LeafSprite = 49;     // LEAF_FX\n"
        "    static constexpr int PetalSprite = 61;\n"
        "    // The leaf_N.png files are grey (about 0.35-0.5), so the biome-like tint is boosted.\n"
        "    static constexpr float LeafTintBoost = 2.0f;\n"
        "    // The leaf sprites are only 5x5 pixels: this makes one texel about one block pixel.\n"
        "    static constexpr float LeafSpriteScale = 2.4f;",
        "sprite constants")
    text = replace_once(
        text, "                particle.velocity.y = -0.55f;\n                break;\n",
        "                particle.velocity.y = -0.55f;\n                break;\n"
        "            case AmbientParticleKind::Petal:   // LEAF_FX: slower and floatier\n"
        "                particle.velocity.x = std::sin(particle.age * 1.3f + phase) * 0.55f;\n"
        "                particle.velocity.z = std::cos(particle.age * 1.0f + phase * 1.7f) * 0.45f;\n"
        "                particle.velocity.y = -0.42f;\n"
        "                break;\n",
        "petal motion")
    text = replace_once(
        text,
        "            case AmbientParticleKind::Snow:   // SNOWFALL\n"
        "            case AmbientParticleKind::Leaf:\n",
        "            case AmbientParticleKind::Snow:   // SNOWFALL\n"
        "            case AmbientParticleKind::Leaf:\n"
        "            case AmbientParticleKind::Petal:   // LEAF_FX\n",
        "petal landing")
    text = replace_once(
        text,
        "            case AmbientParticleKind::Leaf:\n"
        "                alpha = 1.0f - smooth(0.75f, 1.0f, t);\n"
        "                break;\n",
        "            case AmbientParticleKind::Leaf:\n"
        "                alpha = 1.0f - smooth(0.75f, 1.0f, t);\n"
        "                sprite = LeafSprite + std::min(11, static_cast<int>(particle.seed * 12.0f));   // LEAF_FX\n"
        "                break;\n"
        "            case AmbientParticleKind::Petal:\n"
        "                alpha = 1.0f - smooth(0.75f, 1.0f, t);\n"
        "                sprite = PetalSprite + std::min(11, static_cast<int>(particle.seed * 12.0f));\n"
        "                break;\n",
        "draw leaf cases")
    text = replace_once(
        text,
        "            const bool textured = sprite >= 0;\n"
        "            const bool useTint = !textured || particle.kind == AmbientParticleKind::BigSmoke;\n",
        "            const bool textured = sprite >= 0;\n"
        "            const bool leafLike = particle.kind == AmbientParticleKind::Leaf\n"
        "                                  || particle.kind == AmbientParticleKind::Petal;   // LEAF_FX\n"
        "            const bool useTint = !textured || particle.kind == AmbientParticleKind::BigSmoke\n"
        "                                 || particle.kind == AmbientParticleKind::Leaf;\n"
        "            const float tintBoost = (textured && particle.kind == AmbientParticleKind::Leaf)\n"
        "                                        ? LeafTintBoost : 1.0f;\n"
        "            if (textured && leafLike) size *= LeafSpriteScale;\n"
        "            const float spin = (textured && leafLike)\n"
        "                ? particle.seed * 6.28318f + particle.age * (1.2f + particle.seed * 1.6f)\n"
        "                      * (particle.seed < 0.5f ? 1.0f : -1.0f)\n"
        "                : 0.0f;\n"
        "            const float spinCos = std::cos(spin);\n"
        "            const float spinSin = std::sin(spin);\n",
        "draw tint and spin")
    text = replace_once(
        text,
        "                const Vec3 position = particle.position\n"
        "                    + cameraRight * (corners[index][0] * half)\n"
        "                    + cameraUp * (corners[index][1] * half);",
        "                const float cornerX = corners[index][0] * spinCos - corners[index][1] * spinSin;\n"
        "                const float cornerY = corners[index][0] * spinSin + corners[index][1] * spinCos;\n"
        "                const Vec3 position = particle.position\n"
        "                    + cameraRight * (cornerX * half)\n"
        "                    + cameraUp * (cornerY * half);",
        "corner spin")
    text = replace_once(
        text,
        "                    useTint ? particle.red : 1.0f, useTint ? particle.green : 1.0f,\n"
        "                    useTint ? particle.blue : 1.0f, alpha,",
        "                    useTint ? std::min(1.0f, particle.red * tintBoost) : 1.0f,\n"
        "                    useTint ? std::min(1.0f, particle.green * tintBoost) : 1.0f,\n"
        "                    useTint ? std::min(1.0f, particle.blue * tintBoost) : 1.0f, alpha,",
        "tint boost")
    text = replace_once(
        text,
        "static_cast<float>(static_cast<int>(particle.kind)), particle.seed",
        "static_cast<float>(static_cast<int>(\n"
        "                        particle.kind == AmbientParticleKind::Petal\n"
        "                            ? AmbientParticleKind::Leaf : particle.kind)),\n"
        "                    particle.seed",
        "shader kind")
    return text


def patch_main(text):
    if MARKER in text:
        return None
    text = replace_once(
        text, "ambientParticles.spawn(AmbientParticleKind::Leaf,",
        "ambientParticles.spawn(cherry ? AmbientParticleKind::Petal\n"
        "                                               : AmbientParticleKind::Leaf,   // LEAF_FX",
        "leaf spawn")
    text = replace_once(
        text, "leafTimer = 0.18f;",
        "leafTimer = 0.08f;   // LEAF_FX: more falling leaves (was 0.18f)",
        "leaf rate")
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
    for name in NEW_SPRITES:
        file = source / name
        if file.is_file():
            shutil.copy2(file, destination / name)
        else:
            missing.append(name)
    print(f"textures copied to {destination} ({len(NEW_SPRITES) - len(missing)} files)")
    if missing:
        print("missing:", ", ".join(missing))


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--src", type=Path, default=Path("src"))
    parser.add_argument("--textures-from", type=Path, default=None,
                        help="vanilla textures/particle folder to copy leaf_* and cherry_* from")
    parser.add_argument("--textures-to", type=Path,
                        default=Path("assets/textures/particle"))
    args = parser.parse_args()

    ambient = args.src / "AmbientParticles.hpp"
    main_cpp = args.src / "main.cpp"
    for file in (ambient, main_cpp):
        if not file.is_file():
            sys.exit(f"Not found: {file} (run this from the project root or pass --src)")
    # Dry run in memory first: a failed anchor leaves both files untouched.
    patch_ambient(ambient.read_text(encoding="utf-8"))
    patch_main(main_cpp.read_text(encoding="utf-8"))
    edit_file(ambient, patch_ambient)
    edit_file(main_cpp, patch_main)
    if args.textures_from:
        copy_textures(args.textures_from, args.textures_to)


if __name__ == "__main__":
    main()
