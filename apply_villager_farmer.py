#!/usr/bin/env python3
"""apply_villager_farmer.py

Run from the project root AFTER apply_villager_model_fix.py and apply_villager_profession.py:

    python3 apply_villager_farmer.py            # apply
    python3 apply_villager_farmer.py --revert   # restore the .farmbak files (and remove the new header)

What it does (src/entities/mobs/passive/villager/):
  * REAL speed fix: Mob::movementSpeed is blocks/second at speed modifier 1.0, and the
    villager had 0.5 (a vanilla attribute value) = ~0.25 blocks/s. Now 3.0 with modifiers
    stroll 0.6 (1.8 b/s), panic 1.0 (3 b/s), work 0.8 (2.4 b/s).
  * New VillagerGoals.hpp (header only, no build change):
      - AcquireJobGoal: an adult villager without a job finds a COMPOSTER within 12 blocks,
        walks next to it and becomes a FARMER (straw hat).
      - FarmWorkGoal: a farmer finds the nearest fully grown crop within 8 blocks, walks to
        it, harvests it and replants it at stage 0 (wheat, carrots, potatoes, beetroot).
        Harvested crops go into the villager's pockets (Villager::cropPockets()).
  * Goal priorities: panic 1, job/farm 2, stroll 3 (so work beats wandering, panic beats work).
"""
import shutil
import sys
from pathlib import Path

DIR = Path("src/entities/mobs/passive/villager")
F_GOALS = DIR / "VillagerGoals.hpp"
F_VILLAGER_CPP = DIR / "Villager.cpp"
F_VILLAGER_HPP = DIR / "Villager.hpp"
F_MODEL_HPP = DIR / "VillagerModel.hpp"
BAK = ".farmbak"
MARK = "VILLAGER-JOBS"

GOALS_HPP = r"""// VILLAGER-JOBS
#pragma once

#include "entities/ai/AiMath.hpp"
#include "entities/ai/goal/Goal.hpp"
#include "entities/core/Mob.hpp"
#include "entities/mobs/passive/villager/Villager.hpp"
#include "World.hpp"

#include <algorithm>
#include <cmath>
#include <vector>

namespace villager_jobs {

struct Cell {
    int x{0};
    int y{0};
    int z{0};
    bool operator==(const Cell& other) const {
        return x == other.x && y == other.y && z == other.z;
    }
};

// Job-site block -> profession. One line per future profession (lectern -> librarian...).
inline VillagerModel::Profession professionForJobSite(Block block) {
    if (isComposterBlock(block)) return VillagerModel::Profession::Farmer;
    return VillagerModel::Profession::None;
}

// Fully grown: stage 7 (wheat, carrots, potatoes) or 3 (beetroot).
inline bool isMatureCrop(Block block) {
    if (!isCropBlock(block)) return false;
    const bool beetroot = block >= Block::BeetrootStage0 && block <= Block::BeetrootStage3;
    return cropGrowthStage(block) >= (beetroot ? 3 : 7);
}

// Slot in Villager::cropPockets(): 0 wheat, 1 carrot, 2 potato, 3 beetroot.
inline int cropPocketIndex(Block crop) {
    if (isWheatCrop(crop)) return 0;
    if (isCarrotCrop(crop)) return 1;
    if (isPotatoCrop(crop)) return 2;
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
inline bool standingSpotBeside(const Mob& mob, const World& world, const Cell& site,
                               Cell& out) {
    static const int offsets[4][2] = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}};
    static const int heights[3] = {0, 1, -1};
    float best = 0.0f;
    bool found = false;
    for (const auto& offset : offsets) {
        for (const int dy : heights) {
            const Cell spot{site.x + offset[0], site.y + dy, site.z + offset[1]};
            if (!world.isChunkLoadedAt(spot.x, spot.z)) continue;
            if (world.isSolidAtBlock(spot.x, spot.y, spot.z)
                || world.isSolidAtBlock(spot.x, spot.y + 1, spot.z)
                || !world.isSolidAtBlock(spot.x, spot.y - 1, spot.z)) {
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

// ---- AcquireJobGoal -------------------------------------------------------------------
// An adult villager without a job walks to the nearest job-site block and takes the job.
class AcquireJobGoal : public Goal {
public:
    AcquireJobGoal(Villager& owner, float speed) : villager(owner), speedModifier(speed) {
        setFlags(Flag::Move | Flag::Look);
    }

    bool canUse() override {
        if (villager.isBabyVillager()
            || villager.getProfession() != VillagerModel::Profession::None) {
            return false;
        }
        if (--searchDelay > 0) return false;
        searchDelay = adjustedTickDelay(100 + AiMath::randomInt(100));   // 5-10 s
        return findJobSite();
    }

    bool canContinueToUse() override {
        return !gaveUp && villager.getProfession() == VillagerModel::Profession::None
            && elapsed < MaxTicks && siteStillThere();
    }

    void start() override {
        elapsed = 0;
        retries = 0;
        gaveUp = false;
        if (!moveToSite()) gaveUp = true;
    }

    void stop() override { villager.navigation.stop(); }

    void tick() override {
        ++elapsed;
        villager.lookControl.setLookAt(static_cast<float>(site.x) + 0.5f,
                                       static_cast<float>(site.y) + 0.5f,
                                       static_cast<float>(site.z) + 0.5f);
        if (isNearSite()) {
            villager.setProfession(job);   // canContinueToUse() is false from now on
            return;
        }
        if (villager.navigation.isDone()) {
            if (++retries > 3 || !moveToSite()) gaveUp = true;
        }
    }

private:
    static constexpr int SearchRadius = 12;
    static constexpr int SearchHeight = 3;
    static constexpr int MaxTicks = 300;   // full AI ticks (10 per second) = 30 s

    Villager& villager;
    float speedModifier;
    Cell site;
    VillagerModel::Profession job{VillagerModel::Profession::None};
    int searchDelay{20};
    int elapsed{0};
    int retries{0};
    bool gaveUp{false};

    bool findJobSite() {
        World& world = villager.world();
        const Cell origin = cellOf(villager);
        float best = 0.0f;
        bool found = false;
        for (int dx = -SearchRadius; dx <= SearchRadius; ++dx) {
            for (int dz = -SearchRadius; dz <= SearchRadius; ++dz) {
                if (!world.isChunkLoadedAt(origin.x + dx, origin.z + dz)) continue;
                for (int dy = -SearchHeight; dy <= SearchHeight; ++dy) {
                    Block block = Block::Air;
                    if (!world.tryGetBlockAtWorld(origin.x + dx, origin.y + dy, origin.z + dz,
                                                  block)) {
                        continue;
                    }
                    const VillagerModel::Profession candidate = professionForJobSite(block);
                    if (candidate == VillagerModel::Profession::None) continue;
                    const Cell cell{origin.x + dx, origin.y + dy, origin.z + dz};
                    const float distance = horizontalDistanceSquared(villager, cell);
                    if (!found || distance < best) {
                        best = distance;
                        site = cell;
                        job = candidate;
                        found = true;
                    }
                }
            }
        }
        return found;
    }

    bool siteStillThere() const {
        Block block = Block::Air;
        return villager.world().tryGetBlockAtWorld(site.x, site.y, site.z, block)
            && professionForJobSite(block) == job;
    }

    bool isNearSite() const {
        return horizontalDistanceSquared(villager, site) <= 2.5f * 2.5f
            && std::fabs(villager.position.y - static_cast<float>(site.y)) <= 2.0f;
    }

    bool moveToSite() {
        Cell spot;
        if (!standingSpotBeside(villager, villager.world(), site, spot)) return false;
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
        if (villager.getProfession() != VillagerModel::Profession::Farmer) return false;
        if (--searchDelay > 0) return false;
        searchDelay = adjustedTickDelay(40 + AiMath::randomInt(41));   // 2-4 s
        return findCrop();
    }

    bool canContinueToUse() override {
        return !finished && !gaveUp && elapsed < MaxTicks
            && villager.getProfession() == VillagerModel::Profession::Farmer && cropIsReady();
    }

    void start() override {
        elapsed = 0;
        workTicks = 0;
        retries = 0;
        finished = false;
        gaveUp = false;
        if (!moveToCrop()) gaveUp = true;
    }

    void stop() override {
        villager.navigation.stop();
        if (gaveUp || elapsed >= MaxTicks) rememberFailure(crop);   // do not retry it at once
    }

    void tick() override {
        ++elapsed;
        villager.lookControl.setLookAt(static_cast<float>(crop.x) + 0.5f,
                                       static_cast<float>(crop.y) + 0.3f,
                                       static_cast<float>(crop.z) + 0.5f);
        if (isAtCrop()) {
            villager.navigation.stop();
            if (++workTicks >= WorkDelayTicks) harvest();
            return;
        }
        workTicks = 0;
        if (villager.navigation.isDone()) {
            if (++retries > 3 || !moveToCrop()) gaveUp = true;
        }
    }

private:
    static constexpr int SearchRadius = 8;
    static constexpr int SearchHeight = 2;
    static constexpr int MaxTicks = 200;       // full AI ticks (10 per second) = 20 s
    static constexpr int WorkDelayTicks = 8;   // 0.8 s spent "working" at the crop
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
        if (std::find(failures.begin(), failures.end(), cell) != failures.end()) return;
        if (failures.size() >= MaxFailures) failures.erase(failures.begin());
        failures.push_back(cell);
    }

    bool findCrop() {
        World& world = villager.world();
        const Cell origin = cellOf(villager);
        float best = 0.0f;
        bool found = false;
        for (int dx = -SearchRadius; dx <= SearchRadius; ++dx) {
            for (int dz = -SearchRadius; dz <= SearchRadius; ++dz) {
                if (!world.isChunkLoadedAt(origin.x + dx, origin.z + dz)) continue;
                for (int dy = -SearchHeight; dy <= SearchHeight; ++dy) {
                    Block block = Block::Air;
                    if (!world.tryGetBlockAtWorld(origin.x + dx, origin.y + dy, origin.z + dz,
                                                  block)
                        || !isMatureCrop(block)) {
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
        return villager.world().tryGetBlockAtWorld(crop.x, crop.y, crop.z, block)
            && isMatureCrop(block);
    }

    bool isAtCrop() const {
        return horizontalDistanceSquared(villager, crop) <= 1.2f * 1.2f
            && std::fabs(villager.position.y - static_cast<float>(crop.y)) <= 1.6f;
    }

    bool moveToCrop() {
        const Vec3 target{static_cast<float>(crop.x) + 0.5f, static_cast<float>(crop.y),
                          static_cast<float>(crop.z) + 0.5f};
        return villager.navigation.moveTo(target, 0, speedModifier);
    }

    void harvest() {
        World& world = villager.world();
        Block block = Block::Air;
        if (world.tryGetBlockAtWorld(crop.x, crop.y, crop.z, block) && isMatureCrop(block)
            && world.setBlockAtWorld(crop.x, crop.y, crop.z, withCropGrowthStage(block, 0))) {
            villager.cropPockets()[static_cast<std::size_t>(cropPocketIndex(block))] += 1;
        }
        finished = true;
        searchDelay = adjustedTickDelay(10);   // keep going through the field right away
    }
};

}  // namespace villager_jobs

using villager_jobs::AcquireJobGoal;
using villager_jobs::FarmWorkGoal;
"""


def rep(text: str, old: str, new: str, what: str) -> str:
    if text.count(old) != 1:
        raise SystemExit(f"[{what}] expected text not found exactly once - "
                         "were the two previous scripts applied and the files left unchanged?")
    return text.replace(old, new, 1)


def patch_hpp(t: str) -> str:
    t = rep(t, """    void setProfession(VillagerModel::Profession value) {
        if (!isBabyFlag) professionValue = value;
    }
""", """    void setProfession(VillagerModel::Profession value) {
        if (!isBabyFlag) professionValue = value;
    }
    bool isBabyVillager() const { return isBabyFlag; }
    // Crops the villager carries: 0 wheat, 1 carrot, 2 potato, 3 beetroot.
    std::array<int, 4>& cropPockets() { return cropPocketsValue; }
    const std::array<int, 4>& cropPockets() const { return cropPocketsValue; }
""", "hpp accessors")
    return rep(t, "    VillagerModel::Profession professionValue = VillagerModel::Profession::None;\n",
               "    VillagerModel::Profession professionValue = VillagerModel::Profession::None;\n"
               "    std::array<int, 4> cropPocketsValue{};\n", "hpp member")


def patch_cpp(t: str) -> str:
    t = rep(t, '#include "entities/ai/goal/PassiveGoals.hpp"\n',
            '#include "entities/ai/goal/PassiveGoals.hpp"\n'
            '#include "entities/mobs/passive/villager/VillagerGoals.hpp"\n', "cpp include")
    t = rep(t, "    movementSpeed = 0.5f;\n",
            "    movementSpeed = 3.0f;   // blocks/second at speed modifier 1.0 (0.5 was ~0.25 b/s)\n",
            "cpp movementSpeed")
    t = rep(t, """// Walking speeds as goal speed multipliers (was 0.5 / 0.7). Raise if still too slow.
constexpr float StrollSpeed = 0.75f;
constexpr float PanicSpeed = 1.0f;
""", """// Speeds are goal multipliers: blocks/second = movementSpeed (3.0) x multiplier.
constexpr float StrollSpeed = 0.6f;   // 1.8 blocks/s
constexpr float PanicSpeed = 1.0f;    // 3.0 blocks/s
constexpr float WorkSpeed = 0.8f;     // 2.4 blocks/s: walking to a job site or a crop
""", "cpp speeds")
    return rep(t, "    goalSelector.add<RandomStrollGoal>(2, *this, StrollSpeed);\n",
               "    goalSelector.add<AcquireJobGoal>(2, *this, WorkSpeed);   // composter -> farmer\n"
               "    goalSelector.add<FarmWorkGoal>(2, *this, WorkSpeed);     // harvest + replant\n"
               "    goalSelector.add<RandomStrollGoal>(3, *this, StrollSpeed);\n", "cpp goals")


def read(path: Path):
    raw = path.read_bytes().decode("utf-8")
    return raw.replace("\r\n", "\n"), "\r\n" in raw


def write(path: Path, text: str, crlf: bool):
    path.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))


def revert():
    for f in (F_VILLAGER_CPP, F_VILLAGER_HPP):
        bak = f.with_suffix(f.suffix + BAK)
        if bak.exists():
            shutil.copy2(bak, f)
            print(f"restored {f}")
        else:
            print(f"no backup for {f}")
    if F_GOALS.exists() and MARK in F_GOALS.read_text(encoding="utf-8"):
        F_GOALS.unlink()
        print(f"removed {F_GOALS}")


def main():
    if "--revert" in sys.argv:
        return revert()
    for f in (F_VILLAGER_CPP, F_VILLAGER_HPP, F_MODEL_HPP):
        if not f.exists():
            raise SystemExit(f"{f} not found - run from the project root")
    if "professionName" not in F_MODEL_HPP.read_text(encoding="utf-8"):
        raise SystemExit("Run apply_villager_model_fix.py and apply_villager_profession.py first.")
    if "AcquireJobGoal" in F_VILLAGER_CPP.read_text(encoding="utf-8"):
        return print("already patched")
    if F_GOALS.exists() and MARK not in F_GOALS.read_text(encoding="utf-8"):
        raise SystemExit(f"{F_GOALS} already exists and is not ours - not overwriting")

    hpp, hpp_crlf = read(F_VILLAGER_HPP)
    cpp, cpp_crlf = read(F_VILLAGER_CPP)
    new_hpp, new_cpp = patch_hpp(hpp), patch_cpp(cpp)       # everything in memory first

    for f, text, crlf in ((F_VILLAGER_HPP, new_hpp, hpp_crlf), (F_VILLAGER_CPP, new_cpp, cpp_crlf)):
        bak = f.with_suffix(f.suffix + BAK)
        if not bak.exists():
            shutil.copy2(f, bak)
        write(f, text, crlf)
        print(f"patched {f}")
    write(F_GOALS, GOALS_HPP, cpp_crlf)
    print(f"created {F_GOALS}")
    print("\nTest: place a composter near a villager (it becomes a farmer), "
          "with some fully grown wheat within 8 blocks.")


if __name__ == "__main__":
    main()
