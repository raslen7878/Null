#!/usr/bin/env python3
"""CRIT_FX: critical_hit.png stars when the player lands a critical hit.

The game already detects a critical hit (falling, not on the ground) and plays the critical
sound; this adds the particles. With --crit-damage it also makes a critical hit deal 1.5x
damage like vanilla (off by default: it changes the combat balance).

Run it AFTER apply_leaf_particles.py. Edits src/AmbientParticles.hpp and src/main.cpp
(backups: *.before_critical_particles). Optionally copies critical_hit.png.

Usage (from the project root):
    python3 apply_critical_particles.py
    python3 apply_critical_particles.py --crit-damage
    python3 apply_critical_particles.py --textures-from /path/to/minecraft/textures/particle
"""

import argparse
import shutil
import sys
from pathlib import Path

TAG = "before_critical_particles"
MARKER = "CRIT_FX"
DAMAGE_MARKER = "CRIT_DAMAGE"
REQUIRES = "LEAF_FX"

SPAWN_CRIT = '''    // CRIT_FX: critical-hit stars bursting out of `center` (the middle of the hit mob).
    void spawnCriticalHit(Vec3 center, float radius = 0.4f) {
        for (int i = 0; i < 14; ++i) {
            const Vec3 direction = normalize(Vec3{(random01() - 0.5f) * 2.0f,
                                                  (random01() - 0.3f) * 2.0f,
                                                  (random01() - 0.5f) * 2.0f});
            const float speed = 1.5f + random01() * 2.0f;
            spawn(AmbientParticleKind::Crit, center + direction * (radius * random01()),
                  direction * speed, 1.0f, 1.0f, 1.0f,
                  0.18f + random01() * 0.12f, 0.35f + random01() * 0.25f);
        }
    }

'''


def replace_once(text, old, new, label):
    count = text.count(old)
    if count != 1:
        sys.exit(f"[{label}] expected exactly 1 match, found {count}. Nothing was written.")
    return text.replace(old, new)


def patch_ambient(text):
    if MARKER in text:
        return None
    if REQUIRES not in text:
        sys.exit("AmbientParticles.hpp has no LEAF_FX changes: "
                 "run apply_leaf_particles.py first.")
    text = replace_once(
        text, "    Petal = 12   // LEAF_FX: cherry petals\n};",
        "    Petal = 12,   // LEAF_FX: cherry petals\n"
        "    Crit = 13   // CRIT_FX: critical hit stars\n};",
        "enum")
    text = replace_once(
        text, '"cherry_11.png"\n        };',
        '"cherry_11.png",\n            "critical_hit.png"   // CRIT_FX\n        };',
        "sprite names")
    text = replace_once(
        text, "    static constexpr int SpriteCount = 73;  // LEAF_FX: 49 + 12 leaf + 12 cherry",
        "    static constexpr int SpriteCount = 74;  // CRIT_FX: 73 + critical_hit",
        "sprite count")
    text = replace_once(
        text, "    static constexpr int PetalSprite = 61;",
        "    static constexpr int PetalSprite = 61;\n    static constexpr int CritSprite = 73;     // CRIT_FX",
        "crit sprite index")
    text = replace_once(
        text, "    // isWater / isSolid take integer block coordinates.",
        SPAWN_CRIT + "    // isWater / isSolid take integer block coordinates.",
        "spawnCriticalHit")
    text = replace_once(
        text, "                particle.velocity.y = -0.42f;\n                break;\n",
        "                particle.velocity.y = -0.42f;\n                break;\n"
        "            case AmbientParticleKind::Crit:   // CRIT_FX: bursts out, slows down fast\n"
        "                particle.velocity = particle.velocity * (1.0f - std::min(1.0f, 3.0f * dt));\n"
        "                break;\n",
        "crit motion")
    text = replace_once(
        text,
        "                sprite = PetalSprite + std::min(11, static_cast<int>(particle.seed * 12.0f));\n"
        "                break;\n",
        "                sprite = PetalSprite + std::min(11, static_cast<int>(particle.seed * 12.0f));\n"
        "                break;\n"
        "            case AmbientParticleKind::Crit:   // CRIT_FX\n"
        "                alpha = 1.0f - smooth(0.6f, 1.0f, t);\n"
        "                size *= 1.2f - 0.7f * t;\n"
        "                sprite = CritSprite;\n"
        "                break;\n",
        "crit draw")
    text = replace_once(
        text, "|| particle.kind == AmbientParticleKind::ExplosionFlash)) continue;",
        "|| particle.kind == AmbientParticleKind::ExplosionFlash\n"
        "                               || particle.kind == AmbientParticleKind::Crit)) continue;   // CRIT_FX",
        "skip without texture")
    return text


def patch_main(text, crit_damage):
    changed = False
    if MARKER not in text:
        text = replace_once(
            text,
            "const bool criticalHit = !player.isGrounded() && playerVelocity.y < -0.5f;",
            "const bool criticalHit = !player.isGrounded() && playerVelocity.y < -0.5f;\n"
            "            if (criticalHit) {   // CRIT_FX\n"
            "                ambientParticles.spawnCriticalHit(Vec3{\n"
            "                    meleeTarget->position.x,\n"
            "                    meleeTarget->position.y + meleeTarget->height * 0.6f,\n"
            "                    meleeTarget->position.z});\n"
            "            }",
            "crit particles")
        changed = True
    if crit_damage and DAMAGE_MARKER not in text:
        text = replace_once(
            text,
            "const float damage = toolAttackDamage(heldTool, meleeTarget->mobType());",
            "const float damage = toolAttackDamage(heldTool, meleeTarget->mobType())\n"
            "    * (criticalHit ? 1.5f : 1.0f);   // CRIT_DAMAGE: vanilla critical = 1.5x",
            "crit damage")
        changed = True
    return text if changed else None


def edit_file(path, result):
    if result is None:
        print(f"{path}: nothing to do, skipped")
        return
    backup = path.with_name(path.name + "." + TAG)
    if not backup.exists():
        shutil.copy2(path, backup)
    path.write_text(result, encoding="utf-8")
    print(f"{path}: patched (backup {backup.name})")


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--src", type=Path, default=Path("src"))
    parser.add_argument("--crit-damage", action="store_true",
                        help="a critical hit also deals 1.5x damage")
    parser.add_argument("--textures-from", type=Path, default=None,
                        help="vanilla textures/particle folder to copy critical_hit.png from")
    parser.add_argument("--textures-to", type=Path,
                        default=Path("assets/textures/particle"))
    args = parser.parse_args()

    ambient = args.src / "AmbientParticles.hpp"
    main_cpp = args.src / "main.cpp"
    for file in (ambient, main_cpp):
        if not file.is_file():
            sys.exit(f"Not found: {file} (run this from the project root or pass --src)")
    # Dry run in memory first: a failed anchor leaves both files untouched.
    ambient_new = patch_ambient(ambient.read_text(encoding="utf-8"))
    main_new = patch_main(main_cpp.read_text(encoding="utf-8"), args.crit_damage)
    edit_file(ambient, ambient_new)
    edit_file(main_cpp, main_new)
    if args.textures_from:
        args.textures_to.mkdir(parents=True, exist_ok=True)
        source = args.textures_from / "critical_hit.png"
        if source.is_file():
            shutil.copy2(source, args.textures_to / "critical_hit.png")
            print(f"copied critical_hit.png to {args.textures_to}")
        else:
            print(f"missing: {source}")


if __name__ == "__main__":
    main()
