#include "IllagerMagic.hpp"

#include "TextureAtlas.hpp"
#include "World.hpp"
#include "entities/mobs/hostile/pillager/Pillager.hpp"
#include "entities/mobs/hostile/vex/Vex.hpp"
#include "entities/render/SkinModel.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <memory>

namespace {

enum Part { Base, FrontJaw, BackJaw, PartCount };
std::unique_ptr<SkinModel> fangModel;
constexpr float FangLife = 1.1f;
constexpr int MaximumVexes = 6;

} // namespace

bool IllagerMagic::initialize() {
    std::vector<ModelPart> parts(PartCount); // skin 64 x 32
    parts[Base] = {{0, 0, 0}, {-5, -12, -5}, {5, 0, 5}, 0, 0};
    // two jaws facing each other: 4 thick, 8 wide, hinged left and right
    parts[FrontJaw] = {{-2, 0, 0}, {-2, 0, -4}, {2, 14, 4}, 40, 0};
    parts[BackJaw] = {{2, 0, 0}, {-2, 0, -4}, {2, 14, 4}, 40, 0};
    fangModel = std::make_unique<SkinModel>("assets/textures/entity/illager/evoker_fangs.png",
                                            parts, 1.0f / 16.0f);
    if (!fangModel->isValid()) { // no picture: plain bone colour, never invisible fangs
        LoadedImage plain;
        plain.width = 64;
        plain.height = 32;
        for (int i = 0; i < 64 * 32; ++i)
            plain.rgba.insert(plain.rgba.end(), {190, 180, 160, 255});
        fangModel = std::make_unique<SkinModel>(plain, parts, 1.0f / 16.0f);
    }
    if (!fangModel->isValid()) {
        fangModel.reset();
        return false;
    }
    return true;
}

void IllagerMagic::shutdown() {
    fangModel.reset();
}

std::vector<IllagerMagic::Hit> IllagerMagic::update(float deltaTime, const World& world,
                                                    EntityManager& entities, Vec3 playerPosition,
                                                    bool& fangSound) {
    std::vector<Hit> hits;
    std::vector<Vec3> summons; // spawned after the loop: it must not change the list
    int vexCount = 0;
    for (const auto& entity : entities.entities()) {
        if (entity->dead || entity->dying)
            continue;
        if (entity->mobType() == MobType::Vex) {
            ++vexCount;
            if (static_cast<Vex*>(entity.get())->hunt(playerPosition, deltaTime))
                hits.push_back({entity->position, 9.0f});
            continue;
        }
        if (entity->mobType() != MobType::Pillager)
            continue;
        auto* illager = static_cast<Pillager*>(entity.get());
        if (illager->takeFangSpell()) {
            const Vec3 from = illager->position;
            const float dx = playerPosition.x - from.x;
            const float dz = playerPosition.z - from.z;
            const float length = std::max(0.1f, std::hypot(dx, dz));
            const float aim = std::atan2(dx, dz);
            const int top = static_cast<int>(std::floor(std::max(from.y, playerPosition.y))) + 1;
            // one fang on the ground at this angle and distance from the evoker
            const auto place = [&](float angle, float reach, float delay) {
                Vec3 spot{from.x + std::sin(angle) * reach, from.y,
                          from.z + std::cos(angle) * reach};
                const int x = static_cast<int>(std::floor(spot.x));
                const int z = static_cast<int>(std::floor(spot.z));
                for (int y = top; y >= top - 5; --y) {
                    if (world.isSolidAtBlock(x, y - 1, z) && !world.isSolidAtBlock(x, y, z)) {
                        spot.y = static_cast<float>(y);
                        fangs.push_back({spot, angle * 57.29577951f, delay});
                        break;
                    }
                }
            };
            if (length < 3.0f) { // player close: two rings around the evoker
                for (int i = 0; i < 5; ++i)
                    place(aim + static_cast<float>(i) * 1.2566371f, 1.5f, 0.0f);
                for (int i = 0; i < 8; ++i)
                    place(aim + static_cast<float>(i) * 0.7853982f + 1.2566371f, 2.5f, 0.15f);
            } else { // a line towards the player
                for (int i = 0; i < 16; ++i)
                    place(aim, 1.25f * static_cast<float>(i + 1), 0.05f * static_cast<float>(i));
            }
        }
        if (illager->takeVexSpell()) {
            for (int i = 0; i < 3; ++i) {
                summons.push_back({illager->position.x + static_cast<float>(i - 1),
                                   illager->position.y + 2.0f, illager->position.z});
            }
        }
    }
    for (const Vec3& spot : summons) {
        if (vexCount >= MaximumVexes)
            break;
        entities.spawn(std::make_unique<Vex>(spot));
        ++vexCount;
    }

    for (Fang& fang : fangs) {
        if (fang.delay > 0.0f) {
            fang.delay -= deltaTime;
            continue;
        }
        fang.age += deltaTime;
        if (!fang.bitten && fang.age > 0.35f) {
            fang.bitten = true;
            fangSound = true;
            if (std::hypot(playerPosition.x - fang.position.x, playerPosition.z - fang.position.z) <
                    0.8f &&
                std::fabs(playerPosition.y - fang.position.y) < 1.5f) {
                hits.push_back({fang.position, 6.0f});
            }
        }
    }
    fangs.erase(std::remove_if(fangs.begin(), fangs.end(),
                               [](const Fang& fang) { return fang.age > FangLife; }),
                fangs.end());
    return hits;
}

void IllagerMagic::draw(GLuint shaderProgram) const {
    if (!fangModel)
        return;
    for (const Fang& fang : fangs) {
        if (fang.delay > 0.0f)
            continue;
        std::array<float, PartCount> angles{};
        std::array<float, PartCount> roll{};
        // wide open while rising, then they snap shut and cross a little
        const float shut = std::clamp((fang.age - 0.28f) * 12.0f, 0.0f, 1.0f);
        const float open = 40.0f - 47.0f * shut * shut;
        roll[FrontJaw] = open;
        roll[BackJaw] = -open;
        std::array<float, PartCount> yaws{}; // turned around: its teeth face the other jaw
        yaws[FrontJaw] = 180.0f;
        // rises out of the ground, then sinks back
        const float rise = std::min({1.0f, fang.age * 5.0f, (FangLife - fang.age) * 4.0f});
        Vec3 position = fang.position;
        position.y -= (1.0f - std::max(0.0f, rise)) * 0.9f;
        fangModel->draw(shaderProgram, position, fang.yaw, angles.data(), angles.size(), 0.0f, 0.0f,
                        yaws.data(), roll.data());
    }
}
