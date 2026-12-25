// MOBAI-FRAMEWORK
#pragma once

#include "Math.hpp"

#include <algorithm>
#include <cmath>
#include <random>

// Small helpers shared by the goal-based mob AI (goals, controls, navigation).
namespace AiMath {

constexpr float RadToDeg = 57.29577951f;
constexpr float DegToRad = 0.01745329251994329577f;

inline std::mt19937& rng() {
    static std::mt19937 generator{std::random_device{}()};
    return generator;
}

inline float randomFloat() {
    return std::uniform_real_distribution<float>(0.0f, 1.0f)(rng());
}

inline float randomRange(float low, float high) {
    return std::uniform_real_distribution<float>(low, high)(rng());
}

// Uniform integer in [0, bound).
inline int randomInt(int bound) {
    return bound <= 1 ? 0 : std::uniform_int_distribution<int>(0, bound - 1)(rng());
}

inline float wrapDegrees(float angle) {
    angle = std::fmod(angle, 360.0f);
    if (angle >= 180.0f)
        angle -= 360.0f;
    else if (angle < -180.0f)
        angle += 360.0f;
    return angle;
}

// Turns `current` toward `target` by at most `maxStep` degrees.
inline float approachAngle(float current, float target, float maxStep) {
    const float difference = std::clamp(wrapDegrees(target - current), -maxStep, maxStep);
    return wrapDegrees(current + difference);
}

// The mob models face +Z, so a direction (x, z) has yaw = atan2(x, z).
inline float yawTowards(float dx, float dz) {
    return std::atan2(dx, dz) * RadToDeg;
}

inline float lengthSqr(Vec3 v) {
    return dot(v, v);
}
inline float distanceSqr(Vec3 a, Vec3 b) {
    return lengthSqr(a - b);
}
inline float distance(Vec3 a, Vec3 b) {
    return std::sqrt(distanceSqr(a, b));
}
inline float horizontalDistanceSqr(Vec3 a, Vec3 b) {
    const float dx = a.x - b.x;
    const float dz = a.z - b.z;
    return dx * dx + dz * dz;
}

} // namespace AiMath
