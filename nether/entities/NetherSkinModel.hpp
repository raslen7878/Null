#pragma once

// Textured boxes ("cuboids") with the classic Minecraft unwrap, written into
// the vertex layout NetherMobRenderer draws. Header-only.

#include "NetherMobRenderer.hpp"
#include "NetherPose.hpp"

#include <cmath>
#include <utility>
#include <vector>

namespace nether {

struct SkinSheet {
    int width;
    int height;
};

// Pixels. x/y/z = minimum corner, w/h/d = size, u/v = texture origin
// ("texOffs"). Models are built with y pointing down, like the originals.
struct SkinBox {
    float x;
    float y;
    float z;
    float w;
    float h;
    float d;
    int u;
    int v;
    bool mirror;
    float inflate{0.0f};
};

inline void appendSkinBox(std::vector<MobVertex>& out, const SkinBox& box,
                          const Pose& pose, SkinSheet sheet,
                          float r, float g, float b, float scale = 1.0f) {
    float x0 = box.x - box.inflate;
    float x1 = box.x + box.w + box.inflate;
    if (box.mirror) std::swap(x0, x1);
    const float y0 = box.y - box.inflate;
    const float y1 = box.y + box.h + box.inflate;
    const float z0 = box.z - box.inflate;
    const float z1 = box.z + box.d + box.inflate;
    const Vec3 corners[8] = {
        {x0, y0, z0}, {x1, y0, z0}, {x1, y1, z0}, {x0, y1, z0},
        {x0, y0, z1}, {x1, y0, z1}, {x1, y1, z1}, {x0, y1, z1}};

    const float u = static_cast<float>(box.u);
    const float v = static_cast<float>(box.v);
    const float j = u;
    const float k = u + box.d;
    const float l = u + box.d + box.w;
    const float m = u + box.d + box.w + box.w;
    const float n = u + box.d + box.w + box.d;
    const float o = u + box.d + box.w + box.d + box.w;
    const float p = v;
    const float q = v + box.d;
    const float rr = v + box.d + box.h;

    struct Face {
        int corner[4];
        float u1;
        float v1;
        float u2;
        float v2;
    };
    // east, west, down, up, north, south
    const Face faces[6] = {
        {{5, 1, 2, 6}, l, q, n, rr},
        {{0, 4, 7, 3}, j, q, k, rr},
        {{5, 4, 0, 1}, k, p, l, q},
        {{2, 3, 7, 6}, l, q, m, p},
        {{1, 0, 3, 2}, k, q, l, rr},
        {{4, 5, 6, 7}, n, q, o, rr}};

    const float sheetWidth = static_cast<float>(sheet.width);
    const float sheetHeight = static_cast<float>(sheet.height);
    for (const Face& face : faces) {
        const float us[4] = {face.u2, face.u1, face.u1, face.u2};
        const float vs[4] = {face.v1, face.v1, face.v2, face.v2};
        Vec3 world[4];
        for (int i = 0; i < 4; ++i) {
            const Vec3& c = corners[face.corner[i]];
            world[i] = pose.apply(Vec3{c.x * scale / 16.0f, c.y * scale / 16.0f, c.z * scale / 16.0f});
        }
        const Vec3 e1{world[1].x - world[0].x, world[1].y - world[0].y,
                      world[1].z - world[0].z};
        const Vec3 e2{world[2].x - world[0].x, world[2].y - world[0].y,
                      world[2].z - world[0].z};
        const float nx = e1.y * e2.z - e1.z * e2.y;
        const float ny = e1.z * e2.x - e1.x * e2.z;
        const float nz = e1.x * e2.y - e1.y * e2.x;
        const float length = std::sqrt(nx * nx + ny * ny + nz * nz);
        const float light =
            length > 1.0e-6f ? 0.78f + 0.22f * std::fabs(ny / length) : 0.9f;
        for (int index : {0, 1, 2, 0, 2, 3}) {
            out.push_back({world[index].x, world[index].y, world[index].z,
                           us[index] / sheetWidth, vs[index] / sheetHeight,
                           r * light, g * light, b * light});
        }
    }
}

}
