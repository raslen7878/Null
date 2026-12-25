#!/usr/bin/env python3
"""REDSTONE_DROWNED (stage 1): real Drowned.
 * Natural spawn in water at least 3 blocks deep, 16-32 blocks from the player, up to 3 at a time,
   not closer than 8 blocks to another zombie.
 * Swims at full speed (the mob framework halves every mob's speed in water; the Drowned undoes it).
 * Needs Zombie.hpp / Zombie.cpp / main.cpp. Stage 2 (trident) comes separately.
Run from the project root:  python3 apply_drowned.py [--dry-run]
Backups: *.before_drowned. Writes nothing unless every anchor is found."""
import re
import sys
from pathlib import Path

MARK = "REDSTONE_DROWNED"
DRY = "--dry-run" in sys.argv


def die(msg):
    print(f"{MARK}: nothing changed. {msg}")
    sys.exit(1)


def find(name):
    hits = [p for p in (Path.cwd() / "src").rglob(name) if ".before" not in p.name]
    if len(hits) != 1:
        die(f"{name} found {len(hits)} times under src/ (expected 1). Run from the project root.")
    return hits[0]


hpp, cpp, main = find("Zombie.hpp"), find("Zombie.cpp"), find("main.cpp")
h, c, m = (p.read_text(encoding="utf-8") for p in (hpp, cpp, main))
if MARK in h or MARK in c or MARK in m:
    print(f"{MARK}: already applied.")
    sys.exit(0)


def once(text, anchor, label, where):
    n = text.count(anchor)
    if n != 1:
        die(f"anchor '{label}' found {n} times in {where} (expected 1).")


# ---- Zombie.hpp ----
a1 = "    void updateSunExposure(const World& world, bool daytime, float deltaTime);\n"
a2 = "    void frameStart(World& world, float deltaTime) override;\n"
once(h, a1, "updateSunExposure", "Zombie.hpp")
once(h, a2, "frameStart", "Zombie.hpp")
h2 = h.replace(a1, a1 + f"    bool isDrowned() const {{ // {MARK}\n"
               "        return skin == ZombieModel::Skin::Drowned;\n    }\n")
h2 = h2.replace(a2, a2 + f"    void beforePhysics(float deltaTime) override; // {MARK}\n")

# ---- Zombie.cpp ----
a3 = "void Zombie::draw(GLuint shaderProgram) const {\n"
once(c, a3, "Zombie::draw", "Zombie.cpp")
FN = f'''// {MARK}: the mob framework halves every mob's speed in water; a drowned swims at full speed.
void Zombie::beforePhysics(float deltaTime) {{
    (void)deltaTime;
    if (skin == ZombieModel::Skin::Drowned && isInWater() && isMoving()) {{
        velocity.x *= 2.0f;
        velocity.z *= 2.0f;
    }}
}}

'''
c2 = c.replace(a3, FN + a3)

# ---- main.cpp ----
pat = r"^([ \t]*)// SKELETON: natural spawn at night \(like the zombie\)"
found = list(re.finditer(pat, m, re.M))
if len(found) != 1:
    die(f"anchor 'skeleton spawn comment' found {len(found)} times in main.cpp (expected 1).")
i = found[0].group(1)
SPAWN = f'''{i}// {MARK}: drowned spawn in water at least 3 blocks deep, up to 3 at a time.
{i}static float drownedSpawnTimer = 12.0f;
{i}drownedSpawnTimer -= deltaTime;
{i}if (drownedSpawnTimer <= 0.0f) {{
{i}    drownedSpawnTimer = 12.0f;
{i}    int drownedCount = 0;
{i}    for (const auto& entity : entityManager.entities()) {{
{i}        if (entity->mobType() == MobType::Zombie &&
{i}            static_cast<Zombie*>(entity.get())->isDrowned()) {{
{i}            ++drownedCount;
{i}        }}
{i}    }}
{i}    if (drownedCount < 3) {{
{i}        std::uniform_real_distribution<float> drownedAngle(0.0f, 6.28318530718f);
{i}        std::uniform_real_distribution<float> drownedDistance(16.0f, 32.0f);
{i}        const Vec3 drownedPlayer = player.position();
{i}        for (int attempt = 0; attempt < 24; ++attempt) {{
{i}            const float angle = drownedAngle(naturalMobSpawnRandom);
{i}            const float distance = drownedDistance(naturalMobSpawnRandom);
{i}            const int x = static_cast<int>(std::floor(drownedPlayer.x + std::cos(angle) * distance));
{i}            const int z = static_cast<int>(std::floor(drownedPlayer.z + std::sin(angle) * distance));
{i}            if (!world.isChunkLoadedAt(x, z))
{i}                continue;
{i}            const int surface = world.terrainHeightAt(x, z);
{i}            bool deepWater = true;
{i}            for (int blockY = surface + 1; blockY <= surface + 3; ++blockY) {{
{i}                Block block = Block::Air;
{i}                if (!world.tryGetBlockAtWorld(x, blockY, z, block) || !isWaterBlock(block)) {{
{i}                    deepWater = false;
{i}                    break;
{i}                }}
{i}            }}
{i}            if (!deepWater)
{i}                continue;
{i}            bool crowded = false;
{i}            for (const auto& entity : entityManager.entities()) {{
{i}                if (entity->mobType() != MobType::Zombie)
{i}                    continue;
{i}                const float dx = entity->position.x - (static_cast<float>(x) + 0.5f);
{i}                const float dz = entity->position.z - (static_cast<float>(z) + 0.5f);
{i}                if (dx * dx + dz * dz < 64.0f) {{
{i}                    crowded = true;
{i}                    break;
{i}                }}
{i}            }}
{i}            if (crowded)
{i}                continue;
{i}            entityManager.spawn(std::make_unique<Zombie>(
{i}                Vec3{{static_cast<float>(x) + 0.5f, static_cast<float>(surface) + 1.1f,
{i}                     static_cast<float>(z) + 0.5f}},
{i}                ZombieModel::Skin::Drowned));
{i}            break;
{i}        }}
{i}    }}
{i}}}
'''
m2 = m[:found[0].start()] + SPAWN + m[found[0].start():]

if DRY:
    print(f"{MARK}: dry-run OK.")
    sys.exit(0)
for p, old, new in ((hpp, h, h2), (cpp, c, c2), (main, m, m2)):
    (p.parent / (p.name + ".before_drowned")).write_text(old, encoding="utf-8")
    p.write_text(new, encoding="utf-8")
print(f"{MARK}: done. Next: cbuild")
