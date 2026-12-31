#pragma once

#include "Inventory.hpp"
#include "entities/core/Entity.hpp"

#include <array>
#include <filesystem>

class EntityManager;

// ARMOR_STAND: holds one piece per armor slot. Any hit breaks it.
class ArmorStand : public Entity {
  public:
    ArmorStand(Vec3 feetPosition, float yawDegrees);

    void update(World& world, Vec3 playerPosition, float deltaTime) override;
    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;
    // Matrix of the right hand, for drawing the held item.
    Mat4 handModel() const;
    MobType mobType() const override {
        return MobType::ArmorStand;
    }

    std::array<ItemStack, ArmorSlotCount> armor{};
    ItemStack handItem{};
    bool broken{false};

  private:
    float sinceHit{100.0f}; // seconds since the last hit

  public:
    static void shutdown();
    // armor_stands.dat of the world: written after every change.
    static void saveAll(const std::filesystem::path& world, const EntityManager& entities);
    static void loadAll(const std::filesystem::path& world, EntityManager& entities);
};
