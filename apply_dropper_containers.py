#!/usr/bin/env python3
"""REDSTONE_DROPPER_CONTAINERS: a DROPPER with a container in front of its mouth puts the item into it instead of
throwing it: chest, barrel (27 slots), hopper (5 slots), dispenser / dropper (9 slots). The item joins a matching
stack first, otherwise the first empty slot. If the container is full nothing is dropped (like Minecraft).
Furnaces / brewing stands are not filled yet. main.cpp only. Needs apply_dispenser_fire.py.
Run from the project root. --dry-run supported. Idempotent (marker REDSTONE_DROPPER_CONTAINERS).
Backup: main.cpp.before_dropper_containers"""
import sys
from pathlib import Path

MARK = "REDSTONE_DROPPER_CONTAINERS"
DRY = "--dry-run" in sys.argv


def die(msg):
    sys.exit(f"{MARK}: nothing changed. {msg}")


hits = [h for h in Path.cwd().rglob("main.cpp") if h.parent.name == "src" and ".before" not in h.name
        and not any(p.startswith("build") for p in h.parts)]
if len(hits) != 1:
    die(f"main.cpp: {len(hits)} candidates - run from the project root.")
path = hits[0]
text = path.read_text(encoding="utf-8")
if MARK in text:
    print(f"{MARK}: already applied.")
    sys.exit(0)
if "REDSTONE_DISPENSER_FIRE" not in text:
    die("apply_dispenser_fire.py has not been applied.")
anchor = "                ItemStack one = source;\n                one.count = 1;\n"
if text.count(anchor) != 1:
    die(f"anchor found {text.count(anchor)} times (expected 1).")

CODE = f'''                if (shot.dropper) {{   // {MARK}: a container in front takes the item
                    const BlockPosition front{{shot.position.x + dirX, shot.position.y + dirY, shot.position.z + dirZ}};
                    Block frontBlock = Block::Air;
                    std::size_t slotLimit = 0;
                    if (world.tryGetBlockAtWorld(front.x, front.y, front.z, frontBlock)) {{
                        if (frontBlock == Block::Chest || isBarrelBlock(frontBlock)) slotLimit = ChestSlotCount;
                        else if (redstone::isHopper(frontBlock)) slotLimit = HopperSlotCount;
                        else if (redstone::isDispenser(frontBlock)) slotLimit = DispenserSlotCount;
                    }}
                    if (slotLimit > 0) {{
                        ChestState& target = chests.open(front.x, front.y, front.z);
                        ItemStack piece = source;
                        piece.count = 1;
                        bool inserted = false;
                        if (!piece.isTool() && !piece.isArmor()) {{
                            for (std::size_t s = 0; s < slotLimit && !inserted; ++s) {{
                                ItemStack& slot = target.slots[s];
                                if (!slot.empty() && slot.type == piece.type && slot.craftItem == piece.craftItem
                                    && slot.tool == piece.tool && slot.armor == piece.armor
                                    && slot.durability == piece.durability
                                    && slot.unbreakingLevel == piece.unbreakingLevel
                                    && slot.mending == piece.mending
                                    && slot.efficiencyLevel == piece.efficiencyLevel
                                    && slot.count < Inventory::MaximumStackSize) {{
                                    ++slot.count;
                                    inserted = true;
                                }}
                            }}
                        }}
                        for (std::size_t s = 0; s < slotLimit && !inserted; ++s) {{
                            if (target.slots[s].empty()) {{
                                target.slots[s] = piece;
                                inserted = true;
                            }}
                        }}
                        if (inserted && --source.count <= 0) source = ItemStack{{}};
                        continue;   // full container: nothing is dropped
                    }}
                }}
'''
new = text.replace(anchor, CODE + anchor, 1)
if DRY:
    print(f"{MARK}: dry run OK - would patch {path}")
    sys.exit(0)
bk = path.with_name(path.name + ".before_dropper_containers")
if not bk.exists():
    bk.write_bytes(path.read_bytes())
path.write_text(new, encoding="utf-8")
print(f"{MARK}: patched {path}. Now run cbuild.")
