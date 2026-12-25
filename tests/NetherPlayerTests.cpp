#include "NetherPlayer.hpp"
#include "NetherPlayerModel.hpp"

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
    const nether::Player::SolidBlockQuery solid = [](int x, int y, int) {
        return y == 0 || x >= 2;
    };
    nether::Player player({1.0f, 1.0f, 1.0f});
    for (int frame = 0; frame < 20; ++frame) {
        player.update({}, 0.05f, 0.0f, solid);
    }
    passed &= expect(player.grounded()
                     && std::abs(player.position().y - 1.0f) < 0.001f,
                     "the Nether player lands on solid floor blocks");

    nether::PlayerInput walk;
    walk.forward = 1.0f;
    for (int frame = 0; frame < 20; ++frame) {
        player.update(walk, 0.05f, 0.0f, solid);
    }
    passed &= expect(player.position().x > 1.0f && player.position().x < 2.0f,
                     "forward movement stops at solid wall blocks");

    nether::PlayerInput jump;
    jump.jump = true;
    player.update(jump, 0.05f, 0.0f, solid);
    passed &= expect(player.position().y > 1.0f,
                     "the Nether player can jump from the ground");

    const auto model = nether::PlayerModel::buildVertices({3.0f, 4.0f, 5.0f}, 90.0f);
    passed &= expect(model.size() == 216,
                     "the provisional six-part player model produces cuboid triangles");
    bool hasVisibleColor = false;
    for (const nether::PlayerModelVertex& vertex : model) {
        hasVisibleColor = hasVisibleColor || vertex.color.x != vertex.color.y;
        passed &= expect(std::isfinite(vertex.position.x)
                         && std::isfinite(vertex.position.y)
                         && std::isfinite(vertex.position.z),
                         "the player model contains finite world-space vertices");
    }
    passed &= expect(hasVisibleColor,
                     "the player model uses colored parts for a blocky appearance");
    return passed ? 0 : 1;
}
