#!/usr/bin/env python3
"""POTION_FX: potion-effect particles (effect_0..7 and spell_0..7).

* While a potion effect is active, coloured swirls float around the player (the colour is the
  average of the active effects, like vanilla's entity_effect particles). Works in first and
  third person; in first person nothing spawns right in front of the camera.
* Drinking a Healing potion gives a short outward burst of the "spell" sprites in red.
  (Vanilla has no sure burst for a drunk potion: this is only feedback, remove the
  `spawnPotionBurst` line in main.cpp if you do not want it.)

The six effect colours are vanilla-like values; edit EffectColors in main.cpp to taste. A
static_assert reminds you to add a colour when a new EffectType is added.

Run it AFTER apply_mob_poof.py. Edits src/AmbientParticles.hpp and src/main.cpp
(backups: *.before_potion_particles). Optionally copies the PNGs.

Usage (from the project root):
    python3 apply_potion_particles.py
    python3 apply_potion_particles.py --textures-from /path/to/minecraft/textures/particle
"""

import argparse
import shutil
import sys
from pathlib import Path

TAG = "before_potion_particles"
MARKER = "POTION_FX"
REQUIRES = "MOB_POOF"

NEW_SPRITES = ([f"effect_{i}.png" for i in range(8)]
               + [f"spell_{i}.png" for i in range(8)])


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


SPAWN_POTION = '''    // POTION_FX: one swirl of an active potion effect, somewhere in the player's body box
    // (`feet` is the player's feet). Skipped when it would appear within `avoidRadius` of
    // `avoid` (the camera in first person), so nothing blocks the view.
    void spawnPotionSwirl(Vec3 feet, Vec3 avoid, float avoidRadius,
                          float red, float green, float blue) {
        const Vec3 at{feet.x + (random01() - 0.5f) * 0.9f,
                      feet.y + 0.1f + random01() * 1.7f,
                      feet.z + (random01() - 0.5f) * 0.9f};
        const Vec3 away = at - avoid;
        if (dot(away, away) < avoidRadius * avoidRadius) return;
        spawn(AmbientParticleKind::Effect, at,
              Vec3{(random01() - 0.5f) * 0.1f, 0.05f + random01() * 0.15f,
                   (random01() - 0.5f) * 0.1f},
              red, green, blue, 0.22f + random01() * 0.10f, 0.6f + random01() * 1.2f);
    }

    // POTION_FX: a short burst of "spell" sprites flying outward around the player.
    void spawnPotionBurst(Vec3 feet, float red, float green, float blue) {
        for (int i = 0; i < 14; ++i) {
            const float angle = random01() * 6.28318530718f;
            const float outward = 0.6f + random01() * 0.6f;
            spawn(AmbientParticleKind::Spell,
                  Vec3{feet.x + std::cos(angle) * 0.6f, feet.y + 0.2f + random01() * 1.4f,
                       feet.z + std::sin(angle) * 0.6f},
                  Vec3{std::cos(angle) * outward, 0.2f + random01() * 0.5f,
                       std::sin(angle) * outward},
                  red, green, blue, 0.20f + random01() * 0.10f, 0.5f + random01() * 0.4f);
        }
    }

'''

EMITTER = '''
        // POTION_FX: swirls around the player while a potion effect is active (the colour is the
        // average of the active effects, like vanilla).
        {
            static_assert(StatusEffects::TypeCount == 6,
                          "POTION_FX: add a colour for the new effect to EffectColors");
            static constexpr float EffectColors[6][3] = {
                {0.20f, 0.92f, 1.00f},   // Speed
                {0.89f, 0.60f, 0.23f},   // Fire Resistance
                {0.12f, 0.12f, 0.63f},   // Night Vision
                {0.80f, 0.36f, 0.67f},   // Regeneration
                {0.60f, 0.85f, 0.75f},   // Water Breathing
                {0.99f, 1.00f, 0.52f},   // Jump Boost
            };
            float swirlRed = 0.0f;
            float swirlGreen = 0.0f;
            float swirlBlue = 0.0f;
            int activeEffects = 0;
            for (std::size_t i = 0; i < StatusEffects::TypeCount; ++i) {
                if (!statusEffects.active(static_cast<EffectType>(i))) continue;
                swirlRed += EffectColors[i][0];
                swirlGreen += EffectColors[i][1];
                swirlBlue += EffectColors[i][2];
                ++activeEffects;
            }
            if (activeEffects > 0) {
                potionSwirlTimer -= deltaTime;
                if (potionSwirlTimer <= 0.0f) {
                    potionSwirlTimer = 0.12f;
                    const float mix = 1.0f / static_cast<float>(activeEffects);
                    ambientParticles.spawnPotionSwirl(
                        player.position(), camera.position, thirdPerson ? 0.0f : 0.7f,
                        swirlRed * mix, swirlGreen * mix, swirlBlue * mix);
                }
            } else {
                potionSwirlTimer = 0.0f;
            }
        }'''


def patch_ambient(text):
    if MARKER in text:
        return None
    if REQUIRES not in text:
        sys.exit("AmbientParticles.hpp has no MOB_POOF changes: run apply_mob_poof.py first.")
    text = replace_once(
        text, "    Poof = 14   // MOB_POOF: mob death cloud\n};",
        "    Poof = 14,   // MOB_POOF: mob death cloud\n"
        "    Effect = 15, Spell = 16   // POTION_FX: effect swirls, instant-effect burst\n};",
        "enum")
    text = replace_once(
        text, '"critical_hit.png"   // CRIT_FX\n        };',
        '"critical_hit.png",   // CRIT_FX\n'
        "            // POTION_FX: effect_0..7, spell_0..7\n"
        + sprite_names_cpp() + "\n        };",
        "sprite names")
    text = replace_once(
        text, "    static constexpr int SpriteCount = 74;  // CRIT_FX: 73 + critical_hit",
        "    static constexpr int SpriteCount = 90;  // POTION_FX: 74 + 8 effect + 8 spell",
        "sprite count")
    text = replace_once(
        text, "    static constexpr int CritSprite = 73;     // CRIT_FX",
        "    static constexpr int CritSprite = 73;     // CRIT_FX\n"
        "    static constexpr int EffectSprite = 74;   // POTION_FX\n"
        "    static constexpr int SpellSprite = 82;",
        "sprite indices")
    text = replace_once(
        text, "    // isWater / isSolid take integer block coordinates.",
        SPAWN_POTION + "    // isWater / isSolid take integer block coordinates.",
        "potion spawners")
    text = replace_once(
        text,
        "            case AmbientParticleKind::Poof:   // MOB_POOF: drifts up and slows down\n"
        "                particle.velocity = particle.velocity * (1.0f - std::min(1.0f, 2.0f * dt));\n"
        "                break;\n",
        "            case AmbientParticleKind::Poof:   // MOB_POOF: drifts up and slows down\n"
        "                particle.velocity = particle.velocity * (1.0f - std::min(1.0f, 2.0f * dt));\n"
        "                break;\n"
        "            case AmbientParticleKind::Effect:   // POTION_FX: slow floating swirls\n"
        "            case AmbientParticleKind::Spell:\n"
        "                particle.velocity = particle.velocity * (1.0f - std::min(1.0f, 1.5f * dt));\n"
        "                break;\n",
        "potion motion")
    text = replace_once(
        text,
        "                sprite = 11 + std::min(7, static_cast<int>(t * 8.0f));\n"
        "                break;\n",
        "                sprite = 11 + std::min(7, static_cast<int>(t * 8.0f));\n"
        "                break;\n"
        "            case AmbientParticleKind::Effect:   // POTION_FX: effect_0..7 by age\n"
        "                alpha = 0.9f * (1.0f - smooth(0.6f, 1.0f, t));\n"
        "                sprite = EffectSprite + std::min(7, static_cast<int>(t * 8.0f));\n"
        "                break;\n"
        "            case AmbientParticleKind::Spell:   // spell_0..7 by age\n"
        "                alpha = 0.9f * (1.0f - smooth(0.6f, 1.0f, t));\n"
        "                sprite = SpellSprite + std::min(7, static_cast<int>(t * 8.0f));\n"
        "                break;\n",
        "potion draw")
    text = replace_once(
        text, "                                 || particle.kind == AmbientParticleKind::Leaf;",
        "                                 || particle.kind == AmbientParticleKind::Leaf\n"
        "                                 || particle.kind == AmbientParticleKind::Effect   // POTION_FX\n"
        "                                 || particle.kind == AmbientParticleKind::Spell;",
        "potion tint")
    text = replace_once(
        text, "|| particle.kind == AmbientParticleKind::Crit)) continue;   // CRIT_FX",
        "|| particle.kind == AmbientParticleKind::Crit\n"
        "                               || particle.kind == AmbientParticleKind::Effect\n"
        "                               || particle.kind == AmbientParticleKind::Spell)) continue;   // POTION_FX",
        "skip without texture")
    return text


def patch_main(text):
    if MARKER in text:
        return None
    if REQUIRES not in text:
        sys.exit("main.cpp has no MOB_POOF changes: run apply_mob_poof.py first.")
    text = replace_once(
        text, "AmbientParticles ambientParticles;   // AMBIENT_PARTICLES",
        "AmbientParticles ambientParticles;   // AMBIENT_PARTICLES\n"
        "    float potionSwirlTimer = 0.0f;   // POTION_FX",
        "declaration")
    text = replace_once(
        text, "(void)survival.heal(statusEffects.regenerationHealing(deltaTime));",
        "(void)survival.heal(statusEffects.regenerationHealing(deltaTime));" + EMITTER,
        "swirl emitter")
    text = replace_once(
        text, "(void)survival.heal(8.0f);   // Healing is instant, not a timed effect",
        "(void)survival.heal(8.0f);   // Healing is instant, not a timed effect\n"
        "                            ambientParticles.spawnPotionBurst(\n"
        "                                player.position(), 0.97f, 0.14f, 0.14f);   // POTION_FX",
        "healing burst")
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
                        help="vanilla textures/particle folder to copy effect_* and spell_* from")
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
