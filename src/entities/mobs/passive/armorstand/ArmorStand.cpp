#include "entities/mobs/passive/armorstand/ArmorStand.hpp"

#include "TextureAtlas.hpp"
#include "World.hpp"
#include "entities/core/EntityManager.hpp"
#include "entities/render/SkinModel.hpp"

#include <algorithm>
#include <cmath>
#include <fstream>
#include <iostream>
#include <map>
#include <sstream>
#include <memory>
#include <string>
#include <vector>

namespace {

std::unique_ptr<SkinModel> standModel;
std::unique_ptr<SkinModel> armsModel;

constexpr float BreakWindow = 1.0f; // the second hit must come within this time
std::map<std::string, std::unique_ptr<SkinModel>> layers; // "layer/material"

std::string materialOf(ArmorType type) {
    switch (type) {
#define MATERIAL(prefix, name)                                                                     \
    case ArmorType::prefix##Helmet:                                                                \
    case ArmorType::prefix##Chestplate:                                                            \
    case ArmorType::prefix##Leggings:                                                              \
    case ArmorType::prefix##Boots:                                                                 \
        return name;
        MATERIAL(Iron, "iron")
        MATERIAL(Diamond, "diamond")
        MATERIAL(Leather, "leather")
        MATERIAL(Gold, "gold")
        MATERIAL(Chainmail, "chainmail")
        MATERIAL(Netherite, "netherite")
        MATERIAL(Copper, "copper")
#undef MATERIAL
    case ArmorType::TurtleShell:
        return "turtle_scute";
    default:
        return "";
    }
}

ModelPart box(Vec3 low, Vec3 high, int u, int v, float inflate = 0.0f) {
    ModelPart part{{0.0f, 0.0f, 0.0f}, low, high, u, v};
    part.inflate = inflate;
    return part;
}

// Leather textures are grey: dye them brown, then copy the undyed overlay on top.
void dyeLeather(LoadedImage& image, const std::string& overlayPath) {
    constexpr int brown[3] = {0xA0, 0x65, 0x40};
    for (std::size_t i = 0; i + 3 < image.rgba.size(); i += 4)
        for (std::size_t c = 0; c < 3; ++c)
            image.rgba[i + c] = static_cast<unsigned char>(image.rgba[i + c] * brown[c] / 255);
    LoadedImage overlay;
    if (!std::filesystem::exists(overlayPath) || !loadPngRgba(overlayPath, overlay) ||
        overlay.rgba.size() != image.rgba.size())
        return;
    for (std::size_t i = 0; i + 3 < image.rgba.size(); i += 4)
        if (overlay.rgba[i + 3] > 127)
            std::copy_n(overlay.rgba.begin() + static_cast<std::ptrdiff_t>(i), 4,
                        image.rgba.begin() + static_cast<std::ptrdiff_t>(i));
}

// The 64x32 armor layer of one piece, loaded the first time it is drawn.
const SkinModel* armorModel(ArmorSlot slot, const std::string& material) {
    const std::string key = std::to_string(static_cast<int>(slot)) + "/" + material;
    const auto found = layers.find(key);
    if (found != layers.end())
        return found->second.get();
    const bool leggings = slot == ArmorSlot::Leggings;
    // Same folders as PlayerAvatar.
    const std::string folder = std::string("assets/textures/entity/") +
                               (leggings ? "humanoid_leggings/" : "humanoid/");
    const std::string path = folder + material + ".png";
    std::vector<ModelPart> parts;
    if (slot == ArmorSlot::Helmet) {
        parts = {box({-4, 24, -4}, {4, 32, 4}, 0, 0, 1.0f)};
    } else if (slot == ArmorSlot::Chestplate) {
        parts = {box({-4, 12, -2}, {4, 24, 2}, 16, 16, 1.0f),
                 box({-8, 12, -2}, {-4, 24, 2}, 40, 16, 1.0f),
                 box({4, 12, -2}, {8, 24, 2}, 40, 16, 1.0f)};
    } else {
        const float inflate = leggings ? 0.5f : 1.0f;
        parts = {box({-4, 0, -2}, {0, 12, 2}, 0, 16, inflate),
                 box({0, 0, -2}, {4, 12, 2}, 0, 16, inflate)};
        if (leggings)
            parts.push_back(box({-4, 12, -2}, {4, 24, 2}, 16, 16, inflate));
    }
    std::unique_ptr<SkinModel> model;
    LoadedImage image;
    if (loadPngRgba(path, image)) {
        if (material == "leather")
            dyeLeather(image, folder + "leather_overlay.png");
        model = std::make_unique<SkinModel>(image, parts, 1.0f / 16.0f);
        if (!model->isValid())
            model.reset();
    }
    if (!model)
        std::cerr << "Could not load armor layer '" << path << "'\n";
    return (layers[key] = std::move(model)).get();
}

} // namespace

ArmorStand::ArmorStand(Vec3 feetPosition, float yawDegrees)
    : Entity(feetPosition, 0.5f, 1.975f, 1000000.0f) {
    yaw = yawDegrees;
}

void ArmorStand::update(World& world, Vec3, float deltaTime) {
    sinceHit += deltaTime;
    knockback = Vec3{0.0f, 0.0f, 0.0f};
    velocity.x = 0.0f;
    velocity.z = 0.0f;

    // Falls when the block under it is gone. An unloaded chunk holds it in place.
    const float dt = std::clamp(deltaTime, 0.0f, 0.05f);
    const int x = static_cast<int>(std::floor(position.x));
    const int z = static_cast<int>(std::floor(position.z));
    const int below = static_cast<int>(std::floor(position.y - 0.01f));
    Block block = Block::Air;
    if (!world.tryGetBlockAtWorld(x, below, z, block) || world.isSolidAtBlock(x, below, z)) {
        velocity.y = 0.0f;
        return;
    }
    velocity.y = std::max(velocity.y - 32.0f * dt, -20.0f);
    const float next = position.y + velocity.y * dt;
    const int landing = static_cast<int>(std::floor(next));
    if (world.isSolidAtBlock(x, landing, z)) {
        position.y = static_cast<float>(landing + 1);
        velocity.y = 0.0f;
    } else {
        position.y = next;
    }
}

void ArmorStand::onHurt(bool) {
    if (sinceHit <= BreakWindow)
        broken = true; // main drops the items and plays the break sound
    else
        pendingSounds.push_back(MobSound::ArmorStandHit);
    sinceHit = 0.0f;
}

Mat4 ArmorStand::handModel() const {
    return multiply(Mat4::translationYaw(position, yaw),
                    translationMatrix(Vec3{-5.0f / 16.0f, 22.0f / 16.0f, 0.0f}));
}

void ArmorStand::draw(GLuint shaderProgram) const {
    if (standModel == nullptr) {
        // The boxes and 64x64 skin positions of Minecraft's armor stand (arms hidden).
        const std::vector<ModelPart> parts = {
            box({-1, 23, -1}, {1, 30, 1}, 0, 0),           // head
            box({-6, 21, -1.5f}, {6, 24, 1.5f}, 0, 26),    // shoulders
            box({-2.9f, 1, -1}, {-0.9f, 12, 1}, 8, 0),     // right leg
            box({0.9f, 1, -1}, {2.9f, 12, 1}, 40, 16),     // left leg
            box({-3, 14, -1}, {-1, 21, 1}, 16, 0),         // right body stick
            box({1, 14, -1}, {3, 21, 1}, 48, 16),          // left body stick
            box({-4, 12, -1}, {4, 14, 1}, 0, 48),          // waist
            box({-6, 0, -6}, {6, 1, 6}, 0, 32)};           // base plate
        standModel = std::make_unique<SkinModel>(
            "assets/textures/entity/armorstand/wood.png", parts, 1.0f / 16.0f);
        if (!standModel->isValid())
            std::cerr << "Could not load assets/textures/entity/armorstand/wood.png\n";
    }
    if (standModel->isValid())
        standModel->draw(shaderProgram, position, yaw, nullptr, 0);
    if (!handItem.empty()) { // arms show only while it holds something
        if (armsModel == nullptr) {
            const std::vector<ModelPart> arms = {box({-7, 12, -1}, {-5, 24, 1}, 24, 0),
                                                 box({5, 12, -1}, {7, 24, 1}, 32, 16)};
            armsModel = std::make_unique<SkinModel>("assets/textures/entity/armorstand/wood.png",
                                                    arms, 1.0f / 16.0f);
        }
        if (armsModel->isValid())
            armsModel->draw(shaderProgram, position, yaw, nullptr, 0);
    }
    for (std::size_t slot = 0; slot < ArmorSlotCount; ++slot) {
        if (!armor[slot].isArmor())
            continue;
        const std::string material = materialOf(armor[slot].armor);
        if (material.empty())
            continue;
        if (const SkinModel* model = armorModel(static_cast<ArmorSlot>(slot), material))
            model->draw(shaderProgram, position, yaw, nullptr, 0);
    }
}

void ArmorStand::shutdown() {
    standModel.reset();
    armsModel.reset();
    layers.clear();
}

void ArmorStand::saveAll(const std::filesystem::path& world, const EntityManager& entities) {
    std::error_code error;
    std::filesystem::create_directories(world, error);
    const auto path = world / "armor_stands.dat";
    const auto temporary = world / "armor_stands.dat.tmp";
    {
        std::ofstream out(temporary, std::ios::trunc);
        for (const auto& entity : entities.entities()) {
            if (entity->mobType() != MobType::ArmorStand || entity->dead)
                continue;
            const auto& stand = static_cast<const ArmorStand&>(*entity);
            out << stand.position.x << ' ' << stand.position.y << ' ' << stand.position.z << ' '
                << stand.yaw;
            for (const ItemStack& piece : stand.armor) {
                out << ' ' << static_cast<int>(piece.isArmor() ? piece.armor : ArmorType::None)
                    << ' ' << piece.durability << ' ' << static_cast<int>(piece.unbreakingLevel)
                    << ' ' << static_cast<int>(piece.efficiencyLevel) << ' ' << piece.mending;
                for (const auto level : piece.extraEnchantments)
                    out << ' ' << static_cast<int>(level);
            }
            const ItemStack& hand = stand.handItem;
            out << ' ' << static_cast<int>(hand.type) << ' ' << hand.count << ' '
                << static_cast<int>(hand.tool) << ' ' << hand.durability << ' '
                << static_cast<int>(hand.craftItem) << ' ' << static_cast<int>(hand.armor) << ' '
                << static_cast<int>(hand.unbreakingLevel) << ' '
                << static_cast<int>(hand.efficiencyLevel) << ' ' << hand.mending;
            for (const auto level : hand.extraEnchantments)
                out << ' ' << static_cast<int>(level);
            out << '\n';
        }
        if (!out) {
            std::cerr << "Could not save the armor stands\n";
            return;
        }
    }
    std::filesystem::rename(temporary, path, error);
    if (error)
        std::cerr << "Could not save the armor stands: " << error.message() << '\n';
}

void ArmorStand::loadAll(const std::filesystem::path& world, EntityManager& entities) {
    std::ifstream file(world / "armor_stands.dat");
    float x = 0, y = 0, z = 0, yaw = 0;
    std::string line;
    while (std::getline(file, line)) { // one stand per line; old saves have no hand item
        std::istringstream in(line);
        if (!(in >> x >> y >> z >> yaw))
            continue;
        auto stand = std::make_unique<ArmorStand>(Vec3{x, y, z}, yaw);
        for (ItemStack& piece : stand->armor) {
            int type = 0, durability = 0, unbreaking = 0, efficiency = 0;
            bool mending = false;
            in >> type >> durability >> unbreaking >> efficiency >> mending;
            EnchantmentLevels levels{};
            for (auto& level : levels) {
                int value = 0;
                in >> value;
                level = static_cast<std::uint8_t>(value);
            }
            const auto armorType = static_cast<ArmorType>(type);
            if (!isValidArmorType(armorType))
                continue;
            piece = ItemStack{Block::Air, 1, ToolType::None, durability, CraftItem::None,
                              armorType};
            piece.unbreakingLevel = static_cast<std::uint8_t>(unbreaking);
            piece.efficiencyLevel = static_cast<std::uint8_t>(efficiency);
            piece.mending = mending;
            piece.extraEnchantments = levels;
        }
        if (!in)
            continue;
        int type = 0, count = 0, tool = 0, durability = 0, craft = 0, worn = 0;
        int unbreaking = 0, efficiency = 0;
        bool mending = false;
        if (in >> type >> count >> tool >> durability >> craft >> worn >> unbreaking >>
            efficiency >> mending) {
            ItemStack hand{static_cast<Block>(type),       count,
                           static_cast<ToolType>(tool),    durability,
                           static_cast<CraftItem>(craft),  static_cast<ArmorType>(worn)};
            hand.unbreakingLevel = static_cast<std::uint8_t>(unbreaking);
            hand.efficiencyLevel = static_cast<std::uint8_t>(efficiency);
            hand.mending = mending;
            for (auto& level : hand.extraEnchantments) {
                int value = 0;
                in >> value;
                level = static_cast<std::uint8_t>(value);
            }
            if (in && !hand.empty() && hand.count > 0)
                stand->handItem = hand;
        }
        entities.spawn(std::move(stand));
    }
}
