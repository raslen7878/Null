#!/usr/bin/env python3
"""Adds the ocelot (first version). Run from the project root.

    python3 apply_ocelot.py                   # spawn key: = (GLFW_KEY_EQUAL)
    python3 apply_ocelot.py GLFW_KEY_MINUS    # any other GLFW key name"""
import pathlib
import re
import shutil
import sys

FILES = {
    'Ocelot.hpp': r'''#pragma once

#include "entities/ai/Wander.hpp"
#include "entities/core/Entity.hpp"

class SkinModel;

// OCELOT: a shy jungle cat. A wild ocelot runs away from the player; raw cod or salmon
// (1 in 3) wins its trust, and a trusting ocelot stays around, follows a player holding
// fish and can breed. It hunts chickens.
namespace OcelotModel {
bool initialize();
void shutdown();
const SkinModel* get(bool baby);
} // namespace OcelotModel

class Ocelot final : public Entity {
  public:
    explicit Ocelot(Vec3 feetPosition, bool baby = false);

    MobType mobType() const override {
        return MobType::Ocelot;
    }
    void update(World& world, Vec3 playerPosition, float deltaTime) override;
    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;
    bool breedingBlocked() const override {
        return !trusted && !isBaby();
    }

    bool isTrusted() const {
        return trusted;
    }
    // Raw fish offered to an untrusting ocelot: a 1 in 3 chance to win its trust.
    void tryTrust();
    // Set by EntityManager every frame (nearest chicken or nullptr).
    void setPrey(Entity* target) {
        prey = target;
    }

    // main sets this every frame from the item in the player's hand.
    static inline bool playerHoldsFish = false;

  private:
    Wander wander;
    Entity* prey{nullptr};
    Vec3 fleeDirection{0.0f, 0.0f, 0.0f};
    float fleeTimer{0.0f};
    float biteCooldown{0.0f};
    float walkPhase{0.0f};
    float walkBlend{0.0f};
    bool trusted{false};
};
''',
    'Ocelot.cpp': r'''#include "entities/mobs/passive/ocelot/Ocelot.hpp"

#include "entities/core/EntityPhysics.hpp"
#include "entities/render/SkinModel.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <iostream>
#include <memory>
#include <random>
#include <string>
#include <vector>

namespace {

std::mt19937& generator() {
    static std::mt19937 engine{std::random_device{}()};
    return engine;
}

float randomRange(float low, float high) {
    return std::uniform_real_distribution<float>(low, high)(generator());
}

float wrapDegrees(float angle) {
    while (angle > 180.0f) angle -= 360.0f;
    while (angle < -180.0f) angle += 360.0f;
    return angle;
}

enum Part {
    Body, Head, Nose, RightEar, LeftEar,
    BackRightLeg, BackLeftLeg, FrontRightLeg, FrontLeftLeg,
    Tail1, Tail2, PartCount
};

// Adult (64 x 32), vanilla layout converted with (x, y, z) -> (x, 24 - y, -z): y up, front
// = +z. The body box is stored upright and turned by 90 degrees when drawn.
//   head 5x5x5 at (0,0)  nose 3x2x2 at (0,24)  ears 1x1x2 at (0,10) and (6,10)
//   body 4x16x6 at (20,0)  tails 1x8x1 at (0,15) and (4,15)
//   back legs 2x6x2 at (8,13)  front legs 2x10x2 at (40,0)
std::vector<ModelPart> makeAdultParts() {
    const Vec3 head{0.0f, 9.0f, 9.0f};
    const Vec3 tailLo{-0.5f, -8.0f, -1.0f}, tailHi{0.5f, 0.0f, 0.0f};
    std::vector<ModelPart> p(PartCount);
    p[Body] = {{0.0f, 12.0f, 10.0f}, {-2.0f, -19.0f, 2.0f}, {2.0f, -3.0f, 8.0f}, 20, 0};
    p[Head] = {head, {-2.5f, -2.5f, -2.0f}, {2.5f, 2.5f, 3.0f}, 0, 0};
    p[Nose] = {head, {-1.5f, -2.0f, 2.0f}, {1.5f, 0.0f, 4.0f}, 0, 24};
    p[RightEar] = {head, {-2.0f, 2.0f, -2.0f}, {-1.0f, 3.0f, 0.0f}, 0, 10};
    p[LeftEar] = {head, {1.0f, 2.0f, -2.0f}, {2.0f, 3.0f, 0.0f}, 6, 10};
    const Vec3 backLo{-1.0f, -6.0f, -3.0f}, backHi{1.0f, 0.0f, -1.0f};
    p[BackRightLeg] = {{-1.1f, 6.0f, -5.0f}, backLo, backHi, 8, 13};
    p[BackLeftLeg] = {{1.1f, 6.0f, -5.0f}, backLo, backHi, 8, 13};
    const Vec3 frontLo{-1.0f, -10.0f, -2.0f}, frontHi{1.0f, 0.0f, 0.0f};
    p[FrontRightLeg] = {{-1.2f, 9.9f, 5.0f}, frontLo, frontHi, 40, 0};
    p[FrontLeftLeg] = {{1.2f, 9.9f, 5.0f}, frontLo, frontHi, 40, 0};
    p[Tail1] = {{0.0f, 9.0f, -8.0f}, tailLo, tailHi, 0, 15};
    p[Tail2] = {{0.0f, 4.0f, -14.0f}, tailLo, tailHi, 4, 15};
    return p;
}

// Cub (32 x 32), measured from ocelot_baby.png:
//   head 5x4x4 at (0,0)  nose 3x2x1 at (18,3)  ears 1x1x2 at (18,0) and (24,0)
//   body 4x3x7 at (0,8) (not turned)  legs 1x2x2 at (12,18) (18,18) (12,22) (18,22)
//   tail 1x1x5 at (0,18), lying along the back
// Sizes and UVs come from the skin; where each box sits is my own design. Same part order
// as the adult, without the second tail.
std::vector<ModelPart> makeCubParts() {
    const Vec3 head{0.0f, 5.0f, 4.5f};
    std::vector<ModelPart> p(PartCount - 1);
    p[Body] = {{0.0f, 3.5f, 0.0f}, {-2.0f, -1.5f, -3.5f}, {2.0f, 1.5f, 3.5f}, 0, 8};
    p[Head] = {head, {-2.5f, -2.0f, -2.0f}, {2.5f, 2.0f, 2.0f}, 0, 0};
    p[Nose] = {head, {-1.5f, -1.5f, 2.0f}, {1.5f, 0.5f, 3.0f}, 18, 3};
    p[RightEar] = {head, {-2.0f, 2.0f, -1.0f}, {-1.0f, 3.0f, 1.0f}, 18, 0};
    p[LeftEar] = {head, {1.0f, 2.0f, -1.0f}, {2.0f, 3.0f, 1.0f}, 24, 0};
    const Vec3 lo{-0.5f, -2.0f, -1.0f}, hi{0.5f, 0.0f, 1.0f};
    p[BackRightLeg] = {{-1.5f, 2.0f, -2.5f}, lo, hi, 12, 18};
    p[BackLeftLeg] = {{1.5f, 2.0f, -2.5f}, lo, hi, 18, 18};
    p[FrontRightLeg] = {{-1.5f, 2.0f, 2.5f}, lo, hi, 12, 22};
    p[FrontLeftLeg] = {{1.5f, 2.0f, 2.5f}, lo, hi, 18, 22};
    p[Tail1] = {{0.0f, 4.5f, -3.5f}, {-0.5f, -0.5f, -5.0f}, {0.5f, 0.5f, 0.0f}, 0, 18};
    return p;
}

std::unique_ptr<SkinModel> adultModel;
std::unique_ptr<SkinModel> cubModel;

std::unique_ptr<SkinModel> load(const char* file, std::vector<ModelPart> parts) {
    const std::string path = std::string("assets/textures/entity/cat/") + file;
    auto skin = std::make_unique<SkinModel>(path, std::move(parts), 1.0f / 16.0f);
    if (!skin->isValid()) {
        std::cerr << "Could not load ocelot skin '" << path << "'\n";
        return nullptr;
    }
    return skin;
}

} // namespace

namespace OcelotModel {

bool initialize() {
    shutdown();
    adultModel = load("ocelot.png", makeAdultParts());
    cubModel = load("ocelot_baby.png", makeCubParts());
    return adultModel != nullptr;
}

void shutdown() {
    adultModel.reset();
    cubModel.reset();
}

const SkinModel* get(bool baby) {
    const SkinModel* model = baby ? cubModel.get() : adultModel.get();
    return model != nullptr ? model : adultModel.get();
}

} // namespace OcelotModel

Ocelot::Ocelot(Vec3 feetPosition, bool baby) : Entity(feetPosition, 0.6f, 0.7f, 10.0f) {
    if (baby) startAsBaby();
    yaw = randomRange(-180.0f, 180.0f);
}

void Ocelot::tryTrust() {
    if (trusted) return;
    if (std::uniform_int_distribution<int>(0, 2)(generator()) == 0) {
        trusted = true;
        heartBurst = 7;
        fleeTimer = 0.0f;
    }
}

void Ocelot::onHurt(bool died) {
    if (died) return;
    const float angle = randomRange(0.0f, 6.2831853f);
    fleeDirection = {std::cos(angle), 0.0f, std::sin(angle)};
    fleeTimer = 4.0f;
}

void Ocelot::update(World& world, Vec3 playerPosition, float deltaTime) {
    const float dxToPlayer = playerPosition.x - position.x;
    const float dzToPlayer = playerPosition.z - position.z;
    const float distance = std::sqrt(dxToPlayer * dxToPlayer + dzToPlayer * dzToPlayer);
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
    biteCooldown = std::max(0.0f, biteCooldown - deltaTime);

    Vec3 direction{0.0f, 0.0f, 0.0f};
    float speed = 1.2f;
    const bool preyValid = prey != nullptr && !prey->dying && !prey->dead && !isBaby();
    float preyDistance = 0.0f;
    Vec3 toPrey{0.0f, 0.0f, 0.0f};
    if (preyValid) {
        toPrey = {prey->position.x - position.x, 0.0f, prey->position.z - position.z};
        preyDistance = std::sqrt(toPrey.x * toPrey.x + toPrey.z * toPrey.z);
    }

    if (fleeTimer > 0.0f) {
        direction = fleeDirection;
        speed = 4.8f;
    } else if (!trusted && distance < 8.0f) {
        // A wild ocelot keeps away from the player.
        direction = {-dxToPlayer / std::max(distance, 0.1f), 0.0f, -dzToPlayer / std::max(distance, 0.1f)};
        speed = 4.8f;
    } else if (preyValid && preyDistance < 12.0f) {
        if (preyDistance > 1.1f) direction = {toPrey.x / preyDistance, 0.0f, toPrey.z / preyDistance};
        speed = 4.6f;
        if (preyDistance < 1.6f && biteCooldown <= 0.0f) {
            biteCooldown = 1.0f;
            prey->hurt(3.0f, Vec3{toPrey.x * 2.0f, 2.0f, toPrey.z * 2.0f});
        }
    } else if (trusted && playerHoldsFish && distance < 12.0f) {
        if (distance > 2.5f) direction = {dxToPlayer / distance, 0.0f, dzToPlayer / distance};
        speed = 2.4f;
    } else {
        direction = wander.update(deltaTime);
    }

    const bool moving = direction.x != 0.0f || direction.z != 0.0f;
    velocity.x = direction.x * speed;
    velocity.z = direction.z * speed;
    if (moving && grounded && collidedHorizontally) velocity.y = 8.5f;
    Vec3 facing = direction;
    if (!moving && preyValid && preyDistance < 1.6f) facing = toPrey;
    if (facing.x != 0.0f || facing.z != 0.0f) {
        const float target = std::atan2(facing.x, facing.z) * 57.29577951f;
        const float maxTurn = 300.0f * deltaTime;
        yaw = wrapDegrees(yaw + std::clamp(wrapDegrees(target - yaw), -maxTurn, maxTurn));
    }
    if (moving) walkPhase += speed * deltaTime * 2.6f;
    EntityPhysics::step(world, *this, deltaTime);
    walkBlend += ((moving ? 1.0f : 0.0f) - walkBlend) * std::min(1.0f, 8.0f * deltaTime);
}

void Ocelot::draw(GLuint shaderProgram) const {
    const SkinModel* skin = OcelotModel::get(isBaby());
    if (skin == nullptr) return;
    const float progress = deathProgress();
    const float roll = -90.0f * std::sqrt(std::min(1.0f, progress * 1.6f));
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress) : hurtTimer / Entity::HurtDuration;
    const bool running = fleeTimer > 0.0f || (!trusted && !isBaby());
    const float swing = std::sin(walkPhase) * (running ? 45.0f : 32.0f) * walkBlend;

    std::array<float, PartCount> angles{};
    if (!isBaby()) angles[Body] = 90.0f;
    angles[FrontLeftLeg] = swing;
    angles[BackRightLeg] = swing;
    angles[FrontRightLeg] = -swing;
    angles[BackLeftLeg] = -swing;
    angles[Tail1] = isBaby() ? 0.0f : 51.6f + std::sin(walkPhase * 0.5f) * 6.0f * walkBlend;
    angles[Tail2] = 90.0f + std::sin(walkPhase * 0.5f + 1.0f) * 8.0f * walkBlend;

    // The cub model is already small: it grows from 100% to 120% while it matures.
    const float scale = isBaby() ? 1.0f + 0.4f * (modelScale() - 0.5f) : modelScale();
    skin->draw(shaderProgram, position, yaw, angles.data(), isBaby() ? PartCount - 1 : PartCount,
               flash, roll, nullptr, nullptr, 0.0f, Vec3{0.0f, 0.0f, 0.0f}, Vec3{0.0f, 0.0f, 0.0f},
               Vec3{scale, scale, scale});
}
''',
}

MARK = "OCELOT_V1"
DIR = pathlib.Path("src/entities/mobs/passive/ocelot")
ENTITY = pathlib.Path("src/entities/core/Entity.hpp")
BREED = pathlib.Path("src/entities/core/Breeding.cpp")
MANAGER = pathlib.Path("src/entities/core/EntityManager.cpp")
MAIN = pathlib.Path("src/main.cpp")

TRUST = """    // OCELOT_V1: raw fish offered to a wild adult ocelot: 1 in 3 wins its trust.
    if (animal.mobType() == MobType::Ocelot && !animal.dying && !animal.dead &&
        !animal.isBaby() && isBreedingFood(MobType::Ocelot, item) &&
        !static_cast<Ocelot&>(animal).isTrusted()) {
        static_cast<Ocelot&>(animal).tryTrust();
        return true;
    }
"""

HUNT = """// OCELOT_V1: ocelots go after the nearest chicken.
void updateOcelotHunting(const std::vector<std::unique_ptr<Entity>>& list) {
    constexpr float HuntRange = 12.0f;
    for (const auto& entity : list) {
        if (entity->mobType() != MobType::Ocelot) continue;
        Entity* best = nullptr;
        float bestDistance = HuntRange * HuntRange;
        if (!entity->dying && !entity->dead && !entity->isBaby()) {
            for (const auto& other : list) {
                if (other->mobType() != MobType::Chicken || other->dying || other->dead) continue;
                const float dx = other->position.x - entity->position.x;
                const float dz = other->position.z - entity->position.z;
                const float distance = dx * dx + dz * dz;
                if (distance < bestDistance) {
                    bestDistance = distance;
                    best = other.get();
                }
            }
        }
        static_cast<Ocelot*>(entity.get())->setPrey(best);
    }
}
"""

UPDATE = """        // OCELOT_V1: fish in hand (trusting ocelots follow it) and natural spawns in jungles.
        {
            const ItemStack& ocelotHeld =
                inventory.slot(Inventory::MainSlotCount + inventory.selectedHotbar());
            Ocelot::playerHoldsFish =
                ocelotHeld.count > 0 && ocelotHeld.isCraftItem() &&
                (ocelotHeld.craftItem == CraftItem::RawCod ||
                 ocelotHeld.craftItem == CraftItem::RawSalmon);
            int ocelotCount = 0;
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() == MobType::Ocelot) ++ocelotCount;
            }
            ocelotSpawnTimer -= deltaTime;
            if (ocelotSpawnTimer <= 0.0f) {
                ocelotSpawnTimer = 25.0f;
                std::uniform_real_distribution<float> angleRange(0.0f, 6.28318530718f);
                std::uniform_real_distribution<float> distanceRange(16.0f, 40.0f);
                for (int attempt = 0; attempt < 24 && ocelotCount < 3; ++attempt) {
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
                    entityManager.spawn(std::make_unique<Ocelot>(
                        Vec3{x + 0.5f, surface + 1.0f, z + 0.5f}, ocelotCount == 1));
                    ++ocelotCount;
                    break;
                }
            }
        }
"""

KEY = """        // OCELOT_SPAWN_KEY: this key puts an ocelot 2.5 blocks in front of the player
        // (hold Left Shift for a cub).
        {
            static bool spawnOcelotKeyWasDown = false;
            const bool spawnOcelotKeyDown =
                glfwGetKey(window, @KEY@) == GLFW_PRESS;
            if (spawnOcelotKeyDown && !spawnOcelotKeyWasDown && !inventoryOpen && !craftingOpen &&
                !signEditorOpen) {
                const Vec3 f = camera.forward();
                const float length = std::sqrt(f.x * f.x + f.z * f.z);
                const float fx = length > 0.001f ? f.x / length : 1.0f;
                const float fz = length > 0.001f ? f.z / length : 0.0f;
                const Vec3 feet = player.position();
                const bool babyOcelot = glfwGetKey(window, GLFW_KEY_LEFT_SHIFT) == GLFW_PRESS;
                entityManager.spawn(std::make_unique<Ocelot>(
                    Vec3{feet.x + fx * 2.5f, feet.y + 0.5f, feet.z + fz * 2.5f}, babyOcelot));
            }
            spawnOcelotKeyWasDown = spawnOcelotKeyDown;
        }
"""


def main():
    key = sys.argv[1] if len(sys.argv) > 1 else "GLFW_KEY_EQUAL"
    if not re.fullmatch(r"GLFW_KEY_[A-Z0-9_]+", key):
        sys.exit("The key must look like GLFW_KEY_EQUAL or GLFW_KEY_J.")
    paths = {"entity": ENTITY, "breed": BREED, "manager": MANAGER, "main": MAIN}
    texts, crlf = {}, {}
    for name, path in paths.items():
        if not path.is_file():
            sys.exit(f"Missing {path}: run this from the project root.")
        raw = path.read_bytes().decode("utf-8")
        crlf[name] = "\r\n" in raw
        texts[name] = raw.replace("\r\n", "\n")
    if any(MARK in t for t in texts.values()):
        print("Already applied, nothing to do.")
        return

    def sub_one(name, pattern, repl):
        texts[name], n = re.subn(pattern, repl, texts[name])
        if n != 1:
            sys.exit(f"Cannot patch {paths[name]}: {pattern!r} matched {n} times. Nothing was changed.")

    after = lambda extra: (lambda m: m.group(0) + extra)
    before = lambda extra: (lambda m: extra + m.group(0))

    sub_one("entity", r"\n[ \t]*Minecart,[^\n]*\n", after("    Ocelot, // OCELOT_V1\n"))

    sub_one("breed", r'#include "entities/mobs/passive/wolf/Wolf\.hpp"[^\n]*\n',
            after('#include "entities/mobs/passive/ocelot/Ocelot.hpp" // OCELOT_V1\n'))
    sub_one("breed", r"[ \t]*case MobType::PolarBear:[^\n]*\n(?=[ \t]*case MobType::)",
            after("    case MobType::Ocelot: // OCELOT_V1 (cod or salmon, once it trusts you)\n"))
    sub_one("breed", r"[ \t]*case MobType::PolarBear:[^\n]*\n[ \t]*return item == CraftItem::RawCod",
            before("    case MobType::Ocelot: // OCELOT_V1\n"))
    sub_one("breed", r"bool tryFeed\(Entity& animal, CraftItem item\) \{\n", after(TRUST))

    sub_one("manager", r'#include "entities/mobs/passive/fox/Fox\.hpp"[^\n]*\n',
            after('#include "entities/mobs/passive/ocelot/Ocelot.hpp" // OCELOT_V1\n'))
    sub_one("manager", r"\n\}( // namespace)?\n\nEntity\* EntityManager::spawn", lambda m: "\n" + HUNT + m.group(0)[1:])
    sub_one("manager", r"[ \t]*updateFoxHunting\(list\);[^\n]*\n",
            after("    updateOcelotHunting(list);   // OCELOT_V1\n"))

    sub_one("main", r'#include "entities/mobs/passive/polarbear/PolarBear\.hpp"[^\n]*\n',
            after('#include "entities/mobs/passive/ocelot/Ocelot.hpp" // OCELOT_V1\n'))
    sub_one("main", r"        case MobType::PolarBear:\n            return std::make_unique<PolarBear>\(position, true\);[^\n]*\n",
            after("        case MobType::Ocelot:\n            return std::make_unique<Ocelot>(position, true); // OCELOT_V1\n"))
    sub_one("main", r"    if \(!PolarBearModel::initialize\(\)\)\n",
            before('    if (!OcelotModel::initialize())\n        std::cerr << "Ocelot model unavailable\\n"; // OCELOT_V1\n'))
    sub_one("main", r"[ \t]*PolarBearModel::shutdown\(\);[^\n]*\n", after("    OcelotModel::shutdown(); // OCELOT_V1\n"))
    sub_one("main", r"    float polarBearSpawnTimer = 30\.0f;[^\n]*\n",
            after("    float ocelotSpawnTimer = 15.0f;    // OCELOT_V1\n"))
    sub_one("main", r"        polarBearSpawnTimer -= deltaTime;\n", before(UPDATE))
    sub_one("main", r"[ \t]*spawnTurtleKeyWasDown = spawnTurtleKeyDown;\n[ \t]*\}\n",
            after(KEY.replace("@KEY@", key)))
    used = len(re.findall(rf"\b{key}\b", texts["main"])) - 1

    DIR.mkdir(parents=True, exist_ok=True)
    for name, content in FILES.items():
        (DIR / name).write_text(content, encoding="utf-8")
    for name, path in paths.items():
        shutil.copy2(path, str(path) + ".bak_ocelot")
        text = texts[name].replace("\n", "\r\n") if crlf[name] else texts[name]
        path.write_bytes(text.encode("utf-8"))
        print("patched", path)
    print("ocelot key:", key)
    if used > 0:
        print(f"WARNING: {key} is already used {used} time(s) in main.cpp: that key will do both "
              "things at once. Run again with another key name to change it.")


if __name__ == "__main__":
    main()
