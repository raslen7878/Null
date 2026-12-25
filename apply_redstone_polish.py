#!/usr/bin/env python3
"""REDSTONE_POLISH: slower breaking + flat daylight-sensor icon.
 * Tools.cpp: Observer = hardness 3.5 (pickaxe), Note block 0.8 and Daylight sensor 0.2 (axe), Target 0.5 (by hand).
   They no longer break instantly and the right tool is faster. (The daylight sensor was "0" because it is a plant block.)
 * InventoryUI.cpp: the Daylight sensor icon is a flat slab (6/16 high) like the trapdoor icon, not a cube.
 * HandRenderer.hpp: the held Daylight sensor is a thin slab too.
Needs apply_observer_target.py (it uses isObserver). Run from the project root. --dry-run supported.
Idempotent (marker REDSTONE_POLISH). Backups: *.before_polish"""
import sys
from pathlib import Path

MARK = "REDSTONE_POLISH"
DRY = "--dry-run" in sys.argv


def die(msg):
    sys.exit(f"{MARK}: nothing changed. {msg}")


def locate(name):
    hits = [h for h in Path.cwd().rglob(name)
            if not any(p.startswith("build") for p in h.parts) and ".git" not in h.parts
            and ".before" not in h.name and "nether" not in h.parts and h.parent.name == "src"]
    if len(hits) != 1:
        die(f"{name}: {len(hits)} candidates (expected 1) - run from the project root.")
    return hits[0]


def rep(t, old, new, label):
    n = t.count(old)
    if n != 1:
        raise ValueError(f"{label}: anchor found {n} times (expected 1): {old.strip()[:80]!r}")
    return t.replace(old, new, 1)


def t_tools(t):
    t = rep(t, "    if (isComposterBlock(block)) return BlockCategory::Wood;   // COMPOSTER\n",
            "    if (isComposterBlock(block)) return BlockCategory::Wood;   // COMPOSTER\n"
            f"    // {MARK}: observer = pickaxe, note block / daylight sensor = axe, target = by hand\n"
            "    if (redstone::isObserver(block)) return BlockCategory::Stone;\n"
            "    if (redstone::isNoteBlock(block) || redstone::isDaylightSensor(block)) return BlockCategory::Wood;\n",
            "category")
    t = rep(t, "    block = shapedBaseBlock(block);   // SHAPED_BLOCKS\n"
               "    if (block == Block::Air || isPlantBlock(block) || block == Block::SnowLayer) return 0.0f;\n",
            f"    // {MARK}: these must come before the plant check (the daylight sensor is a plant block)\n"
            "    if (redstone::isObserver(block)) return 3.5f;\n"
            "    if (redstone::isNoteBlock(block)) return 0.8f;\n"
            "    if (redstone::isDaylightSensor(block)) return 0.2f;\n"
            "    if (redstone::isTargetBlock(block)) return 0.5f;\n"
            "    block = shapedBaseBlock(block);   // SHAPED_BLOCKS\n"
            "    if (block == Block::Air || isPlantBlock(block) || block == Block::SnowLayer) return 0.0f;\n",
            "hardness")
    return t


def t_ui(t):
    t = rep(t, "    if (isOakTrapdoorBlock(block)) {   // DOOR_ITEMS: a thin slab, 3/16 of a block high\n"
               "        constexpr float slab = 0.1875f;\n",
            f"    if (isOakTrapdoorBlock(block) || redstone::isDaylightSensor(block)) {{   // DOOR_ITEMS / {MARK}: a thin slab\n"
            "        const float slab = redstone::isDaylightSensor(block) ? 0.375f : 0.1875f;\n", "icon")
    t = rep(t, "        const Uv topUv{r.u0, r.vTop, r.u1, r.vBottom};\n        const Uv sideUv{r.u0, r.vTop, r.u1, r.vTop + (r.vBottom - r.vTop) * slab};\n",
            "        const AtlasUvRect rTop = TextureAtlasLayout::blockTileUv(\n"
            "            static_cast<int>(Chunk::textureForBlock(block, 2)));   // the top has its own picture\n"
            "        const Uv topUv{rTop.u0, rTop.vTop, rTop.u1, rTop.vBottom};\n"
            "        const Uv sideUv{r.u0, r.vTop, r.u1, r.vTop + (r.vBottom - r.vTop) * slab};\n", "icon top")
    return t


def t_hand(t):
    return rep(t, "        const bool slab = isOakTrapdoorBlock(block);\n"
                  "        const float height = slab ? 0.1875f : 1.0f;\n",
               f"        const bool slab = isOakTrapdoorBlock(block) || redstone::isDaylightSensor(block);   // {MARK}\n"
               "        const float height = redstone::isDaylightSensor(block) ? 0.375f : slab ? 0.1875f : 1.0f;\n", "hand")


def main():
    plan = [(locate("Tools.cpp"), t_tools), (locate("InventoryUI.cpp"), t_ui), (locate("HandRenderer.hpp"), t_hand)]
    st = [h for h in Path.cwd().rglob("BlockStates.hpp") if ".before" not in h.name and h.parent.name == "redstone"]
    if len(st) != 1 or "isObserver" not in st[0].read_text(encoding="utf-8"):
        die("apply_observer_target.py was not applied.")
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
        die("Partly applied already - restore the *.before_polish files first.")
    for path, text in new.items():
        print(f"{'would change' if DRY else 'changed'}: {path}")
        if not DRY:
            bk = path.with_name(path.name + ".before_polish")
            if not bk.exists():
                bk.write_bytes(path.read_bytes())
            path.write_text(text, encoding="utf-8")
    print(f"{MARK}: {'dry run only' if DRY else 'done'}. Rebuild.")


main()
