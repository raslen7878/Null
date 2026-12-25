#pragma once

#include "entities/core/Mob.hpp"
#include "entities/mobs/passive/villager/VillagerJobSites.hpp"
#include "entities/mobs/passive/villager/VillagerModel.hpp"
#include "entities/mobs/passive/villager/VillagerTrades.hpp"

#include <array>
#include <optional>

class Villager : public Mob {
  public:
    explicit Villager(Vec3 position, bool baby = false,
                      VillagerModel::Profession profession = VillagerModel::Profession::None);

    ~Villager() {
        villager_jobs::release(this);
    }

    // The job-site block this villager owns, if any.
    const std::optional<villager_jobs::Cell>& jobSite() const {
        return jobSiteValue;
    }
    void takeJobSite(const villager_jobs::Cell& cell) {
        villager_jobs::claim(cell, this);
        jobSiteValue = cell;
    }
    // A job-site block it could not walk to: not taken again.
    std::optional<villager_jobs::Cell> unreachableSite;
    int failedWalks{0};

    void leaveJobSite() {
        villager_jobs::release(this);
        jobSiteValue.reset();
    }

    VillagerModel::Profession getProfession() const {
        return professionValue;
    }
    // Babies never wear a profession (same as vanilla).
    void setProfession(VillagerModel::Profession value) {
        if (isBabyFlag || value == professionValue)
            return;
        professionValue = value;
        traderState.assign(value); // a new job comes with fresh level-1 offers
    }
    bool isBabyVillager() const {
        return isBabyFlag;
    }
    // Crops the villager carries: 0 wheat, 1 carrot, 2 potato, 3 beetroot.
    std::array<int, 4>& cropPockets() {
        return cropPocketsValue;
    }
    const std::array<int, 4>& cropPockets() const {
        return cropPocketsValue;
    }
    // Offers, xp and level (see VillagerTrades.hpp).
    villager_trades::TraderState& trader() {
        return traderState;
    }
    const villager_trades::TraderState& trader() const {
        return traderState;
    }
    // true while a player has the trading screen open: it stands still and looks at them
    bool isTrading() const { return tradingFlag; }
    void setTrading(bool value) { tradingFlag = value; }

    MobType mobType() const override {
        return MobType::Villager;
    }
    void draw(GLuint shaderProgram) const override;

    void registerGoals() override;

  protected:
    void afterPhysics(float deltaTime) override;
    void onHurt(bool died) override; // REDSTONE_VILLAGER_SOUNDS
    float idleSoundSeconds{10.0f};

  private:
    bool isBabyFlag = false;
    VillagerModel::Profession professionValue = VillagerModel::Profession::None;
    std::array<int, 4> cropPocketsValue{};
    villager_trades::TraderState traderState;
    bool tradingFlag{false};
    std::optional<villager_jobs::Cell> jobSiteValue;
    float jobCheckSeconds{1.0f};
    float walkPhase{0.0f};
    float walkBlend{0.0f};
    float animTime{0.0f};
};
