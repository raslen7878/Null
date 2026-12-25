#!/usr/bin/env python3
"""REDSTONE_PISTON_SOUND: the piston plays assets/audio/blocks/piston/out.ogg when it extends and in.ogg when it retracts.
 * redstone/Redstone.hpp/.cpp: new PistonEvent {position, extend} queue (same idea as the note events),
   takePistonEvents(); the piston logic pushes an event when it extends / retracts.
 * World.hpp: takeRedstonePistons().
 * SoundManager.hpp/.cpp: playPiston(bool extend, float gain) + the two samples loaded next to the composter sounds.
 * main.cpp: plays the events, louder when close (nothing beyond 32 blocks).
Needs apply_piston_core.py. Run from the project root. --dry-run supported.
Idempotent (marker REDSTONE_PISTON_SOUND). Backups: *.before_piston_sound"""
import re
import sys
from pathlib import Path

MARK = "REDSTONE_PISTON_SOUND"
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


def t_rhpp(t):
    t = rep(t, "struct NoteEvent {",
            f"// {MARK}: a piston that just extended (extend = true) or retracted.\n"
            "struct PistonEvent {\n    BlockPosition position;\n    bool extend{false};\n};\n\nstruct NoteEvent {", "struct")
    t = rep(t, "    std::vector<NoteEvent> takeNoteEvents();\n",
            "    std::vector<NoteEvent> takeNoteEvents();\n    std::vector<PistonEvent> takePistonEvents();   // " + MARK + "\n",
            "take decl")
    return rep(t, "    std::vector<NoteEvent> noteEvents;\n",
               "    std::vector<NoteEvent> noteEvents;\n    std::vector<PistonEvent> pistonEvents;   // " + MARK + "\n",
               "member")


def t_rcpp(t):
    if "REDSTONE_PISTON" not in t:
        raise ValueError("apply_piston_core.py has not been applied")
    t = rep(t, "std::vector<NoteEvent> Redstone::takeNoteEvents() {",
            f"std::vector<PistonEvent> Redstone::takePistonEvents() {{   // {MARK}\n"
            "    std::vector<PistonEvent> events;\n    events.swap(pistonEvents);\n    return events;\n}\n\n"
            "std::vector<NoteEvent> Redstone::takeNoteEvents() {", "take impl")
    t = rep(t, "                        writeBlock(position, pistonBlock(facing, sticky, true));\n",
            "                        writeBlock(position, pistonBlock(facing, sticky, true));\n"
            f"                        if (pistonEvents.size() < 256) pistonEvents.push_back({{position, true}});   // {MARK}\n",
            "extend event")
    return rep(t, "                    writeBlock(position, pistonBlock(facing, sticky, false));\n"
                  "                    pistonDue.erase(position);\n                }\n",
               "                    writeBlock(position, pistonBlock(facing, sticky, false));\n"
               f"                    if (pistonEvents.size() < 256) pistonEvents.push_back({{position, false}});   // {MARK}\n"
               "                    pistonDue.erase(position);\n                }\n", "retract event")


def t_world(t):
    return rep(t, "    std::vector<redstone::NoteEvent> takeRedstoneNotes() { return redstone.takeNoteEvents(); }\n",
               "    std::vector<redstone::NoteEvent> takeRedstoneNotes() { return redstone.takeNoteEvents(); }\n"
               f"    std::vector<redstone::PistonEvent> takeRedstonePistons() {{ return redstone.takePistonEvents(); }}   // {MARK}\n",
               "World.hpp")


def t_shpp(t):
    t = rep(t, "    void playComposter(const char* action);\n",
            "    void playComposter(const char* action);\n"
            f"    void playPiston(bool extend, float gain = 1.0f);   // {MARK}\n", "decl")
    return rep(t, "    SampleSet pumpkinCarveSamples;\n",
               "    SampleSet pumpkinCarveSamples;\n"
               f"    SampleSet pistonOutSamples;   // {MARK}\n    SampleSet pistonInSamples;\n", "members")


def t_scpp(t):
    anchor = '    loadFlatGroup(composterReadySamples, "composter", "ready");\n'
    i = t.find(anchor)
    if i < 0 or t.count(anchor) != 1:
        raise ValueError("composter loading line not found exactly once")
    heads = list(re.finditer(r"\n(?:void|bool) SoundManager::\w+\(([^)]*)\)", t[:i]))
    if not heads or "audioDirectory" not in heads[-1].group(1):
        raise ValueError("the composter loading is not inside a function that has `audioDirectory` - "
                         "send me the function header (sed -n 880,905p src/SoundManager.cpp)")
    load = (f"    {{   // {MARK}\n"
            "        const std::filesystem::path pistonDirectory = audioDirectory / \"blocks\" / \"piston\";\n"
            "        Sample pistonOut;\n"
            "        if (loadOgg(pistonDirectory / \"out.ogg\", pistonOut)) pistonOutSamples.variants.push_back(std::move(pistonOut));\n"
            "        Sample pistonIn;\n"
            "        if (loadOgg(pistonDirectory / \"in.ogg\", pistonIn)) pistonInSamples.variants.push_back(std::move(pistonIn));\n"
            "    }\n")
    t = t[:i + len(anchor)] + load + t[i + len(anchor):]
    return rep(t, "void SoundManager::playPumpkinCarve() { playSampleSet(pumpkinCarveSamples, 0.8f); }\n",
               "void SoundManager::playPumpkinCarve() { playSampleSet(pumpkinCarveSamples, 0.8f); }\n\n"
               f"void SoundManager::playPiston(bool extend, float gain) {{   // {MARK}\n"
               "    SampleSet& set = extend ? pistonOutSamples : pistonInSamples;\n"
               "    if (set.variants.empty() || gain <= 0.0f) return;\n"
               "    playSampleSet(set, 0.8f * gain);\n}\n", "playPiston")


def t_main(t):
    return rep(t, "        {   // REDSTONE_NOTE_DAYLIGHT: note blocks that just got a signal\n",
               f"        {{   // {MARK}\n"
               "            for (const redstone::PistonEvent& pistonEvent : world.takeRedstonePistons()) {\n"
               "                const float dx = static_cast<float>(pistonEvent.position.x) + 0.5f - player.position().x;\n"
               "                const float dy = static_cast<float>(pistonEvent.position.y) + 0.5f - player.position().y;\n"
               "                const float dz = static_cast<float>(pistonEvent.position.z) + 0.5f - player.position().z;\n"
               "                const float distance = std::sqrt(dx * dx + dy * dy + dz * dz);\n"
               "                if (distance < 32.0f)\n"
               "                    soundManager.playPiston(pistonEvent.extend, 1.0f - distance / 32.0f);\n"
               "            }\n        }\n"
               "        {   // REDSTONE_NOTE_DAYLIGHT: note blocks that just got a signal\n", "main.cpp")


def main():
    plan = [(locate("Redstone.hpp", "redstone"), t_rhpp), (locate("Redstone.cpp", "redstone"), t_rcpp),
            (locate("World.hpp", "src"), t_world), (locate("SoundManager.hpp", "src"), t_shpp),
            (locate("SoundManager.cpp", "src"), t_scpp), (locate("main.cpp", "src"), t_main)]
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
        print(f"{MARK}: already applied, nothing to do.")
        return
    if done:
        die("Partly applied already - restore the *.before_piston_sound files first.")
    for path, text in new.items():
        print(f"{'would change' if DRY else 'changed'}: {path}")
        if not DRY:
            bk = path.with_name(path.name + ".before_piston_sound")
            if not bk.exists():
                bk.write_bytes(path.read_bytes())
            path.write_text(text, encoding="utf-8")
    print(f"{MARK}: {'dry run only' if DRY else 'done'}. Rebuild with cbuild.")


main()
