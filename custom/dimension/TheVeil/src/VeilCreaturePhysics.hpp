#pragma once

// Simple AABB physics for Veil creatures. No OpenGL; header-only.
// (x, y, z) is the centre of the feet. Unloaded chunks should read as solid.

#include <algorithm>
#include <cmath>
#include <functional>

namespace veil_dim {

struct CreatureBody {
    float x{0.0f};
    float y{0.0f};
    float z{0.0f};
    float vx{0.0f};
    float vy{0.0f};
    float vz{0.0f};
    float width{1.0f};
    float height{3.0f};
    float yawDegrees{0.0f};
    bool grounded{false};
    bool blocked{false};
};

using SolidQuery = std::function<bool(int, int, int)>;

namespace detail {

constexpr float Gravity = 28.0f;
constexpr float MaxFallSpeed = 55.0f;
constexpr float MoveStep = 0.05f;

inline bool overlapsSolid(const CreatureBody& b, const SolidQuery& solid) {
    const float half = b.width * 0.5f;
    const float eps = 0.001f;
    const int x0 = static_cast<int>(std::floor(b.x - half));
    const int x1 = static_cast<int>(std::floor(b.x + half - eps));
    const int y0 = static_cast<int>(std::floor(b.y));
    const int y1 = static_cast<int>(std::floor(b.y + b.height - eps));
    const int z0 = static_cast<int>(std::floor(b.z - half));
    const int z1 = static_cast<int>(std::floor(b.z + half - eps));
    for (int y = y0; y <= y1; ++y)
        for (int z = z0; z <= z1; ++z)
            for (int x = x0; x <= x1; ++x)
                if (solid(x, y, z)) return true;
    return false;
}

// Moves along one axis in small steps. Returns true if a block stopped it
// (the body is left at the last free position).
inline bool moveAxis(CreatureBody& b, float CreatureBody::* coordinate,
                     float delta, const SolidQuery& solid) {
    if (delta == 0.0f) return false;
    const int steps = std::max(1,
        static_cast<int>(std::ceil(std::fabs(delta) / MoveStep)));
    const float each = delta / static_cast<float>(steps);
    for (int i = 0; i < steps; ++i) {
        b.*coordinate += each;
        if (overlapsSolid(b, solid)) {
            b.*coordinate -= each;
            return true;
        }
    }
    return false;
}

}  // namespace detail

inline void stepBody(CreatureBody& b, float dt, const SolidQuery& solid) {
    dt = std::min(dt, 0.05f);
    b.blocked = false;

    // Pushed out of a block (e.g. spawned inside terrain): rise until free.
    for (int i = 0; i < 64 && detail::overlapsSolid(b, solid); ++i) b.y += 1.0f;

    // Horizontal movement, with automatic 1-block step-up.
    auto slide = [&](float CreatureBody::* coordinate, float& velocity) {
        const float delta = velocity * dt;
        if (delta == 0.0f) return;
        if (!detail::moveAxis(b, coordinate, delta, solid)) return;
        if (b.grounded) {
            const float oldY = b.y;
            b.y += 1.0f;
            if (!detail::overlapsSolid(b, solid)
                && !detail::moveAxis(b, coordinate, delta, solid)) {
                return;  // climbed the step
            }
            b.y = oldY;
        }
        velocity = 0.0f;
        b.blocked = true;
    };
    slide(&CreatureBody::x, b.vx);
    slide(&CreatureBody::z, b.vz);

    // Vertical movement.
    b.vy = std::max(b.vy - detail::Gravity * dt, -detail::MaxFallSpeed);
    const float dy = b.vy * dt;
    const bool hit = detail::moveAxis(b, &CreatureBody::y, dy, solid);
    b.grounded = false;
    if (hit) {
        if (dy < 0.0f) {
            b.grounded = true;
            b.y = std::floor(b.y + 0.001f);  // rest exactly on the block top
        }
        b.vy = 0.0f;
    }

    // Friction.
    const float damp = std::exp(-(b.grounded ? 6.0f : 0.4f) * dt);
    b.vx *= damp;
    b.vz *= damp;
}

}  // namespace veil_dim
