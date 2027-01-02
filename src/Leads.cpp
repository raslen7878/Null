#include "Leads.hpp"

#include "TextureAtlas.hpp"
#include "World.hpp"
#include "entities/core/EntityPhysics.hpp"
#include "entities/render/SkinModel.hpp"

#include <algorithm>
#include <cmath>
#include <memory>

namespace leads {
namespace {
std::unique_ptr<SkinModel> ropeKnot;
std::unique_ptr<SkinModel> fenceKnot; // lead_knot.png
}

bool canLeash(MobType type) {
    switch (type) {
    case MobType::Sheep:
    case MobType::Cow:
    case MobType::Pig:
    case MobType::Chicken:
    case MobType::Rabbit:
    case MobType::Camel:
    case MobType::Horse:
    case MobType::Donkey:
    case MobType::Mule:
    case MobType::Llama:
    case MobType::Wolf:
    case MobType::Cat:
    case MobType::Ocelot:
    case MobType::Fox:
    case MobType::Goat:
    case MobType::PolarBear:
    case MobType::Panda:
    case MobType::Armadillo:
        return true;
    default:
        return false;
    }
}

void update(const World& world, EntityManager& entities, Vec3 playerFeet, float deltaTime,
            std::vector<Vec3>& dropped) {
    for (const auto& entity : entities.entities()) {
        if (!entity->leashed || entity->dead)
            continue;
        Vec3 anchor = playerFeet;
        if (entity->leashHolder != nullptr) { // a trader llama
            const Entity* holder = nullptr;
            for (const auto& other : entities.entities()) {
                if (other.get() == entity->leashHolder)
                    holder = other.get();
            }
            if (holder == nullptr || holder->dying || holder->dead) {
                // The trader left: his llamas leave too. He was killed: they stay, free.
                if (holder == nullptr || !holder->dying)
                    entity->dead = true;
                entity->leashed = false;
                entity->leashHolder = nullptr;
                continue;
            }
            anchor = holder->position;
        } else if (entity->leashTied) {
            anchor = entity->leashAnchor;
            Block block = Block::Air;
            if (world.tryGetBlockAtWorld(static_cast<int>(std::floor(anchor.x)),
                                         static_cast<int>(std::floor(anchor.y)),
                                         static_cast<int>(std::floor(anchor.z)), block) &&
                !isFenceBlock(block)) { // the fence was broken
                entity->leashed = entity->leashTied = false;
                dropped.push_back(anchor);
                continue;
            }
        }
        const float dx = anchor.x - entity->position.x;
        const float dy = anchor.y - entity->position.y;
        const float dz = anchor.z - entity->position.z;
        const float flat = std::sqrt(dx * dx + dz * dz);
        const float distance = std::sqrt(flat * flat + dy * dy);
        if (distance > 12.0f || entity->dying) {
            if (entity->leashHolder != nullptr) {
                entity->position = anchor; // a trader llama never gets lost
            } else {
                entity->leashed = entity->leashTied = false;
                dropped.push_back(entity->position);
                continue;
            }
        } else if (distance > 4.0f && flat > 0.1f) {
            const float step = std::min(0.3f, (distance - 4.0f) * 3.0f * deltaTime);
            bool blocked = EntityPhysics::moveAxis(world, entity->position, 0, dx / flat * step,
                                                   entity->width, entity->height);
            blocked = EntityPhysics::moveAxis(world, entity->position, 2, dz / flat * step,
                                              entity->width, entity->height) ||
                      blocked;
            if (blocked && entity->grounded)
                entity->velocity.y = 7.0f; // hop over one block
            entity->yaw = std::atan2(dx, dz) * 57.29577951f;
        }
        // Where the rope ends: the hand, the trader or the knot.
        entity->leashEnd = entity->leashTied ? anchor : Vec3{anchor.x, anchor.y + 0.9f, anchor.z};
    }
}

bool tieToFence(EntityManager& entities, int x, int y, int z) {
    bool tied = false;
    for (const auto& entity : entities.entities()) {
        if (entity->leashed && !entity->leashTied && entity->leashHolder == nullptr) {
            entity->leashTied = true;
            entity->leashAnchor = Vec3{static_cast<float>(x) + 0.5f, static_cast<float>(y) + 0.6f,
                                       static_cast<float>(z) + 0.5f};
            entity->leashEnd = entity->leashAnchor;
            tied = true;
        }
    }
    return tied;
}

void draw(GLuint shaderProgram, const EntityManager& entities) {
    for (const auto& entity : entities.entities()) {
        if (!entity->leashed || entity->dead)
            continue;
        if (ropeKnot == nullptr) { // a small brown cube, drawn many times along the rope
            LoadedImage skin;
            skin.width = skin.height = 16;
            for (int pixel = 0; pixel < 16 * 16; ++pixel) {
                const bool dark = (pixel % 3) == 0;
                skin.rgba.insert(skin.rgba.end(),
                                 {static_cast<unsigned char>(dark ? 92 : 128),
                                  static_cast<unsigned char>(dark ? 66 : 94),
                                  static_cast<unsigned char>(dark ? 40 : 58), 255});
            }
            const std::vector<ModelPart> cube = {
                {{0.0f, 0.0f, 0.0f}, {-0.5f, -0.5f, -0.5f}, {0.5f, 0.5f, 0.5f}, 0, 0}};
            ropeKnot = std::make_unique<SkinModel>(skin, cube, 1.0f / 16.0f);
        }
        if (!ropeKnot->isValid())
            return;
        if (entity->leashTied) { // the knot around the fence post
            if (fenceKnot == nullptr) {
                const std::vector<ModelPart> knot = {
                    {{0.0f, 0.0f, 0.0f}, {-3.0f, -4.0f, -3.0f}, {3.0f, 4.0f, 3.0f}, 0, 0}};
                fenceKnot = std::make_unique<SkinModel>(
                    "assets/textures/entity/lead_knot/lead_knot.png", knot, 1.0f / 16.0f);
            }
            if (fenceKnot->isValid())
                fenceKnot->draw(shaderProgram, entity->leashAnchor, 0.0f, nullptr, 0);
        }
        const Vec3 from{entity->position.x, entity->position.y + entity->height * 0.7f,
                        entity->position.z};
        const Vec3 to = entity->leashEnd;
        const float dx = to.x - from.x, dy = to.y - from.y, dz = to.z - from.z;
        const int count =
            std::min(200, 2 + static_cast<int>(std::sqrt(dx * dx + dy * dy + dz * dz) / 0.06f));
        for (int i = 0; i <= count; ++i) {
            const float t = static_cast<float>(i) / static_cast<float>(count);
            const Vec3 point{from.x + dx * t, from.y + dy * t - 1.2f * t * (1.0f - t),
                             from.z + dz * t}; // the rope sags in the middle
            ropeKnot->draw(shaderProgram, point, 0.0f, nullptr, 0);
        }
    }
}

void shutdown() {
    ropeKnot.reset();
    fenceKnot.reset();
}

} // namespace leads
