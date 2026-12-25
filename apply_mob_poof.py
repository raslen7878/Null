#!/usr/bin/env python3
"""MOB_POOF: a white cloud where a mob dies (like Minecraft's death "poof").

Uses the generic_0..7.png frames that are already loaded for the snow. No new PNG needed.

How it works: every frame main.cpp remembers the last position/size of each mob and whether it
was dying. When a mob that was dying disappears from the entity list, 20 poof particles spawn
in its bounding box. Mobs that just despawn (not dying) do not puff, and neither does a creeper
that blew itself up (the explosion already has its own effect).

Run it AFTER apply_critical_particles.py. Edits src/AmbientParticles.hpp and src/main.cpp
(backups: *.before_mob_poof).

Usage (from the project root):
    python3 apply_mob_poof.py
"""

import argparse
import shutil
import sys
from pathlib import Path

TAG = "before_mob_poof"
MARKER = "MOB_POOF"
REQUIRES = "CRIT_FX"

SPAWN_POOF = '''    // MOB_POOF: the white cloud of a dying mob (20 puffs spread in its bounding box).
    void spawnMobDeathPoof(Vec3 feet, float width, float height) {
        for (int i = 0; i < 20; ++i) {
            spawn(AmbientParticleKind::Poof,
                  Vec3{feet.x + (random01() - 0.5f) * width,
                       feet.y + random01() * height,
                       feet.z + (random01() - 0.5f) * width},
                  Vec3{(random01() - 0.5f) * 0.5f, 0.2f + random01() * 0.6f,
                       (random01() - 0.5f) * 0.5f},
                  1.0f, 1.0f, 1.0f, 0.30f + random01() * 0.20f, 0.45f + random01() * 0.20f);
        }
    }

'''

DECLARATIONS = '''    // MOB_POOF: last known state of every mob, to puff a cloud when a dying one is removed.
    struct DeathTrack {
        Vec3 position{};
        float width{0.6f};
        float height{1.0f};
        bool dying{false};
        bool seen{false};
    };
    std::unordered_map<const Entity*, DeathTrack> deathTracks;
    Vec3 poofBlastCenter{};
    float poofBlastTimer = 0.0f;'''

TRACKER = '''        // MOB_POOF: a white cloud where a dying mob disappears (not for despawns or blasts).
        {
            poofBlastTimer = std::max(0.0f, poofBlastTimer - deltaTime);
            for (auto& tracked : deathTracks) tracked.second.seen = false;
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() == MobType::LlamaSpit) continue;
                DeathTrack& track = deathTracks[entity.get()];
                track.position = entity->position;
                track.width = entity->width;
                track.height = entity->height;
                track.dying = entity->dying || entity->dead;
                track.seen = true;
            }
            for (auto it = deathTracks.begin(); it != deathTracks.end();) {
                if (it->second.seen) {
                    ++it;
                    continue;
                }
                const DeathTrack& gone = it->second;
                const float blastX = gone.position.x - poofBlastCenter.x;
                const float blastY = gone.position.y - poofBlastCenter.y;
                const float blastZ = gone.position.z - poofBlastCenter.z;
                const bool blown = poofBlastTimer > 0.0f
                    && blastX * blastX + blastY * blastY + blastZ * blastZ < 36.0f;
                if (gone.dying && !blown) {
                    ambientParticles.spawnMobDeathPoof(gone.position, gone.width, gone.height);
                }
                it = deathTracks.erase(it);
            }
        }
'''

COMMENT_ANCHOR = "        // Play queued mob sounds before EntityManager may erase dead entities."
EXPLOSION_ANCHOR = "ambientParticles.spawnExplosion(blastCenter, 3.0f);   // EXPLOSION_FX"
DECL_ANCHOR = "AmbientParticles ambientParticles;   // AMBIENT_PARTICLES"
INCLUDE_ANCHOR = '#include "StatusEffects.hpp"'


def replace_once(text, old, new, label):
    count = text.count(old)
    if count != 1:
        sys.exit(f"[{label}] expected exactly 1 match, found {count}. Nothing was written.")
    return text.replace(old, new)


def patch_ambient(text):
    if MARKER in text:
        return None
    if REQUIRES not in text:
        sys.exit("AmbientParticles.hpp has no CRIT_FX changes: "
                 "run apply_critical_particles.py first.")
    text = replace_once(
        text, "    Crit = 13   // CRIT_FX: critical hit stars\n};",
        "    Crit = 13,   // CRIT_FX: critical hit stars\n"
        "    Poof = 14   // MOB_POOF: mob death cloud\n};",
        "enum")
    text = replace_once(
        text, "    // isWater / isSolid take integer block coordinates.",
        SPAWN_POOF + "    // isWater / isSolid take integer block coordinates.",
        "spawnMobDeathPoof")
    text = replace_once(
        text,
        "                particle.velocity = particle.velocity * (1.0f - std::min(1.0f, 3.0f * dt));\n"
        "                break;\n",
        "                particle.velocity = particle.velocity * (1.0f - std::min(1.0f, 3.0f * dt));\n"
        "                break;\n"
        "            case AmbientParticleKind::Poof:   // MOB_POOF: drifts up and slows down\n"
        "                particle.velocity = particle.velocity * (1.0f - std::min(1.0f, 2.0f * dt));\n"
        "                break;\n",
        "poof motion")
    text = replace_once(
        text, "                sprite = CritSprite;\n                break;\n",
        "                sprite = CritSprite;\n                break;\n"
        "            case AmbientParticleKind::Poof:   // MOB_POOF: generic_0..7 are sprites 11..18\n"
        "                alpha = 0.9f * (1.0f - smooth(0.45f, 1.0f, t));\n"
        "                sprite = 11 + std::min(7, static_cast<int>(t * 8.0f));\n"
        "                break;\n",
        "poof draw")
    return text


def patch_main(text):
    if MARKER in text:
        return None
    text = replace_once(
        text, INCLUDE_ANCHOR,
        INCLUDE_ANCHOR + "\n#include <unordered_map>   // MOB_POOF", "include")
    text = replace_once(text, DECL_ANCHOR, DECL_ANCHOR + "\n" + DECLARATIONS, "declarations")
    text = replace_once(text, COMMENT_ANCHOR, TRACKER + COMMENT_ANCHOR, "tracker")
    if text.count(EXPLOSION_ANCHOR) == 1:
        text = text.replace(
            EXPLOSION_ANCHOR,
            EXPLOSION_ANCHOR + "\n            poofBlastCenter = blastCenter;   // MOB_POOF: no poof for a blown creeper\n"
            "            poofBlastTimer = 0.8f;")
    else:
        print("note: creeper explosion line not found, a creeper that explodes may also puff")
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


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--src", type=Path, default=Path("src"))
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


if __name__ == "__main__":
    main()
