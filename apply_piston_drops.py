#!/usr/bin/env python3
"""REDSTONE_PISTON_DROPS: a plant that an extending piston destroys (the cell at the end of the pushed line) now drops
its item like when you break it by hand (flowers, mushrooms, sugar cane, bush, berry bush, tall flowers -> their base).
Water, lava, snow layers, grass tufts and signs just disappear, as before.
 * Redstone.cpp: reads the destroyed block before the push and puts it (and its cell) into the PistonEvent.
 * Redstone.hpp: PistonEvent gets `destroyed` and `destroyedAt`.
 * main.cpp: spawns the item at that cell.
Needs apply_piston_push.py. Run from the project root. --dry-run supported.
Idempotent (marker REDSTONE_PISTON_DROPS). Backups: *.before_piston_drops"""
import sys
from pathlib import Path

MARK = "REDSTONE_PISTON_DROPS"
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
    if "REDSTONE_PISTON_PUSH" not in t:
        raise ValueError("apply_piston_push.py has not been applied")
    return rep(t, "    int pushed{0};    // cells covered by the head and the pushed blocks\n};",
               "    int pushed{0};    // cells covered by the head and the pushed blocks\n"
               f"    Block destroyed{{Block::Air}};   // {MARK}: what the push destroyed at the end of the line\n"
               "    BlockPosition destroyedAt{};\n};", "PistonEvent")


def t_rcpp(t):
    t = rep(t, "                    if (possible) {\n                        for (std::size_t k = line.size(); k-- > 0;) {",
            "                    if (possible) {\n"
            f"                        Block destroyedBlock = Block::Air;   // {MARK}\n"
            "                        (void)readBlock(cell, destroyedBlock);\n"
            "                        for (std::size_t k = line.size(); k-- > 0;) {", "read destroyed")
    return rep(t, "pistonEvents.push_back({position, true, facing, static_cast<int>(line.size()) + 1});",
               "pistonEvents.push_back({position, true, facing, static_cast<int>(line.size()) + 1,\n"
               "                                                 destroyedBlock, cell});", "event")


DROP = f'''                if (pistonEvent.extend && pistonEvent.destroyed != Block::Air) {{   // {MARK}
                    Block plantItem = Block::Air;
                    switch (pistonEvent.destroyed) {{
                    case Block::Dandelion: case Block::Poppy: case Block::AzureBluet:
                    case Block::OxeyeDaisy: case Block::Cornflower: case Block::RedTulip:
                    case Block::OrangeTulip: case Block::WhiteTulip: case Block::PinkTulip:
                    case Block::Allium: case Block::LilyOfTheValley: case Block::Bush:
                    case Block::BlueOrchid: case Block::CactusFlower: case Block::FireflyBush:
                    case Block::SugarCane: case Block::Wildflowers: case Block::RedMushroom:
                    case Block::BrownMushroom:
                        plantItem = pistonEvent.destroyed; break;
                    case Block::Lilac: case Block::LilacTop: plantItem = Block::Lilac; break;
                    case Block::Peony: case Block::PeonyTop: plantItem = Block::Peony; break;
                    case Block::RoseBush: case Block::RoseBushTop: plantItem = Block::RoseBush; break;
                    case Block::Sunflower: case Block::SunflowerTop: plantItem = Block::Sunflower; break;
                    case Block::SweetBerryBush0: case Block::SweetBerryBush1:
                    case Block::SweetBerryBush2: case Block::SweetBerryBush3:
                        plantItem = Block::SweetBerryBush0; break;
                    default: break;
                    }}
                    if (plantItem != Block::Air) {{
                        droppedItems.spawn(plantItem, Vec3{{static_cast<float>(pistonEvent.destroyedAt.x) + 0.5f,
                                                           static_cast<float>(pistonEvent.destroyedAt.y) + 0.4f,
                                                           static_cast<float>(pistonEvent.destroyedAt.z) + 0.5f}});
                    }}
                }}
'''


def t_main(t):
    anchor = ("                                           {push.x * 0.8f, push.y > 0.0f ? 6.0f : 1.5f, push.z * 0.8f});\n"
              "                }\n")
    return rep(t, anchor, anchor + DROP, "main.cpp")


def main():
    plan = [(locate("Redstone.hpp", "redstone"), t_rhpp), (locate("Redstone.cpp", "redstone"), t_rcpp),
            (locate("main.cpp", "src"), t_main)]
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
        die("Partly applied already - restore the *.before_piston_drops files first.")
    for path, text in new.items():
        print(f"{'would change' if DRY else 'changed'}: {path}")
        if not DRY:
            bk = path.with_name(path.name + ".before_piston_drops")
            if not bk.exists():
                bk.write_bytes(path.read_bytes())
            path.write_text(text, encoding="utf-8")
    print(f"{MARK}: {'dry run only' if DRY else 'done'}. Rebuild with cbuild.")


main()
