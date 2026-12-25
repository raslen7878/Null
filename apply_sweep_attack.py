#!/usr/bin/env python3
"""SWEEP_FX: the sword sweep attack (damage on the neighbours + the white arc + the sound).

Vanilla rules, adapted to this game:
  * the attack must be a sword hit that is NOT a critical hit, on the ground, not sprinting and
    not in water (the game's attack cooldown already means "fully charged");
  * every other creature within 1 block sideways / 0.25 up-down of the target and within 3 blocks
    of the player takes 1 damage and a push away from the player;
  * the white arc (sweep_0..7.png, 8 frames in 0.2 s, 2 blocks wide) appears 1 block in front of
    the player at chest height, and the sweep sound (PlayerAttackSweep) replaces the normal hit
    sound.
Left out: tamed pets are not spared (except the nautilus you ride), and mobs killed only by the
sweep do not give experience (the game tracks the main target only).

The sword types are read from your Tools.hpp (every ToolType name ending in "Sword"), so nothing
is guessed.

Run it AFTER apply_drip_and_damage.py and apply_vanilla_crit.py. Edits src/AmbientParticles.hpp
and src/main.cpp (backups: *.before_sweep_attack). Optionally copies sweep_0..7.png.

Usage (from the project root):
    python3 apply_sweep_attack.py
    python3 apply_sweep_attack.py --textures-from /path/to/minecraft/textures/particle
"""

import argparse
import re
import shutil
import sys
from pathlib import Path

TAG = "before_sweep_attack"
MARKER = "SWEEP_FX"

NEW_SPRITES = [f"sweep_{i}.png" for i in range(8)]


def replace_once(text, old, new, label):
    count = text.count(old)
    if count != 1:
        sys.exit(f"[{label}] expected exactly 1 match, found {count}. Nothing was written.")
    return text.replace(old, new)


def find_sword_types(src):
    for header in sorted(src.glob("*.hpp")):
        text = header.read_text(encoding="utf-8", errors="replace")
        match = re.search(r"enum\s+class\s+ToolType\b[^{]*\{(.*?)\}", text, re.S)
        if not match:
            continue
        body = re.sub(r"//[^\n]*", "", match.group(1))
        names = [part.split("=")[0].strip() for part in body.split(",")]
        swords = [name for name in names if re.fullmatch(r"[A-Za-z0-9_]*Sword", name)]
        if swords:
            return swords
        sys.exit(f"{header}: ToolType has no member ending in 'Sword'. Nothing was written.")
    sys.exit(f"No 'enum class ToolType' found in {src}/*.hpp. Nothing was written.")


SPAWN_SWEEP = '''    // SWEEP_FX: the white arc of a sword sweep (2 blocks wide, 8 frames in 0.2 s).
    void spawnSweep(Vec3 at) {
        const float grey = 0.4f + random01() * 0.6f;   // vanilla tints it with a random grey
        spawn(AmbientParticleKind::Sweep, at, Vec3{0.0f, 0.0f, 0.0f},
              grey, grey, grey, 2.0f, 0.2f);
    }

'''


def sweep_definition(swords):
    held = "\n                || ".join(f"heldTool == ToolType::{name}" for name in swords)
    return (
        "const float knockbackPower = toolKnockback(heldTool);\n"
        "            // SWEEP_FX: a sword hit that is not critical, on the ground, not sprinting.\n"
        "            const bool heldSword = " + held + ";\n"
        "            const bool sweepAttack = heldSword && !criticalHit && player.isGrounded()\n"
        "                && !criticalSprinting && !player.inWater();"
    )


SWEEP_BLOCK = '''meleeTarget->hurt(damage, {dx * knockbackPower, 2.0f, dz * knockbackPower}, true);
            if (sweepAttack) {   // SWEEP_FX
                // Vanilla: the other creatures close to the target (1 block sideways, 0.25 up or
                // down) and within 3 blocks of the player take 1 damage and a small push.
                const Vec3 sweepFeet = player.position();
                for (const auto& other : entityManager.entities()) {
                    Entity* victim = other.get();
                    if (victim == meleeTarget || victim->dying || victim->dead
                        || victim->mobType() == MobType::LlamaSpit
                        || victim == riddenNautilus) continue;
                    const float reach = (victim->width + meleeTarget->width) * 0.5f + 1.0f;
                    if (std::fabs(victim->position.x - meleeTarget->position.x) > reach
                        || std::fabs(victim->position.z - meleeTarget->position.z) > reach) continue;
                    if (victim->position.y > meleeTarget->position.y + meleeTarget->height + 0.25f
                        || victim->position.y + victim->height
                               < meleeTarget->position.y - 0.25f) continue;
                    const float awayX = victim->position.x - sweepFeet.x;
                    const float awayY = victim->position.y - sweepFeet.y;
                    const float awayZ = victim->position.z - sweepFeet.z;
                    if (awayX * awayX + awayY * awayY + awayZ * awayZ >= 9.0f) continue;
                    const float awayLength = std::sqrt(awayX * awayX + awayZ * awayZ);
                    const float pushX = awayLength > 0.0001f ? awayX / awayLength : 0.0f;
                    const float pushZ = awayLength > 0.0001f ? awayZ / awayLength : 0.0f;
                    victim->hurt(1.0f, {pushX * knockbackPower, 2.0f, pushZ * knockbackPower}, true);
                }
                // The arc: 1 block in front of the player, at chest height.
                const Vec3 sweepLook = camera.forward();
                const float sweepLookLength = std::sqrt(sweepLook.x * sweepLook.x
                                                        + sweepLook.z * sweepLook.z);
                const float sweepForwardX = sweepLookLength > 0.0001f
                    ? sweepLook.x / sweepLookLength : 0.0f;
                const float sweepForwardZ = sweepLookLength > 0.0001f
                    ? sweepLook.z / sweepLookLength : 1.0f;
                ambientParticles.spawnSweep(Vec3{sweepFeet.x + sweepForwardX,
                                                 sweepFeet.y + 0.9f,
                                                 sweepFeet.z + sweepForwardZ});
            }'''


def patch_ambient(text):
    if MARKER in text:
        return None
    if "DRIP_FX" not in text:
        sys.exit("AmbientParticles.hpp has no DRIP_FX changes: run apply_drip_and_damage.py first.")
    names = ""
    for start in range(0, len(NEW_SPRITES), 4):
        chunk = NEW_SPRITES[start:start + 4]
        names += "            " + ", ".join(f'"{name}"' for name in chunk) + ",\n"
    names = names.rstrip(",\n")
    text = replace_once(
        text, "    Damage = 19   // DAMAGE_FX: broken hearts when the player hits\n};",
        "    Damage = 19,   // DAMAGE_FX: broken hearts when the player hits\n"
        "    Sweep = 20   // SWEEP_FX: sword sweep arc\n};",
        "enum")
    text = replace_once(
        text, '"drip_hang.png", "drip_fall.png", "drip_land.png", "damage.png"\n        };',
        '"drip_hang.png", "drip_fall.png", "drip_land.png", "damage.png",\n'
        "            // SWEEP_FX: sweep_0..7\n" + names + "\n        };",
        "sprite names")
    text = replace_once(
        text, "    static constexpr int SpriteCount = 94;  // DRIP_FX: 90 + 3 drip + damage",
        "    static constexpr int SpriteCount = 102;  // SWEEP_FX: 94 + 8 sweep",
        "sprite count")
    text = replace_once(
        text, "    static constexpr int DamageSprite = 93;     // DAMAGE_FX",
        "    static constexpr int DamageSprite = 93;     // DAMAGE_FX\n"
        "    static constexpr int SweepSprite = 94;      // SWEEP_FX",
        "sprite index")
    text = replace_once(
        text, "    // isWater / isSolid take integer block coordinates.",
        SPAWN_SWEEP + "    // isWater / isSolid take integer block coordinates.",
        "spawnSweep")
    text = replace_once(
        text,
        "            case AmbientParticleKind::Damage:   // DAMAGE_FX: flies out and stops\n"
        "                particle.velocity = particle.velocity * (1.0f - std::min(1.0f, 2.5f * dt));\n"
        "                break;\n",
        "            case AmbientParticleKind::Damage:   // DAMAGE_FX: flies out and stops\n"
        "                particle.velocity = particle.velocity * (1.0f - std::min(1.0f, 2.5f * dt));\n"
        "                break;\n"
        "            case AmbientParticleKind::Sweep:   // SWEEP_FX: stays where it appeared\n"
        "                break;\n",
        "sweep motion")
    text = replace_once(
        text, "                sprite = DamageSprite;\n                break;\n",
        "                sprite = DamageSprite;\n                break;\n"
        "            case AmbientParticleKind::Sweep:   // SWEEP_FX: sweep_0..7 over its 0.2 s\n"
        "                alpha = 1.0f;\n"
        "                sprite = SweepSprite + std::min(7, static_cast<int>(t * 8.0f));\n"
        "                break;\n",
        "sweep draw")
    text = replace_once(
        text, "                                 || particle.kind == AmbientParticleKind::DripLand;",
        "                                 || particle.kind == AmbientParticleKind::DripLand\n"
        "                                 || particle.kind == AmbientParticleKind::Sweep;   // SWEEP_FX",
        "sweep tint")
    text = replace_once(
        text, "|| particle.kind == AmbientParticleKind::Damage)) continue;   // DRIP_FX",
        "|| particle.kind == AmbientParticleKind::Damage\n"
        "                               || particle.kind == AmbientParticleKind::Sweep)) continue;   // SWEEP_FX",
        "skip without texture")
    return text


def patch_main(text, swords):
    if MARKER in text:
        return None
    if "CRIT_VANILLA" not in text:
        sys.exit("main.cpp has no CRIT_VANILLA changes: run apply_vanilla_crit.py first.")
    text = replace_once(
        text, "const float knockbackPower = toolKnockback(heldTool);",
        sweep_definition(swords), "sweep condition")
    text = replace_once(
        text, "criticalHit ? MobSound::PlayerAttackCritical",
        "criticalHit ? MobSound::PlayerAttackCritical\n"
        "    : sweepAttack ? MobSound::PlayerAttackSweep   // SWEEP_FX",
        "sweep sound")
    text = replace_once(
        text,
        "meleeTarget->hurt(damage, {dx * knockbackPower, 2.0f, dz * knockbackPower}, true);",
        SWEEP_BLOCK, "sweep damage and arc")
    return text


def edit_file(path, result):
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
                        help="vanilla textures/particle folder to copy sweep_0..7 from")
    parser.add_argument("--textures-to", type=Path,
                        default=Path("assets/textures/particle"))
    args = parser.parse_args()
    ambient = args.src / "AmbientParticles.hpp"
    main_cpp = args.src / "main.cpp"
    for file in (ambient, main_cpp):
        if not file.is_file():
            sys.exit(f"Not found: {file} (run this from the project root or pass --src)")
    swords = find_sword_types(args.src)
    print("sword types:", ", ".join(swords))
    # Dry run in memory first: a failed anchor leaves both files untouched.
    ambient_new = patch_ambient(ambient.read_text(encoding="utf-8"))
    main_new = patch_main(main_cpp.read_text(encoding="utf-8"), swords)
    edit_file(ambient, ambient_new)
    edit_file(main_cpp, main_new)
    if args.textures_from:
        copy_textures(args.textures_from, args.textures_to)


if __name__ == "__main__":
    main()
