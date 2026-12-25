#!/usr/bin/env python3
"""MOB_POOF_V2: fewer smoke puffs, and the cloud appears the moment the mob starts dying.

Fixes two things of apply_mob_poof.py:
  * too much smoke: 8-16 puffs (scaled with the mob's size) instead of a fixed 20, a bit smaller
    and a bit more transparent;
  * it appeared late (when the dead mob was finally removed): now it appears as soon as the mob
    starts dying. Only the exploding creeper itself is skipped; other mobs killed by a blast puff.

Run it AFTER apply_mob_poof.py. Edits src/AmbientParticles.hpp and src/main.cpp
(backups: *.before_mob_poof_v2).

Usage (from the project root):
    python3 apply_mob_poof_tweak.py
"""

import argparse
import shutil
import sys
from pathlib import Path

TAG = "before_mob_poof_v2"
MARKER = "MOB_POOF_V2"
REQUIRES = "MOB_POOF"

OLD_SPAWN = '''    // MOB_POOF: the white cloud of a dying mob (20 puffs spread in its bounding box).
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

NEW_SPAWN = '''    // MOB_POOF_V2: the white cloud of a dying mob; bigger mobs get a few more puffs.
    void spawnMobDeathPoof(Vec3 feet, float width, float height) {
        const int count = std::clamp(static_cast<int>(6.0f + width * height * 4.0f), 8, 16);
        for (int i = 0; i < count; ++i) {
            spawn(AmbientParticleKind::Poof,
                  Vec3{feet.x + (random01() - 0.5f) * width,
                       feet.y + random01() * height,
                       feet.z + (random01() - 0.5f) * width},
                  Vec3{(random01() - 0.5f) * 0.5f, 0.2f + random01() * 0.6f,
                       (random01() - 0.5f) * 0.5f},
                  1.0f, 1.0f, 1.0f, 0.24f + random01() * 0.16f, 0.40f + random01() * 0.20f);
        }
    }
'''

OLD_STRUCT = '''        bool dying{false};
        bool seen{false};
    };'''

NEW_STRUCT = '''        bool seen{false};
        bool puffed{false};   // MOB_POOF_V2: the cloud was already spawned for this mob
        bool creeper{false};
    };'''

OLD_TRACKER = '''        // MOB_POOF: a white cloud where a dying mob disappears (not for despawns or blasts).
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

NEW_TRACKER = '''        // MOB_POOF_V2: a white cloud the moment a mob starts dying (not for a blown creeper).
        {
            poofBlastTimer = std::max(0.0f, poofBlastTimer - deltaTime);
            for (auto& tracked : deathTracks) tracked.second.seen = false;
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() == MobType::LlamaSpit) continue;
                DeathTrack& track = deathTracks[entity.get()];
                track.position = entity->position;
                track.width = entity->width;
                track.height = entity->height;
                track.creeper = entity->mobType() == MobType::Creeper;
                track.seen = true;
                if (track.puffed || !(entity->dying || entity->dead)) continue;
                track.puffed = true;
                const float blastX = track.position.x - poofBlastCenter.x;
                const float blastY = track.position.y - poofBlastCenter.y;
                const float blastZ = track.position.z - poofBlastCenter.z;
                const bool blownCreeper = track.creeper && poofBlastTimer > 0.0f
                    && blastX * blastX + blastZ * blastZ < 4.0f && std::abs(blastY) < 2.5f;
                if (!blownCreeper) {
                    ambientParticles.spawnMobDeathPoof(track.position, track.width, track.height);
                }
            }
            for (auto it = deathTracks.begin(); it != deathTracks.end();) {
                if (it->second.seen) ++it;
                else it = deathTracks.erase(it);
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
        sys.exit("AmbientParticles.hpp has no MOB_POOF changes: run apply_mob_poof.py first.")
    text = replace_once(text, OLD_SPAWN, NEW_SPAWN, "spawnMobDeathPoof")
    text = replace_once(
        text, "alpha = 0.9f * (1.0f - smooth(0.45f, 1.0f, t));",
        "alpha = 0.75f * (1.0f - smooth(0.45f, 1.0f, t));", "poof alpha")
    return text


def patch_main(text):
    if MARKER in text:
        return None
    if REQUIRES not in text:
        sys.exit("main.cpp has no MOB_POOF changes: run apply_mob_poof.py first.")
    text = replace_once(text, OLD_STRUCT, NEW_STRUCT, "track struct")
    text = replace_once(text, OLD_TRACKER, NEW_TRACKER, "tracker")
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
