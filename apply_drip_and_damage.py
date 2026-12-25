#!/usr/bin/env python3
"""DRIP_FX + DAMAGE_FX: dripstone drops (drip_hang/fall/land) and broken hearts (damage.png).

1. Dripstone: a drop now hangs at the stalactite tip for a moment (drip_hang), then falls
   (drip_fall) and splashes when it lands on the ground or on water (drip_land). Before it was
   a splash sprite falling. Without the PNGs it falls back to the old procedural droplet.
   The splash droplets of entering the water are not touched.
2. Damage indicator: when the player hits a mob for more than 2 damage, floor(damage / 2)
   broken hearts (max 10) float out of the mob, like vanilla.

Run it AFTER apply_potion_particles.py. Edits src/AmbientParticles.hpp and src/main.cpp
(backups: *.before_drip_damage). Optionally copies the 4 PNGs.

Usage (from the project root):
    python3 apply_drip_and_damage.py
    python3 apply_drip_and_damage.py --textures-from /path/to/minecraft/textures/particle
"""

import argparse
import shutil
import sys
from pathlib import Path

TAG = "before_drip_damage"
MARKER = "DRIP_FX"
REQUIRES = "POTION_FX"

NEW_SPRITES = ["drip_hang.png", "drip_fall.png", "drip_land.png", "damage.png"]

SPAWN_DAMAGE = '''    // DAMAGE_FX: broken hearts floating out of a hit mob (vanilla: one per 2 damage dealt).
    void spawnDamageHearts(Vec3 center, int count) {
        count = std::clamp(count, 0, 10);
        for (int i = 0; i < count; ++i) {
            spawn(AmbientParticleKind::Damage,
                  center + Vec3{(random01() - 0.5f) * 0.3f, (random01() - 0.5f) * 0.3f,
                                (random01() - 0.5f) * 0.3f},
                  Vec3{(random01() - 0.5f) * 1.2f, 0.4f + random01() * 0.8f,
                       (random01() - 0.5f) * 1.2f},
                  1.0f, 1.0f, 1.0f, 0.20f + random01() * 0.06f, 0.7f + random01() * 0.3f);
        }
    }

'''

DRIP_LAND_CASE = '''            case AmbientParticleKind::Drip:   // DRIP_FX: a drop that hits something splashes
                // velocity.y < -2.6 means it has left the cell of the stalactite tip.
                if (particle.velocity.y < -2.6f && (isWater(x, y, z) || isSolid(x, y, z))) {
                    AmbientParticle land = particle;
                    land.kind = AmbientParticleKind::DripLand;
                    land.position.y = static_cast<float>(y) + (isSolid(x, y, z) ? 1.02f : 0.875f);
                    land.velocity = Vec3{0.0f, 0.0f, 0.0f};
                    land.age = 0.0f;
                    land.lifetime = 0.3f;
                    land.size = particle.size * 1.2f;
                    landings.push_back(land);
                    particle.age = particle.lifetime;
                }
                break;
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
        sys.exit("AmbientParticles.hpp has no POTION_FX changes: "
                 "run apply_potion_particles.py first.")
    text = replace_once(
        text,
        "    Effect = 15, Spell = 16   // POTION_FX: effect swirls, instant-effect burst\n};",
        "    Effect = 15, Spell = 16,   // POTION_FX: effect swirls, instant-effect burst\n"
        "    Drip = 17, DripLand = 18,   // DRIP_FX: dripstone drops\n"
        "    Damage = 19   // DAMAGE_FX: broken hearts when the player hits\n};",
        "enum")
    text = replace_once(
        text, '"spell_7.png"\n        };',
        '"spell_7.png",\n'
        "            // DRIP_FX / DAMAGE_FX: drip_hang, drip_fall, drip_land, damage\n"
        '            "drip_hang.png", "drip_fall.png", "drip_land.png", "damage.png"\n        };',
        "sprite names")
    text = replace_once(
        text, "    static constexpr int SpriteCount = 90;  // POTION_FX: 74 + 8 effect + 8 spell",
        "    static constexpr int SpriteCount = 94;  // DRIP_FX: 90 + 3 drip + damage",
        "sprite count")
    text = replace_once(
        text, "    static constexpr int SpellSprite = 82;",
        "    static constexpr int SpellSprite = 82;\n"
        "    static constexpr int DripHangSprite = 90;   // DRIP_FX\n"
        "    static constexpr int DripFallSprite = 91;\n"
        "    static constexpr int DripLandSprite = 92;\n"
        "    static constexpr int DamageSprite = 93;     // DAMAGE_FX\n"
        "    static constexpr float DripHangSeconds = 0.35f;",
        "sprite indices")
    text = replace_once(
        text, "    // isWater / isSolid take integer block coordinates.",
        SPAWN_DAMAGE + "    // isWater / isSolid take integer block coordinates.",
        "spawnDamageHearts")
    text = replace_once(
        text,
        "        const float dt = std::clamp(deltaTime, 0.0f, 0.05f);\n"
        "        for (AmbientParticle& particle : particles) {",
        "        const float dt = std::clamp(deltaTime, 0.0f, 0.05f);\n"
        "        std::vector<AmbientParticle> landings;   // DRIP_FX: splashes of drops that landed\n"
        "        for (AmbientParticle& particle : particles) {",
        "landings vector")
    text = replace_once(
        text,
        "            case AmbientParticleKind::Effect:   // POTION_FX: slow floating swirls\n"
        "            case AmbientParticleKind::Spell:\n"
        "                particle.velocity = particle.velocity * (1.0f - std::min(1.0f, 1.5f * dt));\n"
        "                break;\n",
        "            case AmbientParticleKind::Effect:   // POTION_FX: slow floating swirls\n"
        "            case AmbientParticleKind::Spell:\n"
        "                particle.velocity = particle.velocity * (1.0f - std::min(1.0f, 1.5f * dt));\n"
        "                break;\n"
        "            case AmbientParticleKind::Drip:   // DRIP_FX: hangs at the tip, then falls\n"
        "                if (particle.age >= DripHangSeconds) particle.velocity.y -= 9.0f * dt;\n"
        "                break;\n"
        "            case AmbientParticleKind::DripLand:\n"
        "                break;\n"
        "            case AmbientParticleKind::Damage:   // DAMAGE_FX: flies out and stops\n"
        "                particle.velocity = particle.velocity * (1.0f - std::min(1.0f, 2.5f * dt));\n"
        "                break;\n",
        "drip and damage motion")
    text = replace_once(
        text,
        "            case AmbientParticleKind::Petal:   // LEAF_FX\n"
        "                if (isSolid(x, y, z) || isWater(x, y, z)) particle.age = particle.lifetime;\n"
        "                break;\n",
        "            case AmbientParticleKind::Petal:   // LEAF_FX\n"
        "                if (isSolid(x, y, z) || isWater(x, y, z)) particle.age = particle.lifetime;\n"
        "                break;\n" + DRIP_LAND_CASE,
        "drip landing")
    text = replace_once(
        text,
        "        for (const AmbientParticle& pop : pops) {\n"
        "            if (particles.size() < MaximumParticles) particles.push_back(pop);\n"
        "        }",
        "        for (const AmbientParticle& pop : pops) {\n"
        "            if (particles.size() < MaximumParticles) particles.push_back(pop);\n"
        "        }\n"
        "        for (const AmbientParticle& land : landings) {   // DRIP_FX\n"
        "            if (particles.size() < MaximumParticles) particles.push_back(land);\n"
        "        }",
        "append landings")
    text = replace_once(
        text,
        "                sprite = SpellSprite + std::min(7, static_cast<int>(t * 8.0f));\n"
        "                break;\n",
        "                sprite = SpellSprite + std::min(7, static_cast<int>(t * 8.0f));\n"
        "                break;\n"
        "            case AmbientParticleKind::Drip:   // DRIP_FX: hanging drop, then falling drop\n"
        "                alpha = 1.0f;\n"
        "                if (particle.age < DripHangSeconds) {\n"
        "                    size *= 0.6f + 0.4f * (particle.age / DripHangSeconds);   // the drop swells\n"
        "                    sprite = DripHangSprite;\n"
        "                } else {\n"
        "                    sprite = DripFallSprite;\n"
        "                }\n"
        "                break;\n"
        "            case AmbientParticleKind::DripLand:\n"
        "                alpha = 1.0f - t;\n"
        "                sprite = DripLandSprite;\n"
        "                break;\n"
        "            case AmbientParticleKind::Damage:   // DAMAGE_FX\n"
        "                alpha = 1.0f - smooth(0.7f, 1.0f, t);\n"
        "                sprite = DamageSprite;\n"
        "                break;\n",
        "drip and damage draw")
    text = replace_once(
        text, "                                 || particle.kind == AmbientParticleKind::Spell;",
        "                                 || particle.kind == AmbientParticleKind::Spell\n"
        "                                 || particle.kind == AmbientParticleKind::Drip   // DRIP_FX\n"
        "                                 || particle.kind == AmbientParticleKind::DripLand;",
        "drip tint")
    text = replace_once(
        text, "|| particle.kind == AmbientParticleKind::Spell)) continue;   // POTION_FX",
        "|| particle.kind == AmbientParticleKind::Spell\n"
        "                               || particle.kind == AmbientParticleKind::DripLand\n"
        "                               || particle.kind == AmbientParticleKind::Damage)) continue;   // DRIP_FX",
        "skip without texture")
    text = replace_once(
        text, "? AmbientParticleKind::Leaf : particle.kind)),",
        "? AmbientParticleKind::Leaf\n"
        "                            : particle.kind == AmbientParticleKind::Drip   // DRIP_FX\n"
        "                                ? AmbientParticleKind::Droplet : particle.kind)),",
        "shader kind")
    return text


def patch_main(text):
    if MARKER in text:
        return None
    text = replace_once(
        text, "ambientParticles.spawn(AmbientParticleKind::Droplet, tip, Vec3{0.0f, 0.0f, 0.0f},",
        "ambientParticles.spawn(AmbientParticleKind::Drip, tip, Vec3{0.0f, 0.0f, 0.0f},   // DRIP_FX",
        "dripstone drop kind")
    text = replace_once(
        text, "0.72f, 0.86f, 1.0f, 0.05f, 3.0f);",
        "0.72f, 0.86f, 1.0f, 0.20f, 3.0f);",
        "dripstone drop size")
    text = replace_once(
        text,
        "meleeTarget->hurt(damage, {dx * knockbackPower, 2.0f, dz * knockbackPower}, true);",
        "if (damage > 2.0f) {   // DAMAGE_FX: one broken heart per 2 damage, like vanilla\n"
        "                ambientParticles.spawnDamageHearts(\n"
        "                    Vec3{meleeTarget->position.x,\n"
        "                         meleeTarget->position.y + meleeTarget->height * 0.5f,\n"
        "                         meleeTarget->position.z},\n"
        "                    static_cast<int>(damage * 0.5f));\n"
        "            }\n"
        "            meleeTarget->hurt(damage, {dx * knockbackPower, 2.0f, dz * knockbackPower}, true);",
        "damage hearts")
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
                        help="vanilla textures/particle folder to copy drip_* and damage from")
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
    main_new = patch_main(main_cpp.read_text(encoding="utf-8"))
    edit_file(ambient, ambient_new)
    edit_file(main_cpp, main_new)
    if args.textures_from:
        copy_textures(args.textures_from, args.textures_to)


if __name__ == "__main__":
    main()
