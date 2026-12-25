#!/usr/bin/env python3
"""WOLF_VOICES: the wolf's ambient sound follows vanilla: an angry wolf growls (growl1..3, also the moment it
turns angry, and more often); otherwise 1 time in 3 it pants (panting.ogg) or, if a tamed wolf is hurt
(health under half), whines (whine.ogg); else it barks as before. Uses assets/audio/entities/wolf/big/.
Run from the project root: python3 apply_wolf_voices.py [--dry-run], then cbuild.
Idempotent (marker WOLF_VOICES), backups <file>.before_wolf_voices. Nothing is written unless every edit applies."""
import shutil, sys
from pathlib import Path

MARK = "WOLF_VOICES"
dry = "--dry-run" in sys.argv
def die(m): sys.exit(f"{MARK}: {m} Nothing changed.")

def find(name, must):
    c = [h for h in Path(".").rglob(name) if h.parts[0] not in ("build", "build_asan") and ".before" not in h.name
         and must in h.read_text(encoding="utf-8", errors="ignore")]
    if len(c) != 1: die(f"{name}: expected one file, found {len(c)} - run from the project root.")
    return c[0]

files = {"MobSound.hpp": find("MobSound.hpp", "WolfStep"), "SoundManager.cpp": find("SoundManager.cpp", "WolfStep"),
         "Wolf.cpp": find("Wolf.cpp", "WOLF_TAME")}
text = {k: p.read_text(encoding="utf-8") for k, p in files.items()}
if any(MARK in t for t in text.values()): die("already applied.")
base = Path("assets/audio/entities/wolf/big")
for f in ("growl1.ogg", "growl2.ogg", "growl3.ogg", "panting.ogg", "whine.ogg"):
    if not (base / f).exists(): die(f"{base / f} is missing.")

def edit(key, old, new):
    n = text[key].count(old)
    if n != 1: die(f"{key}: anchor found {n} times (expected 1): {old.strip()[:70]!r}")
    text[key] = text[key].replace(old, new)

T = f"// {MARK}"
edit("MobSound.hpp", "    WolfStep,\n", f"    WolfStep,\n    WolfGrowl,   {T}\n    WolfPant,\n    WolfWhine,\n")
edit("SoundManager.cpp", "    case MobSound::WolfStep: return 0.3f;\n",
     f"    case MobSound::WolfStep: return 0.3f;\n    case MobSound::WolfGrowl: return 0.8f;   {T}\n"
     "    case MobSound::WolfPant: return 0.5f;\n    case MobSound::WolfWhine: return 0.7f;\n")
edit("SoundManager.cpp", '        {MobSound::WolfStep, "entities/wolf", numberedNames("step", 5)},\n',
     '        {MobSound::WolfStep, "entities/wolf", numberedNames("step", 5)},\n'
     f'        {{MobSound::WolfGrowl, "entities/wolf/big", numberedNames("growl", 3)}},   {T}\n'
     '        {MobSound::WolfPant, "entities/wolf/big", {"panting.ogg"}},\n'
     '        {MobSound::WolfWhine, "entities/wolf/big", {"whine.ogg"}},\n')
edit("Wolf.cpp", "        pendingSounds.push_back(MobSound::WolfSay);\n        soundTimer = randomRange(8.0f, 20.0f);\n",
     f"""        {T}: vanilla: angry = growl; else 1 in 3 pant (a hurt tamed wolf whines); else bark
        if (isAngry() && !tamed) {{
            pendingSounds.push_back(MobSound::WolfGrowl);
        }} else if (AiMath::randomInt(3) == 0) {{
            pendingSounds.push_back(tamed && health < TamedHealth * 0.5f ? MobSound::WolfWhine
                                                                          : MobSound::WolfPant);
        }} else {{
            pendingSounds.push_back(MobSound::WolfSay);
        }}
        soundTimer = isAngry() && !tamed ? randomRange(2.5f, 6.0f) : randomRange(8.0f, 20.0f);
""")
edit("Wolf.cpp", "        angerTicks = AngerMinTicks + AiMath::randomInt(AngerMaxTicks - AngerMinTicks + 1);\n",
     "        angerTicks = AngerMinTicks + AiMath::randomInt(AngerMaxTicks - AngerMinTicks + 1);\n"
     f"        pendingSounds.push_back(MobSound::WolfGrowl);   {T}: it just turned angry\n")

print(f"{MARK}: all {len(files)} files ok" + (" (dry run, nothing written)" if dry else ""))
if not dry:
    for k, p in files.items():
        shutil.copy2(p, str(p) + ".before_wolf_voices"); p.write_text(text[k], encoding="utf-8"); print("  patched", p)
