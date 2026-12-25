#pragma once

#include "BlockBreakParticles.hpp"
#include "BlockRaycast.hpp"
#include "Chunk.hpp"
#include "DroppedItems.hpp"

#include <functional>
#include <random>
#include <vector>

class World;

bool breakTargetedBlock(World& world, DroppedItems& droppedItems, BlockBreakParticles& particles,
                        Inventory& inventory, std::size_t toolSlot, const BlockRayHit& hit);
bool stripLog(World& world, Inventory& inventory, std::size_t toolSlot, const BlockRayHit& hit);
bool placeSelectedBlock(World& world, Inventory& inventory, const BlockRayHit& hit,
                        bool intersectsPlayer);
bool useFarmingItem(World& world, Inventory& inventory, const BlockRayHit& hit,
                    std::size_t toolSlot);
// COMPOSTER: adds compostable items or collects bone meal from a full composter.
bool useComposter(World& world, Inventory& inventory, const BlockRayHit& hit);
// REDSTONE_BONE_MEAL: fertilises the block at (x,y,z). True if something happened.
bool applyBoneMeal(World& world, int x, int y, int z);
bool harvestSweetBerryBush(World& world, DroppedItems& droppedItems, const BlockRayHit& hit);
// FARM_FIXES: landing on farmland can turn it back into dirt.
bool trampleFarmland(World& world, DroppedItems& droppedItems, Vec3 feet, float fallDistance);
void updateFarming(World& world, int centerX, int centerY, int centerZ, float deltaTime);
// BED: places a bed (two blocks), the head towards `lookDirection`.
bool placeBed(World& world, Inventory& inventory, const BlockRayHit& hit, Vec3 lookDirection,
              const std::function<bool(int, int, int)>& blockedByPlayer);
bool placeOakDoor(World& world, Inventory& inventory, const BlockRayHit& hit, Vec3 lookDirection,
                  const std::function<bool(int, int, int)>& blockedByPlayer);
bool toggleInteractiveBlock(World& world, const BlockRayHit& hit);
// NETHER_PORTAL: lights an intact 4x5 obsidian frame and fills its 2x3 opening.
bool igniteNetherPortal(World& world, const BlockRayHit& hit);
// WOOD_FENCES: places the fence gate in the selected slot, facing the way the player looks.
bool placeFenceGate(World& world, Inventory& inventory, const BlockRayHit& hit, Vec3 lookDirection,
                    const std::function<bool(int, int, int)>& blockedByPlayer);
// WOOD_SIGNS: places the sign in the selected slot (standing on a block, or on a wall).
bool placeSign(World& world, Inventory& inventory, const BlockRayHit& hit, Vec3 lookDirection);
// BELL
bool placeBell(World& world, Inventory& inventory, const BlockRayHit& hit, Vec3 lookDirection);
// BANNER
bool placeBanner(World& world, Inventory& inventory, const BlockRayHit& hit, Vec3 lookDirection);
// SHAPED_BLOCKS: places the slab / stairs / wall in the selected slot. `origin` and
// `lookDirection` are the camera position and direction (they give the half that was
// clicked and the way stairs face).
bool placeShapedBlock(World& world, Inventory& inventory, const BlockRayHit& hit, Vec3 origin,
                      Vec3 lookDirection,
                      const std::function<bool(int, int, int)>& blockedByPlayer);

// FIRE: burning cells. Flint and Steel lights one; a fire burns out, or spreads to nearby
// leaves / logs / dry grass and eats them. All fires are put out when the game closes.
struct FireCell {
    int x;
    int y;
    int z;
    float age;
    float lifetime;
    float tickTimer;
};

class FireManager {
  public:
    // Flint and Steel on the targeted face. True when a fire was lit.
    bool ignite(World& world, const BlockRayHit& hit);
    void update(World& world, float deltaTime);
    void extinguishAll(World& world);
    const std::vector<FireCell>& cells() const {
        return fires;
    }

  private:
    std::vector<FireCell> fires;
    bool addFire(World& world, int x, int y, int z);
};

// DRIPSTONE_INTERACTION: what pointed dripstone does while the game runs. The manager only
// changes blocks and calls the events below; the particles, the sounds and the damage are
// done by the callbacks you give it (set them once, see apply_dripstone_interaction.py).
// DRIPSTONE_FALLING: what a falling stalactite has touched so far (each creature is hurt once).
struct StalactiteImpact {
    bool playerHit{false};
    std::vector<const void*> hitEntities;
};

struct DripstoneEvents {
    // A drop forms at the tip of a stalactite (the tip cell). `lava` is for a lava source.
    std::function<void(int x, int y, int z, bool lava)> onDrip;
    // A stalactite broke loose: its cells from topY down to tipY (inclusive) are gone and the
    // tip lands on the block at landingY. `length` is the number of cells it had.
    std::function<void(int x, int z, int topY, int tipY, int landingY, int length)>
        onStalactiteFall;
    // A new cell of pointed dripstone grew at (x, y, z).
    std::function<void(int x, int y, int z)> onGrow;
    // A stalactite is falling (called after every cell it moves): its cells are topY (the top one)
    // down to tipY (the tip) at column (x, z), it has fallen `fallDistance` blocks so far and has
    // `length` cells. Hurt what it touches (use `impact` so that nothing is hurt twice).
    std::function<void(int x, int topY, int tipY, int z, float fallDistance, int length,
                       StalactiteImpact& impact)>
        onStalactiteTouch;
};
DripstoneEvents& dripstoneEvents();

// Damage of a falling stalactite on a creature: `fallDistance` is how far the tip fell before
// it reached the creature, `length` the number of cells (half hearts, at most 40).
int stalactiteDamage(int length, float fallDistance);

// Falling on the tip of a stalagmite: the fall counts this much longer, and the damage is
// multiplied (a 3 block fall already hurts).
constexpr float StalagmiteFallDistanceBonus = 2.5f;
constexpr float StalagmiteDamageMultiplier = 2.0f;
inline bool isStalagmiteTip(Block block) {
    return block == Block::PointedDripstoneUpTip;
}

// ANVIL: an anvil with nothing under it falls, one real block per step.
struct FallingAnvil {
    int x{0};
    int y{0}; // the cell it is in now
    int z{0};
    int fallen{0}; // blocks fallen so far
    float delay{0.1f};
    float velocity{0.0f};
    float pending{0.0f};
    bool playerHit{false}; // each creature is hurt once
    std::vector<const void*> hitEntities;
};
// Call once per frame. onMove runs after every block fallen, onLand once at the end.
void updateFallingAnvils(World& world, int centerX, int centerY, int centerZ, float deltaTime,
                         const std::function<void(FallingAnvil&)>& onMove,
                         const std::function<void(const FallingAnvil&)>& onLand);

class DripstoneManager {
  public:
    // Once per frame. Looks at the stalactites around the player about once per second.
    void update(World& world, int centerX, int centerY, int centerZ, float deltaTime);
    // One look: `unit` gives random numbers in [0, 1) (the tests give their own).
    void scan(World& world, int centerX, int centerY, int centerZ,
              const std::function<float()>& unit) const;

  private:
    float timer{0.0f};
};

// BUCKET: scoop water with an empty bucket, pour it with a full one. `solidHit` is the
// result of the normal block raycast (or null); `reach` is the interaction distance.
bool useBucket(World& world, Inventory& inventory, Vec3 origin, Vec3 direction, float reach,
               const BlockRayHit* solidHit);
bool useGlassBottle(World& world, Inventory& inventory, Vec3 origin, Vec3 direction, float reach,
                    const BlockRayHit* solidHit);

// LUSH_GLOW_BERRIES: pick the berries off a lit cave vine / plant a cave vine under a block.
bool pickGlowBerries(World& world, DroppedItems& droppedItems, const BlockRayHit& hit);
bool placeGlowBerries(World& world, Inventory& inventory, std::size_t toolSlot,
                      const BlockRayHit& hit);

// LUSH_PHASE3: lush plants that change while the game runs (big dripleaf tilting, cave vines
// growing).
class LushPlantManager {
  public:
    // Once per frame. `feet` is the player's position (his feet).
    void update(World& world, Vec3 feet, float deltaTime);

    static constexpr float TiltDelay = 0.6f;      // seconds on a leaf before it tilts
    static constexpr float ResetDelay = 3.0f;     // seconds a tilted leaf stays down
    static constexpr float GrowthInterval = 3.0f; // seconds between two looks at the vines
    static constexpr float GrowthChance = 0.12f;  // chance that a vine tip grows at one look
    static constexpr float BerryChance = 0.11f;   // chance that a new tip carries glow berries
    static constexpr int GrowthRadius = 16;       // vines this close to the player grow
    static constexpr int MaxVineLength = 25;
    static constexpr float BambooGrowthChance = 0.10f; // BAMBOO_FIX: per look (every 3 s) and stalk

  private:
    struct Leaf {
        int x;
        int y;
        int z;
        float timer;
        bool tilted;
    };
    std::vector<Leaf> leaves;
    float growthTimer{0.0f};
    std::mt19937 random{std::random_device{}()};

    void updateLeaves(World& world, Vec3 feet, float deltaTime);
    void growVines(World& world, int centerX, int centerY, int centerZ);
    void growBamboo(World& world, int centerX, int centerY, int centerZ); // BAMBOO_FIX
};

// BAMBOO_FIX: grows the bamboo stalk whose top block is at (x, topY, z) by one block (up to 16).
bool growBambooStalk(World& world, int x, int topY, int z);
// Bamboo stands on these (and on other bamboo).
inline bool isBambooSoil(Block block) {
    return block == Block::Grass || block == Block::SnowyGrass || block == Block::Dirt ||
           block == Block::CoarseDirt || block == Block::Podzol || block == Block::Sand ||
           block == Block::Gravel || block == Block::MudBlock || block == Block::MossBlock ||
           block == Block::RootedDirt;
}
