#!/usr/bin/env python3
"""REDSTONE_TRIDENT_SOUNDS: the trident sounds of assets/audio/item/trident/ (throw, pierce, ground
impact, Loyalty return, Riptide 1-3) are played by the game.
 * throw (player and Drowned), hit on a mob, stuck in the ground, Loyalty return, Riptide launch.
Files: MobSound.hpp  SoundManager.cpp  main.cpp  Zombie.cpp   (under src/)
Needs apply_trident_enchants.py applied (apply_trident_riptide.py optional: its sound is wired when present).
Run from the project root.  --dry-run supported.  All-or-nothing."""
import pathlib, re, sys

MARK = "REDSTONE_TRIDENT_SOUNDS"
DRY = "--dry-run" in sys.argv
NAMES = ["MobSound.hpp", "SoundManager.cpp", "main.cpp", "Zombie.cpp"]

def find(name):
    found = [p for p in pathlib.Path("src").rglob(name) if p.is_file()]
    if len(found) != 1:
        print(f"{MARK}: nothing changed. {name} found {len(found)} times under src/ (expected 1)."); sys.exit(1)
    return found[0]

paths = {n: find(n) for n in NAMES}
old = {n: p.read_text(encoding="utf-8") for n, p in paths.items()}
if "REDSTONE_TRIDENT_ENCHANTS" not in old["main.cpp"]:
    print(f"{MARK}: nothing changed. apply_trident_enchants.py must be applied first."); sys.exit(1)
have = [MARK in old[n] for n in NAMES]
if all(have):
    print(f"{MARK}: already applied, nothing to do."); sys.exit(0)
if any(have):
    print(f"{MARK}: nothing changed. applied in only some files; restore the .before_tridentsounds backups first."); sys.exit(1)
audio = pathlib.Path("assets/audio/item/trident")
missing = [f for f in ["throw1.ogg", "pierce1.ogg", "ground_impact1.ogg", "return1.ogg", "riptide1.ogg"] if not (audio / f).exists()]
if missing:
    print(f"{MARK}: note: {audio} lacks {missing}; the code is written anyway, the sounds stay silent until the files are there.")
new = dict(old)

def sub(name, pattern, repl, what, flags=re.M, count=1):
    found = list(re.finditer(pattern, new[name], flags))
    if len(found) != count:
        print(f"{MARK}: nothing changed. anchor '{what}' found {len(found)} times in {name} (expected {count})."); sys.exit(1)
    m = found[0]
    new[name] = new[name][:m.start()] + (repl(m) if callable(repl) else repl) + new[name][m.end():]

C = f"/* {MARK} */"
SOUNDS = ["TridentThrow", "TridentHit", "TridentHitGround", "TridentReturn", "TridentRiptide1", "TridentRiptide2", "TridentRiptide3"]

sub("MobSound.hpp", r"(SnowmanThrow,[^\n]*\n)([ \t]*)(Count\b)",
    lambda m: m.group(1) + f"{m.group(2)}// {MARK}\n" + "".join(f"{m.group(2)}{s},\n" for s in SOUNDS) + f"{m.group(2)}{m.group(3)}", "enum")

SM = "SoundManager.cpp"
gains = {"TridentThrow": "0.9f", "TridentHit": "1.0f", "TridentHitGround": "0.9f", "TridentReturn": "0.8f",
         "TridentRiptide1": "1.0f", "TridentRiptide2": "1.0f", "TridentRiptide3": "1.0f"}
sub(SM, r"([ \t]*)case MobSound::Count:\n([ \t]*)break;",
    lambda m: "".join(f"{m.group(1)}case MobSound::{s}: return {g}; // {MARK}\n" for s, g in gains.items()) + m.group(0), "gain switch")
tables = [("TridentThrow", 'numberedNames("throw", 2)'), ("TridentHit", 'numberedNames("pierce", 3)'),
          ("TridentHitGround", 'numberedNames("ground_impact", 4)'), ("TridentReturn", 'numberedNames("return", 3)'),
          ("TridentRiptide1", '{"riptide1.ogg"}'), ("TridentRiptide2", '{"riptide2.ogg"}'), ("TridentRiptide3", '{"riptide3.ogg"}')]
sub(SM, r"([ \t]*)\{MobSound::SnowmanThrow, [^\n]*\n",
    lambda m: m.group(0) + "".join(f'{m.group(1)}{{MobSound::{s}, "item/trident", {n}}}, // {MARK}\n' for s, n in tables), "table")

M = "main.cpp"
sub(M, r"(entityManager\.spawn\(std::move\(thrownTrident\)\);\n\s*)soundManager\.playGlobalSound\(MobSound::BowShoot\);",
    lambda m: m.group(1) + f"soundManager.playGlobalSound(MobSound::TridentThrow); {C}", "throw sound")
sub(M, r"([ \t]*)(if \(shot->isTrident\(\) && shot->isPlayerShot\(\)\)[^\n]*\n)([ \t]*)(\(void\)returnTridentToPlayer\([^\n]*\n)",
    lambda m: (f"{m.group(1)}{m.group(2)}{m.group(1)}{{\n{m.group(3)}soundManager.playGlobalSound(MobSound::TridentHit); {C}\n"
               f"{m.group(3)}{m.group(4)}{m.group(1)}}}\n"), "hit sound")
sub(M, r"([ \t]*)if \(stuckArrow->isTrident\(\) && stuckArrow->loyaltyLevel\(\) > 0\) \{\s*stuckArrow->stuckSeconds \+= deltaTime;\s*loyaltyRecall = ([^;]*);\s*\}",
    lambda m: (f"{m.group(1)}if (stuckArrow->isTrident()) {{ // {MARK}\n"
               f"{m.group(1)}    if (stuckArrow->stuckSeconds == 0.0f)\n"
               f"{m.group(1)}        soundManager.playGlobalSound(MobSound::TridentHitGround);\n"
               f"{m.group(1)}    stuckArrow->stuckSeconds += deltaTime;\n"
               f"{m.group(1)}    if (stuckArrow->loyaltyLevel() > 0)\n"
               f"{m.group(1)}        loyaltyRecall = {m.group(2)};\n"
               f"{m.group(1)}}}"), "ground sound", flags=re.S)
sub(M, r"(: inventory\.add\(CraftItem::Arrow, 1\) == 0\)\) \{[^\n]*\n\s*stuckArrow->collect\(\);\n\s*)soundManager\.playGlobalSound\(MobSound::ItemPickup\);",
    lambda m: m.group(1) + f"soundManager.playGlobalSound(loyaltyRecall ? MobSound::TridentReturn : MobSound::ItemPickup); {C}", "return sound")
if "REDSTONE_TRIDENT_RIPTIDE" in new[M]:
    sub(M, r"(g_riptideHit\.clear\(\);\n\s*)soundManager\.playGlobalSound\(MobSound::BowShoot\);",
        lambda m: m.group(1) + ("soundManager.playGlobalSound(riptideLevel >= 3   ? MobSound::TridentRiptide3\n"
                                "                                                  : riptideLevel == 2 ? MobSound::TridentRiptide2\n"
                                f"                                                                      : MobSound::TridentRiptide1); {C}"), "riptide sound")

sub("Zombie.cpp", r"pendingSounds\.push_back\(MobSound::BowShoot\);", f"pendingSounds.push_back(MobSound::TridentThrow); {C}", "drowned throw")

if DRY:
    print(f"{MARK}: dry-run OK."); sys.exit(0)
for n in NAMES:
    if new[n] != old[n]:
        b = paths[n].parent / (paths[n].name + ".before_tridentsounds")
        if not b.exists():
            b.write_text(old[n], encoding="utf-8")
        paths[n].write_text(new[n], encoding="utf-8")
print(f"{MARK}: done. Next: cbuild")
