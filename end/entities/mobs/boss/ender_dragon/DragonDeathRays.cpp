#include "DragonDeathRays.hpp"

#include <algorithm>
#include <cmath>
#include <random>

namespace end_dim {

int dragonDeathRayCount(float progress) {
    const float p = std::clamp(progress, 0.0f, 1.0f);
    // Rays number (p + p^2) / 2 * 60, rounded up: 0 at the start, 60 at the end.
    return static_cast<int>(std::ceil((p + p * p) / 2.0f * 60.0f));
}

void buildDragonDeathRays(Vec3 centre, float progress, std::vector<RayVertex>& out) {
    const float p = std::clamp(progress, 0.0f, 1.0f);
    const int count = dragonDeathRayCount(p);
    if (count <= 0) return;
    const float fade = std::min(p > 0.8f ? (p - 0.8f) / 0.2f : 0.0f, 1.0f);
    constexpr float HalfSqrt3 = 0.8660254f;
    constexpr float TwoPi = 2.0f * Pi;

    std::mt19937 random(432U);
    const auto next = [&random]() {
        return static_cast<float>(random() & 0x00ffffffU) / 16777216.0f;
    };

    // The rotations pile up from ray to ray, which scatters the rays all over.
    Pose pose = Pose::translation(centre);
    for (int i = 0; i < count; ++i) {
        pose = pose * Pose::rotationX(next() * TwoPi);
        pose = pose * Pose::rotationY(next() * TwoPi);
        pose = pose * Pose::rotationZ(next() * TwoPi);
        pose = pose * Pose::rotationX(next() * TwoPi);
        pose = pose * Pose::rotationY(next() * TwoPi);
        pose = pose * Pose::rotationZ(next() * TwoPi + p * (Pi * 0.5f));
        const float length = next() * 20.0f + 5.0f + fade * 10.0f;
        const float width = next() * 2.0f + 1.0f + fade * 2.0f;
        const float alpha = 1.0f - fade;

        const Vec3 middle = pose.apply(Vec3{0.0f, 0.0f, 0.0f});
        const Vec3 tips[3] = {
            pose.apply(Vec3{-HalfSqrt3 * width, length, -0.5f * width}),
            pose.apply(Vec3{HalfSqrt3 * width, length, -0.5f * width}),
            pose.apply(Vec3{0.0f, length, width})};
        for (int side = 0; side < 3; ++side) {
            const Vec3& a = tips[side];
            const Vec3& b = tips[(side + 1) % 3];
            out.push_back({middle.x, middle.y, middle.z, 1.0f, 1.0f, 1.0f, alpha});
            out.push_back({a.x, a.y, a.z, 1.0f, 0.0f, 1.0f, 0.0f});
            out.push_back({b.x, b.y, b.z, 1.0f, 0.0f, 1.0f, 0.0f});
        }
    }
}

}
