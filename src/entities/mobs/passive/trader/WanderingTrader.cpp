#include "entities/mobs/passive/trader/WanderingTrader.hpp"

#include "entities/mobs/passive/villager/VillagerClock.hpp"
#include "entities/mobs/passive/villager/VillagerModel.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <random>
#include <vector>

namespace {

using villager_trades::TradeOffer;

TradeOffer sell(CraftItem item, int count, int price, int uses) {
    TradeOffer offer;
    offer.wants.item = CraftItem::Emerald;
    offer.wants.count = price;
    offer.gives.item = item;
    offer.gives.count = count;
    offer.maxUses = uses;
    offer.xp = 0;
    return offer;
}

TradeOffer sellBlock(Block block, int count, int price, int uses) {
    TradeOffer offer = sell(CraftItem::None, count, price, uses);
    offer.gives.block = block;
    return offer;
}

// One way to get emeralds.
TradeOffer buy(CraftItem item, int count, int emeralds) {
    TradeOffer offer = sell(CraftItem::Emerald, emeralds, 1, 4);
    offer.wants.item = item;
    offer.wants.count = count;
    return offer;
}

} // namespace

WanderingTrader::WanderingTrader(Vec3 feetPosition) : PassiveMob(feetPosition, 0.6f, 1.95f, 20.0f) {
    movementSpeed = 3.0f;
    home = feetPosition;
    eyeHeight = 1.62f;

    static std::mt19937 random{std::random_device{}()};
    std::vector<TradeOffer> goods = {
        sell(CraftItem::NautilusShell, 1, 5, 5), sell(CraftItem::GlowInkSac, 1, 3, 6),
        sell(CraftItem::Saddle, 1, 6, 1),        sellBlock(Block::BlueIce, 1, 6, 6),
        sellBlock(Block::Podzol, 3, 3, 6),       sellBlock(Block::Sand, 8, 1, 8),
        sellBlock(Block::Pumpkin, 1, 1, 4),      sellBlock(Block::Cactus, 1, 3, 8),
        sellBlock(Block::SeaPickle, 1, 2, 5)};
    std::shuffle(goods.begin(), goods.end(), random);
    state.offers.assign(goods.begin(), goods.begin() + 5);
    state.offers.push_back(buy(CraftItem::Bread, 4, 1));
    state.offers.push_back(buy(CraftItem::IronIngot, 4, 1));
    registerGoals();
}

void WanderingTrader::registerGoals() {
    addPassiveGoals(0.35f, false);
}

void WanderingTrader::onHurt(bool died) {
    pendingSounds.push_back(died ? MobSound::TraderDeath : MobSound::TraderHurt);
    if (!died) {
        startPanic(3.0f);
        attacked = true;
    }
}

void WanderingTrader::flee(Vec3 danger) {
    if (panicGoal != nullptr && panicGoal->isPanicking())
        return;
    knockback = Vec3{position.x - danger.x, 0.0f, position.z - danger.z};
    startPanic(2.0f);
}

void WanderingTrader::frameStart(World&, float deltaTime) {
    const bool night = villager_clock::phase < 0.23f || villager_clock::phase > 0.77f;
    if (night != invisible) {
        invisible = night;
        pendingSounds.push_back(night ? MobSound::TraderDrinkPotion : MobSound::TraderDrinkMilk);
    }
    homeTimer -= deltaTime;
    const float awayX = position.x - home.x;
    const float awayZ = position.z - home.z;
    if (homeTimer <= 0.0f && awayX * awayX + awayZ * awayZ > 16.0f * 16.0f) {
        homeTimer = 3.0f;
        navigation.moveTo(home, 2, 0.35f);
    }
    const bool leavingSoon = lifetime > 1.0f && lifetime - deltaTime <= 1.0f;
    lifetime -= deltaTime;
    if (leavingSoon)
        pendingSounds.push_back(MobSound::TraderDisappeared);
    sayTimer -= deltaTime;
    if (sayTimer <= 0.0f) {
        sayTimer = 8.0f + static_cast<float>(static_cast<int>(position.x * 7.0f) & 7);
        pendingSounds.push_back(MobSound::TraderIdle);
    }
    if (lifetime <= 0.0f)
        dead = true;
}

void WanderingTrader::afterPhysics(float deltaTime) {
    animate(deltaTime, 5.0f);
}

void WanderingTrader::draw(GLuint shaderProgram) const {
    if (invisible && !dying)
        return;
    const SkinModel* model = VillagerModel::getTrader();
    if (model == nullptr)
        return;
    std::array<float, VillagerModel::PartCount> angles{};
    std::array<float, VillagerModel::PartCount> yawAngles{};
    const float swing = std::sin(walkPhase) * 40.0f * (dying ? 0.0f : walkBlend);
    angles[VillagerModel::RightLeg] = swing;
    angles[VillagerModel::LeftLeg] = -swing;
    angles[VillagerModel::Arms] = angles[VillagerModel::RightArm] =
        angles[VillagerModel::LeftArm] = -43.0f;
    angles[VillagerModel::Head] = angles[VillagerModel::Hat] = headPitchAngle(0.0f);
    yawAngles[VillagerModel::Head] = yawAngles[VillagerModel::Hat] = headYawAngle();
    const float roll = -90.0f * std::sqrt(std::min(1.0f, deathProgress() * 1.6f));
    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(),
                hurtTimer / Entity::HurtDuration, roll, yawAngles.data());
}
