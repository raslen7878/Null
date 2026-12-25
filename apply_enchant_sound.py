#!/usr/bin/env python3
"""
apply_enchant_sound.py

Plays the enchanting table sound when an enchantment is bought, like the game
(block.enchantment_table.use): one of enchant1..3.ogg (never the same twice in a row),
random pitch 0.9 .. 1.0.

Files read: assets/audio/blocks/enchantment_table/enchant1.ogg, enchant2.ogg, enchant3.ogg
Changes:
  src/SoundManager.hpp  playEnchantmentTableUse() + its sample set
  src/SoundManager.cpp  loads the three files, plays them with a random pitch
  src/main.cpp          calls it right after the levels are paid

Usage: python apply_enchant_sound.py [path/to/src] [--dry-run]
Backups: *.bak_enchant_sound. Safe to run twice.
"""
import shutil
import sys
from pathlib import Path

MARKER = "ENCHANT_SOUND"


def replace_once(text, old, new, label):
    count = text.count(old)
    if count != 1:
        raise SystemExit(f"[FAIL] {label}: expected 1 match, found {count}")
    return text.replace(old, new, 1)


def patch_hpp(text):
    if MARKER in text:
        return text
    text = replace_once(
        text, "    void playGrindstoneUse();\n",
        "    void playGrindstoneUse();\n"
        "    // ENCHANT_SOUND: block.enchantment_table.use (enchant1..3.ogg, pitch 0.9 .. 1.0)\n"
        "    void playEnchantmentTableUse(float gain = 0.8f);\n", "hpp declaration")
    return replace_once(
        text, "    SampleSet grindstoneUseSamples;\n",
        "    SampleSet grindstoneUseSamples;\n"
        "    SampleSet enchantmentTableSamples;   // ENCHANT_SOUND\n", "hpp member")


FUNCTION = r'''
// ENCHANT_SOUND: like the game, one of the three files with a random pitch of 0.9 .. 1.0
// (the playback speed changes with the pitch, as for the note blocks).
void SoundManager::playEnchantmentTableUse(float gain) {
    if (audioDevice == 0 || volume <= 0.0f || gain <= 0.0f
        || enchantmentTableSamples.variants.empty()) return;
    const int selected = chooseSoundVariant(
        random, static_cast<int>(enchantmentTableSamples.variants.size()),
        enchantmentTableSamples.previousVariant);
    if (selected < 0) return;
    enchantmentTableSamples.previousVariant = selected;
    const float pitch = 0.9f + std::uniform_real_distribution<float>(0.0f, 0.1f)(random);
    SDL_LockAudioDevice(audioDevice);
    auto voice = std::find_if(voices.begin(), voices.end(),
                              [](const Voice& current) { return current.sample == nullptr; });
    if (voice == voices.end()) {
        voice = std::min_element(voices.begin(), voices.end(),
            [](const Voice& first, const Voice& second) { return first.frame > second.frame; });
    }
    *voice = Voice{};
    voice->sample = &enchantmentTableSamples.variants[static_cast<std::size_t>(selected)];
    voice->gainLeft = volume * gain;
    voice->gainRight = volume * gain;
    voice->rate = pitch;
    SDL_UnlockAudioDevice(audioDevice);
}
'''


def patch_cpp(text):
    if MARKER in text:
        return text
    text = replace_once(
        text,
        '    loadFlatGroup(pumpkinCarveSamples, "pumpkin/carve", "carve");\n',
        '    loadFlatGroup(pumpkinCarveSamples, "pumpkin/carve", "carve");\n'
        '    loadFlatGroup(enchantmentTableSamples, "enchantment_table", "enchant");   // ENCHANT_SOUND\n',
        "cpp load")
    anchor = "void SoundManager::playPumpkinCarve() { playSampleSet(pumpkinCarveSamples, 0.8f); }\n"
    return replace_once(text, anchor, anchor + FUNCTION, "cpp function")


def patch_main(text):
    if MARKER in text:
        return text
    return replace_once(
        text,
        "                                survival.removeExperienceLevels(levelCost);\n",
        "                                survival.removeExperienceLevels(levelCost);\n"
        "                                soundManager.playEnchantmentTableUse();   // ENCHANT_SOUND\n",
        "main.cpp call")


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    dry = "--dry-run" in sys.argv
    src = Path(args[0]) if args else Path("src")
    jobs = [("SoundManager.hpp", patch_hpp), ("SoundManager.cpp", patch_cpp), ("main.cpp", patch_main)]
    results = {}
    for name, fn in jobs:
        path = src / name
        if not path.is_file():
            raise SystemExit(f"[FAIL] not found: {path}")
        original = path.read_text(encoding="utf-8")
        patched = fn(original)
        if patched == original:
            print(f"[skip] {name}: already patched")
        else:
            results[path] = (original, patched)
    for path, (original, patched) in results.items():
        if dry:
            print(f"[dry-run] {path.name}: OK")
            continue
        shutil.copyfile(path, str(path) + ".bak_enchant_sound")
        path.write_text(patched, encoding="utf-8")
        print(f"[ok] patched {path}")
    if results and not dry:
        print("Done. Rebuild. Files needed: assets/audio/blocks/enchantment_table/enchant1..3.ogg")


if __name__ == "__main__":
    main()
