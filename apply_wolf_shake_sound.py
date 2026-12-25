#!/usr/bin/env python3
"""WOLF_SHAKE_SOUND: the wolf plays assets/audio/entities/wolf/shake.ogg when it starts shaking dry.
Needs apply_wolf_beg_shake.py. Run from the project root: python3 apply_wolf_shake_sound.py [--dry-run], then cbuild.
Idempotent (marker WOLF_SHAKE_SOUND), backups <file>.before_wolf_shake_sound. Nothing is written unless every edit applies."""
import shutil, sys
from pathlib import Path

MARK = "WOLF_SHAKE_SOUND"
dry = "--dry-run" in sys.argv
def die(m): sys.exit(f"{MARK}: {m} Nothing changed.")

def find(name, must):
    c = [h for h in Path(".").rglob(name) if h.parts[0] not in ("build", "build_asan") and ".before" not in h.name
         and must in h.read_text(encoding="utf-8", errors="ignore")]
    if len(c) != 1: die(f"{name}: expected one file, found {len(c)} - run from the project root.")
    return c[0]

files = {"MobSound.hpp": find("MobSound.hpp", "WolfStep"), "SoundManager.cpp": find("SoundManager.cpp", "WolfStep"),
         "Wolf.cpp": find("Wolf.cpp", "WOLF_BEG_SHAKE")}
text = {k: p.read_text(encoding="utf-8") for k, p in files.items()}
if any(MARK in t for t in text.values()): die("already applied.")
if not Path("assets/audio/entities/wolf/shake.ogg").exists(): die("assets/audio/entities/wolf/shake.ogg is missing.")

def edit(key, old, new):
    n = text[key].count(old)
    if n != 1: die(f"{key}: anchor found {n} times (expected 1): {old.strip()[:70]!r}")
    text[key] = text[key].replace(old, new)

T = f"// {MARK}"
edit("MobSound.hpp", "    WolfStep,\n", f"    WolfStep,\n    WolfShake,   {T}\n")
edit("SoundManager.cpp", "    case MobSound::WolfStep: return 0.3f;\n",
     f"    case MobSound::WolfStep: return 0.3f;\n    case MobSound::WolfShake: return 0.7f;   {T}\n")
edit("SoundManager.cpp", '        {MobSound::WolfStep, "entities/wolf", numberedNames("step", 5)},\n',
     '        {MobSound::WolfStep, "entities/wolf", numberedNames("step", 5)},\n'
     f'        {{MobSound::WolfShake, "entities/wolf", {{"shake.ogg"}}}},   {T}\n')
edit("Wolf.cpp", "            shakeTime = 0.0f;\n",
     f"            shakeTime = 0.0f;\n            pendingSounds.push_back(MobSound::WolfShake);   {T}\n")

print(f"{MARK}: all {len(files)} files ok" + (" (dry run, nothing written)" if dry else ""))
if not dry:
    for k, p in files.items():
        shutil.copy2(p, str(p) + ".before_wolf_shake_sound"); p.write_text(text[k], encoding="utf-8"); print("  patched", p)
