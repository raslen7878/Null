#include "VeilCreaturePhysics.hpp"

#include <cmath>
#include <iostream>

using namespace veil_dim;

namespace {
int failures = 0;
void check(bool ok, const char* what) {
    if (!ok) {
        std::cerr << "FAIL: " << what << '\n';
        ++failures;
    }
}

CreatureBody makeBody() {
    CreatureBody b;
    b.x = 0.5f;
    b.y = 20.0f;
    b.z = 0.5f;
    b.width = 1.2f;
    b.height = 3.0f;
    return b;
}
}  // namespace

int main() {
    {
        const SolidQuery floor = [](int, int y, int) { return y < 10; };
        CreatureBody b = makeBody();
        for (int i = 0; i < 200; ++i) stepBody(b, 0.02f, floor);
        check(b.grounded, "lands on the floor");
        check(std::fabs(b.y - 10.0f) < 0.01f, "rests on top of the floor");
    }
    {
        const SolidQuery wall = [](int x, int y, int) {
            return y < 10 || (x >= 5 && y < 13);
        };
        CreatureBody b = makeBody();
        for (int i = 0; i < 100; ++i) stepBody(b, 0.02f, wall);
        for (int i = 0; i < 300; ++i) {
            b.vx = 6.0f;
            stepBody(b, 0.02f, wall);
        }
        check(b.x + b.width * 0.5f <= 5.01f, "stopped by a 3-block wall");
    }
    {
        const SolidQuery step = [](int x, int y, int) {
            return y < 10 || (x >= 5 && y < 11);
        };
        CreatureBody b = makeBody();
        for (int i = 0; i < 100; ++i) stepBody(b, 0.02f, step);
        for (int i = 0; i < 300; ++i) {
            b.vx = 3.0f;
            stepBody(b, 0.02f, step);
        }
        check(b.x > 6.5f, "climbs a 1-block step");
        check(std::fabs(b.y - 11.0f) < 0.01f, "stands on the step");
    }
    if (failures == 0) std::cout << "Creature physics tests passed.\n";
    return failures == 0 ? 0 : 1;
}
