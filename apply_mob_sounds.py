#!/usr/bin/env python3
"""REDSTONE_MOB_SOUNDS: sounds for the phantom and the enderman (+ loading for the villager).

 * MobSound.hpp: Phantom{Idle,Hurt,Death,Bite,Swoop}, Villager{Idle,Hurt,Death,Yes,No,Haggle}
 * SoundManager.cpp: gains + files (assets/audio/entities/phantom, .../villager)
 * Phantom: idle every 5-15 s, swoop when it dives, bite on a hit, hurt, death.
 * Enderman: idle (calm) / scream (angry) every 5-20 s, stare sound when it turns hostile,
   hurt, death, teleport sound. (The enum + files for these already existed; nothing played them.)
 * Villager: only the files are loaded; hooks need Villager.cpp (send it to me).
Run from the project root: python3 apply_mob_sounds.py [--dry-run]
Backups: *.before_mob_sounds. Writes nothing unless every anchor is found.
"""
import sys
from pathlib import Path

MARK = "REDSTONE_MOB_SOUNDS"
DRY = "--dry-run" in sys.argv


def die(msg):
    print(f"{MARK}: nothing changed. {msg}")
    sys.exit(1)


def find(name, under="src"):
    hits = [h for h in Path(under).rglob(name) if ".before" not in h.name]
    if len(hits) != 1:
        die(f"{name} not found exactly once ({len(hits)} found). Run from the project root.")
    return hits[0]


mob_h = find("MobSound.hpp")
snd_c = find("SoundManager.cpp")
ph_h = find("Phantom.hpp")
ph_c = find("Phantom.cpp")
en_c = find("Enderman.cpp")
en_h = find("Enderman.hpp")
texts = {p: p.read_text(encoding="utf-8") for p in (mob_h, snd_c, ph_h, ph_c, en_h, en_c)}
if MARK in texts[mob_h]:
    print(f"{MARK}: already applied.")
    sys.exit(0)


def rep(p, old, new, label):
    if texts[p].count(old) != 1:
        die(f"anchor '{label}' not found exactly once in {p}.")
    texts[p] = texts[p].replace(old, new, 1)


# ---- MobSound.hpp ----
rep(mob_h, "    Count\n};",
    f"    // {MARK}\n"
    "    PhantomIdle,\n    PhantomHurt,\n    PhantomDeath,\n    PhantomBite,\n    PhantomSwoop,\n"
    "    VillagerIdle,\n    VillagerHurt,\n    VillagerDeath,\n    VillagerYes,\n    VillagerNo,\n"
    "    VillagerHaggle,\n    Count\n};", "enum Count")

# ---- SoundManager.cpp ----
import re
_m = list(re.finditer(r"^([ \t]*)case MobSound::Count:[ \t]*(?:\n[ \t]*)?break;[ \t]*\n", texts[snd_c], re.M))
if len(_m) != 1:
    die("anchor 'gain table' not found exactly once in " + str(snd_c) + ".")
_ind = _m[0].group(1)
_gains = [("PhantomIdle", "0.8f"), ("PhantomHurt", "0.9f"), ("PhantomDeath", "1.0f"), ("PhantomBite", "1.0f"),
          ("PhantomSwoop", "0.9f"), ("VillagerIdle", "0.7f"), ("VillagerHurt", "0.9f"), ("VillagerDeath", "1.0f"),
          ("VillagerYes", "0.8f"), ("VillagerNo", "0.8f"), ("VillagerHaggle", "0.8f")]
_block = f"{_ind}// {MARK}\n" + "".join(f"{_ind}case MobSound::{n}: return {g};\n" for n, g in _gains)
texts[snd_c] = texts[snd_c][:_m[0].start()] + _block + texts[snd_c][_m[0].start():]
anchor = '        {MobSound::EndermanTeleport, "entities/endermen", {"portal.ogg", "portal2.ogg"}},\n'
rep(snd_c, anchor, anchor +
    f"        // {MARK}\n"
    '        {MobSound::PhantomIdle, "entities/phantom", numberedNames("idle", 5)},\n'
    '        {MobSound::PhantomHurt, "entities/phantom", numberedNames("hurt", 3)},\n'
    '        {MobSound::PhantomDeath, "entities/phantom", numberedNames("death", 3)},\n'
    '        {MobSound::PhantomBite, "entities/phantom", numberedNames("bite", 2)},\n'
    '        {MobSound::PhantomSwoop, "entities/phantom", numberedNames("swoop", 4)},\n'
    '        {MobSound::VillagerIdle, "entities/villager", numberedNames("idle", 3)},\n'
    '        {MobSound::VillagerHurt, "entities/villager", numberedNames("hit", 4)},\n'
    '        {MobSound::VillagerDeath, "entities/villager", {"death.ogg"}},\n'
    '        {MobSound::VillagerYes, "entities/villager", numberedNames("yes", 3)},\n'
    '        {MobSound::VillagerNo, "entities/villager", numberedNames("no", 3)},\n'
    '        {MobSound::VillagerHaggle, "entities/villager", numberedNames("haggle", 3)},\n', "loader list")

# ---- Phantom ----
rep(ph_h, "    bool pendingHit{false};\n",
    f"    bool pendingHit{{false}};\n    int idleSoundTicks{{140}};   // {MARK}\n", "Phantom member")
rep(ph_c, "void Phantom::onHurt(bool died) {\n",
    f"void Phantom::onHurt(bool died) {{\n    pendingSounds.push_back(died ? MobSound::PhantomDeath : MobSound::PhantomHurt);   // {MARK}\n",
    "Phantom::onHurt")
rep(ph_c, "void Phantom::aiTick() {\n",
    f"void Phantom::aiTick() {{\n    if (--idleSoundTicks <= 0) {{   // {MARK}\n"
    "        pendingSounds.push_back(MobSound::PhantomIdle);\n"
    "        idleSoundTicks = 100 + AiMath::randomInt(200);   // every 5-15 s\n    }\n", "Phantom::aiTick")
rep(ph_c, "        phase = Phase::Swoop;\n        setAnchorAboveTarget();\n",
    "        phase = Phase::Swoop;\n        pendingSounds.push_back(MobSound::PhantomSwoop);\n        setAnchorAboveTarget();\n",
    "swoop start")
rep(ph_c, "        if (overlapsPlayer()) {\n            pendingHit = true;\n",
    "        if (overlapsPlayer()) {\n            pendingHit = true;\n            pendingSounds.push_back(MobSound::PhantomBite);\n",
    "bite")

# ---- Enderman (skipped when it already plays its sounds) ----
ENDER_DONE = "MobSound::EndermanHurt" in texts[en_c]
if not ENDER_DONE:
    rep(en_h, "    bool teleported{false};\n",
        f"    bool teleported{{false}};\n    int idleSoundTicks{{140}};   // {MARK}\n", "Enderman member")
    rep(en_c, "    lastTeleportFrom = position;\n    teleported = true;\n",
        "    lastTeleportFrom = position;\n    teleported = true;\n"
        f"    pendingSounds.push_back(MobSound::EndermanTeleport);   // {MARK}\n", "teleport")
    rep(en_c, "void Enderman::onHurt(bool died) {\n    if (died) {\n",
        f"void Enderman::onHurt(bool died) {{\n    pendingSounds.push_back(died ? MobSound::EndermanDeath : MobSound::EndermanHurt);   // {MARK}\n"
        "    if (died) {\n", "Enderman::onHurt")
    rep(en_c, "    if (hasTarget() && !hadTarget) targetSince = aiTime();\n",
        "    if (hasTarget() && !hadTarget) {\n"
        f"        targetSince = aiTime();\n        pendingSounds.push_back(MobSound::EndermanStare);   // {MARK}\n    }}\n"
        "    if (--idleSoundTicks <= 0) {\n"
        "        pendingSounds.push_back(hasTarget() ? MobSound::EndermanScream : MobSound::EndermanIdle);\n"
        "        idleSoundTicks = 100 + AiMath::randomInt(300);   // every 5-20 s\n    }\n", "Enderman::customAiStep")

if DRY:
    print(f"{MARK}: would patch {', '.join(str(p) for p in texts)}.")
    sys.exit(0)
for p, t in texts.items():
    if p in (en_h, en_c) and ENDER_DONE:
        continue
    bk = p.with_name(p.name + ".before_mob_sounds")
    if not bk.exists():
        bk.write_bytes(p.read_bytes())
    p.write_text(t, encoding="utf-8")
print(f"{MARK}: done. Phantom sounds added, villager files loaded"
      + (" (enderman already had its sounds: untouched)." if ENDER_DONE else ", enderman sounds added.") + " Run cbuild.")
