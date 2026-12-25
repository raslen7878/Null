#!/usr/bin/env python3
"""Creepers run away from ocelots (vanilla AvoidEntityGoal: 6 blocks, speed 1.0 / 1.2).
While the fuse is burning the creeper stays put, like vanilla (the swell goal wins).
Run from the project root, after apply_ocelot.py."""
import pathlib
import re
import shutil
import sys

MARK = "CREEPER_FEAR"
CREEPER_HPP = pathlib.Path("src/entities/mobs/hostile/creeper/Creeper.hpp")
CREEPER_CPP = pathlib.Path("src/entities/mobs/hostile/creeper/Creeper.cpp")
MANAGER = pathlib.Path("src/entities/core/EntityManager.cpp")
ENTITY = pathlib.Path("src/entities/core/Entity.hpp")

PUBLIC = """    // CREEPER_FEAR: set by EntityManager every frame: an ocelot is close, run from it.
    void setFearSource(bool afraidNow, Vec3 from) {
        afraid = afraidNow;
        fearFrom = from;
    }

"""

PRIVATE = """    bool afraid{false}; // CREEPER_FEAR
    Vec3 fearFrom{0.0f, 0.0f, 0.0f};
"""

METHOD = """// CREEPER_FEAR: runs away from an ocelot, unless the fuse is burning (vanilla: the swell
// goal has priority over the avoid goal).
void Creeper::beforePhysics(float deltaTime) {
    if (!afraid || dying || dead || exploded || swellDir > 0)
        return;
    float dx = position.x - fearFrom.x;
    float dz = position.z - fearFrom.z;
    float length = std::sqrt(dx * dx + dz * dz);
    if (length < 0.01f) {
        dx = 1.0f;
        dz = 0.0f;
        length = 1.0f;
    }
    dx /= length;
    dz /= length;
    const float speed = length < 3.0f ? ChaseSpeed * 1.2f : ChaseSpeed; // sprints when it is close
    velocity.x = dx * speed;
    velocity.z = dz * speed;
    if (grounded && collidedHorizontally)
        velocity.y = JumpSpeed;
    float difference = std::atan2(dx, dz) * 57.29577951f - yaw;
    while (difference > 180.0f)
        difference -= 360.0f;
    while (difference < -180.0f)
        difference += 360.0f;
    const float maxTurn = TurnSpeed * deltaTime;
    yaw += std::clamp(difference, -maxTurn, maxTurn);
}

"""

FEAR = """// CREEPER_FEAR: creepers keep away from ocelots within 6 blocks.
void updateCreeperFear(const std::vector<std::unique_ptr<Entity>>& list) {
    constexpr float FearRange = 6.0f;
    for (const auto& entity : list) {
        if (entity->mobType() != MobType::Creeper) continue;
        Entity* nearest = nullptr;
        float best = FearRange * FearRange;
        if (!entity->dying && !entity->dead) {
            for (const auto& other : list) {
                if (other->mobType() != MobType::Ocelot || other->dying || other->dead) continue;
                const float dx = other->position.x - entity->position.x;
                const float dz = other->position.z - entity->position.z;
                const float distance = dx * dx + dz * dz;
                if (distance < best) {
                    best = distance;
                    nearest = other.get();
                }
            }
        }
        static_cast<Creeper*>(entity.get())
            ->setFearSource(nearest != nullptr,
                            nearest != nullptr ? nearest->position : Vec3{0.0f, 0.0f, 0.0f});
    }
}
"""


def main():
    paths = {"hpp": CREEPER_HPP, "cpp": CREEPER_CPP, "manager": MANAGER, "entity": ENTITY}
    texts, crlf = {}, {}
    for key, path in paths.items():
        if not path.is_file():
            sys.exit(f"Missing {path}: run this from the project root.")
        raw = path.read_bytes().decode("utf-8")
        crlf[key] = "\r\n" in raw
        texts[key] = raw.replace("\r\n", "\n")
    if any(MARK in t for t in texts.values()):
        print("Already applied, nothing to do.")
        return
    if "Ocelot," not in texts["entity"]:
        sys.exit("Run apply_ocelot.py first (MobType::Ocelot is missing).")

    def sub_one(key, pattern, repl):
        texts[key], n = re.subn(pattern, repl, texts[key])
        if n != 1:
            sys.exit(f"Cannot patch {paths[key]}: {pattern!r} matched {n} times. Nothing was changed.")

    sub_one("hpp", r"class Creeper : public Mob \{\n  public:\n", lambda m: m.group(0) + PUBLIC)
    sub_one("hpp", r"    void whileDying\(float deltaTime\) override;\n",
            lambda m: m.group(0) + "    void beforePhysics(float deltaTime) override; // CREEPER_FEAR\n")
    sub_one("hpp", r"    bool explosionTaken\{false\};\n", lambda m: m.group(0) + PRIVATE)
    sub_one("cpp", r"void Creeper::afterPhysics\(float deltaTime\) \{\n", lambda m: METHOD + m.group(0))
    sub_one("manager", r'#include "entities/mobs/hostile/slime/Slime\.hpp"[^\n]*\n',
            lambda m: m.group(0) + '#include "entities/mobs/hostile/creeper/Creeper.hpp" // CREEPER_FEAR\n')
    sub_one("manager", r"\n\}( // namespace)?\n\nEntity\* EntityManager::spawn", lambda m: "\n" + FEAR + m.group(0)[1:])
    sub_one("manager", r"[ \t]*updateFoxHunting\(list\);[^\n]*\n",
            lambda m: m.group(0) + "    updateCreeperFear(list);   // CREEPER_FEAR\n")

    for key, path in paths.items():
        if key == "entity":
            continue
        shutil.copy2(path, str(path) + ".bak_creeper_fear")
        text = texts[key].replace("\n", "\r\n") if crlf[key] else texts[key]
        path.write_bytes(text.encode("utf-8"))
        print("patched", path)


if __name__ == "__main__":
    main()
