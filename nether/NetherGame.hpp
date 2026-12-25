#pragma once

#include <functional>
#include <cstddef>
#include "Math.hpp"

struct GLFWwindow;

namespace nether {

struct SharedWeaponStats {
    float damage{1.0f};
    float cooldown{0.25f};
    float knockback{3.0f};
    bool sword{false};
};

// Runs the Nether dimension in an already-created OpenGL window/context.
// Returns when the player leaves the dimension (Escape in standalone mode).
int runGame(GLFWwindow* window,
            const std::function<void(std::size_t)>& selectSharedHotbar = {},
            const std::function<void(bool, double, double)>& drawSharedHud = {},
            const std::function<void(double, double, bool)>& clickSharedInventory = {},
            const std::function<void(bool)>& setSharedInventoryOpen = {},
            const std::function<bool(int, ::Vec3)>& spawnSharedDrop = {},
            const std::function<void(::Vec3, float,
                const std::function<bool(::Vec3)>&)>& updateSharedDrops = {},
            const std::function<void(const Mat4&, const Mat4&)>& drawSharedDrops = {},
            const std::function<SharedWeaponStats()>& getSharedWeaponStats = {},
            const std::function<void()>& damageSharedWeapon = {},
            const std::function<bool()>& sharedPlayerWearsGold = {},
            const std::function<void(float, ::Vec3)>& damageSharedPlayer = {},
            const std::function<void(float, float, bool, bool)>& drawSharedHand = {},
            const std::function<void(double, double, int, ::Vec3, ::Vec3)>& dropSharedStack = {},
            const std::function<int(bool)>& sharedPlaceBlock = {},
            // NETHER_LAVA
            const std::function<void(bool, float,
                const std::function<bool(float, float, float)>&)>& sharedLavaTick = {});   // NETHER_HAND

}
