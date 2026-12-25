#include "Chunk.hpp"

#include <cmath>
#include <iostream>

namespace {

bool expect(bool condition, const char* message) {
    if (!condition) std::cerr << "FAIL: " << message << '\n';
    return condition;
}

}

int main() {
    bool passed = true;
    const float openSky = skyLightAfterBlock(Block::Air, 1.0f);
    const float beneathLeaves = skyLightAfterBlock(Block::Leaves, openSky);
    const float beneathGlass = skyLightAfterBlock(Block::Glass, openSky);
    const float beneathStone = skyLightAfterBlock(Block::Stone, openSky);
    passed &= expect(openSky == 1.0f && beneathLeaves < openSky
                     && beneathGlass < openSky && beneathStone == 0.0f,
                     "leaves and glass filter skylight while solid blocks stop it");
    passed &= expect(blockFaceLight(BlockFace::Top, openSky)
                         > blockFaceLight(BlockFace::Top, beneathLeaves)
                     && blockFaceLight(BlockFace::Top, beneathStone)
                         < blockFaceLight(BlockFace::Top, beneathLeaves),
                     "surface light darkens progressively beneath canopies and solid cover");
    passed &= expect(blockFaceLight(BlockFace::Top, openSky)
                         > blockFaceLight(BlockFace::Bottom, openSky),
                     "top faces receive more light than undersides");
    passed &= expect(blockFaceLight(BlockFace::Top, beneathStone) >= 0.56f,
                     "ambient fill keeps shaded surfaces from becoming nearly black");
    return passed ? 0 : 1;
}
