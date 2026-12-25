#include "DragonHeadBlock.hpp"

namespace end_dim {

DragonHeadBlock::DragonHeadBlock(int cellX, int cellY, int cellZ, int facing)
    : faceDirection(facing & 3) {
    const float dx = faceDirection == 0 ? 1.0f : (faceDirection == 1 ? -1.0f : 0.0f);
    const float dz = faceDirection == 2 ? 1.0f : (faceDirection == 3 ? -1.0f : 0.0f);
    pos = Vec3{static_cast<float>(cellX) + 0.5f - dx * 0.25f, static_cast<float>(cellY) + 0.5f,
               static_cast<float>(cellZ) + 0.5f - dz * 0.25f};
}

}
