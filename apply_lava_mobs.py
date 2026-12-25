#!/usr/bin/env python3
"""LAVA_MOBS: lava affects mobs and dropped items in the overworld.
 1. Mobs standing in lava take 4 damage every 0.5 s, are pushed up (they float) and are slowed down.
    Not affected: Fish, Squid, Tadpole, Frogspawn, Nautilus, LlamaSpit.
 2. Dropped items (not snowballs, not Nether ones) that touch lava are destroyed.
Edits: src/main.cpp, src/DroppedItems.hpp, src/DroppedItems.cpp.
Run from the project root. Options: --dry-run. Idempotent (marker LAVA_MOBS). Backups: *.before_lava_mobs"""
import sys
from pathlib import Path

MARK = "LAVA_MOBS"
BACKUP = ".before_lava_mobs"
DRY = "--dry-run" in sys.argv


def find_root():
    for c in (Path.cwd(), Path(__file__).resolve().parent):
        if (c / "src" / "main.cpp").exists():
            return c
    sys.exit(f"{MARK}: nothing changed. src/main.cpp not found - run from the project root.")


def once(t, anchor, label):
    n = t.count(anchor)
    if n != 1:
        raise ValueError(f"{label}: anchor found {n} times (expected 1): {anchor[:90]!r}")


def after(t, anchor, add, label):
    once(t, anchor, label)
    return t.replace(anchor, anchor + add, 1)


def t_main(t):
    t = after(t, "        entityManager.update(world, player.position(), deltaTime);\n", f"""        // {MARK}: mobs in lava burn (4 damage / 0.5 s), float and are slowed down.
        {{
            static float mobLavaCooldown = 0.0f;
            mobLavaCooldown -= deltaTime;
            const bool mobLavaTick = mobLavaCooldown <= 0.0f;
            if (mobLavaTick) mobLavaCooldown = 0.5f;
            const auto lavaAt = [&](float x, float y, float z) {{
                Block cell = Block::Air;
                return world.tryGetBlockAtWorld(static_cast<int>(std::floor(x)),
                                                static_cast<int>(std::floor(y)),
                                                static_cast<int>(std::floor(z)), cell)
                    && isAnyLava(cell);
            }};
            for (const auto& mob : entityManager.entities()) {{
                if (mob->dying || mob->dead) continue;
                const MobType lavaMobType = mob->mobType();
                if (lavaMobType == MobType::Fish || lavaMobType == MobType::Squid
                    || lavaMobType == MobType::Tadpole || lavaMobType == MobType::Frogspawn
                    || lavaMobType == MobType::Nautilus || lavaMobType == MobType::LlamaSpit) {{
                    continue;
                }}
                const Vec3 p = mob->position;
                const bool inMobLava = lavaAt(p.x, p.y + 0.05f, p.z)
                    || lavaAt(p.x, p.y + mob->height * 0.5f, p.z);
                if (!inMobLava) continue;
                mob->velocity.y = std::max(mob->velocity.y, 1.6f);
                mob->velocity.x *= 0.5f;
                mob->velocity.z *= 0.5f;
                if (mobLavaTick) mob->hurt(4.0f, Vec3{{0.0f, 0.0f, 0.0f}});
            }}
        }}
""", "main.cpp entityManager.update")
    t = after(t, "        if (droppedItems.update(world, inventory, player.position(), deltaTime)) {\n"
                 "            soundManager.playGlobalSound(MobSound::ItemPickup);\n        }\n",
              f"        droppedItems.burnInLava(world);   // {MARK}\n", "main.cpp droppedItems.update")
    return t


def t_hpp(t):
    return after(t, "    void removeLast();\n",
                 f"    void burnInLava(const World& world);   // {MARK}\n", "DroppedItems.hpp removeLast")


def t_cpp(t):
    anchor = "bool DroppedItems::update(const World& world, Inventory& inventory,"
    once(t, anchor, "DroppedItems.cpp update")
    add = f"""// {MARK}: dropped items that touch lava are destroyed.
void DroppedItems::burnInLava(const World& world) {{
    for (std::size_t index = 0; index < dropped.size();) {{
        const DroppedItem& item = dropped[index];
        Block cell = Block::Air;
        if (!item.netherDimension && !item.projectile
            && world.tryGetBlockAtWorld(static_cast<int>(std::floor(item.position.x)),
                                        static_cast<int>(std::floor(item.position.y)),
                                        static_cast<int>(std::floor(item.position.z)), cell)
            && isAnyLava(cell)) {{
            dropped.erase(dropped.begin() + static_cast<std::ptrdiff_t>(index));
        }} else {{
            ++index;
        }}
    }}
}}

"""
    return t.replace(anchor, add + anchor, 1)


def main():
    root = find_root()
    plan = [(root / "src/main.cpp", t_main), (root / "src/DroppedItems.hpp", t_hpp),
            (root / "src/DroppedItems.cpp", t_cpp)]
    new = {}
    done = 0
    for path, fn in plan:
        if not path.exists():
            sys.exit(f"{MARK}: nothing changed. {path} not found.")
        text = path.read_text(encoding="utf-8")
        if MARK in text:
            done += 1
            continue
        try:
            new[path] = fn(text)
        except ValueError as e:
            sys.exit(f"{MARK}: nothing changed. {path.name}: {e}")
    if done == len(plan):
        print(f"{MARK}: already applied, nothing to do.")
        return
    if done:
        sys.exit(f"{MARK}: nothing changed. Partly applied already - restore the *{BACKUP} files first.")
    for path, text in new.items():
        print(f"{'would change' if DRY else 'changed'}: {path.relative_to(root)}")
        if not DRY:
            bk = path.with_name(path.name + BACKUP)
            if not bk.exists():
                bk.write_bytes(path.read_bytes())
            path.write_text(text, encoding="utf-8")
    print(f"{MARK}: {'dry run only' if DRY else 'done'}. Rebuild with cbuild.")


main()
