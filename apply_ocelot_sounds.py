#!/usr/bin/env python3
"""Ocelot sounds: idle, hurt, death, and a hiss when it runs from the player.
Run from the project root, after apply_ocelot.py."""
import pathlib
import re
import shutil
import sys

MARK = "OCELOT_SOUNDS"
OCELOT_CPP = pathlib.Path("src/entities/mobs/passive/ocelot/Ocelot.cpp")
OCELOT_HPP = pathlib.Path("src/entities/mobs/passive/ocelot/Ocelot.hpp")
NEW_SOUNDS = ["OcelotSay", "OcelotHurt", "OcelotDeath", "OcelotHiss"]
GAINS = {"OcelotSay": 0.8, "OcelotHurt": 1.0, "OcelotDeath": 1.0, "OcelotHiss": 0.8}
# (sound, folder under assets/audio, files)
SOURCES = [
    ("OcelotSay", "entities/cat/ocelot", [f"idle{i}.ogg" for i in range(1, 5)]),
    ("OcelotHurt", "entities/cat", [f"hitt{i}.ogg" for i in range(1, 4)]),
    ("OcelotDeath", "entities/cat/ocelot", [f"death{i}.ogg" for i in range(1, 4)]),
    ("OcelotHiss", "entities/cat", [f"hiss{i}.ogg" for i in range(1, 4)]),
]


def find_one(name):
    found = [p for p in pathlib.Path("src").rglob(name) if "decompiled" not in p.parts]
    if len(found) != 1:
        sys.exit(f"Expected one {name} under src, found {len(found)}.")
    return found[0]


def main():
    for path in (OCELOT_CPP, OCELOT_HPP):
        if not path.is_file():
            sys.exit(f"Missing {path}: run apply_ocelot.py first (from the project root).")
    paths = {"mobsound": find_one("MobSound.hpp"), "sound": find_one("SoundManager.cpp"),
             "cpp": OCELOT_CPP, "hpp": OCELOT_HPP}
    texts, crlf = {}, {}
    for key, path in paths.items():
        raw = path.read_bytes().decode("utf-8")
        crlf[key] = "\r\n" in raw
        texts[key] = raw.replace("\r\n", "\n")
    if any(MARK in t for t in texts.values()):
        print("Already applied, nothing to do.")
        return

    def sub_one(key, pattern, repl):
        texts[key], n = re.subn(pattern, repl, texts[key])
        if n != 1:
            sys.exit(f"Cannot patch {paths[key]}: {pattern!r} matched {n} times. Nothing was changed.")

    enum_text = "".join(f"    {name}, // {MARK}\n" for name in NEW_SOUNDS)
    sub_one("mobsound", r"\n(\s*)Count\s*\n\};", lambda m: "\n" + enum_text + m.group(1) + "Count\n};")

    lines = "".join(
        f'        {{MobSound::{sound}, "{folder}", {{{", ".join(chr(34) + f + chr(34) for f in files)}}}}}, // {MARK}\n'
        for sound, folder, files in SOURCES)
    sub_one("sound", r"[^\n]*\{MobSound::PolarBearWarning,[^\n]*\n", lambda m: m.group(0) + lines)
    gain_cases = "".join(f"    case MobSound::{n}:\n        return {g}f; // {MARK}\n" for n, g in GAINS.items())
    sub_one("sound", r"    case MobSound::PolarBearWarning:\s*return 1\.0f;\n", lambda m: m.group(0) + gain_cases)

    sub_one("hpp", r"    float biteCooldown\{0\.0f\};\n",
            lambda m: m.group(0) + f"    float hissTimer{{0.0f}};   // {MARK}\n    float sayTimer{{8.0f}};\n")
    sub_one("cpp", r"void Ocelot::onHurt\(bool died\) \{\n    if \(died\) return;\n",
            lambda m: ("void Ocelot::onHurt(bool died) {\n"
                       f"    if (died) {{   // {MARK}\n"
                       "        pendingSounds.push_back(MobSound::OcelotDeath);\n"
                       "        return;\n    }\n"
                       "    pendingSounds.push_back(MobSound::OcelotHurt);\n"))
    sub_one("cpp", r"    biteCooldown = std::max\(0\.0f, biteCooldown - deltaTime\);\n",
            lambda m: m.group(0) + (
                f"    hissTimer = std::max(0.0f, hissTimer - deltaTime);   // {MARK}\n"
                "    sayTimer -= deltaTime;\n"
                "    if (sayTimer <= 0.0f) {\n"
                "        sayTimer = isBaby() ? randomRange(6.0f, 14.0f) : randomRange(10.0f, 26.0f);\n"
                "        pendingSounds.push_back(MobSound::OcelotSay);\n"
                "    }\n"))
    sub_one("cpp", r"        // A wild ocelot keeps away from the player\.\n",
            lambda m: m.group(0) + (
                "        if (hissTimer <= 0.0f) {\n"
                "            hissTimer = 6.0f;\n"
                "            pendingSounds.push_back(MobSound::OcelotHiss);\n"
                "        }\n"))

    for key, path in paths.items():
        shutil.copy2(path, str(path) + ".bak_ocelot_sounds")
        text = texts[key].replace("\n", "\r\n") if crlf[key] else texts[key]
        path.write_bytes(text.encode("utf-8"))
        print("patched", path)


if __name__ == "__main__":
    main()
