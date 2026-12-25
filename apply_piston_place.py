#!/usr/bin/env python3
"""REDSTONE_PISTON_PLACE (part 3 of 3): placing, breaking, dropping pistons + safety + test kit.
 * redstone/BlockStates.hpp: the piston and sticky piston become placeable items (isRedstonePlaceableItem).
 * BlockInteraction.cpp placeSelectedBlock: the piston faces the side you clicked (head comes out of that side).
 * BlockInteraction.cpp breakTargetedBlock: a piston drops itself (as a retracted piston, sticky stays sticky);
   a head drops nothing (the base then retracts by itself).
 * redstone/Redstone.cpp: an extended piston whose head is gone retracts back to normal.
 * main.cpp (optional, skipped if the anchor is missing): starter test kit - 4 pistons, 4 sticky pistons,
   4 redstone blocks, 2 levers (no crafting recipes yet).
Needs apply_piston_core.py first. Run from the project root. --dry-run supported.
Idempotent (marker REDSTONE_PISTON_PLACE). Backups: *.before_piston_place"""
import sys
from pathlib import Path

MARK = "REDSTONE_PISTON_PLACE"
DRY = "--dry-run" in sys.argv


def die(msg):
    sys.exit(f"{MARK}: nothing changed. {msg}")


def locate(name, folder=None, optional=False):
    root = Path.cwd()
    hits = [h for h in root.rglob(name)
            if not any(p.startswith("build") for p in h.parts) and ".git" not in h.parts
            and ".before" not in h.name and (folder is None or h.parent.name.lower() == folder)]
    if len(hits) != 1:
        if optional:
            return None
        die(f"{name}: {len(hits)} candidates (expected 1) - run from the project root.")
    return hits[0]


def rep(t, old, new, label):
    n = t.count(old)
    if n != 1:
        raise ValueError(f"{label}: anchor found {n} times (expected 1): {old.strip()[:80]!r}")
    return t.replace(old, new, 1)


def t_states(t):
    if "REDSTONE_PISTON" not in t:
        raise ValueError("apply_piston_core.py has not been applied")
    return rep(t, "        || (isRedstonePressurePlate(block) && pressurePlateStrength(block) == 0);\n}",
               "        || (isRedstonePressurePlate(block) && pressurePlateStrength(block) == 0)\n"
               f"        || block == pistonBlock(1, false, false) || block == pistonBlock(1, true, false);   // {MARK}\n}}",
               "BlockStates isRedstonePlaceableItem")


def t_inter(t):
    t = rep(t, "    if (placementBlock == Block::Kelp\n        && !isAnyWater(destination)",
            f"    // {MARK}: the piston faces the clicked side (face order: -x +x top bottom -z +z)\n"
            "    if (redstone::isPiston(placementBlock)) {\n"
            "        constexpr int facingOfFace[6] = {4, 5, 1, 0, 2, 3};\n"
            "        placementBlock = redstone::pistonBlock(facingOfFace[static_cast<int>(hit.face)],\n"
            "                                               redstone::pistonSticky(placementBlock), false);\n"
            "    }\n"
            "    if (placementBlock == Block::Kelp\n        && !isAnyWater(destination)", "placement")
    t = rep(t, "            || redstone::isRedstonePressurePlate(actual))) {",
            "            || redstone::isRedstonePressurePlate(actual)\n"
            f"            || redstone::isPiston(actual) || redstone::isPistonHead(actual))) {{   // {MARK}", "break cond")
    t = rep(t, "            else drop = redstone::pressurePlateBlock(redstone::pressurePlateVariant(actual), 0);\n"
               "            if (!droppedItems.spawn(drop, position)) return false;",
            "            else if (redstone::isPiston(actual))\n"
            "                drop = redstone::pistonBlock(1, redstone::pistonSticky(actual), false);\n"
            "            else if (redstone::isPistonHead(actual)) drop = Block::Air;\n"
            "            else drop = redstone::pressurePlateBlock(redstone::pressurePlateVariant(actual), 0);\n"
            "            if (drop != Block::Air && !droppedItems.spawn(drop, position)) return false;",
            "break drop")
    # droppedItems.removeLast() on failure must only run when something was spawned
    t = rep(t, "        if (!world.setBlockAtWorld(hit.block.x, hit.block.y, hit.block.z, Block::Air)) {\n"
               "            droppedItems.removeLast();\n            return false;\n        }\n        particles.spawnBurst(actual,",
            "        if (!world.setBlockAtWorld(hit.block.x, hit.block.y, hit.block.z, Block::Air)) {\n"
            "            if (!redstone::isPistonHead(actual)) droppedItems.removeLast();\n"
            "            return false;\n        }\n        particles.spawnBurst(actual,", "break removeLast")
    return t + f"\n// {MARK}\n"


def t_cpp(t):
    return rep(t, "        if (powered == extended) {\n            pistonDue.erase(position);",
               f"        // {MARK}: an extended piston must have its own head in front of it\n"
               "        if (extended) {\n"
               "            Block headCheck = Block::Air;\n"
               "            if (!readBlock({position.x + dx, position.y + dy, position.z + dz}, headCheck)) return;\n"
               "            if (!(isPistonHead(headCheck) && pistonFacing(headCheck) == facing)) {\n"
               "                writeBlock(position, pistonBlock(facing, sticky, false));\n"
               "                pistonDue.erase(position);\n"
               "                return;\n"
               "            }\n"
               "        }\n"
               "        if (powered == extended) {\n            pistonDue.erase(position);", "health")


def t_main(t):
    anchor = "    // PLAYER_BOW / STARTER_BOW"
    kit = "".join(
        f"    if (inventory.count({b}) < {n}) inventory.add({b}, {n} - inventory.count({b}));\n"
        for b, n in [("redstone::pistonBlock(1, false, false)", 4), ("redstone::pistonBlock(1, true, false)", 4),
                     ("Block::RedstoneBlock", 4), ("Block::RedstoneLeverFloorXOff", 2)])
    return rep(t, anchor, f"    // {MARK}: piston test kit\n" + kit + anchor, "main anchor")


def main():
    inter = locate("BlockInteraction.cpp")
    states = locate("BlockStates.hpp", "redstone")
    cpp = locate("Redstone.cpp", "redstone")
    main_cpp = locate("main.cpp", "src", optional=True)
    plan = [(states, t_states, True), (inter, t_inter, True), (cpp, t_cpp, True)]
    if main_cpp:
        plan.append((main_cpp, t_main, False))
    new, done, skipped = {}, 0, []
    required = 3
    for path, fn, req in plan:
        text = path.read_text(encoding="utf-8")
        if MARK in text:
            done += 1
            continue
        try:
            new[path] = fn(text)
        except ValueError as e:
            if req:
                die(f"{path.name}: {e}")
            skipped.append(f"{path.name}: {e}")
    if done and new and done >= required:
        pass
    elif done and done < required:
        die("Partly applied already - restore the *.before_piston_place files first.")
    if not new:
        print(f"{MARK}: already applied, nothing to do.")
        return
    for path, text in new.items():
        print(f"{'would change' if DRY else 'changed'}: {path}")
        if not DRY:
            bk = path.with_name(path.name + ".before_piston_place")
            if not bk.exists():
                bk.write_bytes(path.read_bytes())
            path.write_text(text, encoding="utf-8")
    for s in skipped:
        print("skipped (optional):", s)
    print(f"{MARK}: {'dry run only' if DRY else 'done'}. Rebuild with cbuild.")


main()
