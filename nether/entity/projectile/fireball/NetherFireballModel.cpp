#include "NetherFireballModel.hpp"

#include <algorithm>
#include <cmath>

namespace nether {
namespace {

Vec3 viewer{};
bool hasViewer = false;

constexpr float SpriteSize = 1.6f;   // blocks, like the thrown fire charge in the original

} // namespace

void NetherFireballModel::setViewer(Vec3 eye) {
    viewer = eye;
    hasViewer = true;
}

std::vector<MobVertex> NetherFireballModel::buildVertices(const FireballPose& p) {
    std::vector<MobVertex> out;
    out.reserve(6);

    float half = SpriteSize * 0.5f * p.scale;
    float r = 1.0f;
    float g = 1.0f;
    float b = 1.0f;
    if (p.exploding) {
        const float t = std::clamp(p.explosion, 0.0f, 1.0f);
        half = SpriteSize * 0.5f + t * 2.6f;     // the flash swells...
        g = 1.0f - 0.55f * t;                    // ...and goes from yellow to red
        b = 1.0f - 0.9f * t;
        r = 1.0f - 0.35f * t;
    }

    // Direction from the ball to the camera.
    float fx = hasViewer ? viewer.x - p.center.x : 0.0f;
    float fy = hasViewer ? viewer.y - p.center.y : 0.0f;
    float fz = hasViewer ? viewer.z - p.center.z : 1.0f;
    float length = std::sqrt(fx * fx + fy * fy + fz * fz);
    if (length < 1.0e-4f) {
        fx = 0.0f;
        fy = 0.0f;
        fz = 1.0f;
        length = 1.0f;
    }
    fx /= length;
    fy /= length;
    fz /= length;

    // right = up x forward, then up again from right and forward.
    float rx = fz;
    float rz = -fx;
    float rLength = std::sqrt(rx * rx + rz * rz);
    if (rLength < 1.0e-4f) {   // looking straight up or down
        rx = 1.0f;
        rz = 0.0f;
        rLength = 1.0f;
    }
    rx /= rLength;
    rz /= rLength;
    const float ux = fy * rz;
    const float uy = fz * rx - fx * rz;
    const float uz = -fy * rx;

    // The sprite turns slowly in its plane.
    const float c = std::cos(p.spin * 0.4f);
    const float s = std::sin(p.spin * 0.4f);
    const float ax = rx * c + ux * s;
    const float ay = 0.0f * c + uy * s;
    const float az = rz * c + uz * s;
    const float bx = ux * c - rx * s;
    const float by = uy * c - 0.0f * s;
    const float bz = uz * c - rz * s;

    // Corners: bottom-left, bottom-right, top-right, top-left.
    const float sx[4] = {-1.0f, 1.0f, 1.0f, -1.0f};
    const float sy[4] = {-1.0f, -1.0f, 1.0f, 1.0f};
    const float u[4] = {0.0f, 1.0f, 1.0f, 0.0f};
    const float v[4] = {1.0f, 1.0f, 0.0f, 0.0f};
    Vec3 corner[4];
    for (int i = 0; i < 4; ++i) {
        corner[i] = Vec3{p.center.x + (ax * sx[i] + bx * sy[i]) * half,
                         p.center.y + (ay * sx[i] + by * sy[i]) * half,
                         p.center.z + (az * sx[i] + bz * sy[i]) * half};
    }
    for (int index : {0, 1, 2, 0, 2, 3}) {
        out.push_back({corner[index].x, corner[index].y, corner[index].z,
                       u[index], v[index], r, g, b});
    }
    return out;
}

} // namespace nether
