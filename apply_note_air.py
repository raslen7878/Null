#!/usr/bin/env python3
"""REDSTONE_NOTE_AIR: a note block only plays when the cell above it is air (a block on top mutes it),
both from redstone and from right-clicking (the pitch still changes). Edits src/redstone/Redstone.cpp and src/main.cpp.
Needs apply_note_daylight_core.py. Run from the project root. --dry-run supported. Idempotent.
Backups: *.before_note_air"""
import sys
from pathlib import Path

MARK = "REDSTONE_NOTE_AIR"
DRY = "--dry-run" in sys.argv


def die(msg):
    sys.exit(f"{MARK}: nothing changed. {msg}")


def locate(name, folder):
    hits = [h for h in Path.cwd().rglob(name)
            if not any(p.startswith("build") for p in h.parts) and ".git" not in h.parts
            and ".before" not in h.name and "nether" not in h.parts and h.parent.name.lower() == folder]
    if len(hits) != 1:
        die(f"{name}: {len(hits)} candidates (expected 1) - run from the project root.")
    return hits[0]


def rep(t, old, new, label):
    n = t.count(old)
    if n != 1:
        raise ValueError(f"{label}: anchor found {n} times (expected 1): {old.strip()[:80]!r}")
    return t.replace(old, new, 1)


def t_red(t):
    t = rep(t, "        if (noteTriggered != noteBlockPowered(current)) {\n"
               "            if (writeBlock(position, noteBlockBlock(noteBlockNote(current), noteTriggered))\n"
               "                && noteTriggered && noteEvents.size() < 256) {\n",
            "        if (noteTriggered != noteBlockPowered(current)) {\n"
            f"            Block aboveNote = Block::Air;   // {MARK}: a block on top mutes it\n"
            "            const bool airAbove = readBlock({position.x, position.y + 1, position.z}, aboveNote)\n"
            "                                  && aboveNote == Block::Air;\n"
            "            if (writeBlock(position, noteBlockBlock(noteBlockNote(current), noteTriggered))\n"
            "                && noteTriggered && airAbove && noteEvents.size() < 256) {\n", "note logic")
    return t


def t_main(t):
    t = rep(t, "                    Block tuned = Block::Air;\n",
            "                    Block tuned = Block::Air;\n"
            f"                    Block overNote = Block::Air;   // {MARK}\n"
            "                    world.tryGetBlockAtWorld(target.block.x, target.block.y + 1, target.block.z, overNote);\n",
            "click 1")
    t = rep(t, "                        && redstone::isNoteBlock(tuned))\n",
            "                        && redstone::isNoteBlock(tuned) && overNote == Block::Air)\n", "click 2")
    return t


def main():
    plan = [(locate("Redstone.cpp", "redstone"), t_red), (locate("main.cpp", "src"), t_main)]
    new, done = {}, 0
    for path, fn in plan:
        text = path.read_text(encoding="utf-8")
        if MARK in text:
            done += 1
            continue
        try:
            new[path] = fn(text)
        except ValueError as e:
            die(f"{path.name}: {e}")
    if done == len(plan):
        print(f"{MARK}: already applied, nothing to do."); return
    if done:
        die("Partly applied already - restore the *.before_note_air files first.")
    for path, text in new.items():
        print(f"{'would change' if DRY else 'changed'}: {path}")
        if not DRY:
            bk = path.with_name(path.name + ".before_note_air")
            if not bk.exists():
                bk.write_bytes(path.read_bytes())
            path.write_text(text, encoding="utf-8")
    print(f"{MARK}: {'dry run only' if DRY else 'done'}. Rebuild.")


main()
