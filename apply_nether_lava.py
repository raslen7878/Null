#!/usr/bin/env python3
"""NETHER_LAVA: the Nether's lava uses the overworld lava rules (damage side).
 - the player in Nether lava takes 4 damage every 0.5 s and burns for 12 s (1 damage / s) unless fire immune
 - dropped items (Nether ones) that touch Nether lava are destroyed
Adds an optional last parameter `sharedLavaTick` to nether::runGame (works after apply_nether_hand/drops/place).
Edits: src/main.cpp, src/DroppedItems.hpp/.cpp, NetherGame.hpp/.cpp.
Run from the project root. Options: --dry-run. Idempotent (marker NETHER_LAVA). Backups: *.before_nether_lava"""
import sys
from pathlib import Path

MARK = "NETHER_LAVA"
BACKUP = ".before_nether_lava"
DRY = "--dry-run" in sys.argv
TYPE = "const std::function<void(bool, float,\n                const std::function<bool(float, float, float)>&)>&"


def die(msg):
    sys.exit(f"{MARK}: nothing changed. {msg}")


def find_root():
    for c in (Path.cwd(), Path(__file__).resolve().parent):
        if (c / "src" / "main.cpp").exists():
            return c
    die("src/main.cpp not found - run from the project root.")


def locate(root, name):
    hits = [h for h in root.rglob(name)
            if not any(p.startswith("build") for p in h.parts) and ".git" not in h.parts
            and ".before" not in h.name]
    if len(hits) != 1:
        die(f"{name}: {len(hits)} candidates (expected 1).")
    return hits[0]


def once(t, anchor, label):
    n = t.count(anchor)
    if n != 1:
        raise ValueError(f"{label}: anchor found {n} times (expected 1): {anchor[:80]!r}")


def add_param(t, start, end, param, label):
    once(t, start, label)
    s = t.index(start)
    e = t.find(end, s)
    if e < 0:
        raise ValueError(f"{label}: end of the parameter list not found")
    return t[:e] + param + t[e:]


def t_main(t):
    call = "nether::runGame("
    once(t, call, "main.cpp runGame call")
    line_start = t.rfind("\n", 0, t.index(call)) + 1
    lam = f"""                // {MARK}: lava in the Nether hurts like lava in the overworld.
                const auto sharedLavaTick = [&](bool inLava, float delta,
                        const std::function<bool(float, float, float)>& lavaAt) {{
                    static float netherLavaCooldown = 0.0f;
                    static float netherBurnCooldown = 0.0f;
                    netherLavaCooldown = std::max(0.0f, netherLavaCooldown - delta);
                    netherBurnCooldown = std::max(0.0f, netherBurnCooldown - delta);
                    if (statusEffects.fireImmune()) {{
                        fireBurnTimer = 0.0f;
                    }} else {{
                        if (inLava) {{
                            fireBurnTimer = std::max(fireBurnTimer, 12.0f);
                            if (netherLavaCooldown <= 0.0f) {{
                                netherLavaCooldown = 0.5f;
                                if (survival.damage(4.0f, inventory)) {{
                                    soundManager.playGlobalSound(MobSound::PlayerHurt, 0.55f);
                                }}
                            }}
                        }}
                        if (fireBurnTimer > 0.0f) {{
                            fireBurnTimer -= delta;
                            if (netherBurnCooldown <= 0.0f) {{
                                netherBurnCooldown = 1.0f;
                                if (survival.damage(1.0f, inventory)) {{
                                    soundManager.playGlobalSound(MobSound::PlayerHurt);
                                }}
                            }}
                        }}
                    }}
                    droppedItems.burnInLavaNether([&](Vec3 p) {{ return lavaAt(p.x, p.y, p.z); }});
                }};
"""
    t = t[:line_start] + lam + t[line_start:]
    s = t.index(call)
    e = t.find(");", s)
    if e < 0:
        raise ValueError("main.cpp: end of the runGame call not found")
    return t[:e] + ",\n                    sharedLavaTick" + t[e:]


def t_dropped_hpp(t):
    anchor = "    void removeLast();\n"
    once(t, anchor, "DroppedItems.hpp removeLast")
    return t.replace(anchor, anchor + f"    void burnInLavaNether(const std::function<bool(Vec3)>& inLava);   // {MARK}\n", 1)


def t_dropped_cpp(t):
    anchor = "bool DroppedItems::update(const World& world, Inventory& inventory,"
    once(t, anchor, "DroppedItems.cpp update")
    add = f"""// {MARK}: Nether items that touch lava are destroyed.
void DroppedItems::burnInLavaNether(const std::function<bool(Vec3)>& inLava) {{
    for (std::size_t index = 0; index < dropped.size();) {{
        const DroppedItem& item = dropped[index];
        if (item.netherDimension && !item.projectile && inLava(item.position)) {{
            dropped.erase(dropped.begin() + static_cast<std::ptrdiff_t>(index));
        }} else {{
            ++index;
        }}
    }}
}}

"""
    return t.replace(anchor, add + anchor, 1)


def t_nether_hpp(t):
    return add_param(t, "int runGame(", ");", f",\n            // {MARK}\n            {TYPE} sharedLavaTick = {{}}", "NetherGame.hpp")


def t_nether_cpp(t):
    t = add_param(t, "int nether::runGame(", ") {", f",\n                    {TYPE} sharedLavaTick", "NetherGame.cpp signature")
    anchor = "        player.update(input, deltaTime, application.yaw, solidAt, inLiquid);\n"
    once(t, anchor, "NetherGame.cpp player.update")
    add = f"""        if (sharedLavaTick) {{   // {MARK}
            const auto lavaAtPoint = [&](float x, float y, float z) {{
                return nether::isLiquid(blockAt(chunks, static_cast<int>(std::floor(x)),
                                                static_cast<int>(std::floor(y)),
                                                static_cast<int>(std::floor(z))));
            }};
            const bool bodyInLava = inLiquid || lavaAtPoint(bodyPosition.x, bodyPosition.y + 0.05f,
                                                            bodyPosition.z);
            sharedLavaTick(bodyInLava, deltaTime, lavaAtPoint);
        }}
"""
    return t.replace(anchor, anchor + add, 1)


def main():
    root = find_root()
    plan = [(root / "src/main.cpp", t_main),
            (root / "src/DroppedItems.hpp", t_dropped_hpp),
            (root / "src/DroppedItems.cpp", t_dropped_cpp),
            (locate(root, "NetherGame.hpp"), t_nether_hpp),
            (locate(root, "NetherGame.cpp"), t_nether_cpp)]
    new, done = {}, 0
    for path, fn in plan:
        if not path.exists():
            die(f"{path} not found.")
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
        die(f"Partly applied already - restore the *{BACKUP} files first.")
    for path, text in new.items():
        print(f"{'would change' if DRY else 'changed'}: {path.relative_to(root)}")
        if not DRY:
            bk = path.with_name(path.name + BACKUP)
            if not bk.exists():
                bk.write_bytes(path.read_bytes())
            path.write_text(text, encoding="utf-8")
    print(f"{MARK}: {'dry run only' if DRY else 'done'}. Rebuild with cbuild.")


main()
