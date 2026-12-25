#!/usr/bin/env python3
"""Adds the panda (first version). Run from the project root."""
import pathlib
import re
import shutil
import sys

FILES = {
    'Panda.hpp': r'''#pragma once

#include "entities/ai/Wander.hpp"
#include "entities/core/Entity.hpp"

// PANDA: wanders, sits down to eat now and then, follows a player holding bamboo and
// runs away when hurt.
namespace PandaModel {
bool initialize();
void shutdown();
}

class Panda final : public Entity {
  public:
    explicit Panda(Vec3 feetPosition, bool baby = false);

    MobType mobType() const override {
        return MobType::Panda;
    }
    void update(World& world, Vec3 playerPosition, float deltaTime) override;
    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;

    void setPlayerHoldsBamboo(bool value) {
        holdsBamboo = value;
    }
    // Bamboo to drop, returned once after death.
    int takeBambooDrop() {
        const int value = bambooDrop;
        bambooDrop = 0;
        return value;
    }

  private:
    Wander wander;
    Vec3 fleeDirection{0.0f, 0.0f, 0.0f};
    float fleeTimer{0.0f};
    float sitTimer{0.0f};
    float nextSit{10.0f};
    float sitBlend{0.0f};
    float walkPhase{0.0f};
    float walkBlend{0.0f};
    float chewPhase{0.0f};
    int bambooDrop{0};
    bool holdsBamboo{false};
};
''',
    'Panda.cpp': r'''#include "entities/mobs/passive/panda/Panda.hpp"

#include "entities/core/EntityPhysics.hpp"
#include "entities/render/SkinModel.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <iostream>
#include <memory>
#include <random>
#include <vector>

namespace {

float randomRange(float low, float high) {
    static std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(low, high)(generator);
}

float wrapDegrees(float angle) {
    while (angle > 180.0f) angle -= 360.0f;
    while (angle < -180.0f) angle += 360.0f;
    return angle;
}

enum Part { Body, Head, Nose, LeftEar, RightEar, LeftHind, RightHind, LeftFront, RightFront, Count };
std::unique_ptr<SkinModel> model;

// Vanilla adult layout (64 x 64): y up, front = +z.
std::vector<ModelPart> makeParts() {
    const Vec3 head{0.0f, 12.5f, 17.0f};
    std::vector<ModelPart> p(Count);
    p[Body] = {{0.0f, 14.0f, 0.0f}, {-9.5f, -13.0f, -6.5f}, {9.5f, 13.0f, 6.5f}, 0, 25};
    p[Head] = {head, {-6.5f, -5.0f, -5.0f}, {6.5f, 5.0f, 4.0f}, 0, 6};
    p[Nose] = {head, {-3.5f, -5.0f, 4.0f}, {3.5f, 0.0f, 6.0f}, 45, 16};
    p[LeftEar] = {head, {3.5f, 4.0f, 0.0f}, {8.5f, 8.0f, 1.0f}, 52, 25};
    p[RightEar] = {head, {-8.5f, 4.0f, 0.0f}, {-3.5f, 8.0f, 1.0f}, 52, 25};
    const Vec3 lo{-3.0f, -9.0f, -3.0f}, hi{3.0f, 0.0f, 3.0f};
    p[LeftHind] = {{5.5f, 9.0f, -9.0f}, lo, hi, 40, 0};
    p[RightHind] = {{-5.5f, 9.0f, -9.0f}, lo, hi, 40, 0};
    p[LeftFront] = {{5.5f, 9.0f, 9.0f}, lo, hi, 40, 0};
    p[RightFront] = {{-5.5f, 9.0f, 9.0f}, lo, hi, 40, 0};
    return p;
}

} // namespace

namespace PandaModel {
bool initialize() {
    shutdown();
    model = std::make_unique<SkinModel>("assets/textures/entity/panda/panda.png", makeParts(),
                                        1.0f / 16.0f);
    if (!model->isValid()) {
        std::cerr << "Could not load panda skin\n";
        model.reset();
    }
    return model != nullptr;
}
void shutdown() {
    model.reset();
}
} // namespace PandaModel

Panda::Panda(Vec3 feetPosition, bool baby) : Entity(feetPosition, 1.3f, 1.25f, 20.0f) {
    if (baby) startAsBaby();
    yaw = randomRange(-180.0f, 180.0f);
    nextSit = randomRange(8.0f, 20.0f);
}

void Panda::onHurt(bool died) {
    sitTimer = 0.0f;
    if (died) {
        if (!isBaby()) bambooDrop = static_cast<int>(randomRange(0.0f, 2.99f));
        return;
    }
    const float angle = randomRange(0.0f, 6.2831853f);
    fleeDirection = {std::cos(angle), 0.0f, std::sin(angle)};
    fleeTimer = 4.0f;
}

void Panda::update(World& world, Vec3 playerPosition, float deltaTime) {
    const float dx = playerPosition.x - position.x;
    const float dz = playerPosition.z - position.z;
    const float distance = std::sqrt(dx * dx + dz * dz);
    if (distance > 100.0f) {
        dead = true;
        return;
    }
    if (dying) {
        velocity.x = velocity.z = 0.0f;
        EntityPhysics::step(world, *this, deltaTime);
        return;
    }
    advanceGrowth(deltaTime);
    fleeTimer = std::max(0.0f, fleeTimer - deltaTime);
    sitTimer = std::max(0.0f, sitTimer - deltaTime);

    Vec3 direction{0.0f, 0.0f, 0.0f};
    float speed = 0.9f;
    if (fleeTimer > 0.0f) {
        direction = fleeDirection;
        speed = 3.0f;
    } else if (holdsBamboo && distance < 10.0f) {
        sitTimer = 0.0f;
        if (distance > 2.5f) direction = {dx / distance, 0.0f, dz / distance};
        speed = 1.8f;
    } else if (sitTimer <= 0.0f) {
        nextSit -= deltaTime;
        if (nextSit <= 0.0f && grounded) {
            sitTimer = randomRange(6.0f, 14.0f);
            nextSit = randomRange(12.0f, 30.0f);
        } else {
            direction = wander.update(deltaTime);
        }
    }

    const bool moving = direction.x != 0.0f || direction.z != 0.0f;
    velocity.x = direction.x * speed;
    velocity.z = direction.z * speed;
    if (moving && grounded && collidedHorizontally) velocity.y = 8.5f;
    if (moving) {
        const float target = std::atan2(direction.x, direction.z) * 57.29577951f;
        const float maxTurn = 200.0f * deltaTime;
        yaw = wrapDegrees(yaw + std::clamp(wrapDegrees(target - yaw), -maxTurn, maxTurn));
        walkPhase += speed * deltaTime * 2.4f;
    }
    EntityPhysics::step(world, *this, deltaTime);

    const float blend = std::min(1.0f, 6.0f * deltaTime);
    walkBlend += ((moving ? 1.0f : 0.0f) - walkBlend) * blend;
    sitBlend += ((sitTimer > 0.0f ? 1.0f : 0.0f) - sitBlend) * blend;
    chewPhase += deltaTime * 9.0f;
}

void Panda::draw(GLuint shaderProgram) const {
    if (!model) return;
    const float progress = deathProgress();
    const float roll = -90.0f * std::sqrt(std::min(1.0f, progress * 1.6f));
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress) : hurtTimer / Entity::HurtDuration;
    const float s = sitBlend;
    const float swing = std::sin(walkPhase) * 30.0f * walkBlend;
    const float chew = std::sin(chewPhase) * 6.0f * s;

    std::array<float, Count> angles{};
    std::array<Vec3, Count> offsets{};   // skin pixels
    angles[Body] = 90.0f - 70.0f * s;    // lying on its belly -> sitting upright
    for (int part : {Head, Nose, LeftEar, RightEar}) {
        angles[part] = chew;
        offsets[part] = {0.0f, 15.5f * s, -12.0f * s};
    }
    angles[LeftHind] = swing * (1.0f - s) - 90.0f * s;
    angles[RightHind] = -swing * (1.0f - s) - 90.0f * s;
    angles[LeftFront] = -swing * (1.0f - s) - 60.0f * s;
    angles[RightFront] = swing * (1.0f - s) - 60.0f * s;
    offsets[LeftHind] = offsets[RightHind] = {0.0f, -6.0f * s, 7.0f * s};
    offsets[LeftFront] = offsets[RightFront] = {0.0f, 9.0f * s, -2.0f * s};

    const float scale = modelScale();
    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll, nullptr,
                nullptr, 0.0f, Vec3{0.0f, 0.0f, 0.0f}, Vec3{0.0f, 0.0f, 0.0f},
                Vec3{scale, scale, scale}, Vec3{1.0f, 0.1f, 0.1f}, offsets.data());
}
''',
}

MARK = "PANDA_V1"
DIR = "src/entities/mobs/passive/panda"
ENTITY = "src/entities/core/Entity.hpp"
BREED = "src/entities/core/Breeding.cpp"
MAIN = "src/main.cpp"

SPAWN = """        // PANDA_V1: follow bamboo, drop bamboo, spawn in jungles.
        {
            const ItemStack& pandaHeld =
                inventory.slot(Inventory::MainSlotCount + inventory.selectedHotbar());
            const bool holdsBamboo = !pandaHeld.isCraftItem() && pandaHeld.count > 0 &&
                                     pandaHeld.type == Block::Bamboo;
            int pandaCount = 0;
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() != MobType::Panda)
                    continue;
                ++pandaCount;
                Panda* panda = static_cast<Panda*>(entity.get());
                panda->setPlayerHoldsBamboo(holdsBamboo);
                const int bamboo = panda->takeBambooDrop();
                if (bamboo > 0) {
                    ItemStack drop;
                    drop.type = Block::Bamboo;
                    drop.count = bamboo;
                    droppedItems.spawnStack(
                        drop, {panda->position.x, panda->position.y + 0.45f, panda->position.z},
                        {0.0f, 2.0f, 0.0f}, false, 0.0f, 0.6f);
                }
            }
            pandaSpawnTimer -= deltaTime;
            if (pandaSpawnTimer <= 0.0f) {
                pandaSpawnTimer = 20.0f;
                std::uniform_real_distribution<float> angleRange(0.0f, 6.28318530718f);
                std::uniform_real_distribution<float> distanceRange(16.0f, 40.0f);
                for (int attempt = 0; attempt < 24 && pandaCount < 4; ++attempt) {
                    const float angle = angleRange(naturalMobSpawnRandom);
                    const float distance = distanceRange(naturalMobSpawnRandom);
                    const int x = static_cast<int>(
                        std::floor(player.position().x + std::cos(angle) * distance));
                    const int z = static_cast<int>(
                        std::floor(player.position().z + std::sin(angle) * distance));
                    if (!world.isChunkLoadedAt(x, z))
                        continue;
                    const BiomeType biome = world.biomeAtWorld(x, z);
                    if (biome != BiomeType::BambooJungle && biome != BiomeType::Jungle)
                        continue;
                    const int surface = world.terrainHeightAt(x, z);
                    Block lower = Block::Air;
                    Block upper = Block::Air;
                    if (!world.isSolidAtBlock(x, surface, z) ||
                        !world.tryGetBlockAtWorld(x, surface + 1, z, lower) || lower != Block::Air ||
                        !world.tryGetBlockAtWorld(x, surface + 2, z, upper) || upper != Block::Air)
                        continue;
                    entityManager.spawn(std::make_unique<Panda>(
                        Vec3{x + 0.5f, surface + 1.0f, z + 0.5f}, pandaCount % 3 == 2));
                    ++pandaCount;
                    break;
                }
            }
        }
"""

# (file, anchor, text, put_after)
EDITS = [
    (BREED, "    case MobType::PolarBear: // BREED_POLAR\n", "    case MobType::Panda:     // PANDA_V1\n", True),
    (BREED, "    if (!(hayFood || seagrassFood) || ",
     "    const bool bambooFood = type == MobType::Panda && block == Block::Bamboo; // PANDA_V1\n", False),
    (MAIN, "        case MobType::PolarBear:\n            return std::make_unique<PolarBear>(position, true); // BREED_POLAR\n",
     "        case MobType::Panda:\n            return std::make_unique<Panda>(position, true); // PANDA_V1\n", True),
    (MAIN, "    if (!PolarBearModel::initialize())\n",
     '    if (!PandaModel::initialize())\n        std::cerr << "Panda model unavailable\\n"; // PANDA_V1\n', False),
    (MAIN, "    float polarBearSpawnTimer = 30.0f; // POLAR_BEAR\n",
     "    float pandaSpawnTimer = 10.0f;     // PANDA_V1\n", True),
    (MAIN, "        polarBearSpawnTimer -= deltaTime;\n", SPAWN, False),
    (MAIN, "PolarBearModel::shutdown(); // POLAR_BEAR\n", "    PandaModel::shutdown();     // PANDA_V1\n", True),
]


def main():
    paths = (ENTITY, BREED, MAIN)
    texts, crlf = {}, {}
    for path in paths:
        if not pathlib.Path(path).is_file():
            sys.exit(f"Missing {path}: run this from the project root.")
        raw = pathlib.Path(path).read_bytes().decode("utf-8")
        crlf[path] = "\r\n" in raw
        texts[path] = raw.replace("\r\n", "\n")
    if any(MARK in t for t in texts.values()):
        print("Already applied, nothing to do.")
        return

    def regex_insert(path, pattern, extra):
        texts[path], n = re.subn(pattern, lambda m: m.group(0) + extra, texts[path])
        if n != 1:
            sys.exit(f"Cannot patch {path}: {pattern} matched {n} times. Nothing was changed.")

    regex_insert(ENTITY, r"\n[ \t]*Minecart,[^\n]*\n", "    Panda, // PANDA_V1\n")
    regex_insert(MAIN, r'#include "entities/mobs/passive/polarbear/PolarBear\.hpp"[^\n]*\n',
                 '#include "entities/mobs/passive/panda/Panda.hpp" // PANDA_V1\n')
    for path, anchor, extra, after in EDITS:
        if texts[path].count(anchor) != 1:
            sys.exit(f"Cannot patch {path}, nothing was changed. Anchor:\n{anchor}")
        texts[path] = texts[path].replace(anchor, anchor + extra if after else extra + anchor)
    old = "!(hayFood || seagrassFood)"
    texts[BREED] = texts[BREED].replace(old, "!(hayFood || seagrassFood || bambooFood)")

    pathlib.Path(DIR).mkdir(parents=True, exist_ok=True)
    for name, content in FILES.items():
        pathlib.Path(DIR, name).write_text(content, encoding="utf-8")
    for path, text in texts.items():
        shutil.copy2(path, path + ".bak_panda")
        if crlf[path]:
            text = text.replace("\n", "\r\n")
        pathlib.Path(path).write_bytes(text.encode("utf-8"))
        print("patched", path)


if __name__ == "__main__":
    main()
