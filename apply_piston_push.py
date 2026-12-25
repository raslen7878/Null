#!/usr/bin/env python3
"""REDSTONE_PISTON_PUSH: an extending piston throws the entities (player, mobs, dropped items) that stand in the
cells of its head and of the blocks it pushes, in the direction of the piston.
 * redstone PistonEvent gets `facing` and `pushed` (number of cells the head + pushed blocks cover).
 * main.cpp: for every extend event: player.addImpulse, mob velocity, DroppedItems::pushInBox.
 * DroppedItems.hpp/.cpp: new pushInBox(min, max, velocity).
Needs apply_piston_sound.py (event queue) and apply_lava_mobs.py (DroppedItems::burnInLava anchor).
Run from the project root. --dry-run supported. Idempotent (marker REDSTONE_PISTON_PUSH).
Backups: *.before_piston_push"""
import sys
from pathlib import Path

MARK = "REDSTONE_PISTON_PUSH"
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
    if "REDSTONE_PISTON_SOUND" not in t:
        raise ValueError("apply_piston_sound.py has not been applied")
    return rep(t, "struct PistonEvent {\n    BlockPosition position;\n    bool extend{false};\n};",
               "struct PistonEvent {\n    BlockPosition position;\n    bool extend{false};\n"
               f"    int facing{{0}};   // {MARK}: 0 down 1 up 2 north 3 south 4 west 5 east\n"
               "    int pushed{0};    // cells covered by the head and the pushed blocks\n};", "PistonEvent")


def t_rcpp(t):
    t = rep(t, "pistonEvents.push_back({position, true});",
            "pistonEvents.push_back({position, true, facing, static_cast<int>(line.size()) + 1});", "extend push")
    t = rep(t, "pistonEvents.push_back({position, false});",
            "pistonEvents.push_back({position, false, facing, 0});", "retract push")
    return t + f"\n// {MARK}\n"


MAIN_OLD = ("                    soundManager.playPiston(pistonEvent.extend, 1.0f - distance / 32.0f);\n"
            "            }\n")
MAIN_NEW = ("                    soundManager.playPiston(pistonEvent.extend, 1.0f - distance / 32.0f);\n"
            f"                if (pistonEvent.extend && pistonEvent.pushed > 0) {{   // {MARK}\n"
            "                    static constexpr int pushX[6] = {0, 0, 0, 0, -1, 1};\n"
            "                    static constexpr int pushY[6] = {-1, 1, 0, 0, 0, 0};\n"
            "                    static constexpr int pushZ[6] = {0, 0, -1, 1, 0, 0};\n"
            "                    const int f = pistonEvent.facing % 6;\n"
            "                    const int last = pistonEvent.pushed;\n"
            "                    const float cellX0 = static_cast<float>(pistonEvent.position.x + pushX[f]);\n"
            "                    const float cellY0 = static_cast<float>(pistonEvent.position.y + pushY[f]);\n"
            "                    const float cellZ0 = static_cast<float>(pistonEvent.position.z + pushZ[f]);\n"
            "                    const float cellX1 = static_cast<float>(pistonEvent.position.x + pushX[f] * last);\n"
            "                    const float cellY1 = static_cast<float>(pistonEvent.position.y + pushY[f] * last);\n"
            "                    const float cellZ1 = static_cast<float>(pistonEvent.position.z + pushZ[f] * last);\n"
            "                    const float boxMinX = std::min(cellX0, cellX1);\n"
            "                    const float boxMinY = std::min(cellY0, cellY1);\n"
            "                    const float boxMinZ = std::min(cellZ0, cellZ1);\n"
            "                    const float boxMaxX = std::max(cellX0, cellX1) + 1.0f;\n"
            "                    const float boxMaxY = std::max(cellY0, cellY1) + 1.0f + (pushY[f] > 0 ? 0.15f : 0.0f);\n"
            "                    const float boxMaxZ = std::max(cellZ0, cellZ1) + 1.0f;\n"
            "                    const auto inside = [&](Vec3 feet, float height) {\n"
            "                        return feet.x > boxMinX - 0.3f && feet.x < boxMaxX + 0.3f\n"
            "                            && feet.z > boxMinZ - 0.3f && feet.z < boxMaxZ + 0.3f\n"
            "                            && feet.y < boxMaxY && feet.y + height > boxMinY;\n"
            "                    };\n"
            "                    const Vec3 push{static_cast<float>(pushX[f]) * 7.0f,\n"
            "                                    pushY[f] > 0 ? 8.0f : 0.0f,\n"
            "                                    static_cast<float>(pushZ[f]) * 7.0f};\n"
            "                    if (inside(player.position(), 1.8f)) player.addImpulse(push);\n"
            "                    for (const auto& mob : entityManager.entities()) {\n"
            "                        if (mob->dying || mob->dead || !inside(mob->position, mob->height)) continue;\n"
            "                        mob->velocity.x += push.x;\n"
            "                        mob->velocity.z += push.z;\n"
            "                        if (push.y > 0.0f) mob->velocity.y = std::max(mob->velocity.y, push.y);\n"
            "                    }\n"
            "                    droppedItems.pushInBox({boxMinX - 0.3f, boxMinY, boxMinZ - 0.3f},\n"
            "                                           {boxMaxX + 0.3f, boxMaxY, boxMaxZ + 0.3f},\n"
            "                                           {push.x * 0.8f, push.y > 0.0f ? 6.0f : 1.5f, push.z * 0.8f});\n"
            "                }\n"
            "            }\n")


def t_main(t):
    if "REDSTONE_PISTON_SOUND" not in t:
        raise ValueError("apply_piston_sound.py has not been applied")
    return rep(t, MAIN_OLD, MAIN_NEW, "main.cpp piston loop")


def t_dhpp(t):
    return rep(t, "    void burnInLava(const World& world);   // LAVA_MOBS\n",
               "    void burnInLava(const World& world);   // LAVA_MOBS\n"
               f"    // {MARK}: gives every item inside the box (min..max) an extra velocity.\n"
               "    void pushInBox(Vec3 boxMin, Vec3 boxMax, Vec3 velocityChange);\n", "DroppedItems.hpp")


def t_dcpp(t):
    return rep(t, "void DroppedItems::burnInLava(const World& world) {",
               f"// {MARK}\n"
               "void DroppedItems::pushInBox(Vec3 boxMin, Vec3 boxMax, Vec3 velocityChange) {\n"
               "    for (DroppedItem& item : dropped) {\n"
               "        if (item.projectile || item.netherDimension) continue;\n"
               "        if (item.position.x < boxMin.x || item.position.x > boxMax.x\n"
               "            || item.position.y < boxMin.y || item.position.y > boxMax.y\n"
               "            || item.position.z < boxMin.z || item.position.z > boxMax.z) continue;\n"
               "        item.velocity.x += velocityChange.x;\n"
               "        item.velocity.y = std::max(item.velocity.y, velocityChange.y);\n"
               "        item.velocity.z += velocityChange.z;\n"
               "        item.grounded = false;\n"
               "    }\n}\n\n"
               "void DroppedItems::burnInLava(const World& world) {", "DroppedItems.cpp")


def main():
    plan = [(locate("Redstone.hpp", "redstone"), t_rhpp), (locate("Redstone.cpp", "redstone"), t_rcpp),
            (locate("main.cpp", "src"), t_main), (locate("DroppedItems.hpp", "src"), t_dhpp),
            (locate("DroppedItems.cpp", "src"), t_dcpp)]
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
        print(f"{MARK}: already applied, nothing to do.")
        return
    if done:
        die("Partly applied already - restore the *.before_piston_push files first.")
    for path, text in new.items():
        print(f"{'would change' if DRY else 'changed'}: {path}")
        if not DRY:
            bk = path.with_name(path.name + ".before_piston_push")
            if not bk.exists():
                bk.write_bytes(path.read_bytes())
            path.write_text(text, encoding="utf-8")
    print(f"{MARK}: {'dry run only' if DRY else 'done'}. Rebuild with cbuild.")


main()
