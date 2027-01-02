#!/usr/bin/env python3
"""Adds the Magma Cube to the Nether. Run from the project root:
    python3 apply_magma_cube.py

Texture: nether/assets/textures/entity/magma_cube/magmacube.png   (64x64)
Sounds:  nether/assets/audio/entity/magma_cube/*.ogg
"""
import re
import sys
from pathlib import Path

MARKER = "MAGMA_CUBE"
HEADER = "nether/entity/hostile/magmacube/NetherMagmaCube.hpp"

HEADER_TEXT = r"""#pragma once
// MAGMA_CUBE: hops at the player, splits into smaller cubes when it dies.

#include "../../../entities/NetherAI.hpp"
#include "../../../entities/NetherEntity.hpp"
#include "../../../entities/NetherEntityPhysics.hpp"
#include "../../../entities/NetherMobRenderer.hpp"
#include "../../../entities/NetherPose.hpp"
#include "../../../entities/NetherSkinModel.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <memory>
#include <vector>

namespace nether {

class NetherMagmaCube final : public NetherEntity {
public:
    // size: 1, 2 or 4. Without a size one is picked from the spawn position.
    explicit NetherMagmaCube(Vec3 feet = {}, int size = 0) : NetherEntity(feet) {
        seed = static_cast<std::uint32_t>(static_cast<std::int32_t>(std::floor(feet.x * 13.0f)))
                   * 73856093U
               ^ static_cast<std::uint32_t>(static_cast<std::int32_t>(std::floor(feet.z * 13.0f)))
                   * 19349663U;
        cubeSize = size > 0 ? size : 1 << static_cast<int>(random01() * 3.0f);
        entityWidth = entityHeight = 0.52f * static_cast<float>(cubeSize);
        health = cubeSize == 1 ? 1.0f : cubeSize == 2 ? 4.0f : 16.0f;
        jumpTimer = 0.5f + random01();
        heading = random01() * 2.0f * ModelPi - ModelPi;
        yawDegrees = heading * 180.0f / ModelPi;
    }

    EntityType type() const override { return EntityType::MagmaCube; }
    int size() const { return cubeSize; }

    void update(float, Vec3) override {}

    bool hurt(float damage, Vec3 impulse) override {
        if (dying || hurtTimer > 0.0f || !(damage > 0.0f)) return false;
        health -= damage;
        hurtTimer = 0.4f;
        knockbackTimer = 0.25f;
        velocityVector.x = impulse.x;
        velocityVector.z = impulse.z;
        if (grounded) velocityVector.y = std::max(impulse.y, 4.5f);
        if (health <= 0.0f) {
            dying = true;
            queueSound(MobSound::Death);
        } else {
            queueSound(MobSound::Hurt);
        }
        return true;
    }

    void think(float rawDelta, const EntityContext& context) override {
        if (!std::isfinite(rawDelta) || rawDelta <= 0.0f) return;
        const float dt = std::min(rawDelta, 0.05f);
        hurtTimer = std::max(0.0f, hurtTimer - (dying ? 0.0f : dt));
        attackCooldown = std::max(0.0f, attackCooldown - dt);

        if (dying) {
            velocityVector.x = 0.0f;
            velocityVector.z = 0.0f;
            deathTime += dt;
            if (deathTime >= 0.4f) {
                split(context);
                kill();
            }
            return;
        }

        // Stretched while in the air, flat for a moment after landing.
        const float wanted = grounded ? 0.0f : 0.6f;
        if (grounded && airborne) {
            squish = -0.35f;
            queueSound(MobSound::Idle); // landing
        }
        airborne = !grounded;
        squish += (wanted - squish) * std::min(1.0f, 10.0f * dt);

        const float toX = context.playerPosition.x - feetPosition.x;
        const float toZ = context.playerPosition.z - feetPosition.z;
        const float distance = std::sqrt(toX * toX + toZ * toZ);

        if (knockbackTimer > 0.0f) {
            knockbackTimer -= dt;
        } else if (grounded) {
            velocityVector.x = 0.0f;
            velocityVector.z = 0.0f;
            jumpTimer -= dt;
            if (jumpTimer <= 0.0f) {
                const float s = static_cast<float>(cubeSize);
                const bool hunting = distance < 16.0f && context.solidAt
                    && ai::canSee(context.solidAt,
                                  {feetPosition.x, feetPosition.y + entityHeight * 0.75f,
                                   feetPosition.z},
                                  context.playerEye);
                if (hunting && distance > 0.01f) {
                    heading = std::atan2(toZ, toX);
                    jumpTimer = 0.5f + random01() * 0.6f;
                } else {
                    heading = random01() * 2.0f * ModelPi - ModelPi;
                    jumpTimer = 1.5f + random01() * 2.0f;
                }
                yawDegrees = heading * 180.0f / ModelPi;
                hopSpeed = 2.5f + 0.4f * s;
                velocityVector = {std::cos(heading) * hopSpeed, 7.0f + 0.6f * s,
                                  std::sin(heading) * hopSpeed};
                queueSound(MobSound::Step); // jump
            }
        } else { // keep moving forward, also after brushing a ledge
            velocityVector.x = std::cos(heading) * hopSpeed;
            velocityVector.z = std::sin(heading) * hopSpeed;
        }

        // Touching the player hurts.
        const float reach = (entityWidth + Player::Width) * 0.5f + 0.1f;
        if (attackCooldown <= 0.0f && context.damagePlayer && std::abs(toX) < reach
            && std::abs(toZ) < reach
            && context.playerPosition.y < feetPosition.y + entityHeight + 0.1f
            && context.playerPosition.y + Player::Height > feetPosition.y - 0.1f) {
            attackCooldown = 1.0f;
            const float length = std::max(0.001f, distance);
            context.damagePlayer(cubeSize == 1 ? 3.0f : cubeSize == 2 ? 4.0f : 6.0f,
                                 Vec3{toX / length, 0.0f, toZ / length});
        }
    }

    std::vector<MobVertex> vertices() const {
        // The vanilla model on its 64x64 skin: 8 slices of 8x1x8 and a glowing core.
        constexpr SkinSheet Sheet{64, 64};
        const float s = static_cast<float>(cubeSize);
        const float flash = dying ? 1.0f : std::clamp(hurtTimer / 0.4f, 0.0f, 1.0f);
        const float gb = 1.0f - 0.65f * flash;
        const Pose root = entityPose(feetPosition, heading, 0.0f, 0.0f)
            * Pose::translation(Vec3{0.0f, 24.0f * s / 16.0f, 0.0f})
            * Pose::rotationZ(ModelPi);
        std::vector<MobVertex> out;
        out.reserve(9 * 36);
        const float stretch = std::max(0.0f, squish) * 1.7f;
        const float flat = std::max(0.0f, -squish);
        for (int i = 0; i < 8; ++i) {
            // Flat after a landing: every slice moves down towards the feet.
            const float y = 16.0f + static_cast<float>(i)
                - static_cast<float>(7 - i) * stretch + static_cast<float>(7 - i) * flat * 0.5f;
            const SkinBox slice{-4, y, -4, 8, 1, 8, i < 4 ? 0 : 32, 9 * (i % 4), false};
            appendSkinBox(out, slice, root, Sheet, 1.0f, gb, gb, s);
        }
        const SkinBox core{-2, 18, -2, 4, 4, 4, 24, 40, false};
        appendSkinBox(out, core, root, Sheet, 1.0f, gb, gb, s);
        return out;
    }

private:
    float random01() {
        seed = seed * 1664525U + 1013904223U;
        return static_cast<float>(seed >> 8U) / 16777216.0f;
    }

    void split(const EntityContext& context) {
        if (cubeSize <= 1 || !context.spawn) return;
        const int childSize = cubeSize / 2;
        const float childWidth = 0.52f * static_cast<float>(childSize);
        const int count = 2 + static_cast<int>(random01() * 3.0f);
        for (int i = 0; i < count; ++i) {
            Vec3 at = feetPosition;
            at.x += (i % 2 ? 0.25f : -0.25f) * childWidth;
            at.z += (i / 2 ? 0.25f : -0.25f) * childWidth;
            if (context.solidAt
                && NetherEntityPhysics::collidesAt(at, childWidth, childWidth, context.solidAt))
                at = feetPosition;
            auto child = std::make_unique<NetherMagmaCube>(at, childSize);
            child->seed ^= static_cast<std::uint32_t>(i + 1) * 2654435761U;
            child->hurtTimer = 0.5f; // not killed by the same blow
            child->velocityVector = {(at.x - feetPosition.x) * 6.0f, 4.0f,
                                     (at.z - feetPosition.z) * 6.0f};
            child->knockbackTimer = 0.25f;
            context.spawn(std::move(child));
        }
    }

    int cubeSize{1};
    std::uint32_t seed{0};
    float health{1.0f};
    float heading{0.0f};
    float hopSpeed{0.0f};
    float jumpTimer{1.0f};
    float hurtTimer{0.0f};
    float knockbackTimer{0.0f};
    float attackCooldown{0.0f};
    float deathTime{0.0f};
    float squish{0.0f};
    bool airborne{false};
    bool dying{false};
};

} // namespace nether
"""

files = {}


def load(path):
    if path not in files:
        p = Path(path)
        if not p.exists():
            sys.exit(f"الملف غير موجود: {path} (شغّل السكربت من مجلد المشروع)")
        files[path] = [p.read_text(encoding="utf-8")] * 2  # [original, edited]
    return files[path][1]


def edit(path, pattern, make, what):
    text = load(path)
    m = re.search(pattern, text)
    if not m:
        sys.exit(f"لم أجد موضع التعديل ({what}) في {path} - لم يتغير أي ملف.")
    files[path][1] = text[:m.start()] + make(m) + text[m.end():]


def before(path, pattern, code, what):
    edit(path, pattern, lambda m: code + m.group(0), what)


def after(path, pattern, code, what):
    edit(path, pattern, lambda m: m.group(0) + code, what)


TYPES = "nether/entities/EntityType.hpp"
if MARKER in load(TYPES):
    print("مطبّق من قبل، لا شيء للتغيير.")
    sys.exit(0)

before(TYPES, r"[ \t]*Count\s*\};\s*constexpr std::size_t EntityTypeCount",
       "    MagmaCube, // MAGMA_CUBE\n", "EntityType")

REG = "nether/entities/NetherEntityRegistration.cpp"
before(REG, r'#include "\.\./entity/hostile/ghast/NetherGhast\.hpp"',
       '#include "../entity/hostile/magmacube/NetherMagmaCube.hpp"\n', "include")
before(REG, r"[ \t]*entityRegistry\.registerType\(\s*EntityType::Hoglin", r"""    // MAGMA_CUBE
    entityRegistry.registerType(
        EntityType::MagmaCube,
        [](Vec3 position) -> std::unique_ptr<NetherEntity> {
            return std::make_unique<NetherMagmaCube>(position);
        }
    );

    renderRegistry.registerRenderer(
        EntityType::MagmaCube,
        EntityRenderDefinition{
            entityTexture("magma_cube", "magmacube.png"),
            [](const NetherEntity& entity) {
                return static_cast<const NetherMagmaCube&>(entity).vertices();
            },
            {}
        }
    );

""", "registration")

rows = "".join(
    f'        {{EntityType::MagmaCube, MobSound::{sound}, "{folder}", "{prefix}"}},\n'
    for folder in ("magma_cube", "magmacube")
    for sound, prefix in (("Step", "jump"), ("Idle", "big"), ("Hurt", "small"), ("Death", "small")))
before("nether/NetherSound.cpp", r"[ \t]*\{EntityType::Hoglin,\s*MobSound::Idle", rows, "sounds")

GAME = "nether/NetherGame.cpp"
after(GAME, r"const int piglins = spawnMobs\([^;]*;",
      "\n            spawnMobs(nether::EntityType::MagmaCube, 1.1f, 2, 14.0f, 40.0f, false);",
      "first spawn")
before(GAME, r"[ \t]*// --- crimson hoglin spawner begin", r"""        // --- magma cube spawner begin -------------------------------------------
        {
            // Magma Cubes live in the Wastes and the Basalt Deltas.
            static float timer = 8.0f;
            timer -= deltaTime;
            if (timer <= 0.0f) {
                timer = 10.0f;
                int near = 0;
                for (std::size_t i = 0; i < entities.size(); ++i) {
                    auto* mob = entities.at(i);
                    if (mob == nullptr || !mob->isAlive()
                        || mob->type() != nether::EntityType::MagmaCube) continue;
                    const float dx = mob->position().x - feet.x;
                    const float dz = mob->position().z - feet.z;
                    if (dx * dx + dz * dz < 64.0f * 64.0f) ++near;
                }
                const auto random01 = [&]() {
                    mobSpawnRandom = mobSpawnRandom * 1664525u + 1013904223u;
                    return static_cast<float>(mobSpawnRandom >> 8) / 16777216.0f;
                };
                for (int attempt = 0; attempt < 24 && near < 4; ++attempt) {
                    const float angle = random01() * 6.2831853f;
                    const float radius = 20.0f + random01() * 24.0f;
                    const int x = static_cast<int>(std::floor(feet.x + std::cos(angle) * radius));
                    const int z = static_cast<int>(std::floor(feet.z + std::sin(angle) * radius));
                    const nether::Biome biome = nether::World::biomeAt(x, z, Seed);
                    if (biome != nether::Biome::NetherWastes
                        && biome != nether::Biome::BasaltDeltas) continue;
                    const int floorY = nether::World::floorHeightAt(x, z, Seed);
                    if (floorY <= nether::World::LavaSeaLevel) continue;
                    for (int y = floorY + 3; y >= std::max(1, floorY - 3); --y) {
                        if (!nether::isSolidBlock(blockAt(chunks, x, y - 1, z))) continue;
                        bool fits = true; // room for the biggest cube (2.1 blocks)
                        for (int dx = -1; dx <= 1; ++dx)
                            for (int dz = -1; dz <= 1; ++dz)
                                for (int dy = 0; dy <= 2; ++dy)
                                    fits = fits
                                        && !nether::isSolidBlock(blockAt(chunks, x + dx, y + dy, z + dz));
                        if (!fits) continue;
                        auto mob = entityRegistry.create(
                            nether::EntityType::MagmaCube,
                            nether::Vec3{static_cast<float>(x) + 0.5f,
                                         static_cast<float>(y) + 0.02f,
                                         static_cast<float>(z) + 0.5f});
                        if (mob) {
                            entities.add(std::move(mob));
                            ++near;
                        }
                        break;
                    }
                }
            }
        }
        // --- magma cube spawner end ---------------------------------------------

""", "spawner")

before("src/main.cpp", r"[ \t]*case nether::EntityType::Hoglin:\s*experience",
       r"""                    case nether::EntityType::MagmaCube:
                        experience = 2;
                        give(CraftItem::MagmaCream, between(0, 1));
                        break;
""", "loot")

header = Path(HEADER)
header.parent.mkdir(parents=True, exist_ok=True)
header.write_text(HEADER_TEXT, encoding="utf-8")
print("أُنشئ:", HEADER)
for path, (original, edited) in files.items():
    if original != edited:
        Path(path + ".bak_magmacube").write_text(original, encoding="utf-8")
        Path(path).write_text(edited, encoding="utf-8")
        print("عُدّل:", path)

for folder in ("nether/assets/textures/entity/magma_cube", "nether/assets/audio/entity/magma_cube"):
    Path(folder).mkdir(parents=True, exist_ok=True)
print("\nانسخ magmacube.png إلى nether/assets/textures/entity/magma_cube/\n"
      "وملفات الأصوات إلى nether/assets/audio/entity/magma_cube/\nثم نفّذ: cbuild")
