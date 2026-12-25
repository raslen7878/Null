#include "EndPlayer.hpp"

#include <cmath>
#include <iostream>

namespace {

bool expect(bool condition, const char* message) {
    if (condition) return true;
    std::cerr << "FAILED: " << message << '\n';
    return false;
}

}

int main() {
    end_dim::Player player;
    player.applyKnockback({3.0f, 4.0f, -2.0f});
    const end_dim::Vec3 velocity = player.velocity();
    bool passed = true;
    passed &= expect(std::abs(velocity.x - 3.0f) < 0.001f, "knockback sets horizontal X");
    passed &= expect(std::abs(velocity.y - 4.0f) < 0.001f, "knockback sets upward velocity");
    passed &= expect(std::abs(velocity.z + 2.0f) < 0.001f, "knockback sets horizontal Z");

    player.applyKnockback({100.0f, 100.0f, -100.0f});
    const end_dim::Vec3 cappedVelocity = player.velocity();
    passed &= expect(std::abs(cappedVelocity.x - 12.0f) < 0.001f,
                     "horizontal knockback is capped");
    passed &= expect(std::abs(cappedVelocity.y - 14.0f) < 0.001f,
                     "vertical knockback is capped");
    passed &= expect(std::abs(cappedVelocity.z + 12.0f) < 0.001f,
                     "horizontal knockback is capped on both axes");

    player.teleport({1.0f, 2.0f, 3.0f});
    const end_dim::Vec3 resetVelocity = player.velocity();
    passed &= expect(resetVelocity.x == 0.0f && resetVelocity.y == 0.0f
                     && resetVelocity.z == 0.0f, "teleport clears knockback velocity");

    if (passed) std::cout << "End player tests passed\n";
    return passed ? 0 : 1;
}
