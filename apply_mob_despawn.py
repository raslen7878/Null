#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
apply_mob_despawn.py  -  remove mobs that are far from the player

Problem: every natural spawn has a global cap (4 zombies, 4 spiders, 10 passive mobs, ...)
that counts ALL mobs in the world, and mobs outside the loaded chunks are frozen forever.
After you walk away, the old mobs keep filling the caps, so nothing new spawns near you.

Fix (one block in main.cpp, right after entityManager.update(...)):
  * farther than InstantDespawnDistance (80 blocks, just outside the loaded chunks):
    the mob is removed at once
  * farther than RandomDespawnDistance (40 blocks) for IdleSeconds (30 s): the mob is removed
    with a 2.5 % chance every second (about 40 s on average), so nothing vanishes in front of you
  * mobs that are dying are left alone, and so are llama spit projectiles
  The numbers are constants at the top of the block: change them there.

Usage
  python3 apply_mob_despawn.py [--main path/to/main.cpp] [--dry-run] [--revert]
Backup: main.cpp.despawn.bak (undo with --revert, which removes only this block)
"""
import argparse
import re
import shutil
import sys
from pathlib import Path

BACKUP_SUFFIX = ".despawn.bak"

BLOCK = """\
{i}// MOB-DESPAWN-BEGIN (apply_mob_despawn.py): mobs far from the player disappear, so the
{i}// natural-spawn caps do not fill up with mobs that were left behind.
{i}{{
{i}    constexpr float InstantDespawnDistance = 80.0f;   // removed at once beyond this
{i}    constexpr float RandomDespawnDistance = 40.0f;    // may be removed beyond this ...
{i}    constexpr float IdleSeconds = 30.0f;              // ... after being that far this long
{i}    constexpr float DespawnChancePerSecond = 0.025f;  // ... with this chance every second
{i}    struct FarMob {{
{i}        const Entity* entity;
{i}        float seconds;
{i}        bool seen;
{i}    }};
{i}    static std::vector<FarMob> farMobs;
{i}    for (FarMob& far : farMobs) far.seen = false;
{i}    const Vec3 despawnCenter = player.position();
{i}    for (const auto& entity : entityManager.entities()) {{
{i}        if (entity->dead || entity->dying || entity->mobType() == MobType::LlamaSpit) continue;
{i}        const float dx = entity->position.x - despawnCenter.x;
{i}        const float dy = entity->position.y - despawnCenter.y;
{i}        const float dz = entity->position.z - despawnCenter.z;
{i}        const float distanceSqr = dx * dx + dy * dy + dz * dz;
{i}        if (distanceSqr > InstantDespawnDistance * InstantDespawnDistance) {{
{i}            entity->dead = true;
{i}            continue;
{i}        }}
{i}        if (distanceSqr <= RandomDespawnDistance * RandomDespawnDistance) continue;
{i}        FarMob* entry = nullptr;
{i}        for (FarMob& far : farMobs) {{
{i}            if (far.entity == entity.get()) {{
{i}                entry = &far;
{i}                break;
{i}            }}
{i}        }}
{i}        if (entry == nullptr) {{
{i}            farMobs.push_back({{entity.get(), 0.0f, true}});
{i}            entry = &farMobs.back();
{i}        }}
{i}        entry->seen = true;
{i}        entry->seconds += deltaTime;
{i}        if (entry->seconds >= IdleSeconds
{i}            && std::uniform_real_distribution<float>(0.0f, 1.0f)(naturalMobSpawnRandom)
{i}                < DespawnChancePerSecond * deltaTime) {{
{i}            entity->dead = true;
{i}        }}
{i}    }}
{i}    // forget the mobs that came back near, or no longer exist
{i}    std::size_t kept = 0;
{i}    for (std::size_t index = 0; index < farMobs.size(); ++index) {{
{i}        if (farMobs[index].seen) farMobs[kept++] = farMobs[index];
{i}    }}
{i}    farMobs.resize(kept);
{i}}}
{i}// MOB-DESPAWN-END
"""

ANCHOR_RE = re.compile(r"^([ \t]*)entityManager\.update\(world, player\.position\(\), deltaTime\);[ \t]*\n",
                       re.M)
BLOCK_RE = re.compile(r"[ \t]*// MOB-DESPAWN-BEGIN[^\n]*\n.*?[ \t]*// MOB-DESPAWN-END[^\n]*\n", re.S)


def read_text(path: Path):
    text = path.read_text(encoding="utf-8")
    crlf = "\r\n" in text
    return (text.replace("\r\n", "\n") if crlf else text), crlf


def write_text(path: Path, text: str, crlf: bool):
    path.write_text(text.replace("\n", "\r\n") if crlf else text, encoding="utf-8", newline="")


def find_main(explicit):
    if explicit:
        p = Path(explicit)
        return p if p.exists() else None
    cwd = Path.cwd()
    bases = [cwd, *cwd.parents[:2]]
    for base in list(bases):
        try:
            bases += [c for c in base.iterdir() if c.is_dir() and not c.name.startswith(".")]
        except OSError:
            pass
    for base in bases:
        p = base / "main.cpp"
        if p.exists() and "entityManager.update(" in p.read_text(encoding="utf-8", errors="ignore"):
            return p
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--main")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--revert", action="store_true")
    args = ap.parse_args()

    path = find_main(args.main)
    if path is None:
        print("ERROR: main.cpp not found. Run from your project or pass --main <path>.")
        return 2
    print(f"main.cpp: {path}")
    text, crlf = read_text(path)
    backup = path.with_name(path.name + BACKUP_SUFFIX)

    if args.revert:
        new = BLOCK_RE.sub("", text)
        if new == text:
            print("No despawn block found: nothing to revert.")
        else:
            print("Removed the despawn block.")
            if not args.dry_run:
                write_text(path, new, crlf)
        if backup.exists() and not args.dry_run:
            backup.unlink()
        return 0

    if "MOB-DESPAWN-BEGIN" in text:
        print("The despawn block is already in main.cpp: nothing to do.")
        return 0
    matches = ANCHOR_RE.findall(text)
    if len(matches) != 1:
        print("ERROR: expected exactly one line 'entityManager.update(world, player.position(), deltaTime);' "
              f"in main.cpp, found {len(matches)}.\nNothing was changed. Insert the block by hand after the "
              "line that updates the EntityManager each frame.")
        return 2
    match = ANCHOR_RE.search(text)
    new_text = text[:match.end()] + BLOCK.format(i=match.group(1)) + text[match.end():]
    print(f"Inserting the despawn block after line {text[:match.end()].count(chr(10))} "
          f"({len(BLOCK.splitlines())} lines).")
    if args.dry_run:
        print("(dry run: nothing written)")
        return 0
    if not backup.exists():
        shutil.copy2(path, backup)
    write_text(path, new_text, crlf)
    print(f"Done. Backup: {backup.name}   Undo: python3 apply_mob_despawn.py --revert")
    print("Tune InstantDespawnDistance / RandomDespawnDistance / IdleSeconds in the new block.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
