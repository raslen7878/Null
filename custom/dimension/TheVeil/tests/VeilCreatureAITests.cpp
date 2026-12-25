#include "VeilCreatureAI.hpp"

#include <cmath>
#include <iostream>

using namespace veil_dim;

int main() {
    // A 21x21 platform with nothing around it: the creature must wander
    // without ever walking off the edge.
    const SolidQuery platform = [](int x, int y, int z) {
        return y < 10 && x >= -10 && x <= 10 && z >= -10 && z <= 10;
    };
    CreatureBody body;
    body.x = 0.5f;
    body.y = 10.0f;
    body.z = 0.5f;
    body.width = 1.2f;
    body.height = 3.0f;
    CreatureBrain brain;
    brain.seed(12345);

    float lowest = body.y;
    float travelled = 0.0f;
    float lastX = body.x;
    float lastZ = body.z;
    for (int i = 0; i < 3000; ++i) {  // 60 simulated seconds
        thinkCreature(brain, body, 0.02f, 500.0f, 500.0f, platform);
        stepBody(body, 0.02f, platform);
        lowest = std::min(lowest, body.y);
        travelled += std::hypot(body.x - lastX, body.z - lastZ);
        lastX = body.x;
        lastZ = body.z;
    }

    int failures = 0;
    if (lowest < 9.99f) {
        std::cerr << "FAIL: walked off the platform (lowest y " << lowest << ")\n";
        ++failures;
    }
    if (travelled < 3.0f) {
        std::cerr << "FAIL: barely moved (" << travelled << " blocks)\n";
        ++failures;
    }
    if (failures == 0) {
        std::cout << "Creature AI tests passed (walked " << travelled << " blocks).\n";
    }
    return failures == 0 ? 0 : 1;
}
