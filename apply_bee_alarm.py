#!/usr/bin/env python3
"""BEE_ALARM: hurting a bee makes the bees around it angry too (within 16 blocks, 40 seconds).

Only Bee.hpp / Bee.cpp change. A bee that gets hurt (or killed) raises an alarm: a shared counter and the
place where it happened. Every other bee notices it on its next update; if it is within 16 blocks it
turns angry. A bee that spawns later ignores old alarms.

Run from the project root, AFTER apply_bee_anger.py:   python3 apply_bee_alarm.py [--root DIR]
All-or-nothing. Backups: <file>.before_bee_alarm.
"""
import argparse
import pathlib
import shutil
import sys

TAG = "BEE_ALARM"
EDITS = {}


def fail(message):
    raise SystemExit("apply_bee_alarm.py: " + message + "\nNothing was changed.")


def edit(name, old, new, expected=1):
    def apply(text):
        found = text.count(old)
        if found != expected:
            fail(f"{name}: anchor expected {expected}x, found {found}x:\n{old}")
        return text.replace(old, new)
    EDITS.setdefault(name, []).append(apply)


edit("Bee.hpp",
     "    float stingCooldown{0.0f};\n",
     "    float stingCooldown{0.0f};\n"
     "    // BEE_ALARM: shared by all bees. Hurting a bee raises the alarm (a new serial number and the place);\n"
     "    // every bee reacts once to each serial it has not seen yet.\n"
     "    static inline int alarmSerial{0};\n"
     "    static inline Vec3 alarmPosition{};\n"
     "    int seenAlarm{0};\n")
edit("Bee.cpp",
     "    yaw = randomRange(-180.0f, 180.0f);\n}\n",
     "    yaw = randomRange(-180.0f, 180.0f);\n"
     "    seenAlarm = alarmSerial;   // BEE_ALARM: a new bee ignores alarms from before it existed\n}\n")
edit("Bee.cpp",
     "    pendingSounds.push_back(died ? MobSound::BeeDeath : MobSound::BeeHurt);\n"
     "    if (!died) angryTimer = 12.0f;\n",
     "    pendingSounds.push_back(died ? MobSound::BeeDeath : MobSound::BeeHurt);\n"
     "    if (!died) angryTimer = 12.0f;\n"
     "    ++alarmSerial;   // BEE_ALARM: the other bees around come for the player\n"
     "    alarmPosition = position;\n")
edit("Bee.cpp",
     "    angryTimer = std::max(0.0f, angryTimer - deltaTime);\n",
     "    if (seenAlarm != alarmSerial) {   // BEE_ALARM\n"
     "        seenAlarm = alarmSerial;\n"
     "        const float ax = alarmPosition.x - position.x;\n"
     "        const float ay = alarmPosition.y - position.y;\n"
     "        const float az = alarmPosition.z - position.z;\n"
     "        if (ax * ax + ay * ay + az * az < 16.0f * 16.0f) anger(40.0f);\n"
     "    }\n"
     "    angryTimer = std::max(0.0f, angryTimer - deltaTime);\n")


def find_file(root, name):
    direct = root / "src" / name
    if direct.is_file():
        return direct
    hits = [p for p in root.rglob(name) if p.is_file()
            and not any(part in ("tests", "tools", "build", "build_asan", "end", "nether", ".git")
                        for part in p.parts)]
    if len(hits) == 1:
        return hits[0]
    fail(f"could not find a unique {name} under {root} (found {len(hits)})")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=".")
    root = pathlib.Path(parser.parse_args().root).resolve()
    if "void anger(float seconds)" not in find_file(root, "Bee.hpp").read_text(encoding="utf-8"):
        fail("Bee.hpp has no anger(): run apply_bee_anger.py first")
    results = {}
    for name, functions in EDITS.items():
        path = find_file(root, name)
        text = path.read_text(encoding="utf-8")
        if TAG in text:
            print(f"{path}: already patched, skipping")
            continue
        for function in functions:
            text = function(text)
        results[path] = text
    for path, text in results.items():
        backup = path.with_name(path.name + ".before_bee_alarm")
        if not backup.exists():
            shutil.copy2(path, backup)
        path.write_text(text, encoding="utf-8")
        print(f"patched {path}")
    print("Done. Rebuild: hit one bee and the others around it get angry.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
