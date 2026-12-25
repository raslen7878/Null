#include "entities/mobs/passive/nautilus/Nautilus.hpp"

#include "World.hpp"
#include "entities/core/EntityPhysics.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <random>

namespace {

constexpr float MaximumHealth = 15.0f;
constexpr float SwimSpeed = 1.6f; // blocks per second at the top of a pulse
constexpr float ChaseSpeed = 2.6f;
constexpr float FollowSpeed = 1.8f; // towards a player holding a fish
constexpr float FollowRange = 10.0f;
constexpr float DashSpeed = 9.0f;
constexpr float AngerSeconds = 12.0f;
constexpr float DashStartRange = 6.0f; // how close it must be to get ready to dash
constexpr float ReadySeconds = 0.8f;
constexpr float DashSeconds = 0.7f;
constexpr float RestSeconds = 1.6f;
constexpr float HitRange = 1.4f;
constexpr float RideTopSpeed = 6.5f; // vanilla: up to 6.5 blocks per second
constexpr float RideAcceleration = 2.5f;
constexpr float RiderDashSpeed = 16.0f; // 0.7 s at 16 = about 11 blocks
constexpr float RiderDashCooldown = 2.0f;
constexpr float RideLandSpeed = 0.88f; // vanilla: on land it crawls
constexpr float RadToDeg = 57.29577951f;
constexpr float Pi = 3.14159265f;

float randomRange(float low, float high) {
    static std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(low, high)(generator);
}

bool chance(float probability) {
    static std::mt19937 generator{std::random_device{}()};
    return std::bernoulli_distribution(probability)(generator);
}

bool submergedAt(const World& world, Vec3 position, float height) {
    const int x = static_cast<int>(std::floor(position.x));
    const int z = static_cast<int>(std::floor(position.z));
    const int footY = static_cast<int>(std::floor(position.y + 0.08f));
    const int headY = static_cast<int>(std::floor(position.y + height * 0.85f));
    Block foot = Block::Air;
    Block head = Block::Air;
    return world.tryGetBlockAtWorld(x, footY, z, foot) &&
           world.tryGetBlockAtWorld(x, headY, z, head) && isWaterBlock(foot) && isWaterBlock(head);
}

float lengthOf(Vec3 v) {
    return std::sqrt(v.x * v.x + v.y * v.y + v.z * v.z);
}

Vec3 normalized(Vec3 v) {
    const float length = lengthOf(v);
    if (length < 0.0001f)
        return Vec3{0.0f, 0.0f, 1.0f};
    return Vec3{v.x / length, v.y / length, v.z / length};
}

} // namespace

Nautilus::Nautilus(Vec3 feetPosition, bool baby)
    : Entity(feetPosition, 0.875f, 0.95f, MaximumHealth) {
    if (baby)
        startAsBaby(1200.0f); // a baby nautilus grows up in 20 minutes
    yaw = randomRange(-180.0f, 180.0f);
    directionTimer = randomRange(0.5f, 2.0f);
    pulseTimer = randomRange(0.2f, 2.0f);
    soundTimer = randomRange(4.0f, 10.0f);
    landSoundTimer = randomRange(1.0f, 3.0f);
}

void Nautilus::onHurt(bool died) {
    if (died) {
        pendingSounds.push_back(inWater ? MobSound::NautilusDeath : MobSound::NautilusDeathLand);
        if (!isBaby() && chance(0.05f)) {
            // Vanilla: 5% chance of one nautilus shell.
            pendingDrops.push_back({Block::Air, 1, ToolType::None, 0, CraftItem::NautilusShell});
        }
        if (saddled) {
            pendingDrops.push_back({Block::Air, 1, ToolType::None, 0, CraftItem::Saddle});
        }
        return;
    }
    pendingSounds.push_back(inWater ? MobSound::NautilusHurt : MobSound::NautilusHurtLand);
    persistent = true; // any interaction makes it stay
    if (!tamed)
        angerSeconds = AngerSeconds; // provoked: it chases and dashes at the player
    state = State::Swim;
}

bool Nautilus::feed(CraftItem item) {
    float heal = 0.0f;
    switch (item) {
    case CraftItem::Pufferfish:
    case CraftItem::TropicalFish:
        heal = 2.0f;
        break;
    case CraftItem::RawCod:
    case CraftItem::RawSalmon:
        heal = 4.0f;
        break;
    case CraftItem::CookedCod:
        heal = 10.0f;
        break;
    case CraftItem::CookedSalmon:
        heal = 12.0f;
        break;
    default:
        return false;
    }
    const bool taming = !tamed && item == CraftItem::Pufferfish;
    if (!taming && health >= MaximumHealth)
        return false; // nothing to heal
    health = std::min(MaximumHealth, health + heal);
    persistent = true;
    pendingSounds.push_back(MobSound::NautilusEat);
    pendingBubbles += 3;
    if (taming && chance(1.0f / 3.0f)) {
        tamed = true;
        angerSeconds = 0.0f;
        state = State::Swim;
        pendingBubbles += 8; // a little celebration
    }
    return true;
}

bool Nautilus::saddle() {
    if (!tamed || saddled || isBaby())
        return false;
    saddled = true;
    pendingBubbles += 4;
    return true;
}

bool Nautilus::attackPlayer(Vec3 playerPosition) {
    if (dying || tamed || state != State::Dash || hitThisDash)
        return false;
    const float dx = playerPosition.x - position.x;
    const float dz = playerPosition.z - position.z;
    const float dy = playerPosition.y - (position.y + height * 0.5f);
    if (dx * dx + dz * dz > HitRange * HitRange || std::abs(dy) > 2.5f)
        return false;
    hitThisDash = true;
    state = State::Rest;
    stateTimer = RestSeconds;
    return true;
}

void Nautilus::update(World& world, Vec3 playerPosition, float deltaTime) {
    const bool ridden = riderActive; // main.cpp sets this every frame while riding
    riderActive = false;

    const float farX = position.x - playerPosition.x;
    const float farZ = position.z - playerPosition.z;
    if (!tamed && !persistent && farX * farX + farZ * farZ > 80.0f * 80.0f) {
        dead = true;
        return;
    }
    if (dying) {
        velocity.x = 0.0f;
        velocity.z = 0.0f;
        EntityPhysics::step(world, *this, deltaTime);
        return;
    }
    advanceGrowth(deltaTime);
    dashCooldown = std::max(0.0f, dashCooldown - deltaTime);

    inWater = submergedAt(world, position, height);
    if (!inWater) {
        if (ridden) {
            // Out of the water a ridden nautilus still crawls, slowly.
            const float wishLength =
                std::sqrt(riderWish.x * riderWish.x + riderWish.z * riderWish.z);
            if (wishLength > 0.01f) {
                velocity.x = riderWish.x / wishLength * RideLandSpeed;
                velocity.z = riderWish.z / wishLength * RideLandSpeed;
                yaw = std::atan2(riderWish.x, riderWish.z) * RadToDeg;
            } else {
                velocity.x = 0.0f;
                velocity.z = 0.0f;
            }
            state = State::Swim;
            rideSpeed = 0.0f;
            EntityPhysics::step(world, *this, deltaTime);
            return;
        }
        // Out of the water it flops around and cannot breathe for long.
        outOfWaterTimer += deltaTime;
        velocity.x *= 0.9f;
        velocity.z *= 0.9f;
        state = State::Swim;
        thrust = 0.0f;
        landSoundTimer -= deltaTime;
        if (landSoundTimer <= 0.0f) {
            pendingSounds.push_back(MobSound::NautilusAmbientLand);
            landSoundTimer = randomRange(2.0f, 5.0f);
        }
        EntityPhysics::step(world, *this, deltaTime);
        if (outOfWaterTimer > 10.0f && !tamed)
            dead = true;
        return;
    }
    outOfWaterTimer = 0.0f;

    angerSeconds = std::max(0.0f, angerSeconds - deltaTime);
    stateTimer -= deltaTime;

    const Vec3 toPlayer{playerPosition.x - position.x,
                        playerPosition.y + 0.9f - (position.y + height * 0.5f),
                        playerPosition.z - position.z};
    const float distanceToPlayer = lengthOf(toPlayer);

    Vec3 moveDirection = swimDirection;
    float speed = 0.0f;

    if (ridden) {
        // The rider steers: W/S/A/D swim in the direction they look, SPACE dashes.
        angerSeconds = 0.0f;
        const float wishLength = lengthOf(riderWish);
        if (riderDash && dashCooldown <= 0.0f && state != State::Dash) {
            dashDirection =
                wishLength > 0.01f
                    ? normalized(riderWish)
                    : normalized(Vec3{std::sin(yaw / RadToDeg), 0.0f, std::cos(yaw / RadToDeg)});
            state = State::Dash;
            stateTimer = DashSeconds;
            dashCooldown = RiderDashCooldown;
            hitThisDash = true; // a ridden dash never hurts the rider
            pendingSounds.push_back(MobSound::NautilusDash);
            pendingBubbles += 8;
        }
        if (state == State::Dash) {
            moveDirection = dashDirection;
            speed = RiderDashSpeed;
            bubbleAccumulator += deltaTime * 30.0f;
            while (bubbleAccumulator >= 1.0f) {
                bubbleAccumulator -= 1.0f;
                ++pendingBubbles;
            }
            if (stateTimer <= 0.0f) {
                state = State::Swim;
                rideSpeed = RideTopSpeed * 0.5f;
            }
        } else {
            state = State::Swim;
            if (wishLength > 0.01f) {
                // It gains speed while it keeps swimming in a straight line.
                rideSpeed = std::min(RideTopSpeed, rideSpeed + RideAcceleration * deltaTime);
                moveDirection = normalized(riderWish);
                swimDirection = moveDirection;
            } else {
                rideSpeed = std::max(0.0f, rideSpeed - 4.0f * deltaTime);
            }
            speed = rideSpeed;
        }
    } else {
        switch (state) {
        case State::Swim: {
            directionTimer -= deltaTime;
            if (angerSeconds > 0.0f) {
                // Provoked: swim towards the player; when close, get ready to dash.
                moveDirection = normalized(toPlayer);
                thrust = std::max(thrust, 0.5f);
                speed = ChaseSpeed * thrust;
                if (distanceToPlayer < DashStartRange) {
                    state = State::Ready;
                    stateTimer = ReadySeconds;
                    pendingSounds.push_back(MobSound::NautilusDashReady);
                    pendingBubbles += 2;
                }
            } else if (hasMate && loveTimer > 0.0f) { // BREED_NAUTILUS: swim to the partner
                const Vec3 toMate{matePosition.x - position.x, matePosition.y - position.y,
                                  matePosition.z - position.z};
                if (lengthOf(toMate) > 0.9f) {
                    moveDirection = normalized(toMate);
                    swimDirection = moveDirection;
                    thrust = std::max(thrust, 0.5f);
                    speed = FollowSpeed;
                } else {
                    speed = 0.0f; // close enough: hold still, facing the partner
                }
            } else if (playerHoldsFish && distanceToPlayer < FollowRange &&
                       distanceToPlayer > 2.0f) {
                // Tempted by a fish: swim up to the player.
                moveDirection = normalized(toPlayer);
                thrust = std::max(thrust, 0.5f);
                speed = FollowSpeed * thrust;
                swimDirection = moveDirection;
                pulseTimer -= deltaTime;
                if (pulseTimer <= 0.0f) {
                    thrust = 1.0f;
                    pulseTimer = randomRange(1.5f, 2.5f);
                    if (chance(0.5f))
                        pendingSounds.push_back(MobSound::NautilusSwim);
                }
                thrust *= std::pow(0.93f, deltaTime * 20.0f);
            } else {
                if (directionTimer <= 0.0f) {
                    const float angle = randomRange(-Pi, Pi);
                    swimDirection = normalized(
                        Vec3{std::sin(angle), randomRange(-0.25f, 0.25f), std::cos(angle)});
                    directionTimer = randomRange(3.0f, 7.0f);
                }
                pulseTimer -= deltaTime;
                if (pulseTimer <= 0.0f) {
                    // One gentle pulse of the siphon.
                    thrust = 1.0f;
                    pulseTimer = randomRange(2.0f, 3.5f);
                    if (chance(0.5f))
                        pendingSounds.push_back(MobSound::NautilusSwim);
                    if (chance(0.45f)) {
                        pendingBubbles += 1 + static_cast<int>(randomRange(0.0f, 2.5f));
                    }
                }
                thrust *= std::pow(0.93f, deltaTime * 20.0f);
                speed = SwimSpeed * thrust;
                moveDirection = swimDirection;
            }
            break;
        }
        case State::Ready:
            // Hold still and face the player.
            moveDirection = normalized(toPlayer);
            speed = 0.0f;
            if (stateTimer <= 0.0f) {
                dashDirection = normalized(toPlayer);
                state = State::Dash;
                stateTimer = DashSeconds;
                hitThisDash = false;
                pendingSounds.push_back(MobSound::NautilusDash);
                pendingBubbles += 8;
            }
            break;
        case State::Dash:
            moveDirection = dashDirection;
            speed = DashSpeed;
            // A stream of bubbles behind it.
            bubbleAccumulator += deltaTime * 30.0f;
            while (bubbleAccumulator >= 1.0f) {
                bubbleAccumulator -= 1.0f;
                ++pendingBubbles;
            }
            if (stateTimer <= 0.0f) {
                state = State::Rest;
                stateTimer = RestSeconds;
            }
            break;
        case State::Rest:
            moveDirection = swimDirection;
            speed = SwimSpeed * 0.3f;
            if (stateTimer <= 0.0f)
                state = State::Swim;
            break;
        }
    }

    velocity.x = moveDirection.x * speed;
    velocity.y = moveDirection.y * speed;
    velocity.z = moveDirection.z * speed;

    const Vec3 previous = position;
    const float dt = std::clamp(deltaTime, 0.0f, 0.05f);
    EntityPhysics::moveAxis(world, position, 0, velocity.x * dt, width, height);
    EntityPhysics::moveAxis(world, position, 1, velocity.y * dt, width, height);
    EntityPhysics::moveAxis(world, position, 2, velocity.z * dt, width, height);
    if (!submergedAt(world, position, height)) {
        // Do not leave the water: turn back (a ridden one simply stops).
        position = previous;
        if (ridden) {
            rideSpeed = 0.0f;
            if (state == State::Dash)
                state = State::Swim;
        } else {
            swimDirection = Vec3{-swimDirection.x, -swimDirection.y, -swimDirection.z};
            directionTimer = randomRange(1.0f, 3.0f);
            if (state == State::Dash) {
                state = State::Rest;
                stateTimer = RestSeconds;
            }
        }
    }

    // Face the way it moves and tilt up or down with the vertical part of the move.
    const float horizontal =
        std::sqrt(moveDirection.x * moveDirection.x + moveDirection.z * moveDirection.z);
    if (horizontal > 0.05f && (speed > 0.05f || state == State::Ready)) {
        const float targetYaw = std::atan2(moveDirection.x, moveDirection.z) * RadToDeg;
        float difference = targetYaw - yaw;
        while (difference > 180.0f)
            difference -= 360.0f;
        while (difference < -180.0f)
            difference += 360.0f;
        const float turnRate = (state == State::Dash || ridden) ? 10.0f : 3.0f;
        yaw += difference * std::min(1.0f, deltaTime * turnRate);
    }
    const float targetPitch = -std::clamp(moveDirection.y, -1.0f, 1.0f) * 30.0f *
                              std::clamp(speed / SwimSpeed, 0.0f, 1.0f);
    bodyPitch += (targetPitch - bodyPitch) * std::min(1.0f, deltaTime * 4.0f);
    finPhase +=
        deltaTime *
        (state == State::Dash ? 22.0f : 4.0f + std::max(thrust, speed / RideTopSpeed) * 4.0f);

    soundTimer -= deltaTime;
    if (soundTimer <= 0.0f) {
        pendingSounds.push_back(MobSound::NautilusAmbient);
        soundTimer = randomRange(6.0f, 16.0f);
    }
}

void Nautilus::draw(GLuint shaderProgram) const {
    const SkinModel* babyModel = isBaby() ? NautilusModel::getBaby() : nullptr;
    const SkinModel* model = babyModel != nullptr ? babyModel : NautilusModel::get();
    if (model == nullptr)
        return;

    // Minecraft's swimming animation: once per cycle the mouth opens (upper +30 degrees,
    // lower -30) and closes again.
    float cycle = finPhase / 6.2831853f;
    cycle -= std::floor(cycle);
    const float open =
        cycle < 0.5f ? cycle / 0.5f : (cycle < 0.75f ? 1.0f - (cycle - 0.5f) / 0.25f : 0.0f);
    std::array<float, NautilusModel::PartCount> angles{};
    angles[NautilusModel::UpperMouth] = 30.0f * open;
    angles[NautilusModel::LowerMouth] = -30.0f * open;

    const float progress = deathProgress();
    const float roll = -90.0f * std::sqrt(std::min(1.0f, progress * 1.6f));
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress) : hurtTimer / Entity::HurtDuration;
    // The baby model is already half the adult's size: 1x at birth, 2x when grown.
    const float scale = babyModel != nullptr ? modelScale() * 2.0f : modelScale();
    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll, nullptr,
                nullptr, bodyPitch, Vec3{0.0f, 0.45f * scale, 0.0f}, Vec3{0.0f, 0.0f, 0.0f},
                Vec3{scale, scale, scale});

    // The saddle: the saddle skin drawn over the shell.
    if (saddled && !isBaby()) {
        if (const SkinModel* saddleModel = NautilusModel::getSaddle()) {
            const float noAngle = 0.0f;
            saddleModel->draw(shaderProgram, position, yaw, &noAngle, 1, flash, roll, nullptr,
                              nullptr, bodyPitch, Vec3{0.0f, 0.45f * scale, 0.0f},
                              Vec3{0.0f, 0.0f, 0.0f}, Vec3{scale, scale, scale});
        }
    }
}
