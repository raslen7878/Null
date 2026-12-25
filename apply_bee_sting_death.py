#!/usr/bin/env python3
"""BEE_STING_DEATH: a bee that stung loses its stinger and dies a little later (8 to 25 seconds), like vanilla.

  * After a sting the bee calms down, cannot sting or be angered again, and dies on its own after a
    random 8..25 seconds (the normal death: sound and animation).
  * That death does NOT raise the alarm: the other bees do not get angry because a stung bee died.

Only Bee.hpp / Bee.cpp change. Run from the project root, AFTER apply_bee_alarm.py:
    python3 apply_bee_sting_death.py [--root DIR]        Backups: <file>.before_bee_sting_death
"""
import argparse
import pathlib
import shutil
import sys

TAG = "BEE_STING_DEATH"
EDITS = {}


def fail(message):
    raise SystemExit("apply_bee_sting_death.py: " + message + "\nNothing was changed.")


def edit(name, old, new, expected=1):
    def apply(text):
        found = text.count(old)
        if found != expected:
            fail(f"{name}: anchor expected {expected}x, found {found}x:\n{old}")
        return text.replace(old, new)
    EDITS.setdefault(name, []).append(apply)


edit("Bee.hpp",
     "    int seenAlarm{0};\n",
     "    int seenAlarm{0};\n"
     "    // BEE_STING_DEATH: a bee that stung dies when stungTimer runs out (its own death is no alarm)\n"
     "    bool hasStung{false};\n"
     "    float stungTimer{0.0f};\n"
     "    bool stingDeath{false};\n")
edit("Bee.cpp",
     "    ++alarmSerial;   // BEE_ALARM: the other bees around come for the player\n"
     "    alarmPosition = position;\n",
     "    if (!stingDeath) {   // BEE_STING_DEATH: a bee dying of its sting does not alarm the others\n"
     "        ++alarmSerial;   // BEE_ALARM: the other bees around come for the player\n"
     "        alarmPosition = position;\n"
     "    }\n")
edit("Bee.cpp",
     "    if (dying || dead) return;\n"
     "    if (angryTimer <= 0.0f) pendingSounds.push_back(MobSound::BeeAngry);\n",
     "    if (dying || dead || hasStung) return;   // BEE_STING_DEATH: a stung bee has no stinger left\n"
     "    if (angryTimer <= 0.0f) pendingSounds.push_back(MobSound::BeeAngry);\n")
edit("Bee.cpp",
     "    angryTimer = std::max(0.0f, angryTimer - deltaTime);\n",
     "    if (hasStung) {   // BEE_STING_DEATH: it dies a little after stinging\n"
     "        stungTimer -= deltaTime;\n"
     "        if (stungTimer <= 0.0f) {\n"
     "            stingDeath = true;\n"
     "            hurt(1000.0f, Vec3{0.0f, 0.0f, 0.0f});\n"
     "            stingDeath = false;\n"
     "            return;\n"
     "        }\n"
     "    }\n"
     "    angryTimer = std::max(0.0f, angryTimer - deltaTime);\n")
edit("Bee.cpp",
     "    if (dying || dead || angryTimer <= 0.0f || stingCooldown > 0.0f) return false;\n",
     "    if (dying || dead || hasStung || angryTimer <= 0.0f || stingCooldown > 0.0f) return false;   // BEE_STING_DEATH\n")
edit("Bee.cpp",
     "    stingCooldown = 1.0f;\n    angryTimer = 0.0f;\n    return true;\n",
     "    stingCooldown = 1.0f;\n    angryTimer = 0.0f;\n"
     "    hasStung = true;   // BEE_STING_DEATH: the stinger stays in the player; the bee dies soon\n"
     "    stungTimer = randomRange(8.0f, 25.0f);\n"
     "    return true;\n")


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
    if "BEE_ALARM" not in find_file(root, "Bee.cpp").read_text(encoding="utf-8"):
        fail("Bee.cpp has no BEE_ALARM: run apply_bee_alarm.py first")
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
        backup = path.with_name(path.name + ".before_bee_sting_death")
        if not backup.exists():
            shutil.copy2(path, backup)
        path.write_text(text, encoding="utf-8")
        print(f"patched {path}")
    print("Done. Rebuild: a bee that stings you dies a few seconds later.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
