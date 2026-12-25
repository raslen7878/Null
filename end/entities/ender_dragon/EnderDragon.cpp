#include "EnderDragon.hpp"

#include "entities/core/EndEntityWorld.hpp"

#include <algorithm>
#include <cmath>
#include <utility>

namespace end_dim {
namespace {

// 1 skin pixel = 0.1 world units (vanilla uses 0.0625; change if you want a
// smaller dragon, and adjust the hitbox in the constructor to match).
constexpr float DragonPixelScale = 0.1f;

// Height (in skin pixels) of the model origin above the entity's feet, so the
// feet touch the ground in the default pose.
constexpr float RootLift = 80.4f;
constexpr float DragonPi = 3.14159265358979323846f;

float length(Vec3 value) {
    return std::sqrt(value.x * value.x + value.y * value.y + value.z * value.z);
}

Vec3 normalized(Vec3 value) {
    const float magnitude = length(value);
    if (magnitude <= 0.0001f) return {};
    return {value.x / magnitude, value.y / magnitude, value.z / magnitude};
}

float approach(float current, float target, float maxStep) {
    return current < target ? std::min(current + maxStep, target)
                            : std::max(current - maxStep, target);
}

// Builds the rig using the *vanilla Minecraft* numbers (Y down, head towards
// -Z) and converts them on the fly to this engine's convention (Y up, model
// faces +Z). That conversion is a 180 degree turn around the X axis, so
// textures and rotations stay correct.
class RigBuilder {
public:
    std::vector<ModelPart> parts;

    std::size_t addRoot(float px, float py, float pz,
                        float bx, float by, float bz, float w, float h, float d,
                        int u, int v, bool mirror = false, float inflate = 0.0f) {
        return push(-1, px, py, pz, bx, by, bz, w, h, d, u, v, mirror, inflate);
    }

    std::size_t addChild(std::size_t parent, float px, float py, float pz,
                         float bx, float by, float bz, float w, float h, float d,
                         int u, int v, bool mirror = false, float inflate = 0.0f) {
        return push(static_cast<int>(parent), px, py, pz, bx, by, bz, w, h, d,
                    u, v, mirror, inflate);
    }

private:
    std::size_t push(int parent, float px, float py, float pz,
                     float bx, float by, float bz, float w, float h, float d,
                     int u, int v, bool mirror, float inflate) {
        ModelPart part;
        const float lift = parent < 0 ? RootLift : 0.0f;
        part.pivot = Vec3{px, -py + lift, -pz};
        part.boxMin = Vec3{bx, -(by + h), -(bz + d)};
        part.boxMax = Vec3{bx + w, -by, -bz};
        part.u = u;
        part.v = v;
        part.mirror = mirror;
        part.inflate = inflate;
        part.parent = parent;
        parts.push_back(part);
        return parts.size() - 1;
    }
};

// Vanilla "spine" cube used by every neck and tail segment.
std::size_t addSpineSegment(RigBuilder& b, bool isRoot, std::size_t parent,
                            float px, float py, float pz) {
    const std::size_t segment = isRoot
        ? b.addRoot(px, py, pz, -5, -5, -5, 10, 10, 10, 192, 104)
        : b.addChild(parent, px, py, pz, -5, -5, -5, 10, 10, 10, 192, 104);
    b.addChild(segment, 0, 0, 0, -1, -9, -3, 2, 4, 6, 48, 0); // dorsal spike
    return segment;
}

}

DragonRig buildDragonRig() {
    RigBuilder b;
    DragonRig rig;

    // ---- body (+ 3 dorsal spikes) -------------------------------------
    rig.body = b.addRoot(0, 4, 8, -12, 0, -16, 24, 24, 64, 0, 0);
    b.addChild(rig.body, 0, 0, 0, -1, -6, -10, 2, 6, 12, 220, 53);
    b.addChild(rig.body, 0, 0, 0, -1, -6, 10, 2, 6, 12, 220, 53);
    b.addChild(rig.body, 0, 0, 0, -1, -6, 30, 2, 6, 12, 220, 53);

    // ---- neck: 5 cubes chained towards the front ------------------------
    for (std::size_t i = 0; i < DragonRig::NeckSegments; ++i) {
        rig.neck[i] = i == 0
            ? addSpineSegment(b, true, 0, 0, 11, -10)
            : addSpineSegment(b, false, rig.neck[i - 1], 0, 0, -10);
    }

    // ---- head ------------------------------------------------------------
    rig.head = b.addChild(rig.neck[DragonRig::NeckSegments - 1], 0, 0, -10,
                          -8, -8, -10, 16, 16, 16, 112, 30);              // upper head
    b.addChild(rig.head, 0, 0, 0, -6, -1, -24, 12, 5, 16, 176, 44);       // upper lip
    b.addChild(rig.head, 0, 0, 0, -5, -12, -4, 2, 4, 6, 0, 0, true);      // horn L
    b.addChild(rig.head, 0, 0, 0, 3, -12, -4, 2, 4, 6, 0, 0);             // horn R
    b.addChild(rig.head, 0, 0, 0, -5, -3, -22, 2, 2, 4, 112, 0, true);    // nostril L
    b.addChild(rig.head, 0, 0, 0, 3, -3, -22, 2, 2, 4, 112, 0);           // nostril R
    rig.jaw = b.addChild(rig.head, 0, 4, -8, -6, 0, -16, 12, 4, 16, 176, 65);

    // ---- tail: 12 cubes chained towards the back --------------------------
    for (std::size_t i = 0; i < DragonRig::TailSegments; ++i) {
        rig.tail[i] = i == 0
            ? addSpineSegment(b, true, 0, 0, 14, 58)
            : addSpineSegment(b, false, rig.tail[i - 1], 0, 0, 10);
    }

    // ---- wings (bone + membrane, then wing tip bone + membrane) -----------
    // Membranes are flat; a tiny inflate keeps their two faces from z-fighting.
    constexpr float MembraneThickness = 0.1f;
    for (std::size_t side = 0; side < 2; ++side) {
        const bool right = side == DragonRig::Right;
        const float x = right ? 12.0f : -12.0f;
        const float boxX = right ? 0.0f : -56.0f;
        const float tipPivotX = right ? 56.0f : -56.0f;

        rig.wing[side] = b.addRoot(x, 5, 2, boxX, -4, -4, 56, 8, 8, 112, 88, right);
        b.addChild(rig.wing[side], 0, 0, 0, boxX, 0, 2, 56, 0, 56, -56, 88, right,
                   MembraneThickness);
        rig.wingTip[side] = b.addChild(rig.wing[side], tipPivotX, 0, 0,
                                       boxX, -2, -2, 56, 4, 4, 112, 136, right);
        b.addChild(rig.wingTip[side], 0, 0, 0, boxX, 0, 2, 56, 0, 56, -56, 144, right,
                   MembraneThickness);
    }

    // ---- legs ----------------------------------------------------------------
    for (std::size_t side = 0; side < 2; ++side) {
        const bool right = side == DragonRig::Right;
        const float sign = right ? 1.0f : -1.0f;

        rig.frontLeg[side] = b.addRoot(sign * 12, 20, 2, -3, -3, -3, 6, 23, 6,
                                       112, 104, right);
        rig.frontLegTip[side] = b.addChild(rig.frontLeg[side], 0, 20, -1,
                                           -2.5f, -1, -2.5f, 5, 24, 5, 226, 138, right);
        rig.frontFoot[side] = b.addChild(rig.frontLegTip[side], 0, 23, 0,
                                         -3, 0, -9, 6, 3, 12, 144, 104, right);

        rig.rearLeg[side] = b.addRoot(sign * 16, 16, 42, -6, -3, -6, 12, 35, 12,
                                      0, 0, right);
        rig.rearLegTip[side] = b.addChild(rig.rearLeg[side], 0, 32, -4,
                                          -4.5f, -1.5f, 0, 9, 33, 9, 196, 0, right);
        rig.rearFoot[side] = b.addChild(rig.rearLegTip[side], 0, 31, 4,
                                        -6, 0, -15, 12, 4, 18, 112, 0, right);
    }

    rig.parts = std::move(b.parts);
    return rig;
}

// Angles are in degrees.
//  * neck / head / jaw : +pitch tilts the front DOWN (jaw: opens)
//  * tail              : +pitch lifts the tail tip UP
//  * legs              : +pitch swings the foot BACKWARDS
//  * wings             : roll is chosen so a positive "raise" lifts the tip
void poseDragon(const DragonRig& rig, float time, std::vector<PartPose>& poses) {
    poses.assign(rig.parts.size(), PartPose{});

    // wings
    const float flap = time * 2.2f;
    const float raise = (std::sin(flap) + 0.125f) * 45.0f;
    const float tipRaise = 8.0f + 25.0f * std::sin(flap - 2.0f);
    constexpr float Sweep = 14.0f; // wings are swept slightly backwards
    for (std::size_t side = 0; side < 2; ++side) {
        const float sign = side == DragonRig::Left ? -1.0f : 1.0f;
        poses[rig.wing[side]].roll = sign * raise;
        poses[rig.wing[side]].yaw = sign * Sweep;
        poses[rig.wingTip[side]].roll = sign * tipRaise;
    }

    // neck rises gently, head compensates so it looks forward
    float neckTotal = 0.0f;
    for (std::size_t i = 0; i < DragonRig::NeckSegments; ++i) {
        const float k = static_cast<float>(i);
        PartPose& pose = poses[rig.neck[i]];
        pose.pitch = -6.0f + 2.5f * std::sin(time * 1.1f - k * 0.6f);
        pose.yaw = 4.0f * std::sin(time * 0.7f + k * 0.5f);
        neckTotal += pose.pitch;
    }
    poses[rig.head].pitch = -neckTotal + 8.0f;
    poses[rig.jaw].pitch = 7.0f + 7.0f * std::sin(time * 1.3f);

    // tail sways and droops a little
    for (std::size_t i = 0; i < DragonRig::TailSegments; ++i) {
        const float k = static_cast<float>(i);
        PartPose& pose = poses[rig.tail[i]];
        pose.pitch = -1.5f + 2.0f * std::sin(time * 1.1f - k * 0.5f);
        pose.yaw = 8.0f * std::sin(time * 1.3f - k * 0.45f);
    }

    // Fold the legs back along the body during flight instead of letting them hang.
    for (std::size_t side = 0; side < 2; ++side) {
        const float sidePhase = side == DragonRig::Left ? 0.0f : 1.2f;
        const float tuck = 3.0f * std::sin(time * 1.8f + sidePhase);
        poses[rig.frontLeg[side]].pitch = 38.0f + tuck;
        poses[rig.frontLegTip[side]].pitch = -8.0f - tuck;
        poses[rig.frontFoot[side]].pitch = -30.0f;
        poses[rig.rearLeg[side]].pitch = 46.0f - tuck;
        poses[rig.rearLegTip[side]].pitch = -12.0f + tuck;
        poses[rig.rearFoot[side]].pitch = -34.0f;
    }
}

EnderDragon::EnderDragon(Vec3 feetPosition, const std::string& texturePath)
    : Entity(feetPosition, 11.2f, 4.0f, 200.0f),
      rig(buildDragonRig()),
      model(texturePath, rig.parts, DragonPixelScale) {}

void EnderDragon::update(EntityWorldView& world, Vec3 playerPosition, float deltaTime) {
    (void)world;
    updateFlight(playerPosition, deltaTime);
}

void EnderDragon::setPhase(DragonPhase next) {
    phase = next;
    phaseTimer = 0.0f;
    if (next == DragonPhase::Sitting) {
        velocity = {};
        flightSpeed = 0.0f;
        position = arena;
    } else if (next == DragonPhase::TakeOff) {
        velocity = {0.0f, 4.0f, 0.0f};
        flightSpeed = 4.0f;
    } else if (next == DragonPhase::Dying) {
        pendingSounds.push_back(EntitySound::DragonDeath);
    }
}

void EnderDragon::onHurt(bool died) {
    if (died) {
        setPhase(DragonPhase::Dying);
    } else {
        pendingSounds.push_back(EntitySound::DragonHit);
        // Getting hurt while perched makes the dragon flee upwards.
        if (phase == DragonPhase::Sitting) setPhase(DragonPhase::TakeOff);
    }
}

void EnderDragon::steer(Vec3 target, float speed, float turnRate, float dt) {
    const Vec3 desired = normalized({target.x - position.x, target.y - position.y,
                                     target.z - position.z});
    Vec3 current = flightSpeed > 0.05f ? normalized(velocity) : Vec3{};
    if (length(current) < 0.001f) {
        const float rad = yaw * DragonPi / 180.0f;
        current = {std::sin(rad), 0.0f, std::cos(rad)};
    }
    const float t = std::clamp(turnRate * dt, 0.0f, 1.0f);
    Vec3 dir = normalized({current.x + (desired.x - current.x) * t,
                           current.y + (desired.y - current.y) * t,
                           current.z + (desired.z - current.z) * t});
    if (length(dir) < 0.001f) dir = desired;

    flightSpeed = approach(flightSpeed, speed, 12.0f * dt);
    velocity = {dir.x * flightSpeed, dir.y * flightSpeed, dir.z * flightSpeed};
    position.x += velocity.x * dt;
    position.y += velocity.y * dt;
    position.z += velocity.z * dt;
    if (length(dir) > 0.001f) yaw = std::atan2(dir.x, dir.z) * 180.0f / DragonPi;
}

void EnderDragon::updateFlight(Vec3 playerPosition, float deltaTime) {
    if (!std::isfinite(deltaTime) || deltaTime <= 0.0f) return;
    const float dt = std::min(deltaTime, 0.05f);
    phaseTimer += dt;
    fireballCooldown -= dt;

    // End crystals slowly heal the dragon.
    if (phase != DragonPhase::Dying && crystalsAlive > 0 && health < maxHealth) {
        healTimer += dt;
        if (healTimer >= 0.5f) {
            healTimer = 0.0f;
            health = std::min(maxHealth, health + 1.0f);
        }
    }

    const Vec3 aim{playerPosition.x, playerPosition.y + 1.0f, playerPosition.z};
    const Vec3 toPlayer{aim.x - position.x, aim.y - position.y, aim.z - position.z};
    const float distance = length(toPlayer);
    const float horizontal = std::sqrt(toPlayer.x * toPlayer.x + toPlayer.z * toPlayer.z);
    const Vec3 heading = flightSpeed > 0.05f ? normalized(velocity) : Vec3{};
    const Vec3 toPlayerDir = normalized(toPlayer);
    const bool facingPlayer = heading.x * toPlayerDir.x + heading.y * toPlayerDir.y
                              + heading.z * toPlayerDir.z > 0.4f;

    const auto fire = [&](float cooldown) {
        const Vec3 origin{position.x, position.y + 2.0f, position.z};
        const Vec3 dir = normalized({aim.x - origin.x, aim.y - origin.y, aim.z - origin.z});
        pendingFireballs.push_back({origin, {dir.x * 13.0f, dir.y * 13.0f, dir.z * 13.0f},
                                    5.0f});
        fireballCooldown = cooldown;
    };

    Vec3 target = position;
    float speed = 0.0f;
    float turn = 1.5f;
    bool fly = true;
    animSpeed = 1.0f;

    switch (phase) {
    case DragonPhase::Holding: {
        orbitAngle += 0.25f * dt;
        constexpr float Radius = 38.0f;
        target = {arena.x + Radius * std::cos(orbitAngle),
                  arena.y + 28.0f + 6.0f * std::sin(orbitAngle * 2.0f),
                  arena.z + Radius * std::sin(orbitAngle)};
        speed = 14.0f;
        turn = 1.4f;
        if (phaseTimer > 8.0f && horizontal < 120.0f) {
            ++holdCount;
            setPhase(holdCount % 3 == 0 ? DragonPhase::LandingApproach
                                        : DragonPhase::Strafe);
        }
        break;
    }
    case DragonPhase::Strafe: {
        const float a = phaseTimer * 0.8f;
        target = {aim.x + 14.0f * std::cos(a), aim.y + 8.0f, aim.z + 14.0f * std::sin(a)};
        speed = 15.0f;
        turn = 1.8f;
        if (fireballCooldown <= 0.0f && facingPlayer && distance > 6.0f && distance < 45.0f) {
            fire(1.4f);
        }
        if (phaseTimer > 7.0f) {
            ++strafeCount;
            setPhase(strafeCount % 2 == 1 ? DragonPhase::Charge : DragonPhase::Holding);
        }
        break;
    }
    case DragonPhase::Charge: {
        target = aim;
        speed = 22.0f;
        turn = 2.2f;
        if (distance < 3.5f) {
            diveHitPending = true;
            setPhase(DragonPhase::Holding);
        } else if (phaseTimer > 5.0f) {
            setPhase(DragonPhase::Holding);
        }
        break;
    }
    case DragonPhase::LandingApproach: {
        target = {arena.x, arena.y + 2.0f, arena.z};
        const float dx = arena.x - position.x;
        const float dz = arena.z - position.z;
        const float distToPortal = std::sqrt(dx * dx + dz * dz);
        speed = std::clamp(distToPortal * 0.8f, 4.0f, 12.0f);
        turn = distToPortal < 20.0f ? 3.0f : 1.6f;
        if (distToPortal < 3.0f && position.y < arena.y + 4.0f) {
            setPhase(DragonPhase::Sitting);
            fly = false;
        } else if (phaseTimer > 20.0f) {
            setPhase(DragonPhase::TakeOff);
        }
        break;
    }
    case DragonPhase::Sitting: {
        fly = false;
        animSpeed = 0.35f;
        if (horizontal > 0.001f) yaw = std::atan2(toPlayer.x, toPlayer.z) * 180.0f / DragonPi;
        if (fireballCooldown <= 0.0f && distance < 30.0f) fire(1.2f);
        if (phaseTimer > 10.0f) setPhase(DragonPhase::TakeOff);
        break;
    }
    case DragonPhase::TakeOff: {
        target = {arena.x, arena.y + 40.0f, arena.z};
        speed = 14.0f;
        turn = 1.2f;
        if (position.y > arena.y + 22.0f) setPhase(DragonPhase::Holding);
        break;
    }
    case DragonPhase::Dying: {
        fly = false;
        animSpeed = 0.5f;
        break;
    }
    }

    if (fly) {
        steer(target, speed, turn, dt);
        position.y = std::clamp(position.y, 8.0f,
                                static_cast<float>(Chunk::Height) - height - 2.0f);
    }
    previewTime += dt * animSpeed;
}

std::vector<DragonFireball> EnderDragon::takeFireballs() {
    std::vector<DragonFireball> result;
    result.swap(pendingFireballs);
    return result;
}

bool EnderDragon::consumeDiveHit() {
    const bool hit = diveHitPending;
    diveHitPending = false;
    return hit;
}

void EnderDragon::draw(unsigned int shaderProgram) const {
    std::vector<PartPose> poses;
    poseDragon(rig, previewTime, poses);
    model.drawPosed(shaderProgram, position, yaw, poses.data(), poses.size());
}

}
