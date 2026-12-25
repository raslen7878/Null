#!/usr/bin/env python3
"""REDSTONE_DISPENSER_ITEMS: what a DISPENSER does with some items (droppers still just drop them):
 * water bucket / lava bucket: pours a source block into the cell in front of the mouth (if it is air or flowing
   water / flowing lava); the slot becomes an empty bucket. A full bucket stack bigger than 1 is thrown instead.
 * empty bucket (a stack of 1): scoops up a water / lava source block in front of the mouth.
 * snowball: thrown as a real snowball projectile (the same one the player throws).
 (Bone meal is not here: the project has no bone-meal fertilising yet - see the answer.)
main.cpp only. Needs apply_dispenser_fire.py. Run from the project root. --dry-run supported.
Idempotent (marker REDSTONE_DISPENSER_ITEMS). Backup: main.cpp.before_dispenser_items"""
import sys
from pathlib import Path

MARK = "REDSTONE_DISPENSER_ITEMS"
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

CODE = f'''                if (!shot.dropper && source.isCraftItem()) {{   // {MARK}
                    const BlockPosition front{{shot.position.x + dirX, shot.position.y + dirY, shot.position.z + dirZ}};
                    Block frontBlock = Block::Air;
                    const bool frontKnown = world.tryGetBlockAtWorld(front.x, front.y, front.z, frontBlock);
                    bool handled = false;
                    bool liquidSound = false;
                    if (frontKnown && source.count == 1
                        && (source.craftItem == CraftItem::WaterBucket || source.craftItem == CraftItem::LavaBucket)) {{
                        const bool water = source.craftItem == CraftItem::WaterBucket;
                        const bool freeCell = frontBlock == Block::Air
                            || (water ? (isAnyWater(frontBlock) && frontBlock != Block::Water)
                                      : (isAnyLava(frontBlock) && frontBlock != Block::Lava));
                        if (freeCell && world.setBlockAtWorld(front.x, front.y, front.z,
                                                              water ? Block::Water : Block::Lava)) {{
                            source = ItemStack{{Block::Air, 1, ToolType::None, 0, CraftItem::Bucket}};
                            handled = true;
                            liquidSound = true;
                        }}
                    }} else if (frontKnown && source.count == 1 && source.craftItem == CraftItem::Bucket
                               && (frontBlock == Block::Water || frontBlock == Block::Lava)) {{
                        const bool water = frontBlock == Block::Water;
                        if (world.setBlockAtWorld(front.x, front.y, front.z, Block::Air)) {{
                            source = ItemStack{{Block::Air, 1, ToolType::None, 0,
                                               water ? CraftItem::WaterBucket : CraftItem::LavaBucket}};
                            handled = true;
                            liquidSound = true;
                        }}
                    }} else if (source.craftItem == CraftItem::Snowball) {{
                        droppedItems.spawnSnowballProjectile(
                            Vec3{{static_cast<float>(shot.position.x) + 0.5f + static_cast<float>(dirX) * 0.7f,
                                 static_cast<float>(shot.position.y) + 0.5f + static_cast<float>(dirY) * 0.7f,
                                 static_cast<float>(shot.position.z) + 0.5f + static_cast<float>(dirZ) * 0.7f}},
                            Vec3{{static_cast<float>(dirX) * 14.0f + (nextRandom() - 0.5f) * 1.0f,
                                 static_cast<float>(dirY) * 14.0f + (dirY == 0 ? 1.0f : 0.0f) + (nextRandom() - 0.5f) * 1.0f,
                                 static_cast<float>(dirZ) * 14.0f + (nextRandom() - 0.5f) * 1.0f}});
                        if (--source.count <= 0) source = ItemStack{{}};
                        soundManager.playBreak(Block::Snow);
                        handled = true;
                    }}
                    if (liquidSound) {{
                        const float hearX = static_cast<float>(front.x) + 0.5f - player.position().x;
                        const float hearY = static_cast<float>(front.y) + 0.5f - player.position().y;
                        const float hearZ = static_cast<float>(front.z) + 0.5f - player.position().z;
                        if (hearX * hearX + hearY * hearY + hearZ * hearZ < 24.0f * 24.0f)
                            soundManager.playGlobalSound(MobSound::WaterBucketEmpty);
                    }}
                    if (handled) continue;
                }}
'''
new = text.replace(anchor, CODE + anchor, 1)
if DRY:
    print(f"{MARK}: dry run OK - would patch {path}")
    sys.exit(0)
bk = path.with_name(path.name + ".before_dispenser_items")
if not bk.exists():
    bk.write_bytes(path.read_bytes())
path.write_text(new, encoding="utf-8")
print(f"{MARK}: patched {path}. Now run cbuild.")
