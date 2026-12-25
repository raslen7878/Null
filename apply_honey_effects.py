#!/usr/bin/env python3
"""HONEY_EFFECTS: what a honey block does to the PLAYER (Player.cpp only), like vanilla.

  * Walking on a honey block: speed x0.4 (a slime block already gives x0.8).
  * Jumping off a honey block: jump height about a quarter (jump speed x0.5, like vanilla's factor).
  * Landing on a honey block: fall damage x0.2.
  * Against a honey WALL in the air: you slide down slowly (1 block per second) and take no fall damage.
    Standing on the ground next to a honey block does nothing.
Not here: mobs and other entities (EntityPhysics.cpp has the slime bounce; honey would be a similar change).

Run from the project root, AFTER apply_honey_block.py:   python3 apply_honey_effects.py [--root DIR]
Backup: Player.cpp.before_honey_effects
"""
import argparse
import pathlib
import shutil
import sys

TAG = "HONEY_EFFECTS"


def fail(message):
    raise SystemExit("apply_honey_effects.py: " + message + "\nNothing was changed.")


EDITS = [
    # helpers, next to the slime one
    ("// SLIME_BLOCK: is there a slime block under a box whose feet are at `feet`?\n",
     "// HONEY_EFFECTS: is there a honey block under a box whose feet are at `feet`?\n"
     "bool honeyBlockUnder(const World& world, Vec3 feet, float halfWidth) {\n"
     "    const int y = static_cast<int>(std::floor(feet.y - 0.05f));\n"
     "    const float offsets[3] = {-halfWidth * 0.9f, 0.0f, halfWidth * 0.9f};\n"
     "    for (const float dx : offsets) {\n"
     "        for (const float dz : offsets) {\n"
     "            Block block = Block::Air;\n"
     "            if (world.tryGetBlockAtWorld(static_cast<int>(std::floor(feet.x + dx)), y,\n"
     "                                         static_cast<int>(std::floor(feet.z + dz)), block)\n"
     "                && block == Block::HoneyBlock) {\n"
     "                return true;\n"
     "            }\n"
     "        }\n"
     "    }\n"
     "    return false;\n"
     "}\n\n"
     "// HONEY_EFFECTS: is a honey block pressed against the body (feet, chest or head height)?\n"
     "bool honeyBlockBeside(const World& world, Vec3 feet, float halfWidth) {\n"
     "    const float reach = halfWidth + 0.06f;\n"
     "    const float heights[3] = {0.2f, 0.9f, 1.6f};\n"
     "    const float directions[4][2] = {{1.0f, 0.0f}, {-1.0f, 0.0f}, {0.0f, 1.0f}, {0.0f, -1.0f}};\n"
     "    for (const float height : heights) {\n"
     "        for (const auto& direction : directions) {\n"
     "            Block block = Block::Air;\n"
     "            if (world.tryGetBlockAtWorld(static_cast<int>(std::floor(feet.x + direction[0] * reach)),\n"
     "                                         static_cast<int>(std::floor(feet.y + height)),\n"
     "                                         static_cast<int>(std::floor(feet.z + direction[1] * reach)), block)\n"
     "                && block == Block::HoneyBlock) {\n"
     "                return true;\n"
     "            }\n"
     "        }\n"
     "    }\n"
     "    return false;\n"
     "}\n\n"
     "// SLIME_BLOCK: is there a slime block under a box whose feet are at `feet`?\n"),
    # walking speed
    ("    const bool sprinting = !inFluid\n",
     "    const bool onHoney = grounded && honeyBlockUnder(world, feetPosition, Width * 0.5f);   // HONEY_EFFECTS\n"
     "    const bool sprinting = !inFluid\n"),
    ("        * (grounded && slimeBlockUnder(world, feetPosition, Width * 0.5f) ? 0.8f : 1.0f);   // SLIME_BLOCK\n",
     "        * (grounded && slimeBlockUnder(world, feetPosition, Width * 0.5f) ? 0.8f : 1.0f)   // SLIME_BLOCK\n"
     "        * (onHoney ? 0.4f : 1.0f);   // HONEY_EFFECTS: slow\n"),
    # jump
    ("        movementVelocity.y = JumpSpeed * jumpMultiplier;   // JUMP_BOOST\n",
     "        movementVelocity.y = JumpSpeed * jumpMultiplier * (onHoney ? 0.5f : 1.0f);   // JUMP_BOOST, HONEY_EFFECTS\n"),
    # sliding down a honey wall
    ("    const float verticalMove = movementVelocity.y * dt;\n"
     "    if (!grounded && verticalMove < 0.0f) {\n",
     "    // HONEY_EFFECTS: against a honey wall in the air you slide down slowly and take no fall damage\n"
     "    if (!inFluid && !grounded && movementVelocity.y < 0.0f\n"
     "        && honeyBlockBeside(world, feetPosition, Width * 0.5f)) {\n"
     "        movementVelocity.y = std::max(movementVelocity.y, -1.0f);\n"
     "        fallDistance = 0.0f;\n"
     "    }\n"
     "    const float verticalMove = movementVelocity.y * dt;\n"
     "    if (!grounded && verticalMove < 0.0f) {\n"),
    # landing on honey: fall damage x0.2 (both landing paths)
    ("        if (verticalMove < 0.0f && impactSpeed > 4.0f && !inWaterFlag\n"
     "            && slimeBlockUnder(world, feetPosition, Width * 0.5f)) {   // SLIME_BLOCK\n",
     "        if (verticalMove < 0.0f && honeyBlockUnder(world, feetPosition, Width * 0.5f)) {\n"
     "            landingDistance *= 0.2f;   // HONEY_EFFECTS: a soft landing\n"
     "        }\n"
     "        if (verticalMove < 0.0f && impactSpeed > 4.0f && !inWaterFlag\n"
     "            && slimeBlockUnder(world, feetPosition, Width * 0.5f)) {   // SLIME_BLOCK\n"),
    ("        landingDistance = fallDistance;\n"
     "        fallDistance = 0.0f;\n"
     "        grounded = true;\n",
     "        landingDistance = fallDistance;\n"
     "        if (honeyBlockUnder(world, feetPosition, Width * 0.5f)) landingDistance *= 0.2f;   // HONEY_EFFECTS\n"
     "        fallDistance = 0.0f;\n"
     "        grounded = true;\n"),
]


def find_file(root, name):
    direct = root / "src" / name
    if direct.is_file():
        return direct
    hits = [p for p in root.rglob(name) if p.is_file()
            and not any(part in ("tests", "tools", "build", "build_asan", "end", "nether", ".git")
                        for part in p.parts)]
    if len(hits) == 1:
        return hits[0]
    fail(f"could not find a unique {name} under {root} (found {len(hits)})")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=".")
    root = pathlib.Path(parser.parse_args().root).resolve()
    if "HoneyBlock" not in find_file(root, "Chunk.hpp").read_text(encoding="utf-8"):
        fail("Chunk.hpp has no HoneyBlock: run apply_honey_block.py first")
    path = find_file(root, "Player.cpp")
    text = path.read_text(encoding="utf-8")
    if TAG in text:
        print(f"{path}: already patched, skipping")
        return 0
    for old, new in EDITS:
        found = text.count(old)
        if found != 1:
            fail(f"Player.cpp: anchor expected 1x, found {found}x:\n{old}")
        text = text.replace(old, new)
    backup = path.with_name("Player.cpp.before_honey_effects")
    if not backup.exists():
        shutil.copy2(path, backup)
    path.write_text(text, encoding="utf-8")
    print(f"patched {path}")
    print("Done. Rebuild: honey slows you, softens landings and you slide down its walls.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
