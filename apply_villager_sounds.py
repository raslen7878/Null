#!/usr/bin/env python3
"""REDSTONE_VILLAGER_SOUNDS: the villager says hmm (idle) every 8-20 s, grunts when hurt, and dies noisily.
Needs apply_mob_sounds.py first (it adds MobSound::Villager*).
Run from the project root: python3 apply_villager_sounds.py [--dry-run]   Backups: *.before_villager_sounds
"""
import re, sys
from pathlib import Path
MARK = "REDSTONE_VILLAGER_SOUNDS"
DRY = "--dry-run" in sys.argv
def die(m):
    print(f"{MARK}: nothing changed. {m}"); sys.exit(1)
def find(name):
    hits = [h for h in Path("src").rglob(name) if ".before" not in h.name]
    if len(hits) != 1: die(f"{name} not found exactly once ({len(hits)} found). Run from the project root.")
    return hits[0]
hp, cp, sp = find("Villager.hpp"), find("Villager.cpp"), find("MobSound.hpp")
h, c = hp.read_text(encoding="utf-8"), cp.read_text(encoding="utf-8")
if MARK in c:
    print(f"{MARK}: already applied."); sys.exit(0)
if "VillagerIdle" not in sp.read_text(encoding="utf-8"): die("run apply_mob_sounds.py first.")
if "onHurt" in h: die("Villager.hpp already declares onHurt; send it to me.")
m = re.search(r"^([ \t]*)void afterPhysics\(float deltaTime\)[^\n]*\n", h, re.M)
if not m or len(re.findall(r"void afterPhysics\(float deltaTime\)", h)) != 1:
    die("'void afterPhysics(float deltaTime)' not found exactly once in Villager.hpp.")
ind = m.group(1)
h = h[:m.end()] + (f"{ind}void onHurt(bool died) override;   // {MARK}\n"
                   f"{ind}float idleSoundSeconds{{10.0f}};\n") + h[m.end():]
def rep(old, new, label):
    global c
    if c.count(old) != 1: die(f"anchor '{label}' not found exactly once in Villager.cpp.")
    c = c.replace(old, new, 1)
rep("#include <cmath>\n", "#include <cmath>\n#include <random>\n", "includes")
rep("Villager::Villager(Vec3 position,",
    f"// {MARK}\nnamespace {{\nfloat villagerRandom(float low, float high) {{\n"
    "    static std::mt19937 generator{std::random_device{}()};\n"
    "    return std::uniform_real_distribution<float>(low, high)(generator);\n}\n}\n\n"
    "Villager::Villager(Vec3 position,", "constructor")
rep("void Villager::afterPhysics(float deltaTime) {\n",
    f"void Villager::onHurt(bool died) {{   // {MARK}\n"
    "    pendingSounds.push_back(died ? MobSound::VillagerDeath : MobSound::VillagerHurt);\n}\n\n"
    "void Villager::afterPhysics(float deltaTime) {\n"
    "    if (!dying && (idleSoundSeconds -= deltaTime) <= 0.0f) {\n"
    "        pendingSounds.push_back(MobSound::VillagerIdle);\n"
    "        idleSoundSeconds = villagerRandom(8.0f, 20.0f);\n    }\n", "afterPhysics")
if DRY:
    print(f"{MARK}: would patch {hp} and {cp}."); sys.exit(0)
for p, t in ((hp, h), (cp, c)):
    bk = p.with_name(p.name + ".before_villager_sounds")
    if not bk.exists(): bk.write_bytes(p.read_bytes())
    p.write_text(t, encoding="utf-8")
print(f"{MARK}: done. Run cbuild.")
