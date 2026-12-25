#include "NetherFlameModel.hpp"

#include <algorithm>
#include <cmath>

namespace nether {
namespace {

constexpr float Height = 1.4f;         // flames reach above the block
constexpr float BottomOffset = 0.22f;  // each plane starts this far from the middle...
constexpr float TopOffset = 0.32f;     // ...and leans a little outward: the flame widens upwards
constexpr float FramesPerSecond = 10.0f;

} // namespace

std::vector<MobVertex> NetherFlameModel::buildVertices(const FlamePose& p) {
    std::vector<MobVertex> out;
    out.reserve(24);

    const float size = std::clamp(p.size, 0.0f, 1.0f);
    if (size <= 0.01f) return out;

    const int frame = static_cast<int>(p.time * FramesPerSecond) % FrameCount;
    const int half = p.variant == 0 ? 0 : 1;

    // A quarter of a texel is left out at the edges so neighbouring frames and
    // the other half never bleed in.
    constexpr float SheetHeight = 16.0f * static_cast<float>(FrameCount);
    const float u0 = static_cast<float>(half) * 0.5f + 0.25f / 32.0f;
    const float u1 = static_cast<float>(half + 1) * 0.5f - 0.25f / 32.0f;
    const float v0 = static_cast<float>(frame) / static_cast<float>(FrameCount) + 0.25f / SheetHeight;
    const float v1 = static_cast<float>(frame + 1) / static_cast<float>(FrameCount) - 0.25f / SheetHeight;

    const float cx = p.position.x;
    const float cz = p.position.z;
    const float top = Height * size;
    const float halfWidth = 0.5f * size;

    // Four planes in a "#": two along z (they sit at x = +-0.22 and lean outward)
    // and two along x (the same at z = +-0.22).
    for (int axis = 0; axis < 2; ++axis) {
        for (int side = -1; side <= 1; side += 2) {
            const float bottom = static_cast<float>(side) * BottomOffset * size;
            const float tip = static_cast<float>(side) * TopOffset * size;
            Vec3 corner[4];
            if (axis == 0) {          // plane along z, offset in x
                corner[0] = {cx + bottom, p.position.y, cz - halfWidth};
                corner[1] = {cx + bottom, p.position.y, cz + halfWidth};
                corner[2] = {cx + tip, p.position.y + top, cz + halfWidth};
                corner[3] = {cx + tip, p.position.y + top, cz - halfWidth};
            } else {                  // plane along x, offset in z
                corner[0] = {cx - halfWidth, p.position.y, cz + bottom};
                corner[1] = {cx + halfWidth, p.position.y, cz + bottom};
                corner[2] = {cx + halfWidth, p.position.y + top, cz + tip};
                corner[3] = {cx - halfWidth, p.position.y + top, cz + tip};
            }
            const float u[4] = {u0, u1, u1, u0};
            const float v[4] = {v1, v1, v0, v0};
            for (int index : {0, 1, 2, 0, 2, 3}) {
                out.push_back({corner[index].x, corner[index].y, corner[index].z,
                               u[index], v[index], 1.0f, 1.0f, 1.0f});
            }
        }
    }
    return out;
}

} // namespace nether
