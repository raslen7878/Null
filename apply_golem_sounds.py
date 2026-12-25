#!/usr/bin/env python3
"""apply_golem_sounds.py - real iron golem sounds (run AFTER apply_iron_golem.py).

Usage: python3 apply_golem_sounds.py [project_root]

Expects the files in assets/audio/entities/irongolem/ :
  throw.ogg (punch)  hit1-4.ogg (hurt)  damage1-2.ogg (gets more cracked)  death.ogg
  walk1-4.ogg (steps)  repair.ogg (registered, unused: there is no iron-ingot repair yet)

  * MobSound.hpp    : 6 new sounds IronGolem{Attack,Hurt,Damage,Death,Step,Repair}.
                      The enum had 252 values, which is the limit of std::uint8_t, so its
                      underlying type becomes std::uint16_t.
  * SoundManager.cpp: gains + file lists for them (missing files are skipped, like the others)
  * IronGolem.hpp   : the placeholder zombie sounds are replaced; the "damage" sound plays when
                      the golem reaches a worse crack stage (75 %, 50 %, 25 % health)
Backups: <file>.bak_golem_sounds.  Nothing is written unless every patch matches.
"""
import os
import shutil
import sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else "."


def find(name):
    hits = []
    for base, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in (".git", "Decompiled", "decompiled", "build")]
        if name in files:
            hits.append(os.path.join(base, name))
    if len(hits) > 1:
        pref = [h for h in hits if os.sep + "src" + os.sep in os.path.abspath(h)
                and os.sep + "end" + os.sep not in os.path.abspath(h)]
        if len(pref) == 1:
            hits = pref
    if len(hits) != 1:
        sys.exit(f"ERROR: expected exactly one {name}, found {len(hits)}: {hits}")
    return hits[0]


MOB_SOUND = find("MobSound.hpp")
SOUND_MANAGER = find("SoundManager.cpp")
try:
    GOLEM = find("IronGolem.hpp")
except SystemExit:
    sys.exit("ERROR: IronGolem.hpp not found - run apply_iron_golem.py first.")

PATCHES = {
    MOB_SOUND: [
        ("enum class MobSound : std::uint8_t {", "enum class MobSound : std::uint16_t {"),
        ("    Count\n};",
         "    // IRON_GOLEM_SOUNDS\n"
         "    IronGolemAttack,\n    IronGolemHurt,\n    IronGolemDamage,\n"
         "    IronGolemDeath,\n    IronGolemStep,\n    IronGolemRepair,\n"
         "    Count\n};"),
    ],
    SOUND_MANAGER: [
        ("    case MobSound::Count:\n        break;\n",
         "    // IRON_GOLEM_SOUNDS\n"
         "    case MobSound::IronGolemAttack: return 1.0f;\n"
         "    case MobSound::IronGolemHurt: return 1.0f;\n"
         "    case MobSound::IronGolemDamage: return 1.0f;\n"
         "    case MobSound::IronGolemDeath: return 1.0f;\n"
         "    case MobSound::IronGolemStep: return 0.6f;\n"
         "    case MobSound::IronGolemRepair: return 1.0f;\n"
         "    case MobSound::Count:\n        break;\n"),
        ('        {MobSound::WitchThrow, "entities/witch", {"throw1.ogg", "throw2.ogg", "throw3.ogg"}},\n    };\n',
         '        {MobSound::WitchThrow, "entities/witch", {"throw1.ogg", "throw2.ogg", "throw3.ogg"}},\n'
         '        // IRON_GOLEM_SOUNDS\n'
         '        {MobSound::IronGolemAttack, "entities/irongolem", {"throw.ogg"}},\n'
         '        {MobSound::IronGolemHurt, "entities/irongolem", numberedNames("hit", 4)},\n'
         '        {MobSound::IronGolemDamage, "entities/irongolem", numberedNames("damage", 2)},\n'
         '        {MobSound::IronGolemDeath, "entities/irongolem", {"death.ogg"}},\n'
         '        {MobSound::IronGolemStep, "entities/irongolem", numberedNames("walk", 4)},\n'
         '        {MobSound::IronGolemRepair, "entities/irongolem", {"repair.ogg"}},\n    };\n'),
    ],
    GOLEM: [
        ("// Placeholder sounds (no golem sounds exist yet): swap these 4 lines when you add real ones.\n"
         "constexpr MobSound HurtSound = MobSound::ZombieHurt;\n"
         "constexpr MobSound DeathSound = MobSound::ZombieDeath;\n"
         "constexpr MobSound StepSound = MobSound::ZombieStep;\n"
         "constexpr MobSound AttackSound = MobSound::PlayerAttackStrong;\n",
         "// Sounds (assets/audio/entities/irongolem, registered in SoundManager.cpp).\n"
         "constexpr MobSound HurtSound = MobSound::IronGolemHurt;\n"
         "constexpr MobSound DamageSound = MobSound::IronGolemDamage; // a worse crack stage\n"
         "constexpr MobSound DeathSound = MobSound::IronGolemDeath;\n"
         "constexpr MobSound StepSound = MobSound::IronGolemStep;\n"
         "constexpr MobSound AttackSound = MobSound::IronGolemAttack;\n"),
        ("        pendingSounds.push_back(died ? IronGolemTuning::DeathSound : IronGolemTuning::HurtSound);\n"
         "        if (!died)\n            return;\n",
         "        pendingSounds.push_back(died ? IronGolemTuning::DeathSound : IronGolemTuning::HurtSound);\n"
         "        if (!died) {\n"
         "            const int level = crackLevel();\n"
         "            if (level > lastCrackLevel) // more cracked than before: the metal groans\n"
         "                pendingSounds.push_back(IronGolemTuning::DamageSound);\n"
         "            lastCrackLevel = level;\n"
         "            return;\n"
         "        }\n"),
        ("    void startAttackAnimation() {\n",
         "    int crackLevel() const {\n"
         "        const float fraction = health / IronGolemTuning::Health;\n"
         "        return fraction < 0.25f ? 3 : fraction < 0.5f ? 2 : fraction < 0.75f ? 1 : 0;\n"
         "    }\n\n"
         "    void startAttackAnimation() {\n"),
        ("    float attackAnim{0.0f};\n    int lastStepIndex{0};\n};",
         "    float attackAnim{0.0f};\n    int lastStepIndex{0};\n    int lastCrackLevel{0};\n};"),
    ],
}

results = {}
for path, pairs in PATCHES.items():
    if os.path.exists(path + ".bak_golem_sounds"):
        sys.exit(f"Already applied ({path}.bak_golem_sounds exists). Nothing changed.")
    text = open(path, encoding="utf-8").read()
    for old, new in pairs:
        if text.count(old) != 1:
            sys.exit(f"ERROR in {path}: expected 1 match, found {text.count(old)} for:\n{old}\n"
                     "Nothing was changed.")
        text = text.replace(old, new)
    results[path] = text
for path, text in results.items():
    shutil.copy2(path, path + ".bak_golem_sounds")
    open(path, "w", encoding="utf-8", newline="\n").write(text)
    print("patched", path)

audio = os.path.join(ROOT, "assets", "audio", "entities", "irongolem")
wanted = (["throw.ogg", "death.ogg", "repair.ogg"] + [f"hit{i}.ogg" for i in range(1, 5)] +
          [f"damage{i}.ogg" for i in (1, 2)] + [f"walk{i}.ogg" for i in range(1, 5)])
missing = [name for name in wanted if not os.path.exists(os.path.join(audio, name))]
if missing:
    print(f"\nNOTE: missing in {audio}: {', '.join(missing)}")
print("\nDone. Rebuild the whole project (MobSound.hpp changed, so everything recompiles).")
