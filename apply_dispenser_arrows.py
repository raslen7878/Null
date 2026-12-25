#!/usr/bin/env python3
"""REDSTONE_DISPENSER_ARROWS: a DISPENSER (not a dropper) with an arrow in the chosen slot shoots a real arrow
(like the player's bow: flies in an arc, hurts mobs, can be picked up from where it lands) instead of throwing the
arrow item. Speed 20 blocks/s, damage 6, a little spread; plays the bow sound when you are within 24 blocks.
Droppers still just drop the arrow item. main.cpp only. Needs apply_dispenser_fire.py.
Run from the project root. --dry-run supported. Idempotent (marker REDSTONE_DISPENSER_ARROWS).
Backup: main.cpp.before_dispenser_arrows"""
import sys
from pathlib import Path

MARK = "REDSTONE_DISPENSER_ARROWS"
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

CODE = f'''                if (!shot.dropper && source.isCraftItem() && source.craftItem == CraftItem::Arrow) {{   // {MARK}
                    const float arrowSpeed = 20.0f;
                    const Vec3 arrowOrigin{{static_cast<float>(shot.position.x) + 0.5f + static_cast<float>(dirX) * 0.7f,
                                           static_cast<float>(shot.position.y) + 0.5f + static_cast<float>(dirY) * 0.7f,
                                           static_cast<float>(shot.position.z) + 0.5f + static_cast<float>(dirZ) * 0.7f}};
                    const Vec3 arrowVelocity{{static_cast<float>(dirX) * arrowSpeed + (nextRandom() - 0.5f) * 1.2f,
                                             static_cast<float>(dirY) * arrowSpeed + (nextRandom() - 0.5f) * 1.2f,
                                             static_cast<float>(dirZ) * arrowSpeed + (nextRandom() - 0.5f) * 1.2f}};
                    entityManager.spawn(std::make_unique<Arrow>(arrowOrigin, arrowVelocity, true, 6.0f));
                    if (--source.count <= 0) source = ItemStack{{}};
                    const float hearX = arrowOrigin.x - player.position().x;
                    const float hearY = arrowOrigin.y - player.position().y;
                    const float hearZ = arrowOrigin.z - player.position().z;
                    if (hearX * hearX + hearY * hearY + hearZ * hearZ < 24.0f * 24.0f)
                        soundManager.playGlobalSound(MobSound::BowShoot);
                    continue;
                }}
'''
new = text.replace(anchor, CODE + anchor, 1)
if DRY:
    print(f"{MARK}: dry run OK - would patch {path}")
    sys.exit(0)
bk = path.with_name(path.name + ".before_dispenser_arrows")
if not bk.exists():
    bk.write_bytes(path.read_bytes())
path.write_text(new, encoding="utf-8")
print(f"{MARK}: patched {path}. Now run cbuild.")
