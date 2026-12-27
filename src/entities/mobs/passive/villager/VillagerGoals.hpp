// VILLAGER-JOBS
#pragma once

#include "World.hpp"
#include "entities/ai/AiMath.hpp"
#include "entities/ai/goal/Goal.hpp"
#include "entities/core/Mob.hpp"
#include "entities/mobs/passive/villager/Villager.hpp"

#include <algorithm>
#include <cmath>
#include <vector>

namespace villager_jobs {

// Job-site block -> profession.
// TOOLSMITH: add Block::SmithingTable here once the block exists.
inline VillagerModel::Profession professionForJobSite(Block block) {
    using Profession = VillagerModel::Profession;
    if (isComposterBlock(block))
        return Profession::Farmer;
    if (isBarrelBlock(block))
        return Profession::Fisherman;
    switch (block) {
    case Block::BlastFurnace:
    case Block::LitBlastFurnace:
        return Profession::Armorer;
    case Block::Smoker:
    case Block::LitSmoker:
        return Profession::Butcher;
    case Block::CartographyTable:
        return Profession::Cartographer;
    case Block::BrewingStand:
        return Profession::Cleric;
    case Block::FletchingTable:
        return Profession::Fletcher;
    case Block::WaterCauldron1:
    case Block::WaterCauldron2:
    case Block::WaterCauldron3:
    case Block::Cauldron:
        return Profession::Leatherworker;
    case Block::Lectern:
        return Profession::Librarian;
    case Block::Stonecutter:
        return Profession::Mason;
    case Block::Loom:
        return Profession::Shepherd;
    case Block::SmithingTable:
        return Profession::Toolsmith;
    case Block::Grindstone:
        return Profession::Weaponsmith;
    default:
        return Profession::None;
    }
}

// Fully grown: stage 7 (wheat, carrots, potatoes) or 3 (beetroot).
inline bool isMatureCrop(Block block) {
    if (!isCropBlock(block))
        return false;
    const bool beetroot = block >= Block::BeetrootStage0 && block <= Block::BeetrootStage3;
    return cropGrowthStage(block) >= (beetroot ? 3 : 7);
}

// Slot in Villager::cropPockets(): 0 wheat, 1 carrot, 2 potato, 3 beetroot.
inline int cropPocketIndex(Block crop) {
    if (isWheatCrop(crop))
        return 0;
    if (isCarrotCrop(crop))
        return 1;
    if (isPotatoCrop(crop))
        return 2;
    return 3;
}

inline float horizontalDistanceSquared(const Mob& mob, const Cell& cell) {
    const float dx = mob.position.x - (static_cast<float>(cell.x) + 0.5f);
    const float dz = mob.position.z - (static_cast<float>(cell.z) + 0.5f);
    return dx * dx + dz * dz;
}

inline Cell cellOf(const Mob& mob) {
    return {static_cast<int>(std::floor(mob.position.x)),
            static_cast<int>(std::floor(mob.position.y + 0.1f)),
            static_cast<int>(std::floor(mob.position.z))};
}

// A feet cell next to `site` where the villager can stand (free, free above, ground below,
// not in water). The one closest to the mob wins.
inline bool standingSpotBeside(const Mob& mob, const World& world, const Cell& site, Cell& out) {
    static const int offsets[4][2] = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}};
    static const int heights[3] = {0, 1, -1};
    float best = 0.0f;
    bool found = false;
    for (const auto& offset : offsets) {
        for (const int dy : heights) {
            const Cell spot{site.x + offset[0], site.y + dy, site.z + offset[1]};
            if (!world.isChunkLoadedAt(spot.x, spot.z))
                continue;
            if (world.isSolidAtBlock(spot.x, spot.y, spot.z) ||
                world.isSolidAtBlock(spot.x, spot.y + 1, spot.z) ||
                !world.isSolidAtBlock(spot.x, spot.y - 1, spot.z)) {
                continue;
            }
            Block block = Block::Air;
            if (world.tryGetBlockAtWorld(spot.x, spot.y, spot.z, block) && isWaterBlock(block)) {
                continue;
            }
            const float distance = horizontalDistanceSquared(mob, spot);
            if (!found || distance < best) {
                best = distance;
                out = spot;
                found = true;
            }
        }
    }
    return found;
}

// ---- job sites ------------------------------------------------------------------------
// Nearest job-site block that no other villager owns. `wanted` == None accepts any job.
inline bool findFreeJobSite(const Villager& villager, World& world,
                            VillagerModel::Profession wanted, Cell& out,
                            VillagerModel::Profession& job) {
    constexpr int Radius = 12;
    constexpr int Height = 3;
    const Cell origin = cellOf(villager);
    float best = 0.0f;
    bool found = false;
    for (int dx = -Radius; dx <= Radius; ++dx) {
        for (int dz = -Radius; dz <= Radius; ++dz) {
            if (!world.isChunkLoadedAt(origin.x + dx, origin.z + dz))
                continue;
            for (int dy = -Height; dy <= Height; ++dy) {
                const Cell cell{origin.x + dx, origin.y + dy, origin.z + dz};
                Block block = Block::Air;
                if (!world.tryGetBlockAtWorld(cell.x, cell.y, cell.z, block))
                    continue;
                const VillagerModel::Profession candidate = professionForJobSite(block);
                if (candidate == VillagerModel::Profession::None ||
                    (wanted != VillagerModel::Profession::None && candidate != wanted) ||
                    claimedByOther(cell, &villager) ||
                    (villager.unreachableSite && *villager.unreachableSite == cell)) {
                    continue;
                }
                const float distance = horizontalDistanceSquared(villager, cell);
                if (!found || distance < best) {
                    best = distance;
                    out = cell;
                    job = candidate;
                    found = true;
                }
            }
        }
    }
    return found;
}

// Drops a broken job site and gives a villager with a job a free one. A villager that
// loses its block before its first trade also loses the job (as in vanilla).
inline void maintainJobSite(Villager& villager) {
    const VillagerModel::Profession job = villager.getProfession();
    if (job == VillagerModel::Profession::None || job == VillagerModel::Profession::Nitwit)
        return;
    World& world = villager.world();
    if (villager.jobSite()) {
        const Cell site = *villager.jobSite();
        Block block = Block::Air;
        const bool tooFar = horizontalDistanceSquared(villager, site) > 20.0f * 20.0f;
        if (!tooFar && (!world.isChunkLoadedAt(site.x, site.z) ||
                        !world.tryGetBlockAtWorld(site.x, site.y, site.z, block) ||
                        professionForJobSite(block) == job)) {
            return;
        }
        if (villager.isTrading())
            return; // decide after the screen is closed
        villager.leaveJobSite();
        if (villager.trader().level == 1 && villager.trader().xp == 0) {
            villager.setProfession(VillagerModel::Profession::None);
            return;
        }
    }
    Cell cell;
    VillagerModel::Profession found{VillagerModel::Profession::None};
    if (findFreeJobSite(villager, world, job, cell, found))
        villager.takeJobSite(cell);
}

// ---- AcquireJobGoal -------------------------------------------------------------------
// An adult villager without a job walks to the nearest job-site block and takes the job.
class AcquireJobGoal : public Goal {
  public:
    AcquireJobGoal(Villager& owner, float speed) : villager(owner), speedModifier(speed) {
        setFlags(Flag::Move | Flag::Look);
    }

    bool canUse() override {
        if (villager.isBabyVillager() ||
            villager.getProfession() != VillagerModel::Profession::None) {
            return false;
        }
        if (--searchDelay > 0)
            return false;
        searchDelay = adjustedTickDelay(100 + AiMath::randomInt(100)); // 5-10 s
        return findJobSite();
    }

    bool canContinueToUse() override {
        return !gaveUp && villager.getProfession() == VillagerModel::Profession::None &&
               elapsed < MaxTicks && siteStillThere();
    }

    void start() override {
        elapsed = 0;
        retries = 0;
        gaveUp = false;
        if (!moveToSite())
            gaveUp = true;
    }

    void stop() override {
        villager.navigation.stop();
    }

    void tick() override {
        ++elapsed;
        villager.lookControl.setLookAt(static_cast<float>(site.x) + 0.5f,
                                       static_cast<float>(site.y) + 0.5f,
                                       static_cast<float>(site.z) + 0.5f);
        if (isNearSite()) {
            if (claimedByOther(site, &villager)) {
                gaveUp = true; // somebody was faster
                return;
            }
            villager.takeJobSite(site);
            villager.setProfession(job); // canContinueToUse() is false from now on
            return;
        }
        if (villager.navigation.isDone()) {
            if (++retries > 3 || !moveToSite())
                gaveUp = true;
        }
    }

  private:
    static constexpr int SearchRadius = 12;
    static constexpr int SearchHeight = 3;
    static constexpr int MaxTicks = 300; // full AI ticks (10 per second) = 30 s

    Villager& villager;
    float speedModifier;
    Cell site;
    VillagerModel::Profession job{VillagerModel::Profession::None};
    int searchDelay{20};
    int elapsed{0};
    int retries{0};
    bool gaveUp{false};

    bool findJobSite() {
        return findFreeJobSite(villager, villager.world(), VillagerModel::Profession::None, site,
                               job);
    }

    bool siteStillThere() const {
        Block block = Block::Air;
        return villager.world().tryGetBlockAtWorld(site.x, site.y, site.z, block) &&
               professionForJobSite(block) == job;
    }

    bool isNearSite() const {
        return horizontalDistanceSquared(villager, site) <= 2.5f * 2.5f &&
               std::fabs(villager.position.y - static_cast<float>(site.y)) <= 2.0f;
    }

    bool moveToSite() {
        Cell spot;
        if (!standingSpotBeside(villager, villager.world(), site, spot))
            return false;
        const Vec3 target{static_cast<float>(spot.x) + 0.5f, static_cast<float>(spot.y),
                          static_cast<float>(spot.z) + 0.5f};
        return villager.navigation.moveTo(target, 0, speedModifier);
    }
};

// ---- RestockGoal ----------------------------------------------------------------------
// A villager with used offers walks to its job-site block and restocks them there.
class RestockGoal : public Goal {
  public:
    RestockGoal(Villager& owner, float speed) : villager(owner), speedModifier(speed) {
        setFlags(Flag::Move | Flag::Look);
    }

    bool canUse() override {
        if (--searchDelay > 0)
            return false;
        searchDelay = adjustedTickDelay(60 + AiMath::randomInt(60)); // 3-6 s
        return wanted();
    }

    bool canContinueToUse() override {
        return !gaveUp && elapsed < MaxTicks && wanted();
    }

    void start() override {
        elapsed = 0;
        gaveUp = !moveToSite();
    }

    void stop() override {
        villager.navigation.stop();
        // three failed walks in a row (a wall, a hole): give the block up
        if ((gaveUp || elapsed >= MaxTicks) && villager.jobSite() && ++villager.failedWalks >= 3) {
            villager.unreachableSite = villager.jobSite();
            villager.leaveJobSite();
            villager.failedWalks = 0;
        }
    }

    void tick() override {
        ++elapsed;
        if (!villager.jobSite())
            return;
        const Cell site = *villager.jobSite();
        villager.lookControl.setLookAt(static_cast<float>(site.x) + 0.5f,
                                       static_cast<float>(site.y) + 0.5f,
                                       static_cast<float>(site.z) + 0.5f);
        if (horizontalDistanceSquared(villager, site) <= 2.5f * 2.5f &&
            std::fabs(villager.position.y - static_cast<float>(site.y)) <= 2.0f) {
            villager.trader().restock();
            villager.failedWalks = 0;
        } else if (villager.navigation.isDone() && !moveToSite()) {
            gaveUp = true;
        }
    }

  private:
    static constexpr int MaxTicks = 300;

    Villager& villager;
    float speedModifier;
    int searchDelay{20};
    int elapsed{0};
    bool gaveUp{false};

    bool wanted() const {
        return villager.jobSite().has_value() && !villager.isTrading() &&
               villager.trader().needsRestock();
    }

    bool moveToSite() {
        Cell spot;
        if (!villager.jobSite() ||
            !standingSpotBeside(villager, villager.world(), *villager.jobSite(), spot))
            return false;
        const Vec3 target{static_cast<float>(spot.x) + 0.5f, static_cast<float>(spot.y),
                          static_cast<float>(spot.z) + 0.5f};
        return villager.navigation.moveTo(target, 0, speedModifier);
    }
};

// ---- FarmWorkGoal ---------------------------------------------------------------------
// A farmer walks to the nearest fully grown crop, harvests it and plants it again.
class FarmWorkGoal : public Goal {
  public:
    FarmWorkGoal(Villager& owner, float speed) : villager(owner), speedModifier(speed) {
        setFlags(Flag::Move | Flag::Look);
    }

    bool canUse() override {
        if (villager.getProfession() != VillagerModel::Profession::Farmer)
            return false;
        if (--searchDelay > 0)
            return false;
        searchDelay = adjustedTickDelay(40 + AiMath::randomInt(41)); // 2-4 s
        return findCrop();
    }

    bool canContinueToUse() override {
        return !finished && !gaveUp && elapsed < MaxTicks &&
               villager.getProfession() == VillagerModel::Profession::Farmer && cropIsReady();
    }

    void start() override {
        elapsed = 0;
        workTicks = 0;
        retries = 0;
        finished = false;
        gaveUp = false;
        if (!moveToCrop())
            gaveUp = true;
    }

    void stop() override {
        villager.navigation.stop();
        if (gaveUp || elapsed >= MaxTicks)
            rememberFailure(crop); // do not retry it at once
    }

    void tick() override {
        ++elapsed;
        villager.lookControl.setLookAt(static_cast<float>(crop.x) + 0.5f,
                                       static_cast<float>(crop.y) + 0.3f,
                                       static_cast<float>(crop.z) + 0.5f);
        if (isAtCrop()) {
            villager.navigation.stop();
            if (++workTicks >= WorkDelayTicks)
                harvest();
            return;
        }
        workTicks = 0;
        if (villager.navigation.isDone()) {
            if (++retries > 3 || !moveToCrop())
                gaveUp = true;
        }
    }

  private:
    static constexpr int SearchRadius = 8;
    static constexpr int SearchHeight = 2;
    static constexpr int MaxTicks = 200;     // full AI ticks (10 per second) = 20 s
    static constexpr int WorkDelayTicks = 8; // 0.8 s spent "working" at the crop
    static constexpr std::size_t MaxFailures = 6;

    Villager& villager;
    float speedModifier;
    Cell crop;
    std::vector<Cell> failures;
    int searchDelay{20};
    int elapsed{0};
    int workTicks{0};
    int retries{0};
    bool finished{false};
    bool gaveUp{false};

    void rememberFailure(const Cell& cell) {
        if (std::find(failures.begin(), failures.end(), cell) != failures.end())
            return;
        if (failures.size() >= MaxFailures)
            failures.erase(failures.begin());
        failures.push_back(cell);
    }

    bool findCrop() {
        World& world = villager.world();
        const Cell origin = cellOf(villager);
        float best = 0.0f;
        bool found = false;
        for (int dx = -SearchRadius; dx <= SearchRadius; ++dx) {
            for (int dz = -SearchRadius; dz <= SearchRadius; ++dz) {
                if (!world.isChunkLoadedAt(origin.x + dx, origin.z + dz))
                    continue;
                for (int dy = -SearchHeight; dy <= SearchHeight; ++dy) {
                    Block block = Block::Air;
                    if (!world.tryGetBlockAtWorld(origin.x + dx, origin.y + dy, origin.z + dz,
                                                  block) ||
                        !isMatureCrop(block)) {
                        continue;
                    }
                    const Cell cell{origin.x + dx, origin.y + dy, origin.z + dz};
                    if (std::find(failures.begin(), failures.end(), cell) != failures.end()) {
                        continue;
                    }
                    const float distance = horizontalDistanceSquared(villager, cell);
                    if (!found || distance < best) {
                        best = distance;
                        crop = cell;
                        found = true;
                    }
                }
            }
        }
        return found;
    }

    bool cropIsReady() const {
        Block block = Block::Air;
        return villager.world().tryGetBlockAtWorld(crop.x, crop.y, crop.z, block) &&
               isMatureCrop(block);
    }

    bool isAtCrop() const {
        return horizontalDistanceSquared(villager, crop) <= 1.2f * 1.2f &&
               std::fabs(villager.position.y - static_cast<float>(crop.y)) <= 1.6f;
    }

    bool moveToCrop() {
        const Vec3 target{static_cast<float>(crop.x) + 0.5f, static_cast<float>(crop.y),
                          static_cast<float>(crop.z) + 0.5f};
        return villager.navigation.moveTo(target, 0, speedModifier);
    }

    void harvest() {
        World& world = villager.world();
        Block block = Block::Air;
        if (world.tryGetBlockAtWorld(crop.x, crop.y, crop.z, block) && isMatureCrop(block) &&
            world.setBlockAtWorld(crop.x, crop.y, crop.z, withCropGrowthStage(block, 0))) {
            villager.cropPockets()[static_cast<std::size_t>(cropPocketIndex(block))] += 1;
        }
        finished = true;
        searchDelay = adjustedTickDelay(10); // keep going through the field right away
    }
};

} // namespace villager_jobs

using villager_jobs::AcquireJobGoal;
using villager_jobs::RestockGoal;
using villager_jobs::FarmWorkGoal;
