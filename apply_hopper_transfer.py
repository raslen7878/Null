#!/usr/bin/env python3
"""HOPPER_TRANSFER (patch 3 of 3): hoppers move items.

Every 0.4 s (8 redstone ticks) each hopper that is not powered
  1. pushes ONE item into the container it faces: chest, barrel, another hopper, or a furnace
     (facing down -> the input slot, sideways -> the fuel slot; only what the furnace accepts)
  2. pulls ONE item from the container above it (chest, barrel, hopper) or, when there is no
     container above, from a dropped item lying on top of it.
A hopper is "powered" (locked) when a lever / button / lit torch / repeater / redstone block /
dust / pressure plate next to it powers it, directly or through a solid block.

  * Chest.hpp / Chest.cpp : chestInsertOne, chestMoveOne (one item, with stack limits)
  * DroppedItems.hpp/.cpp : takeOneWith (hands one lying item to a callback)
  * main.cpp              : the tick, after furnaces.update()

Hoppers keep their items in ChestManager, so the tick walks chests.all() and keeps the entries
whose block is a hopper. A hopper that was never opened has no entry yet, so once per second the
hoppers around the player (16 blocks) are registered.

Not yet: taking the finished item out of a furnace below... (hopper under a furnace).

Run from the project root, AFTER apply_hopper_ui.py:  python3 apply_hopper_transfer.py [--root DIR]
All-or-nothing. Backups: <file>.before_hopper_transfer.
"""
import argparse
import pathlib
import shutil
import sys

TAG = "HOPPER_TRANSFER"
EDITS = {}


def fail(message):
    raise SystemExit("apply_hopper_transfer.py: " + message + "\nNothing was changed.")


def edit(name, old, new, expected=1):
    def apply(text):
        found = text.count(old)
        if found != expected:
            fail(f"{name}: anchor expected {expected}x, found {found}x:\n{old}")
        return text.replace(old, new)
    EDITS.setdefault(name, []).append(apply)


# ============================================================================== Chest.hpp/.cpp
edit("Chest.hpp",
     "bool hopperQuickMoveIn(ChestState& chest, Inventory& inventory, std::size_t slotIndex);\n",
     "bool hopperQuickMoveIn(ChestState& chest, Inventory& inventory, std::size_t slotIndex);\n"
     "// HOPPER_TRANSFER: put ONE item (`one`, count 1) into the first of the first `usableSlots`\n"
     "// slots that can take it (a matching stack with room, else an empty slot).\n"
     "bool chestInsertOne(ChestState& chest, std::size_t usableSlots, const ItemStack& one);\n"
     "// Moves one item from the first non-empty slot of `source` that fits into `target`.\n"
     "bool chestMoveOne(ChestState& source, std::size_t sourceSlots,\n"
     "                  ChestState& target, std::size_t targetSlots);\n")
edit("Chest.cpp",
     "    return quickMoveIntoSlots(chest, inventory, slotIndex, HopperSlotCount);\n}\n",
     "    return quickMoveIntoSlots(chest, inventory, slotIndex, HopperSlotCount);\n}\n\n"
     "// HOPPER_TRANSFER\n"
     "static int hopperStackLimit(const ItemStack& item) {\n"
     "    if (item.isTool() || item.isArmor()) return 1;\n"
     "    if (item.isCraftItem()) return craftItemStackLimit(item.craftItem);\n"
     "    return Inventory::MaximumStackSize;\n}\n\n"
     "bool chestInsertOne(ChestState& chest, std::size_t usableSlots, const ItemStack& one) {\n"
     "    if (one.empty()) return false;\n"
     "    const std::size_t slotLimit = std::min(usableSlots, ChestSlotCount);\n"
     "    const int limit = hopperStackLimit(one);\n"
     "    if (limit > 1) {\n"
     "        for (std::size_t index = 0; index < slotLimit; ++index) {\n"
     "            ItemStack& target = chest.slots[index];\n"
     "            if (target.empty() || !stacksMerge(target, one) || target.count >= limit) continue;\n"
     "            target.count += 1;\n"
     "            return true;\n"
     "        }\n"
     "    }\n"
     "    for (std::size_t index = 0; index < slotLimit; ++index) {\n"
     "        if (!chest.slots[index].empty()) continue;\n"
     "        chest.slots[index] = one;\n"
     "        chest.slots[index].count = 1;\n"
     "        return true;\n"
     "    }\n"
     "    return false;\n}\n\n"
     "bool chestMoveOne(ChestState& source, std::size_t sourceSlots,\n"
     "                  ChestState& target, std::size_t targetSlots) {\n"
     "    const std::size_t slotLimit = std::min(sourceSlots, ChestSlotCount);\n"
     "    for (std::size_t index = 0; index < slotLimit; ++index) {\n"
     "        ItemStack& slot = source.slots[index];\n"
     "        if (slot.empty()) continue;\n"
     "        ItemStack one = slot;\n"
     "        one.count = 1;\n"
     "        if (!chestInsertOne(target, targetSlots, one)) continue;\n"
     "        if (--slot.count <= 0) slot = {};\n"
     "        return true;\n"
     "    }\n"
     "    return false;\n}\n")

# ================================================================== DroppedItems.hpp/.cpp
edit("DroppedItems.hpp",
     "    void removeLast();\n",
     "    void removeLast();\n"
     "    // HOPPER_TRANSFER: offers ONE item lying inside the box to `handler`; when the handler\n"
     "    // takes it, that item loses one count (and disappears at 0). True when one was taken.\n"
     "    bool takeOneWith(Vec3 boxMin, Vec3 boxMax,\n"
     "                     const std::function<bool(const ItemStack&)>& handler);\n")
edit("DroppedItems.cpp",
     "int collectDroppedItem(Inventory& inventory, DroppedItem& item) {\n",
     "// HOPPER_TRANSFER\n"
     "bool DroppedItems::takeOneWith(Vec3 boxMin, Vec3 boxMax,\n"
     "                               const std::function<bool(const ItemStack&)>& handler) {\n"
     "    for (std::size_t index = 0; index < dropped.size(); ++index) {\n"
     "        DroppedItem& item = dropped[index];\n"
     "        if (item.projectile || item.count <= 0) continue;\n"
     "        if (item.position.x < boxMin.x || item.position.x > boxMax.x\n"
     "            || item.position.y < boxMin.y || item.position.y > boxMax.y\n"
     "            || item.position.z < boxMin.z || item.position.z > boxMax.z) continue;\n"
     "        ItemStack one;\n"
     "        one.type = item.type;\n"
     "        one.count = 1;\n"
     "        one.tool = item.tool;\n"
     "        one.craftItem = item.craftItem;\n"
     "        one.armor = item.armor;\n"
     "        one.durability = item.durability;\n"
     "        one.unbreakingLevel = item.unbreakingLevel;\n"
     "        one.mending = item.mending;\n"
     "        one.efficiencyLevel = item.efficiencyLevel;\n"
     "        if (!handler(one)) continue;\n"
     "        if (--item.count <= 0) dropped.erase(dropped.begin() + static_cast<std::ptrdiff_t>(index));\n"
     "        return true;\n"
     "    }\n"
     "    return false;\n}\n\n"
     "int collectDroppedItem(Inventory& inventory, DroppedItem& item) {\n")

# ============================================================================== main.cpp
MAIN_BLOCK = r'''        furnaces.update(world, deltaTime);
        // HOPPER_TRANSFER: every 0.4 s (8 redstone ticks) each unpowered hopper pushes one item into
        // the container it faces, then pulls one item from the container above it (or from an item
        // lying on top of it). Hoppers keep their items in `chests` (the first 5 slots).
        {
            static float hopperClock = 0.0f;
            static float hopperScanClock = 1.0f;
            hopperClock += deltaTime;
            hopperScanClock += deltaTime;
            if (hopperScanClock >= 1.0f) {
                // A hopper that was never opened has no storage yet: register the ones near the player.
                hopperScanClock = 0.0f;
                const Vec3 scanCenter = player.position();
                const int scanX = static_cast<int>(std::floor(scanCenter.x));
                const int scanY = static_cast<int>(std::floor(scanCenter.y));
                const int scanZ = static_cast<int>(std::floor(scanCenter.z));
                for (int hx = scanX - 16; hx <= scanX + 16; ++hx) {
                    for (int hz = scanZ - 16; hz <= scanZ + 16; ++hz) {
                        if (!world.isChunkLoadedAt(hx, hz)) continue;
                        for (int hy = scanY - 12; hy <= scanY + 12; ++hy) {
                            Block scanned = Block::Air;
                            if (world.tryGetBlockAtWorld(hx, hy, hz, scanned)
                                && redstone::isHopper(scanned)) {
                                chests.open(hx, hy, hz);
                            }
                        }
                    }
                }
            }
            if (hopperClock >= 0.4f) {
                hopperClock = 0.0f;
                std::vector<ChestKey> hopperKeys;
                for (const auto& entry : chests.all()) {
                    Block here = Block::Air;
                    if (world.isChunkLoadedAt(entry.first.x, entry.first.z)
                        && world.tryGetBlockAtWorld(entry.first.x, entry.first.y, entry.first.z, here)
                        && redstone::isHopper(here)) {
                        hopperKeys.push_back(entry.first);
                    }
                }
                // Locked by redstone: a power source next to the hopper, directly or through a
                // solid block (same rules the doors use).
                const auto hopperPowered = [&](const ChestKey& key) -> bool {
                    constexpr int around[6][3] = {{-1, 0, 0}, {1, 0, 0}, {0, -1, 0},
                                                  {0, 1, 0}, {0, 0, -1}, {0, 0, 1}};
                    const redstone::BlockPosition self{key.x, key.y, key.z};
                    for (const auto& o : around) {
                        const redstone::BlockPosition np{key.x + o[0], key.y + o[1], key.z + o[2]};
                        Block nb = Block::Air;
                        if (!world.tryGetBlockAtWorld(np.x, np.y, np.z, nb)) continue;
                        if (redstone::Redstone::signalToward(nb, np, self) > 0) return true;
                        if (!redstone::Redstone::supportsRedstone(nb)) continue;
                        for (const auto& p : around) {
                            const redstone::BlockPosition sp{np.x + p[0], np.y + p[1], np.z + p[2]};
                            Block sb = Block::Air;
                            if (!world.tryGetBlockAtWorld(sp.x, sp.y, sp.z, sb)) continue;
                            int sx = 0, sy = 0, sz = 0;
                            if (redstone::isRedstoneLever(sb) && redstone::leverPowered(sb)) {
                                redstone::leverSupportOffset(sb, sx, sy, sz);
                                if (sp.x + sx == np.x && sp.y + sy == np.y && sp.z + sz == np.z) return true;
                            } else if (redstone::isRedstoneButton(sb) && redstone::buttonPressed(sb)) {
                                redstone::leverSupportOffset(
                                    redstone::leverBlock(redstone::buttonMount(sb), false), sx, sy, sz);
                                if (sp.x + sx == np.x && sp.y + sy == np.y && sp.z + sz == np.z) return true;
                            } else if (redstone::isRepeater(sb) && redstone::repeaterPowered(sb)) {
                                if (redstone::Redstone::signalToward(sb, sp, np) > 0) return true;
                            } else if (redstone::isRedstoneTorch(sb) && redstone::redstoneTorchLit(sb)
                                       && p[1] == -1) {
                                return true;   // a lit torch under the solid block
                            } else if (redstone::isRedstonePressurePlate(sb)
                                       && redstone::pressurePlateStrength(sb) > 0 && p[1] == 1) {
                                return true;   // a pressed plate on top of the solid block
                            }
                        }
                    }
                    return false;
                };
                // One item into a furnace: from above -> input (what it can smelt), sideways -> fuel.
                const auto pushIntoFurnace = [&](int fx, int fy, int fz, Block furnaceBlock,
                                                 bool fromTop, const ItemStack& one) -> bool {
                    const bool accepted = fromTop
                        ? furnaceCanSmelt(one, unlitFurnaceBlock(furnaceBlock))
                        : furnaceFuelSeconds(one) > 0.0f;
                    if (!accepted) return false;
                    FurnaceState& furnace = furnaces.open(fx, fy, fz);
                    ItemStack& slot = fromTop ? furnace.input : furnace.fuel;
                    if (slot.empty()) {
                        slot = one;
                        if (fromTop) furnace.cookProgress = 0.0f;
                        return true;
                    }
                    if (stacksMerge(slot, one) && slot.count < Inventory::MaximumStackSize) {
                        slot.count += 1;
                        return true;
                    }
                    return false;
                };
                for (const ChestKey& key : hopperKeys) {
                    Block here = Block::Air;
                    if (!world.tryGetBlockAtWorld(key.x, key.y, key.z, here)
                        || !redstone::isHopper(here) || hopperPowered(key)) continue;
                    ChestState& hopper = chests.open(key.x, key.y, key.z);
                    const int facing = redstone::hopperFacing(here);

                    // 1. push one item into the container the spout points at
                    int tx = key.x, ty = key.y, tz = key.z;
                    switch (facing) {
                    case 0: --ty; break;   // down
                    case 1: --tz; break;   // north
                    case 2: ++tx; break;   // east
                    case 3: ++tz; break;   // south
                    default: --tx; break;  // west
                    }
                    Block targetBlock = Block::Air;
                    if (world.isChunkLoadedAt(tx, tz) && world.tryGetBlockAtWorld(tx, ty, tz, targetBlock)) {
                        if (redstone::isHopper(targetBlock)) {
                            chestMoveOne(hopper, HopperSlotCount, chests.open(tx, ty, tz), HopperSlotCount);
                        } else if (targetBlock == Block::Chest || isBarrelBlock(targetBlock)) {
                            chestMoveOne(hopper, HopperSlotCount, chests.open(tx, ty, tz), ChestSlotCount);
                        } else if (isFurnaceLikeBlock(targetBlock)) {
                            for (std::size_t index = 0; index < HopperSlotCount; ++index) {
                                ItemStack& slot = hopper.slots[index];
                                if (slot.empty()) continue;
                                ItemStack one = slot;
                                one.count = 1;
                                if (!pushIntoFurnace(tx, ty, tz, targetBlock, facing == 0, one)) continue;
                                if (--slot.count <= 0) slot = {};
                                break;
                            }
                        }
                    }

                    // 2. pull one item from the container above, else suck up an item lying on top
                    Block above = Block::Air;
                    if (!world.tryGetBlockAtWorld(key.x, key.y + 1, key.z, above)) continue;
                    if (redstone::isHopper(above) || above == Block::Chest || isBarrelBlock(above)) {
                        chestMoveOne(chests.open(key.x, key.y + 1, key.z),
                                     redstone::isHopper(above) ? HopperSlotCount : ChestSlotCount,
                                     hopper, HopperSlotCount);
                    } else {
                        droppedItems.takeOneWith(
                            Vec3{static_cast<float>(key.x), key.y + 0.9f, static_cast<float>(key.z)},
                            Vec3{key.x + 1.0f, key.y + 1.9f, key.z + 1.0f},
                            [&](const ItemStack& one) {
                                return chestInsertOne(hopper, HopperSlotCount, one);
                            });
                    }
                }
            }
        }
'''
edit("main.cpp", "        furnaces.update(world, deltaTime);\n", MAIN_BLOCK)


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
    if "HopperSlotCount" not in find_file(root, "Chest.hpp").read_text(encoding="utf-8"):
        fail("Chest.hpp has no HopperSlotCount: run apply_hopper_ui.py first")
    results = {}
    for name, functions in EDITS.items():
        path = find_file(root, name)
        text = path.read_text(encoding="utf-8")
        if TAG in text:
            print(f"{path}: already patched, skipping")
            continue
        for function in functions:
            text = function(text)
        results[path] = text
    for path, text in results.items():
        backup = path.with_name(path.name + ".before_hopper_transfer")
        if not backup.exists():
            shutil.copy2(path, backup)
        path.write_text(text, encoding="utf-8")
        print(f"patched {path}")
    print("Done. Rebuild: chest -> hopper -> chest works, a lever next to a hopper locks it.")


if __name__ == "__main__":
    sys.exit(main())
