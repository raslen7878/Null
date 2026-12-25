#include "NetherPlayerModel.hpp"

#include <array>
#include <cmath>

namespace nether {
namespace {

struct Box {
    Vec3 minimum;
    Vec3 maximum;
    Vec3 color;
};

void appendBox(std::vector<PlayerModelVertex>& vertices, Vec3 feetPosition,
               float yawDegrees, const Box& box) {
    constexpr float RadiansPerDegree = 0.01745329251994329577f;
    const float yaw = yawDegrees * RadiansPerDegree;
    const float cosine = std::cos(yaw);
    const float sine = std::sin(yaw);
    const Vec3 corners[8] = {
        {box.minimum.x, box.minimum.y, box.minimum.z},
        {box.maximum.x, box.minimum.y, box.minimum.z},
        {box.maximum.x, box.maximum.y, box.minimum.z},
        {box.minimum.x, box.maximum.y, box.minimum.z},
        {box.minimum.x, box.minimum.y, box.maximum.z},
        {box.maximum.x, box.minimum.y, box.maximum.z},
        {box.maximum.x, box.maximum.y, box.maximum.z},
        {box.minimum.x, box.maximum.y, box.maximum.z}
    };
    constexpr int faces[6][6] = {
        {0, 3, 2, 2, 1, 0}, {4, 5, 6, 6, 7, 4},
        {3, 7, 6, 6, 2, 3}, {0, 1, 5, 5, 4, 0},
        {0, 4, 7, 7, 3, 0}, {1, 2, 6, 6, 5, 1}
    };
    for (const auto& face : faces) {
        for (int cornerIndex : face) {
            const Vec3 corner = corners[cornerIndex];
            vertices.push_back({
                {feetPosition.x + corner.x * cosine - corner.z * sine,
                 feetPosition.y + corner.y,
                 feetPosition.z + corner.x * sine + corner.z * cosine},
                box.color
            });
        }
    }
}

}

std::vector<PlayerModelVertex> PlayerModel::buildVertices(Vec3 feetPosition,
                                                           float yawDegrees) {
    const std::array<Box, 6> parts{{
        {{-0.20f, 0.78f, -0.10f}, {0.20f, 1.38f, 0.10f}, {0.18f, 0.48f, 0.68f}},
        {{-0.14f, 1.38f, -0.14f}, {0.14f, 1.66f, 0.14f}, {0.76f, 0.57f, 0.38f}},
        {{-0.30f, 0.80f, -0.09f}, {-0.20f, 1.36f, 0.09f}, {0.42f, 0.30f, 0.20f}},
        {{0.20f, 0.80f, -0.09f}, {0.30f, 1.36f, 0.09f}, {0.42f, 0.30f, 0.20f}},
        {{-0.19f, 0.12f, -0.09f}, {-0.02f, 0.78f, 0.09f}, {0.20f, 0.22f, 0.30f}},
        {{0.02f, 0.12f, -0.09f}, {0.19f, 0.78f, 0.09f}, {0.20f, 0.22f, 0.30f}}
    }};
    std::vector<PlayerModelVertex> vertices;
    vertices.reserve(parts.size() * 36);
    for (const Box& part : parts) {
        appendBox(vertices, feetPosition, yawDegrees, part);
    }
    return vertices;
}

}
