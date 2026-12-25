#!/usr/bin/env python3
"""apply_creaking_sounds.py  (CREAKING_SOUNDS)  - the sounds of the Creaking and of the creaking heart

Run it after apply_pale_sounds.py (the sound categories of the moss and the creaking heart) and, for the
Creaking's own sounds, after apply_creaking.py.

1. The creaking heart block (break / step / place) now finds its files in the layout of mcassets.py:
       assets/audio/blocks/creaking_heart/creaking_heart_break/creaking_heart_break.ogg
       assets/audio/blocks/creaking_heart/creaking_heart_step/creaking_heart_step1.ogg  ...
   (the flat folders of apply_pale_sounds.py still work). The pale moss uses the same rule with "moss":
   blocks/moss/moss_break/moss_break1.ogg ...   Until the files exist: grass / wood sounds as before.
   A file may have a number or none (creaking_heart_break.ogg).
2. The Creaking (assets/audio/entities/creaking/): steps (one for each stride), an idle creak or a sway
   every 4-10 s, an attack when it hits you, a freeze / unfreeze sound when you look at it / away (not more
   than twice a second), a twitch when you hit it, a death sound, and spawn + activate when it appears,
   deactivate when it collapses. New MobSound values CreakingSay ... CreakingDeactivate.
   Not used: the heart's own idle / hurt (trail) / spawnmob sounds, parrot_imitate_creaking.ogg.

Usage: python3 apply_creaking_sounds.py [project_root]    Backups: <file>.before_creaking_sounds
Nothing is written unless every edit could be applied.   Undo: --undo
"""
import re
import sys
from pathlib import Path

TAG = "CREAKING_SOUNDS"
args = [a for a in sys.argv[1:] if not a.startswith("--")]
ROOT = Path(args[0]).resolve() if args else Path.cwd()
SKIP = {"__pycache__", ".git"}
SUFFIX = ".before_creaking_sounds"
STAGED = {}

NEW_SOUNDS = ["CreakingSay", "CreakingStep", "CreakingAttack", "CreakingFreeze", "CreakingUnfreeze",
              "CreakingSway", "CreakingTwitch", "CreakingDeath", "CreakingSpawn", "CreakingActivate",
              "CreakingDeactivate"]


def fail(message):
    print("ERROR:", message)
    sys.exit(1)


def all_files(suffixes):
    for path in ROOT.rglob("*"):
        if (path.suffix in suffixes and path.is_file() and not SKIP & set(path.parts)
                and ".before_" not in path.name
                and not any(p.startswith("build") or p.startswith("cmake-build")
                            for p in path.relative_to(ROOT).parts)):
            yield path


def find_one(name, must_contain="", optional=False):
    found = [p for p in all_files({Path(name).suffix}) if p.name == name
             and must_contain in p.read_text(encoding="utf-8", errors="ignore")]
    if not found:
        if optional:
            return None
        fail(f"{name} (containing '{must_contain}') not found under {ROOT}")
    if len(found) > 1:
        fail(f"several {name} found:\n  " + "\n  ".join(map(str, found)))
    return found[0]


def load(path):
    return STAGED.get(path, path.read_text(encoding="utf-8"))


def sub_once(text, pattern, replacement, label, flags=re.S):
    new, count = re.subn(pattern, replacement, text, count=1, flags=flags)
    if count != 1:
        fail(f"anchor not found for: {label}")
    return new


if "--undo" in sys.argv:
    restored = 0
    for path in list(ROOT.rglob("*" + SUFFIX)):
        original = path.with_name(path.name[:-len(SUFFIX)])
        original.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
        path.unlink()
        restored += 1
        print("restored", original)
    print(f"{restored} file(s) restored.")
    sys.exit(0)

# =================================================================== MobSound.hpp
mob_sound = find_one("MobSound.hpp", "enum class MobSound")
text = load(mob_sound)
if "CreakingSay" in text:
    fail("already applied (run --undo first)")
text = sub_once(text, r"(,?\n)(    Count\n\};)",
                lambda m: ",\n    // " + TAG + "\n" + ",\n".join("    " + name for name in NEW_SOUNDS) + ",\n" + m.group(2),
                "MobSound enum")
STAGED[mob_sound] = text
print("MobSound.hpp: 11 sounds added")

# =================================================================== SoundManager.cpp
sound_cpp = find_one("SoundManager.cpp", "bool SoundManager::loadSampleSet")
text = load(sound_cpp)
if "SoundCategory::CreakingHeart" not in text:
    fail("run apply_pale_sounds.py first (SoundCategory::CreakingHeart not found)")

helper = '''// ''' + TAG + ''': the .ogg files of `directory` called <prefix>.ogg or <prefix><number>.ogg, in number order.
std::vector<std::filesystem::path> filesWithPrefix(const std::filesystem::path& directory,
                                                   const std::string& prefix) {
    std::vector<std::pair<int, std::filesystem::path>> found;
    std::error_code error;
    if (!std::filesystem::is_directory(directory, error)) return {};
    for (const auto& entry : std::filesystem::directory_iterator(directory, error)) {
        if (!entry.is_regular_file() || entry.path().extension() != ".ogg") continue;
        const std::string stem = entry.path().stem().string();
        if (stem.size() < prefix.size() || stem.compare(0, prefix.size(), prefix) != 0) continue;
        const std::string tail = stem.substr(prefix.size());
        if (!tail.empty() && tail.find_first_not_of("0123456789") != std::string::npos) continue;
        found.emplace_back(tail.empty() ? 0 : std::stoi(tail), entry.path());
    }
    std::sort(found.begin(), found.end());
    std::vector<std::filesystem::path> paths;
    for (auto& item : found) paths.push_back(std::move(item.second));
    return paths;
}

'''
text = sub_once(text, r"(int clampSample\(int value\) \{)", lambda m: helper + m.group(1), "helper before clampSample")

text = sub_once(
    text, r"(    for \(const std::filesystem::path& path : )numberedSamples\(directory, filePrefix\)\) \{\n"
          r"        Sample sample;\n"
          r"        if \(loadOgg\(path, sample\)\) sampleSet\.variants\.push_back\(std::move\(sample\)\);\n"
          r"        else std::cerr << \"Warning: could not load sound '\" << path\.string\(\) << \"'\\n\";\n"
          r"    \}\n",
    lambda m: "    std::vector<std::filesystem::path> files = numberedSamples(directory, filePrefix);\n"
    "    if (files.empty() && (category == SoundCategory::Moss || category == SoundCategory::CreakingHeart)) {\n"
    "        // " + TAG + ": the layout of mcassets.py: blocks/<name>/<name>_<event>/<name>_<event><number>.ogg\n"
    "        const std::string stem = std::string(categoryName(category)) + \"_\" + eventName(event);\n"
    "        files = filesWithPrefix(directory / stem, stem);\n"
    "    }\n"
    "    for (const std::filesystem::path& path : files) {\n"
    "        Sample sample;\n"
    "        if (loadOgg(path, sample)) sampleSet.variants.push_back(std::move(sample));\n"
    "        else std::cerr << \"Warning: could not load sound '\" << path.string() << \"'\\n\";\n"
    "    }\n", "loadSampleSet")

text = sub_once(
    text, r'(        \{MobSound::TntExplode, "entities/tnt", \{"explode1\.ogg", "explode2\.ogg"\}\},\n)',
    lambda m: m.group(1) + "        // " + TAG + "\n"
    '        {MobSound::CreakingSay, "entities/creaking", numberedNames("creaking_idle", 6)},\n'
    '        {MobSound::CreakingStep, "entities/creaking", numberedNames("creaking_step", 5)},\n'
    '        {MobSound::CreakingAttack, "entities/creaking", numberedNames("creaking_attack", 4)},\n'
    '        {MobSound::CreakingFreeze, "entities/creaking", numberedNames("creaking_freeze", 4)},\n'
    '        {MobSound::CreakingUnfreeze, "entities/creaking", numberedNames("creaking_unfreeze", 3)},\n'
    '        {MobSound::CreakingSway, "entities/creaking", numberedNames("creaking_sway", 4)},\n'
    '        {MobSound::CreakingTwitch, "entities/creaking", {"creaking_twitch.ogg"}},\n'
    '        {MobSound::CreakingDeath, "entities/creaking", {"creaking_death.ogg"}},\n'
    '        {MobSound::CreakingSpawn, "entities/creaking", {"creaking_spawn.ogg"}},\n'
    '        {MobSound::CreakingActivate, "entities/creaking", {"creaking_activate.ogg"}},\n'
    '        {MobSound::CreakingDeactivate, "entities/creaking", {"creaking_deactivate.ogg"}},\n',
    "mob sound table")
text = sub_once(text, r"(    case MobSound::TntExplode: return 1\.0f;\n)",
                lambda m: m.group(1) + "    case MobSound::CreakingSay: return 0.8f;   // " + TAG + "\n"
                "    case MobSound::CreakingStep: return 0.7f;\n"
                "    case MobSound::CreakingAttack: return 1.0f;\n"
                "    case MobSound::CreakingFreeze: return 0.9f;\n"
                "    case MobSound::CreakingUnfreeze: return 0.9f;\n"
                "    case MobSound::CreakingSway: return 0.7f;\n"
                "    case MobSound::CreakingTwitch: return 0.9f;\n"
                "    case MobSound::CreakingDeath: return 1.0f;\n"
                "    case MobSound::CreakingSpawn: return 1.0f;\n"
                "    case MobSound::CreakingActivate: return 1.0f;\n"
                "    case MobSound::CreakingDeactivate: return 0.9f;\n", "base gains")
STAGED[sound_cpp] = text
print("SoundManager.cpp: patched")

# =================================================================== the Creaking itself
creaking_h = find_one("Creaking.hpp", "class Creaking", optional=True)
creaking_cpp = find_one("Creaking.cpp", "Creaking::onHurt", optional=True)
if creaking_h is not None and creaking_cpp is not None:
    text = load(creaking_h)
    text = sub_once(text, r"    bool attackPlayer\(Vec3 playerPosition\) \{\n        \(void\)playerPosition;\n        return takeAttack\(\);\n    \}\n",
                    "    bool attackPlayer(Vec3 playerPosition) {\n"
                    "        (void)playerPosition;\n"
                    "        const bool hit = takeAttack();\n"
                    "        if (hit) pendingSounds.push_back(MobSound::CreakingAttack);   // " + TAG + "\n"
                    "        return hit;\n"
                    "    }\n", "attackPlayer")
    text = sub_once(text, r"(    mutable bool frozen\{false\};\n)",
                    lambda m: m.group(1) + "    mutable bool wasFrozen{false};   // " + TAG + "\n"
                    "    mutable int soundDelay{0};\n"
                    "    float sayTimer{5.0f};\n"
                    "    int lastStepIndex{0};\n", "sound members")
    STAGED[creaking_h] = text

    text = load(creaking_cpp)
    text = sub_once(text, r"(    attackReach = 1\.0f;\n    registerGoals\(\);\n)\}",
                    lambda m: m.group(1) + "    pendingSounds.push_back(MobSound::CreakingSpawn);   // " + TAG + "\n"
                    "    pendingSounds.push_back(MobSound::CreakingActivate);\n}", "constructor")
    text = sub_once(text, r"(void Creaking::onHurt\(bool died\) \{\n)    \(void\)died;[^\n]*\n",
                    lambda m: m.group(1) + "    // " + TAG + ": a twitch when it is hit, a death sound when it collapses\n"
                    "    pendingSounds.push_back(died ? MobSound::CreakingDeath : MobSound::CreakingTwitch);\n",
                    "onHurt")
    text = sub_once(text, r"(void Creaking::collapse\(\) \{\n    if \(dying \|\| dead\) return;\n)",
                    lambda m: m.group(1) + "    pendingSounds.push_back(MobSound::CreakingDeactivate);   // " + TAG + "\n", "collapse")
    text = sub_once(
        text, r"    frozen = !dying && !dead && isBeingWatched\(\) && grounded;\n    return frozen;\n",
        "    frozen = !dying && !dead && isBeingWatched() && grounded;\n"
        "    // " + TAG + ": a sound when it freezes / unfreezes (at most twice a second). This function is const\n"
        "    // (it runs before the update); the Creaking is not a const object, so the queue can be written.\n"
        "    if (soundDelay > 0) --soundDelay;\n"
        "    if (frozen != wasFrozen) {\n"
        "        if (soundDelay == 0 && !dying) {\n"
        "            const_cast<Creaking*>(this)->pendingSounds.push_back(\n"
        "                frozen ? MobSound::CreakingFreeze : MobSound::CreakingUnfreeze);\n"
        "            soundDelay = 30;\n"
        "        }\n"
        "        wasFrozen = frozen;\n"
        "    }\n"
        "    return frozen;\n", "isAiFrozen")
    text = sub_once(
        text, r"(    walkPhase \+= \(moving \? moveSpeed : 0\.0f\) \* deltaTime \* 3\.2f;\n)\}",
        lambda m: m.group(1) +
        "    // " + TAG + ": one step for each stride, a creak or a sway now and then.\n"
        "    constexpr float Pi = 3.14159265f;\n"
        "    const int stepIndex = static_cast<int>(walkPhase / Pi);\n"
        "    if (stepIndex != lastStepIndex) {\n"
        "        lastStepIndex = stepIndex;\n"
        "        if (grounded && moving) pendingSounds.push_back(MobSound::CreakingStep);\n"
        "    }\n"
        "    sayTimer -= deltaTime;\n"
        "    if (sayTimer <= 0.0f) {\n"
        "        pendingSounds.push_back(AiMath::randomFloat() < 0.3f ? MobSound::CreakingSway : MobSound::CreakingSay);\n"
        "        sayTimer = 4.0f + 6.0f * AiMath::randomFloat();\n"
        "    }\n}", "afterPhysics")
    STAGED[creaking_cpp] = text
    print("Creaking.hpp / Creaking.cpp: sounds added")
else:
    print("note: the Creaking is not applied (apply_creaking.py): only the heart's block sounds and the sound "
          "table were added; run apply_creaking.py, then this script's Creaking part needs a second run "
          "(undo this script first)")

for path, new_text in STAGED.items():
    backup = path.with_name(path.name + SUFFIX)
    if not backup.exists():
        backup.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
    path.write_text(new_text, encoding="utf-8")
print(f"\n{len(STAGED)} file(s) written.")

audio = ROOT / "assets" / "audio"
folder = audio / "entities" / "creaking"
needed = ["creaking_idle1.ogg", "creaking_step1.ogg", "creaking_attack1.ogg", "creaking_freeze1.ogg",
          "creaking_unfreeze1.ogg", "creaking_twitch.ogg", "creaking_death.ogg", "creaking_spawn.ogg"]
absent = [name for name in needed if not (folder / name).exists()]
if absent:
    print("note: missing in assets/audio/entities/creaking/:", ", ".join(absent))
if not (audio / "blocks" / "creaking_heart").is_dir():
    print("note: assets/audio/blocks/creaking_heart/ not found (the heart keeps wood sounds)")
print("\nNext: rebuild.")
