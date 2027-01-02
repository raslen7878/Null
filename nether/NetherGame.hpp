#pragma once

#include <functional>
#include <cstddef>
#include <string>
#include "Math.hpp"

struct GLFWwindow;

namespace nether {

struct SharedWeaponStats {
    float damage{1.0f};
    float cooldown{0.25f};
    float knockback{3.0f};
    bool sword{false};
};

// REDSTONE_NETHER_LINK2: how the overworld and the Nether talk to each other.
struct NetherLink {
    // in: where the player stood in the overworld when entering
    bool hasEntry{false};
    std::string saveDirectory; // NETHER_SAVE: the world folder (empty = do not save)
    // PIGLIN_BARTER
    std::function<bool()> takeHeldGold;            // one gold ingot from the hand
    std::function<bool(::Vec3)> takeThrownGold;    // one gold ingot lying near this point
    std::function<void(::Vec3, ::Vec3)> giveBarter; // (from, towards the player)
    std::function<void()> standOnMagma; // MAGMA_DAMAGE
    float entryX{0.0f}, entryY{0.0f}, entryZ{0.0f};
    // out: the player left through a portal -> overworld position of the portal it belongs to
    bool exitedByPortal{false};
    float exitX{0.0f}, exitY{0.0f}, exitZ{0.0f};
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
                const std::function<bool(float, float, float)>&)>& sharedLavaTick = {},   // NETHER_HAND
            // REDSTONE_NETHER_MOBS: (EntityType, overworld position, killed by the player) / per-frame status tick
            const std::function<void(int, ::Vec3, bool)>& onMobKilled = {},
            const std::function<void(float)>& sharedStatusTick = {},
            NetherLink* link = nullptr);   // REDSTONE_NETHER_LINK2

}
