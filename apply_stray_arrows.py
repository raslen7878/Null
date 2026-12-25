#!/usr/bin/env python3
"""REDSTONE_STRAY_ARROWS: a stray's arrows slow the player down (Slowness for 30 seconds).

Run from the project root:   python3 apply_stray_arrows.py [--dry-run]
Needs apply_stray.py applied first (Skeleton::isStray()).
  Arrow.hpp : setSlowing(bool) / slows() on the arrow
  main.cpp  : an arrow shot by a stray is marked; when it reaches the player the usual damage
              applies and statusEffects.add(EffectType::Slowness, 30.0f)
Backups: *.before_stray_arrows. Writes nothing unless every anchor is found.
"""
import sys
from pathlib import Path

MARK = "REDSTONE_STRAY_ARROWS"
DRY = "--dry-run" in sys.argv


def die(msg):
    print(f"{MARK}: nothing changed. {msg}")
    sys.exit(1)


def find(name, hint):
    p = Path(hint) / name
    if p.is_file():
        return p
    hits = [h for h in Path(".").rglob(name) if ".before" not in h.name and "build" not in h.parts]
    if name == "Arrow.hpp":
        hits = [h for h in hits if "skeleton" in h.parts]
    if len(hits) == 1:
        return hits[0]
    die(f"{name} not found. Run from the project root.")


arrow_p = find("Arrow.hpp", "src/entities/mobs/hostile/skeleton")
main_p = find("main.cpp", "src")
skel_p = find("Skeleton.hpp", "src/entities/mobs/hostile/skeleton")
if "isStray" not in skel_p.read_text(encoding="utf-8"):
    die("apply_stray.py has not been applied yet (Skeleton::isStray is missing).")
texts = {arrow_p: arrow_p.read_text(encoding="utf-8"), main_p: main_p.read_text(encoding="utf-8")}
if MARK in texts[arrow_p] or MARK in texts[main_p]:
    print(f"{MARK}: already applied.")
    sys.exit(0)


def rep(p, old, new, label):
    if texts[p].count(old) != 1:
        die(f"anchor not found exactly once in {p.name}: {label}")
    texts[p] = texts[p].replace(old, new, 1)


rep(arrow_p, "    void collect() { dead = true; }\n",
    "    void collect() { dead = true; }\n"
    "    // REDSTONE_STRAY_ARROWS: an arrow shot by a stray slows the player it hits\n"
    "    void setSlowing(bool on) { slowing = on; }\n"
    "    bool slows() const { return slowing; }\n", "collect()")
rep(arrow_p, "    bool hitTaken{false};\n};",
    "    bool hitTaken{false};\n    bool slowing{false};   // REDSTONE_STRAY_ARROWS\n};", "members")

rep(main_p,
    "            struct ArrowLaunch {\n                Vec3 origin;\n                Vec3 velocity;\n            };",
    "            struct ArrowLaunch {\n                Vec3 origin;\n                Vec3 velocity;\n"
    "                bool slowing{false};   // REDSTONE_STRAY_ARROWS\n            };", "ArrowLaunch")
rep(main_p,
    "                    if (static_cast<Skeleton*>(entity.get())->takeShot(origin, velocity)) {\n"
    "                        arrowLaunches.push_back({origin, velocity});",
    "                    if (static_cast<Skeleton*>(entity.get())->takeShot(origin, velocity)) {\n"
    "                        arrowLaunches.push_back({origin, velocity,\n"
    "                                                 static_cast<Skeleton*>(entity.get())->isStray()});",
    "takeShot")
rep(main_p,
    "                    hurtPlayerFrom(entity->position, 3.0f, 1.5f);\n                }\n            }\n"
    "            for (const ArrowLaunch& launch : arrowLaunches) {\n"
    "                entityManager.spawn(std::make_unique<Arrow>(launch.origin, launch.velocity));\n",
    "                    hurtPlayerFrom(entity->position, 3.0f, 1.5f);\n"
    "                    if (static_cast<Arrow*>(entity.get())->slows()) {   // REDSTONE_STRAY_ARROWS\n"
    "                        statusEffects.add(EffectType::Slowness, 30.0f);\n"
    "                    }\n                }\n            }\n"
    "            for (const ArrowLaunch& launch : arrowLaunches) {\n"
    "                auto strayArrow = std::make_unique<Arrow>(launch.origin, launch.velocity);\n"
    "                strayArrow->setSlowing(launch.slowing);\n"
    "                entityManager.spawn(std::move(strayArrow));\n",
    "hit and spawn")

if DRY:
    print(f"{MARK}: would patch {arrow_p} and {main_p}.")
    sys.exit(0)
for p, t in texts.items():
    bk = p.with_name(p.name + ".before_stray_arrows")
    if not bk.exists():
        bk.write_bytes(p.read_bytes())
    p.write_text(t, encoding="utf-8")
print(f"{MARK}: done. Now run cbuild.")
