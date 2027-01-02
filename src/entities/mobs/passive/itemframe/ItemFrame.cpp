#include "entities/mobs/passive/itemframe/ItemFrame.hpp"

#include "TextureAtlas.hpp"
#include "World.hpp"
#include "entities/core/EntityManager.hpp"
#include "entities/render/SkinModel.hpp"

#include <cmath>
#include <fstream>
#include <iostream>
#include <memory>
#include <string>
#include <vector>

namespace {

std::unique_ptr<SkinModel> wallBack, wallBorder, flatBack, flatBorder;

// A 64x64 skin filled with one 16x16 block texture (or a plain color if it is missing).
LoadedImage tiled(const std::string& path, unsigned char r, unsigned char g, unsigned char b) {
    LoadedImage tile;
    const bool loaded = loadPngRgba(path, tile) && tile.width > 0 && tile.height > 0;
    LoadedImage skin;
    skin.width = skin.height = 64;
    for (int y = 0; y < 64; ++y) {
        for (int x = 0; x < 64; ++x) {
            if (loaded) {
                const std::size_t at =
                    static_cast<std::size_t>((y % tile.height) * tile.width + (x % tile.width)) * 4;
                skin.rgba.insert(skin.rgba.end(), tile.rgba.begin() + at,
                                 tile.rgba.begin() + at + 4);
            } else {
                skin.rgba.insert(skin.rgba.end(), {r, g, b, 255});
            }
        }
    }
    return skin;
}

ModelPart box(Vec3 low, Vec3 high) {
    return {{0.0f, 0.0f, 0.0f}, low, high, 0, 0};
}

void build() {
    if (wallBack != nullptr)
        return;
    const LoadedImage back = tiled("assets/textures/blocks/item_frame.png", 150, 90, 60);
    const LoadedImage wood = tiled("assets/textures/blocks/birch_planks.png", 196, 176, 118);
    constexpr float px = 1.0f / 16.0f;
    // Wall: flat in x/y, facing +z. Flat: the same frame lying in x/z.
    wallBack = std::make_unique<SkinModel>(
        back, std::vector<ModelPart>{box({-5, -5, -0.5f}, {5, 5, 0.0f})}, px);
    wallBorder = std::make_unique<SkinModel>(
        wood,
        std::vector<ModelPart>{box({-6, 5, -0.5f}, {6, 6, 0.5f}), box({-6, -6, -0.5f}, {6, -5, 0.5f}),
                               box({-6, -5, -0.5f}, {-5, 5, 0.5f}), box({5, -5, -0.5f}, {6, 5, 0.5f})},
        px);
    flatBack = std::make_unique<SkinModel>(
        back, std::vector<ModelPart>{box({-5, -0.25f, -5}, {5, 0.25f, 5})}, px);
    flatBorder = std::make_unique<SkinModel>(
        wood,
        std::vector<ModelPart>{box({-6, -0.5f, 5}, {6, 0.5f, 6}), box({-6, -0.5f, -6}, {6, 0.5f, -5}),
                               box({-6, -0.5f, -5}, {-5, 0.5f, 5}), box({5, -0.5f, -5}, {6, 0.5f, 5})},
        px);
}

} // namespace

ItemFrame::ItemFrame(int bx, int by, int bz, int nx, int ny, int nz)
    : Entity(Vec3{0.0f, 0.0f, 0.0f}, ny == 0 ? 0.6f : 0.75f, ny == 0 ? 0.75f : 0.12f, 1000000.0f),
      support{bx, by, bz}, face{nx, ny, nz} {
    const Vec3 middle = center();
    position = Vec3{middle.x, middle.y - height * 0.5f, middle.z};
    yaw = std::atan2(static_cast<float>(nx), static_cast<float>(nz)) * 57.29577951f;
}

Vec3 ItemFrame::center() const {
    constexpr float out = 0.5f + 0.5f / 16.0f;
    return Vec3{support[0] + 0.5f + face[0] * out, support[1] + 0.5f + face[1] * out,
                support[2] + 0.5f + face[2] * out};
}

void ItemFrame::update(World& world, Vec3, float) {
    knockback = Vec3{0.0f, 0.0f, 0.0f};
    velocity = Vec3{0.0f, 0.0f, 0.0f};
    Block block = Block::Stone;
    if (world.tryGetBlockAtWorld(support[0], support[1], support[2], block) && block == Block::Air)
        supportGone = true;
}

void ItemFrame::onHurt(bool) {
    hitByPlayer = true;
}

void ItemFrame::draw(GLuint shaderProgram) const {
    build();
    const Vec3 middle = center();
    const bool wall = face[1] == 0;
    for (const SkinModel* model : {wall ? wallBack.get() : flatBack.get(),
                                   wall ? wallBorder.get() : flatBorder.get()}) {
        if (model != nullptr && model->isValid())
            model->draw(shaderProgram, middle, wall ? yaw : 0.0f, nullptr, 0);
    }
}

Mat4 ItemFrame::itemModel() const {
    const Vec3 middle = center();
    const Vec3 spot{middle.x + face[0] * 0.05f, middle.y + face[1] * 0.05f,
                    middle.z + face[2] * 0.05f};
    Mat4 place{};
    if (face[1] == 0) {
        place = Mat4::translationYaw(spot, yaw);
    } else { // lying: the front of the item looks up (floor) or down (ceiling)
        const float s = face[1] > 0 ? 1.0f : -1.0f;
        place.value = {1.0f, 0.0f, 0.0f, 0.0f, 0.0f, 0.0f, -s,     0.0f,
                       0.0f, s,    0.0f, 0.0f, spot.x, spot.y, spot.z, 1.0f};
    }
    const float angle = -0.78539816f * static_cast<float>(rotation);
    const bool block = item.craftItem == CraftItem::None && item.tool == ToolType::None &&
                       item.armor == ArmorType::None;
    const float size = block ? 0.25f : 0.5f;
    const float c = std::cos(angle) * size;
    const float s = std::sin(angle) * size;
    Mat4 turn{};
    turn.value = {c,    s,    0.0f, 0.0f, -s,   c,    0.0f, 0.0f,
                  0.0f, 0.0f, size, 0.0f, 0.0f, 0.0f, 0.0f, 1.0f};
    return place * turn;
}

void ItemFrame::shutdown() {
    wallBack.reset();
    wallBorder.reset();
    flatBack.reset();
    flatBorder.reset();
}

void ItemFrame::saveAll(const std::filesystem::path& world, const EntityManager& entities) {
    std::error_code error;
    std::filesystem::create_directories(world, error);
    const auto temporary = world / "item_frames.dat.tmp";
    {
        std::ofstream out(temporary, std::ios::trunc);
        for (const auto& entity : entities.entities()) {
            if (entity->mobType() != MobType::ItemFrame || entity->dead)
                continue;
            const auto& frame = static_cast<const ItemFrame&>(*entity);
            const ItemStack& s = frame.item;
            out << frame.support[0] << ' ' << frame.support[1] << ' ' << frame.support[2] << ' '
                << frame.face[0] << ' ' << frame.face[1] << ' ' << frame.face[2] << ' '
                << frame.rotation << ' ' << static_cast<int>(s.type) << ' ' << s.count << ' '
                << static_cast<int>(s.craftItem) << ' ' << static_cast<int>(s.tool) << ' '
                << static_cast<int>(s.armor) << ' ' << s.durability << ' '
                << static_cast<int>(s.unbreakingLevel) << ' '
                << static_cast<int>(s.efficiencyLevel) << ' ' << s.mending;
            for (const auto level : s.extraEnchantments)
                out << ' ' << static_cast<int>(level);
            out << '\n';
        }
        if (!out) {
            std::cerr << "Could not save the item frames\n";
            return;
        }
    }
    std::filesystem::rename(temporary, world / "item_frames.dat", error);
    if (error)
        std::cerr << "Could not save the item frames: " << error.message() << '\n';
}

void ItemFrame::loadAll(const std::filesystem::path& world, EntityManager& entities) {
    std::ifstream in(world / "item_frames.dat");
    int bx, by, bz, nx, ny, nz;
    while (in >> bx >> by >> bz >> nx >> ny >> nz) {
        auto frame = std::make_unique<ItemFrame>(bx, by, bz, nx, ny, nz);
        int type = 0, count = 0, craft = 0, tool = 0, armor = 0, durability = 0, unbreaking = 0,
            efficiency = 0;
        bool mending = false;
        in >> frame->rotation >> type >> count >> craft >> tool >> armor >> durability >>
            unbreaking >> efficiency >> mending;
        ItemStack stack{static_cast<Block>(type), count, static_cast<ToolType>(tool), durability,
                        static_cast<CraftItem>(craft), static_cast<ArmorType>(armor)};
        stack.unbreakingLevel = static_cast<std::uint8_t>(unbreaking);
        stack.efficiencyLevel = static_cast<std::uint8_t>(efficiency);
        stack.mending = mending;
        for (auto& level : stack.extraEnchantments) {
            int value = 0;
            in >> value;
            level = static_cast<std::uint8_t>(value);
        }
        if (!in)
            break;
        frame->item = stack;
        entities.spawn(std::move(frame));
    }
}
