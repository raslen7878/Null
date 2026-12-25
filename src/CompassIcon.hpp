#pragma once

#include "TextureAtlas.hpp"

#include <cmath>

// COMPASS: the needle of every Compass item. Frame 16 = straight ahead, 1 frame = 11.25 degrees
// clockwise. compassUpdate() is called once per frame; compassUiTile() is the UI icon tile.
inline int compassFrameValue = 16;

inline void compassUpdate(float playerX, float playerZ, float forwardX, float forwardZ,
                          float spawnX, float spawnZ) {
    const float toSpawnX = spawnX - playerX;
    const float toSpawnZ = spawnZ - playerZ;
    const float forwardLength = std::sqrt(forwardX * forwardX + forwardZ * forwardZ);
    const float spawnLength = std::sqrt(toSpawnX * toSpawnX + toSpawnZ * toSpawnZ);
    if (forwardLength < 0.0001f || spawnLength < 0.5f)
        return; // keep the last needle
    const float cross = forwardX * toSpawnZ - forwardZ * toSpawnX;
    const float dot = forwardX * toSpawnX + forwardZ * toSpawnZ;
    const float turn = std::atan2(cross, dot); // clockwise from the view direction to the spawn
    int step = static_cast<int>(std::lround(turn / 6.28318530718f * 32.0f));
    compassFrameValue = ((16 + step) % 32 + 32) % 32;
}

inline int compassUiTile() {
    return compassFrameValue == 0
               ? static_cast<int>(UiTextureTile::Compass)
               : static_cast<int>(UiTextureTile::CompassFrame1) + compassFrameValue - 1;
}
