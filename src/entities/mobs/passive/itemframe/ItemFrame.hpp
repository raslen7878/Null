#pragma once

#include "Inventory.hpp"
#include "Math.hpp"
#include "entities/core/Entity.hpp"

#include <filesystem>

class EntityManager;

// ITEM_FRAME: hangs on a block face and shows one item. A hit takes the item out, a second
// hit (or losing the block behind) breaks the frame.
class ItemFrame : public Entity {
  public:
    // (bx, by, bz) is the block it hangs on, (nx, ny, nz) the face.
    ItemFrame(int bx, int by, int bz, int nx, int ny, int nz);

    void update(World& world, Vec3 playerPosition, float deltaTime) override;
    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;
    MobType mobType() const override {
        return MobType::ItemFrame;
    }

    // Full model matrix of the shown item (for DroppedItems::drawHeld).
    Mat4 itemModel() const;

    int support[3]{};
    int face[3]{};
    ItemStack item{};
    int rotation{0}; // 0..7, 45 degrees each
    bool hitByPlayer{false};
    bool supportGone{false};

    static void shutdown();
    // item_frames.dat of the world: written after every change.
    static void saveAll(const std::filesystem::path& world, const EntityManager& entities);
    static void loadAll(const std::filesystem::path& world, EntityManager& entities);

  private:
    Vec3 center() const;
};
