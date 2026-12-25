#!/usr/bin/env python3
"""apply_pale_sounds.py  (PALE_SOUNDS)  - the sounds of the Pale Garden blocks

Run it AFTER apply_pale_garden.py (and apply_creaking_heart.py if you applied it).

1. The ambient sound of pale hanging moss: every 0.4 s the game looks at a few random cells
   around the player (12 blocks sideways, -6..+8 up) and, when one holds hanging moss, plays
   one of assets/audio/blocks/pale_hanging_moss/pale_hanging_moss1..15.ogg from that place
   (quieter far away, left / right like the dripstone drips).
2. Break / step / place sounds for the new blocks (before this, these blocks were SILENT):
     pale oak leaves, mangrove leaves  -> grass
     eyeblossoms                       -> grass
     pale moss block / carpet / hanging moss -> NEW category "moss"
                                         assets/audio/blocks/moss/break1.ogg step1.ogg place1.ogg ...
     creaking heart                    -> NEW category "creaking_heart"
                                         assets/audio/blocks/creaking_heart/break1.ogg step1.ogg place1.ogg ...
   The new folders are flat (like leaf_litter), the way Minecraft stores them. While a folder is
   missing or empty the block plays grass (moss) or wood (creaking heart) sounds instead.

Usage: python3 apply_pale_sounds.py [project_root]    Backups: <file>.before_pale_sounds
Nothing is written unless every edit could be applied.   Undo: --undo
"""
import re
import sys
from pathlib import Path

TAG = "PALE_SOUNDS"
args = [a for a in sys.argv[1:] if not a.startswith("--")]
UNDO = "--undo" in sys.argv
ROOT = Path(args[0]).resolve() if args else Path.cwd()
SKIP = {"__pycache__", ".git"}
BACKUP_SUFFIX = ".before_pale_sounds"
STAGED = {}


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


def find_one(name, must_contain):
    found = [p for p in all_files({Path(name).suffix}) if p.name == name
             and must_contain in p.read_text(encoding="utf-8", errors="ignore")]
    if not found:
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


if UNDO:
    restored = 0
    for path in ROOT.rglob("*" + BACKUP_SUFFIX):
        original = path.with_name(path.name[:-len(BACKUP_SUFFIX)])
        original.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
        path.unlink()
        restored += 1
        print("restored", original)
    print(f"{restored} file(s) restored.")
    sys.exit(0)

# =================================================================== SoundManager.hpp
sound_h = find_one("SoundManager.hpp", "enum class SoundCategory")
text = load(sound_h)
if TAG in text:
    print("SoundManager.hpp: already patched")
else:
    text = sub_once(text, r"(    Slime,   // SLIME_FEEL\n)(    Count\n)",
                    lambda m: m.group(1) + "    Moss,   // " + TAG + ": pale moss (flat folder blocks/moss)\n"
                    "    CreakingHeart,   // " + TAG + " (flat folder blocks/creaking_heart)\n" + m.group(2),
                    "SoundCategory enum")
    text = sub_once(text, r"(    void playStalactiteLand\(Vec3 source, Vec3 listener, float listenerYawDegrees, float gain = 1\.0f\);\n)",
                    lambda m: m.group(1) + "    // " + TAG + ": the quiet creaking of pale hanging moss (blocks/pale_hanging_moss/*.ogg).\n"
                    "    void playPaleHangingMoss(Vec3 source, Vec3 listener, float listenerYawDegrees, float gain = 1.0f);\n",
                    "playPaleHangingMoss declaration")
    text = sub_once(text, r"(    SampleSet dripSamples;[^\n]*\n)",
                    lambda m: m.group(1) + "    SampleSet paleHangingMossSamples;   // " + TAG + "\n", "sample set")
    STAGED[sound_h] = text
    print("SoundManager.hpp: patched")

# =================================================================== SoundManager.cpp
sound_cpp = find_one("SoundManager.cpp", "bool soundCategoryForBlock")
text = load(sound_cpp)
if TAG in text:
    print("SoundManager.cpp: already patched")
else:
    text = sub_once(text, r'(    case SoundCategory::Copper: return "copper";\n)',
                    lambda m: m.group(1) + '    case SoundCategory::Moss: return "moss";   // ' + TAG + '\n'
                    '    case SoundCategory::CreakingHeart: return "creaking_heart";\n', "category names")
    text = sub_once(text, r"(    case SoundCategory::ShelfMushroom:\n)(        return eventName\(event\);)",
                    lambda m: m.group(1) + "    case SoundCategory::Moss:   // " + TAG + "\n"
                    "    case SoundCategory::CreakingHeart:\n" + m.group(2), "file prefixes")
    text = sub_once(text, r"(        \|\| category == SoundCategory::ShelfMushroom)\) \{",
                    lambda m: m.group(1) + "\n        || category == SoundCategory::Moss || category == SoundCategory::CreakingHeart) {   // " + TAG,
                    "flat folders")
    text = sub_once(text, r"(    case Block::DarkOakLeaves:\n)",
                    lambda m: m.group(1) + "    case Block::MangroveLeaves:   // " + TAG + ": were silent\n"
                    "    case Block::PaleOakLeaves:\n"
                    "    case Block::ClosedEyeblossom:\n"
                    "    case Block::OpenEyeblossom:\n", "leaves and eyeblossoms are grass")
    text = sub_once(
        text, r"(    case Block::Air:\n        return false;\n    default:\n        break;\n    \}\n    return false;\n\}\n\nint chooseSoundVariant)",
        lambda m: "    case Block::PaleMossBlock:   // " + TAG + "\n"
        "    case Block::PaleMossCarpet:\n"
        "    case Block::PaleHangingMoss:\n"
        "    case Block::PaleHangingMossTip:\n"
        "        category = SoundCategory::Moss;\n"
        "        return true;\n"
        + m.group(1), "block categories")
    text = sub_once(
        text, r"(        category = SoundCategory::Stone;\n    \}\n)(    SampleSet& selectedSamples =)",
        lambda m: m.group(1) + "    // " + TAG + ": without the moss / creaking heart files: grass / wood sounds\n"
        "    if (sampleSet.variants.empty() && category == SoundCategory::Moss) {\n"
        "        category = SoundCategory::Grass;\n"
        "    } else if (sampleSet.variants.empty() && category == SoundCategory::CreakingHeart) {\n"
        "        category = SoundCategory::Wood;\n"
        "    }\n" + m.group(2), "fallback")
    text = sub_once(
        text, r"(    anyLoaded = !stripSamples\.variants\.empty\(\) \|\| anyLoaded;\n)",
        lambda m: m.group(1) + "    // " + TAG + ": the ambient creaking of pale hanging moss\n"
        "    for (const std::filesystem::path& path : numberedSamples(\n"
        '             audioDirectory / "blocks" / "pale_hanging_moss", "pale_hanging_moss")) {\n'
        "        Sample sample;\n"
        "        if (loadOgg(path, sample)) paleHangingMossSamples.variants.push_back(std::move(sample));\n"
        "        else std::cerr << \"Warning: could not load sound '\" << path.string() << \"'\\n\";\n"
        "    }\n"
        "    anyLoaded = !paleHangingMossSamples.variants.empty() || anyLoaded;\n", "load ambient set")
    text = sub_once(
        text, r"(void SoundManager::playStalactiteLand\(Vec3 source, Vec3 listener, float listenerYawDegrees,)",
        lambda m: "// " + TAG + "\nvoid SoundManager::playPaleHangingMoss(Vec3 source, Vec3 listener, float listenerYawDegrees,\n"
        "                                      float gain) {\n"
        "    playPositionalSet(paleHangingMossSamples, 0.5f, source, listener, listenerYawDegrees, gain);\n"
        "}\n\n" + m.group(1), "playPaleHangingMoss")
    STAGED[sound_cpp] = text
    print("SoundManager.cpp: patched")

# the creaking heart blocks only exist after apply_creaking_heart.py: run this script again after it
text = load(sound_cpp)
chunk_text = load(find_one("Chunk.hpp", "enum class TextureTile"))
if "CreakingHeartAwake" in chunk_text and "case Block::CreakingHeart:" not in text:
    text = sub_once(
        text, r"(    case Block::Air:\n        return false;\n    default:\n        break;\n    \}\n    return false;\n\}\n\nint chooseSoundVariant)",
        lambda m: "    case Block::CreakingHeart:   // " + TAG + "\n"
        "    case Block::CreakingHeartDormant:\n"
        "    case Block::CreakingHeartAwake:\n"
        "        category = SoundCategory::CreakingHeart;\n"
        "        return true;\n" + m.group(1), "creaking heart sounds")
    STAGED[sound_cpp] = text
    print("SoundManager.cpp: creaking heart sounds added")
elif "CreakingHeartAwake" not in chunk_text:
    print("note: no creaking heart blocks yet; run this script again after apply_creaking_heart.py")

# =================================================================== main.cpp: the ambient scan
main_cpp = find_one("main.cpp", "dripstone.update(")
text = load(main_cpp)
if TAG in text:
    print("main.cpp: already patched")
else:
    ambient = """        // PALE_SOUNDS: the quiet creaking of pale hanging moss around the player. Every 0.4 s a few random
        // cells near the player are looked at; a hanging moss cell plays its sound now and then.
        {
            static float paleMossTimer = 0.0f;
            static std::mt19937 paleMossRandom{std::random_device{}()};
            paleMossTimer -= deltaTime;
            if (paleMossTimer <= 0.0f) {
                paleMossTimer = 0.4f;
                const int centerX = static_cast<int>(std::floor(player.position().x));
                const int centerY = static_cast<int>(std::floor(player.position().y));
                const int centerZ = static_cast<int>(std::floor(player.position().z));
                std::uniform_int_distribution<int> sideways(-12, 12);
                std::uniform_int_distribution<int> upDown(-6, 8);
                for (int attempt = 0; attempt < 48; ++attempt) {
                    const int blockX = centerX + sideways(paleMossRandom);
                    const int blockY = centerY + upDown(paleMossRandom);
                    const int blockZ = centerZ + sideways(paleMossRandom);
                    Block mossBlock = Block::Air;
                    if (!world.tryGetBlockAtWorld(blockX, blockY, blockZ, mossBlock)
                        || (mossBlock != Block::PaleHangingMoss && mossBlock != Block::PaleHangingMossTip)) {
                        continue;
                    }
                    if (paleMossRandom() % 5U != 0U) continue;
                    soundManager.playPaleHangingMoss({static_cast<float>(blockX) + 0.5f,
                                                      static_cast<float>(blockY) + 0.5f,
                                                      static_cast<float>(blockZ) + 0.5f},
                                                     camera.position, camera.yaw);
                    break;
                }
            }
        }
"""
    text = sub_once(text, r"(        dripstone\.update\(world,   // DRIPSTONE_INTERACTION\n.*?deltaTime\);\n)",
                    lambda m: m.group(1) + ambient, "ambient scan after the dripstone update")
    STAGED[main_cpp] = text
    print("main.cpp: patched")

# =================================================================== write everything
for path, new_text in STAGED.items():
    backup = path.with_name(path.name + BACKUP_SUFFIX)
    if not backup.exists():
        backup.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
    path.write_text(new_text, encoding="utf-8")
print(f"\n{len(STAGED)} file(s) written.")

audio = ROOT / "assets" / "audio" / "blocks"
for folder, what in (("pale_hanging_moss", "the ambient moss sounds"),
                     ("moss", "break1.ogg step1.ogg place1.ogg ... of the pale moss (grass sounds until then)"),
                     ("creaking_heart", "break1.ogg step1.ogg place1.ogg ... (wood sounds until then)")):
    if not (audio / folder).is_dir() or not any((audio / folder).glob("*.ogg")):
        print(f"  note: assets/audio/blocks/{folder}/ is empty or missing: {what}")
print("\nNext: rebuild.")
