#include "EndChunk.hpp"
#include "EndPlayer.hpp"

#include <cstdlib>
#include <iostream>

using namespace end_dim;

namespace {
int failures = 0;
void check(bool ok, const char* what) {
    if (!ok) {
        std::cerr << "FAILED: " << what << '\n';
        ++failures;
    }
}
}

int main() {
    // Four ladders, one per facing, and they are not solid.
    for (int facing = 0; facing < 4; ++facing) {
        const Block ladder = ladderOf(facing);
        check(isLadder(ladder) && ladderFacing(ladder) == facing, "facing round trip");
        check(!isSolidBlock(ladder) && isTargetable(ladder) && !hidesFaces(ladder), "not solid, aimable");
    }
    check(!isLadder(Block::Chest) && !isLadder(stairsOf(false, 3)) && !isLadder(Block::Air), "others are not ladders");
    check(isSolidBlock(Block::Chest), "chest still solid");
    const CellBox box = ladderBox(ladderOf(0));      // faces +x: hangs on the wall at -x
    check(box.x0 == 0.0f && box.x1 > 0.1f && box.x1 < 0.25f && box.y1 == 1.0f, "ladder box");
    const CellBox other = ladderBox(ladderOf(3));    // faces -z: hangs on the wall at +z
    check(other.z1 == 1.0f && other.z0 < 0.9f, "ladder box on +z");

    // A wall at x >= 1, a floor at y < 1, a ladder column in x = 0, z = 0 from y = 1 to y = 12.
    const auto solid = [](int x, int y, int) { return y < 1 || x >= 1 || y > 40; };
    const auto ladder = [](int x, int y, int z) { return x == 0 && z == 0 && y >= 1 && y <= 12; };

    // Pushing into the wall climbs.
    Player climber(Vec3{0.5f, 1.0f, 0.5f});
    climber.setLadderQuery(ladder);
    PlayerInput forward;
    forward.forward = 1.0f;
    for (int i = 0; i < 100; ++i) climber.update(forward, 0.02f, 0.0f, solid);   // yaw 0 faces +x
    check(climber.position().y > 4.0f, "walking into the wall climbs");

    // Jump climbs too.
    Player jumper(Vec3{0.5f, 1.0f, 0.5f});
    jumper.setLadderQuery(ladder);
    PlayerInput jump;
    jump.jump = true;
    for (int i = 0; i < 100; ++i) jumper.update(jump, 0.02f, 0.0f, solid);
    check(jumper.position().y > 4.0f, "jump climbs");

    // Without a ladder, pushing into a wall does nothing.
    Player plain(Vec3{0.5f, 1.0f, 0.5f});
    for (int i = 0; i < 100; ++i) plain.update(forward, 0.02f, 0.0f, solid);
    check(plain.position().y < 1.01f, "no climbing without a ladder");

    // Letting go slides down slowly (not a fall).
    Player slider(Vec3{0.5f, 9.0f, 0.5f});
    slider.setLadderQuery(ladder);
    PlayerInput nothing;
    for (int i = 0; i < 50; ++i) slider.update(nothing, 0.02f, 0.0f, solid);   // one second
    check(slider.position().y < 9.0f && slider.position().y > 5.9f, "slides down slowly");
    check(slider.velocity().y >= -3.01f, "sliding speed is limited");

    // It stops at the floor.
    for (int i = 0; i < 400; ++i) slider.update(nothing, 0.02f, 0.0f, solid);
    check(slider.position().y >= 0.99f && slider.position().y < 1.05f, "ends on the floor");

    // Above the top of the ladder the fall is a normal fall.
    Player faller(Vec3{0.5f, 20.0f, 0.5f});
    faller.setLadderQuery(ladder);
    for (int i = 0; i < 25; ++i) faller.update(nothing, 0.02f, 0.0f, solid);
    check(faller.velocity().y < -8.0f, "normal gravity away from the ladder");

    if (failures == 0) std::cout << "end_ladder_tests passed\n";
    return failures == 0 ? EXIT_SUCCESS : EXIT_FAILURE;
}
