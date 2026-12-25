#!/usr/bin/env python3
"""REDSTONE_DISPENSER_FIRE: a dispenser / dropper that gets a redstone signal throws one item out of a random filled
slot, in front of its mouth (once per signal: it fires on the rising edge, the `triggered` state remembers it).
 * dispenser: the item flies out fast;  dropper: the item is dropped gently.   (phase 3: both only throw items)
 * redstone/Redstone.hpp/.cpp: DispenseEvent, takeDispenseEvents, the dispenser branch (power from all 6 sides).
 * World.hpp: takeRedstoneDispenses().   * main.cpp: takes the item out of the ChestManager slot and spawns it.
Needs apply_dispenser_block.py, apply_dispenser_ui.py, apply_piston_core.py and apply_piston_sound.py.
Run from the project root. --dry-run supported. Idempotent (marker REDSTONE_DISPENSER_FIRE).
Backups: *.before_dispenser_fire"""
import sys
from pathlib import Path

MARK = "REDSTONE_DISPENSER_FIRE"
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
            f"// {MARK}: a dispenser / dropper that just got a signal.\n"
            "struct DispenseEvent {\n    BlockPosition position;\n    int facing{0};   // 0 -x, 1 +x, 2 up, 3 down, 4 -z, 5 +z\n"
            "    bool dropper{false};\n};\n\nstruct NoteEvent {", "struct")
    t = rep(t, "    std::vector<NoteEvent> takeNoteEvents();\n",
            "    std::vector<NoteEvent> takeNoteEvents();\n"
            f"    std::vector<DispenseEvent> takeDispenseEvents();   // {MARK}\n", "take decl")
    return rep(t, "    std::vector<NoteEvent> noteEvents;\n",
               "    std::vector<NoteEvent> noteEvents;\n"
               f"    std::vector<DispenseEvent> dispenseEvents;   // {MARK}\n", "member")


BRANCH = f'''    // {MARK}: fires once when the signal arrives (rising edge), `triggered` remembers it
    if (isDispenser(current)) {{
        bool powered = false;
        for (const auto& o : TorchNeighborOffsetsForPiston) {{
            const BlockPosition np{{position.x + o[0], position.y + o[1], position.z + o[2]}};
            Block nb = Block::Air;
            if (!readBlock(np, nb)) return;
            if (powerFrom(np, nb, position) > 0) powered = true;
        }}
        if (readFailed) return;
        const bool dropper = dispenserIsDropper(current);
        const int facing = dispenserFacing(current);
        const bool triggered = dispenserTriggered(current);
        if (powered && !triggered) {{
            writeBlock(position, dispenserBlock(dropper, facing, true));
            if (dispenseEvents.size() < 256) dispenseEvents.push_back({{position, facing, dropper}});
        }} else if (!powered && triggered) {{
            writeBlock(position, dispenserBlock(dropper, facing, false));
        }}
        return;
    }}
'''


def t_rcpp(t):
    if "REDSTONE_PISTON_SOUND" not in t:
        raise ValueError("apply_piston_sound.py has not been applied")
    t = rep(t, "std::vector<NoteEvent> Redstone::takeNoteEvents() {",
            f"std::vector<DispenseEvent> Redstone::takeDispenseEvents() {{   // {MARK}\n"
            "    std::vector<DispenseEvent> events;\n    events.swap(dispenseEvents);\n    return events;\n}\n\n"
            "std::vector<NoteEvent> Redstone::takeNoteEvents() {", "take impl")
    return rep(t, "    // REDSTONE_PISTON\n    if (isPistonHead(current)) {\n",
               BRANCH + "    // REDSTONE_PISTON\n    if (isPistonHead(current)) {\n", "branch")


def t_world(t):
    return rep(t, "    std::vector<redstone::NoteEvent> takeRedstoneNotes() { return redstone.takeNoteEvents(); }\n",
               "    std::vector<redstone::NoteEvent> takeRedstoneNotes() { return redstone.takeNoteEvents(); }\n"
               f"    std::vector<redstone::DispenseEvent> takeRedstoneDispenses() {{ return redstone.takeDispenseEvents(); }}   // {MARK}\n",
               "World.hpp")


FIRE = f'''        {{   // {MARK}: dispensers / droppers that just got a signal throw one item out
            for (const redstone::DispenseEvent& shot : world.takeRedstoneDispenses()) {{
                ChestState* box = chests.find(shot.position.x, shot.position.y, shot.position.z);
                if (box == nullptr) continue;
                int filled[DispenserSlotCount];
                int filledCount = 0;
                for (std::size_t s = 0; s < DispenserSlotCount; ++s) {{
                    if (!box->slots[s].empty() && box->slots[s].count > 0) filled[filledCount++] = static_cast<int>(s);
                }}
                if (filledCount == 0) continue;
                static unsigned dispenseSeed = 2463534242u;
                const auto nextRandom = [&]() {{
                    dispenseSeed = dispenseSeed * 1664525u + 1013904223u;
                    return static_cast<float>((dispenseSeed >> 8) & 0xFFFF) / 65535.0f;
                }};
                ItemStack& source = box->slots[static_cast<std::size_t>(
                    filled[static_cast<int>(nextRandom() * static_cast<float>(filledCount)) % filledCount])];
                int dirX = 0, dirY = 0, dirZ = 0;
                redstone::observerDirection(shot.facing, dirX, dirY, dirZ);
                const Vec3 origin{{static_cast<float>(shot.position.x) + 0.5f + static_cast<float>(dirX) * 0.7f,
                                  static_cast<float>(shot.position.y) + 0.5f + static_cast<float>(dirY) * 0.7f
                                      - (dirY == 0 ? 0.15f : 0.0f),
                                  static_cast<float>(shot.position.z) + 0.5f + static_cast<float>(dirZ) * 0.7f}};
                const float speed = shot.dropper ? 1.6f : 4.0f;
                const float spread = shot.dropper ? 0.15f : 0.5f;
                const Vec3 velocity{{static_cast<float>(dirX) * speed + (nextRandom() - 0.5f) * spread * (dirX == 0 ? 1.0f : 0.3f),
                                    static_cast<float>(dirY) * speed + (dirY == 0 ? 1.2f : 0.0f) + (nextRandom() - 0.5f) * spread * 0.5f,
                                    static_cast<float>(dirZ) * speed + (nextRandom() - 0.5f) * spread * (dirZ == 0 ? 1.0f : 0.3f)}};
                ItemStack one = source;
                one.count = 1;
                const bool thrown = (one.isCraftItem() && one.craftItem != CraftItem::FilledMap)
                    ? droppedItems.spawnCraftStack(one.craftItem, 1, origin, velocity, false, 0.0f, 0.6f)
                    : droppedItems.spawnStack(one, origin, velocity, false, 0.0f, 0.6f);
                if (thrown) {{
                    if (--source.count <= 0) source = ItemStack{{}};
                }}
            }}
        }}
'''


def t_main(t):
    return rep(t, "        {   // REDSTONE_NOTE_DAYLIGHT: note blocks that just got a signal\n",
               FIRE + "        {   // REDSTONE_NOTE_DAYLIGHT: note blocks that just got a signal\n", "main.cpp")


def main():
    plan = [(locate("Redstone.hpp", "redstone"), t_rhpp), (locate("Redstone.cpp", "redstone"), t_rcpp),
            (locate("World.hpp", "src"), t_world), (locate("main.cpp", "src"), t_main)]
    new, done = {}, 0
    for path, fn in plan:
        text = path.read_text(encoding="utf-8")
        if MARK in text:
            done += 1
            continue
        if path.name == "main.cpp" and "REDSTONE_DISPENSER_UI" not in text:
            die("apply_dispenser_ui.py has not been applied (main.cpp).")
        try:
            new[path] = fn(text)
        except ValueError as e:
            die(f"{path.name}: {e}")
    if done == len(plan):
        print(f"{MARK}: already applied, nothing to do.")
        return
    if done:
        die("Partly applied already - restore the *.before_dispenser_fire files first.")
    for path, text in new.items():
        print(f"{'would change' if DRY else 'changed'}: {path}")
        if not DRY:
            bk = path.with_name(path.name + ".before_dispenser_fire")
            if not bk.exists():
                bk.write_bytes(path.read_bytes())
            path.write_text(text, encoding="utf-8")
    print(f"{MARK}: {'dry run only' if DRY else 'done'}. Now run cbuild.")


main()
