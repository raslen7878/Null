#include "VeilCreatureStalker.hpp"

#include <algorithm>
#include <cmath>
#include <iostream>
#include <set>

using namespace veil_dim;

int main() {
    // Endless flat ground. The "player" stands still looking toward +Z.
    const SolidQuery ground = [](int, int y, int) { return y < 10; };
    CreatureBody body;
    body.x = 30.5f;
    body.y = 10.0f;
    body.z = 0.5f;
    body.width = 1.2f;
    body.height = 3.0f;
    CreatureBrain brain;
    brain.seed(777);
    StalkerBrain stalker;

    float minDistance = 1.0e9f;
    float maxSpeed = 0.0f;
    float lowest = body.y;
    std::set<int> attemptsSeen;
    int lastRushCount = 0;

    for (int i = 0; i < 30000; ++i) {  // 600 simulated seconds
        thinkStalker(stalker, brain, body, 0.02f, 0.5f, 0.5f, 0.0f, 1.0f, ground);
        stepBody(body, 0.02f, ground);
        minDistance = std::min(minDistance,
                               std::hypot(body.x - 0.5f, body.z - 0.5f));
        maxSpeed = std::max(maxSpeed, std::hypot(body.vx, body.vz));
        lowest = std::min(lowest, body.y);
        if (stalker.rushCount != lastRushCount) {
            lastRushCount = stalker.rushCount;
            attemptsSeen.insert(stalker.lastRushAttempt);
        }
    }

    int failures = 0;
    auto check = [&](bool ok, const char* what) {
        if (!ok) { std::cerr << "FAIL: " << what << '\n'; ++failures; }
    };
    check(stalker.rushCount >= 5, "rushes repeatedly");
    check(*attemptsSeen.begin() >= 1 && *attemptsSeen.rbegin() <= 5,
          "rush always happens within attempts 1..5");
    check(attemptsSeen.size() >= 2, "the rushing attempt varies");
    check(maxSpeed > 14.0f, "rush is faster than the player's walking speed (12)");
    check(minDistance > 1.0f, "never runs into the player");
    check(lowest > 9.99f, "stays on the ground");
    if (failures == 0) {
        std::cout << "Stalker tests passed (" << stalker.rushCount
                  << " rushes, attempts seen:";
        for (int a : attemptsSeen) std::cout << ' ' << a;
        std::cout << ").\n";
    }
    return failures == 0 ? 0 : 1;
}
