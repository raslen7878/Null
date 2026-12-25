#include "EnderDragon.hpp"

#include "DragonBreath.hpp"

#include <algorithm>
#include <cmath>

namespace end_dim {
namespace {

Vec3 add(Vec3 a, Vec3 b) { return Vec3{a.x + b.x, a.y + b.y, a.z + b.z}; }
Vec3 scaled(Vec3 v, float f) { return Vec3{v.x * f, v.y * f, v.z * f}; }

bool raySphere(Vec3 origin, Vec3 direction, Vec3 centre, float radius, float& hit) {
    const float ox = origin.x - centre.x;
    const float oy = origin.y - centre.y;
    const float oz = origin.z - centre.z;
    const float b = ox * direction.x + oy * direction.y + oz * direction.z;
    const float c = ox * ox + oy * oy + oz * oz - radius * radius;
    const float discriminant = b * b - c;
    if (discriminant < 0.0f) return false;
    const float root = std::sqrt(discriminant);
    float t = -b - root;
    if (t < 0.0f) t = -b + root;
    if (t < 0.0f) return false;
    hit = t;
    return true;
}

}

EnderDragon::EnderDragon(Vec3 start, std::uint64_t seed) : flight(seed) {
    flightBody.position = start;
    flightBody.yaw = Pi * 0.5f;   // starts flying along the ring
    flightBody.speed = 16.0f;
    pos = start;
    history.fill({flightBody.yaw, 0.0f});
}

void EnderDragon::update(float deltaTime, const EntityContext& context) {
    if (!std::isfinite(deltaTime) || deltaTime <= 0.0f) return;
    const float dt = std::min(deltaTime, 0.05f);

    if (currentHealth <= 0.0f) flight.beginDying();
    flight.update(flightBody, dt, context);
    pos = flightBody.position;
    hurtTimer = std::max(0.0f, hurtTimer - dt);

    // Shooting: the fireball leaves the mouth, aimed at the player.
    if (flight.takeFireRequest() && currentHealth > 0.0f) {
        const DragonSkeleton shape = skeleton();
        const Vec3 forward = forwardVector(shape.head.yaw, shape.head.pitch);
        emit(std::make_unique<DragonFireball>(add(shape.head.position, scaled(forward, 1.3f)),
                                              context.playerPosition));
        fireEvent = true;
    }

    const DragonPhase phase = flight.phase();
    const bool resting = phase == DragonPhase::Perched;

    // Animation state: a roar when it starts an attack or comes in to land,
    // a kick of the head after shooting, wings folding as it settles.
    animClock += dt;
    if (phase != previousPhase) {
        if (phase == DragonPhase::Charging || phase == DragonPhase::Strafing
            || phase == DragonPhase::Landing) {
            roarTimer = RoarDuration;
        }
        previousPhase = phase;
    }
    if (fireEvent) recoilTimer = RecoilDuration;
    roarTimer = std::max(0.0f, roarTimer - dt);
    recoilTimer = std::max(0.0f, recoilTimer - dt);
    const float perchDx = context.perchPoint.x - flightBody.position.x;
    const float perchDz = context.perchPoint.z - flightBody.position.z;
    const bool nearPerch = phase == DragonPhase::Landing
        && std::sqrt(perchDx * perchDx + perchDz * perchDz) < 12.0f;
    const float foldTarget = resting ? 1.0f : (nearPerch ? 0.3f : 0.0f);
    wingFoldAmount += std::clamp(foldTarget - wingFoldAmount, -1.5f * dt, 1.5f * dt);

    flap += dt * (resting ? 2.0f : 5.0f + flightBody.speed * 0.12f);
    const float legsTarget = (phase == DragonPhase::Landing || resting) ? 1.0f : 0.0f;
    legs += std::clamp(legsTarget - legs, -1.5f * dt, 1.5f * dt);

    // The head follows the player when it is close or attacking.
    float wantedYaw = 0.0f;
    float wantedPitch = 0.0f;
    const float dx = context.playerPosition.x - flightBody.position.x;
    const float dy = context.playerPosition.y - flightBody.position.y;
    const float dz = context.playerPosition.z - flightBody.position.z;
    const float horizontal = std::sqrt(dx * dx + dz * dz);
    if (phase != DragonPhase::Dying && (phase == DragonPhase::Charging || phase == DragonPhase::Strafing
                                        || resting || horizontal < 60.0f)) {
        wantedYaw = std::clamp(wrapAngle(std::atan2(dz, dx) - flightBody.yaw), -0.9f, 0.9f);
        wantedPitch = std::clamp(std::atan2(dy, std::max(horizontal, 1.0f)) - flightBody.pitch,
                                 -0.5f, 0.5f);
    }
    headYaw += (wantedYaw - headYaw) * std::min(1.0f, 3.0f * dt);
    headPitch += (wantedPitch - headPitch) * std::min(1.0f, 3.0f * dt);
    const float jawTarget = (phase == DragonPhase::Charging || phase == DragonPhase::Strafing || resting)
        ? 0.6f : 0.05f;
    jaw += (jawTarget - jaw) * std::min(1.0f, 4.0f * dt);

    // Remember the heading so the tail can follow the path the body took.
    historyTimer += dt;
    while (historyTimer >= HistoryInterval) {
        historyTimer -= HistoryInterval;
        historyHead = (historyHead + 1) % HistorySize;
        history[static_cast<std::size_t>(historyHead)] = {flightBody.yaw, flightBody.pitch};
    }

    // Healing: the nearest crystal within reach restores 1 health every half second.
    healingIndex = -1;
    if (currentHealth > 0.0f && phase != DragonPhase::Dying) {
        float nearest = 90.0f;
        for (std::size_t i = 0; i < context.crystalPositions.size(); ++i) {
            const Vec3 c = context.crystalPositions[i];
            const float cx = c.x - flightBody.position.x;
            const float cy = c.y - flightBody.position.y;
            const float cz = c.z - flightBody.position.z;
            const float distance = std::sqrt(cx * cx + cy * cy + cz * cz);
            if (distance < nearest) {
                nearest = distance;
                healingIndex = static_cast<int>(i);
            }
        }
        if (healingIndex >= 0 && currentHealth < MaxHealth) {
            healTimer += dt;
            while (healTimer >= 0.5f) {
                healTimer -= 0.5f;
                currentHealth = std::min(MaxHealth, currentHealth + 1.0f);
            }
        }
    }
}

bool EnderDragon::damage(float amount, bool headshot) {
    if (currentHealth <= 0.0f || hurtTimer > 0.0f || !(amount > 0.0f)) return false;
    if (flight.phase() == DragonPhase::Perched) amount *= 2.0f;
    if (headshot) amount *= 1.5f;
    currentHealth = std::max(0.0f, currentHealth - amount);
    hurtTimer = HurtDuration;
    return true;
}

void EnderDragon::crystalBlast() {
    if (currentHealth <= 0.0f) return;
    currentHealth = std::max(0.0f, currentHealth - 10.0f);
    hurtTimer = HurtDuration;
    healingIndex = -1;
}

float EnderDragon::roar() const {
    if (roarTimer <= 0.0f) return 0.0f;
    return std::sin(Pi * (1.0f - roarTimer / RoarDuration));
}

float EnderDragon::recoil() const {
    if (recoilTimer <= 0.0f) return 0.0f;
    return std::sin(Pi * 0.5f * (recoilTimer / RecoilDuration));
}

EnderDragon::HistorySample EnderDragon::sampleHistory(float secondsAgo) const {
    const float position = std::max(0.0f, secondsAgo) / HistoryInterval;
    const int older = static_cast<int>(std::floor(position));
    const float fraction = position - static_cast<float>(older);
    const auto at = [this](int stepsBack) {
        const int clamped = std::min(stepsBack, HistorySize - 1);
        return history[static_cast<std::size_t>(((historyHead - clamped) % HistorySize + HistorySize)
                                                 % HistorySize)];
    };
    const HistorySample a = at(older);
    const HistorySample b = at(older + 1);
    return {a.yaw + wrapAngle(b.yaw - a.yaw) * fraction, a.pitch + (b.pitch - a.pitch) * fraction};
}

DragonSkeleton EnderDragon::skeleton() const {
    DragonSkeleton skeleton;
    skeleton.model = entityPose(flightBody.position, flightBody.yaw, flightBody.pitch,
                                flightBody.roll) * Pose::rotationZ(Pi);

    // Neck: five links curving up from the front of the body towards the head.
    Vec3 cursor = skeleton.model.apply(Vec3{0.0f, 1.0f, -0.5f});
    for (int i = 0; i < DragonSkeleton::NeckSegments; ++i) {
        const float share = static_cast<float>(i + 1) / (DragonSkeleton::NeckSegments + 1);
        DragonSegment& segment = skeleton.neck[static_cast<std::size_t>(i)];
        const float sway = 0.05f * std::sin(animClock * 1.7f + static_cast<float>(i) * 0.9f);
        const float bob = 0.05f * std::sin(animClock * 2.2f + static_cast<float>(i) * 0.7f);
        segment.yaw = flightBody.yaw + headYaw * share + sway;
        segment.pitch = flightBody.pitch + 0.45f - 0.14f * static_cast<float>(i) + headPitch * share
            + bob + roar() * 0.1f * share;
        cursor = add(cursor, scaled(forwardVector(segment.yaw, segment.pitch), 0.5f));
        segment.position = cursor;
    }
    skeleton.head.yaw = flightBody.yaw + headYaw;
    skeleton.head.pitch = flightBody.pitch + headPitch + roar() * 0.5f + recoil() * 0.3f
        + hurtFlash() * 0.3f;
    skeleton.head.position = add(cursor, scaled(forwardVector(skeleton.head.yaw, skeleton.head.pitch), 0.7f));

    // Tail: twelve links, each one following the heading the body had a moment ago.
    cursor = skeleton.model.apply(Vec3{0.0f, 1.0f, 3.5f});
    for (int i = 0; i < DragonSkeleton::TailSegments; ++i) {
        const HistorySample past = sampleHistory(static_cast<float>(i + 1) * 0.09f);
        DragonSegment& segment = skeleton.tail[static_cast<std::size_t>(i)];
        // The tail whips from side to side, harder the faster it flies.
        const float lash = 0.12f * (0.4f + 0.6f * std::min(1.0f, flightBody.speed / 16.0f));
        segment.yaw = past.yaw + lash * std::sin(animClock * 2.6f - static_cast<float>(i) * 0.45f);
        segment.pitch = past.pitch;
        cursor = add(cursor, scaled(forwardVector(segment.yaw, segment.pitch), -0.625f));
        segment.position = cursor;
    }
    return skeleton;
}

Vec3 EnderDragon::beamTarget() const {
    return skeleton().model.apply(Vec3{0.0f, 1.0f, 1.5f});
}

bool EnderDragon::raycast(Vec3 origin, Vec3 direction, float maxDistance, float& hitDistance,
                          bool& headHit) const {
    const DragonSkeleton s = skeleton();
    struct Ball {
        Vec3 centre;
        float radius;
        bool head;
    };
    const Vec3 headForward = forwardVector(s.head.yaw, s.head.pitch);
    const Ball balls[] = {
        {s.model.apply(Vec3{0.0f, 1.0f, 1.5f}), 2.4f, false},
        {s.model.apply(Vec3{3.5f, 1.0f, 0.6f}), 2.2f, false},
        {s.model.apply(Vec3{-3.5f, 1.0f, 0.6f}), 2.2f, false},
        {add(s.head.position, scaled(headForward, 0.5f)), 1.7f, true},
        {s.neck[2].position, 1.0f, false},
        {s.tail[0].position, 1.1f, false},
        {s.tail[2].position, 1.0f, false},
    };
    bool found = false;
    float best = maxDistance;
    for (const Ball& ball : balls) {
        float t = 0.0f;
        if (raySphere(origin, direction, ball.centre, ball.radius, t) && t <= best) {
            best = t;
            headHit = ball.head;
            found = true;
        }
    }
    if (found) hitDistance = best;
    return found;
}

}
