#!/usr/bin/env python3
"""apply_end_ladders.py - ladders for the End Cities (the ship and the tower base).

    python3 apply_end_ladders.py

* A new block family Block::LadderFirst + facing (ladderOf / isLadder / ladderFacing, EndChunk.hpp):
  not solid (you walk through the cell), you can aim at it and break it (0.4 s).
* End City pieces: the ladder spots of the structure files (14 on the ship, 3 in the tower base)
  now get a ladder facing the way the original does (EndCity.cpp).
* Drawing: a flat sheet 1/16 from the wall (EndGame.cpp), texture end/assets/textures/block/ladder.png
  which is added to the atlas as the last tile (EndTextureAtlas.hpp, generate_atlas.py, CMake).
* Climbing (EndPlayer): inside a ladder cell, jump or walk into the wall to climb (3 blocks/s);
  let go and you slide down at most 3 blocks/s. A new test: end_ladder_tests.

Patches end/EndChunk.hpp, EndPlayer.hpp, EndPlayer.cpp, EndCity.cpp, EndTextureAtlas.hpp,
generate_atlas.py, EndGame.cpp, CMakeLists.txt (backups: *.before_end_ladders).
Then re-run cmake and rebuild mini_end.
"""
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ROOT = ROOT if (ROOT / "end").is_dir() else ROOT.parent
END = ROOT / "end"

NEW_FILES = {
    "tests/EndLadderTests.cpp": r"""#include "EndChunk.hpp"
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
""",
}


def read(path):
    return path.read_text(encoding="utf-8")


def write(path, text):
    if path.exists():
        backup = path.with_name(path.name + ".before_end_ladders")
        if not backup.exists():
            shutil.copy2(path, backup)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    print(f"patched {path}")


def once(text, old, new, what):
    if text.count(old) != 1:
        raise SystemExit(f"{what}: expected exactly one match, found {text.count(old)} - nothing written")
    return text.replace(old, new, 1)


# ---- EndChunk.hpp -----------------------------------------------------------------------------
LADDER_API = '''// ---- ladders ----------------------------------------------------------------------------------
// Four consecutive blocks starting at LadderFirst, one for every facing: the side the ladder
// looks to (0 +x, 1 -x, 2 +z, 3 -z); it hangs on the wall on the opposite side.
inline Block ladderOf(int facing) {
    return static_cast<Block>(static_cast<int>(Block::LadderFirst) + (facing & 3));
}
inline bool isLadder(Block block) {
    return static_cast<int>(block) >= static_cast<int>(Block::LadderFirst)
        && static_cast<int>(block) < static_cast<int>(Block::LadderFirst) + 4;
}
inline int ladderFacing(Block block) { return static_cast<int>(block) - static_cast<int>(Block::LadderFirst); }

'''

LADDER_BOX = '''// The flat box of a ladder (to aim at it): 3/16 deep against its wall.
inline CellBox ladderBox(Block block) {
    constexpr float depth = 0.1875f;
    switch (ladderFacing(block)) {
    case 0: return CellBox{0.0f, 0.0f, 0.0f, depth, 1.0f, 1.0f};
    case 1: return CellBox{1.0f - depth, 0.0f, 0.0f, 1.0f, 1.0f, 1.0f};
    case 2: return CellBox{0.0f, 0.0f, 0.0f, 1.0f, 1.0f, depth};
    default: return CellBox{0.0f, 0.0f, 1.0f - depth, 1.0f, 1.0f, 1.0f};
    }
}

'''


def patch_chunk():
    path = END / "EndChunk.hpp"
    text = read(path)
    if "ladderOf" in text:
        return
    text = once(text, "    Chest = 103        // rendered as a simple model; chest texture is not bundled yet\n};",
                "    Chest = 103,       // rendered as a simple model; chest texture is not bundled yet\n"
                "    LadderFirst = 104  // four consecutive ladders: see ladderOf()\n};", "enum")
    text = once(text, "// ---- partial blocks: slabs, stairs and end rods", LADDER_API
                + "// ---- partial blocks: slabs, stairs and end rods", "ladder api")
    text = once(text, "inline bool isSolidBlock(Block block) { return block != Block::Air && block != Block::EndGateway; }",
                "inline bool isSolidBlock(Block block) {\n"
                "    return block != Block::Air && block != Block::EndGateway && !isLadder(block);\n}", "solid")
    text = once(text, "inline bool isLiquid(Block) { return false; }", LADDER_BOX + "inline bool isLiquid(Block) { return false; }", "box")
    text = once(text, "inline bool isTargetable(Block block) { return block != Block::Air && block != Block::EndGateway; }",
                "inline bool isTargetable(Block block) { return block != Block::Air && block != Block::EndGateway; }", "targetable")
    write(path, text)


# ---- EndPlayer.hpp / .cpp -----------------------------------------------------------------------
def patch_player():
    hpp = END / "EndPlayer.hpp"
    text = read(hpp)
    if "LadderQuery" not in text:
        text = once(text, "    using CellBoxQuery = std::function<int(int, int, int, CellBox*)>;\n",
                    "    using CellBoxQuery = std::function<int(int, int, int, CellBox*)>;\n"
                    "    // True when the cell holds a ladder: inside one the player climbs.\n"
                    "    using LadderQuery = std::function<bool(int, int, int)>;\n", "player hpp query")
        text = once(text, "    void setCellBoxQuery(CellBoxQuery query) { cellBoxes = std::move(query); }\n",
                    "    void setCellBoxQuery(CellBoxQuery query) { cellBoxes = std::move(query); }\n"
                    "    void setLadderQuery(LadderQuery query) { ladderCells = std::move(query); }\n"
                    "    bool onLadder() const { return touchesLadder(); }\n", "player hpp setter")
        text = once(text, "    CellBoxQuery cellBoxes;\n", "    CellBoxQuery cellBoxes;\n    LadderQuery ladderCells;\n", "player hpp member")
        text = once(text, "    bool collidesAt(Vec3 feet, const SolidBlockQuery& isSolid) const;\n",
                    "    bool collidesAt(Vec3 feet, const SolidBlockQuery& isSolid) const;\n"
                    "    bool touchesLadder() const;\n", "player hpp method")
        write(hpp, text)
    cpp = END / "EndPlayer.cpp"
    text = read(cpp)
    if "touchesLadder" in text:
        return
    text = once(text, "constexpr float MaximumStepUp = 0.6f;\n",
                "constexpr float MaximumStepUp = 0.6f;\nconstexpr float ClimbSpeed = 3.0f;   // up a ladder, blocks per second\n"
                "constexpr float SlideSpeed = 3.0f;   // the most you fall on a ladder\n", "constants")
    text = once(text, "    moveAxis(0, wishX * speed * dt, isSolid);\n    moveAxis(2, wishZ * speed * dt, isSolid);\n",
                "    const bool pushedX = moveAxis(0, wishX * speed * dt, isSolid);\n"
                "    const bool pushedZ = moveAxis(2, wishZ * speed * dt, isSolid);\n", "move")
    text = once(text, "    } else {\n        if (input.jump && isGrounded) {\n",
                "    } else if (touchesLadder()) {\n"
                "        // On a ladder: jump, or walk into the wall, to climb; otherwise slide down slowly.\n"
                "        const bool climb = input.jump || ((pushedX || pushedZ) && wishLength > 0.1f);\n"
                "        movementVelocity.y = climb\n"
                "            ? ClimbSpeed : std::max(movementVelocity.y - Gravity * dt, -SlideSpeed);\n"
                "        isGrounded = false;\n"
                "    } else {\n        if (input.jump && isGrounded) {\n", "ladder branch")
    text = once(text, "bool Player::collidesAt(Vec3 feet, const SolidBlockQuery& isSolid) const {\n",
                "// Is any cell the player's box overlaps a ladder?\n"
                "bool Player::touchesLadder() const {\n"
                "    if (!ladderCells) return false;\n"
                "    const float halfWidth = Width * 0.5f;\n"
                "    const int minX = static_cast<int>(std::floor(feetPosition.x - halfWidth + CollisionEpsilon));\n"
                "    const int maxX = static_cast<int>(std::floor(feetPosition.x + halfWidth - CollisionEpsilon));\n"
                "    const int minY = static_cast<int>(std::floor(feetPosition.y + CollisionEpsilon));\n"
                "    const int maxY = static_cast<int>(std::floor(feetPosition.y + Height - CollisionEpsilon));\n"
                "    const int minZ = static_cast<int>(std::floor(feetPosition.z - halfWidth + CollisionEpsilon));\n"
                "    const int maxZ = static_cast<int>(std::floor(feetPosition.z + halfWidth - CollisionEpsilon));\n"
                "    for (int x = minX; x <= maxX; ++x) {\n"
                "        for (int y = minY; y <= maxY; ++y) {\n"
                "            for (int z = minZ; z <= maxZ; ++z) {\n"
                "                if (ladderCells(x, y, z)) return true;\n"
                "            }\n"
                "        }\n"
                "    }\n"
                "    return false;\n"
                "}\n\n"
                "bool Player::collidesAt(Vec3 feet, const SolidBlockQuery& isSolid) const {\n", "touchesLadder")
    write(cpp, text)


# ---- the city puts its ladders -------------------------------------------------------------------
def patch_city():
    path = END / "EndCity.cpp"
    text = read(path)
    if "ladderOf" in text:
        return
    text = once(text, "                if (marker.kind != MarkerChest) continue;\n",
                "                if (marker.kind == MarkerLadder) {\n"
                "                    builder.put(marker.x, marker.y, marker.z, ladderOf(marker.data));\n"
                "                    continue;\n"
                "                }\n"
                "                if (marker.kind != MarkerChest) continue;\n", "city ladders")
    write(path, text)


# ---- texture ----------------------------------------------------------------------------------------
def patch_atlas():
    path = END / "EndTextureAtlas.hpp"
    text = read(path)
    if "Ladder" not in text:
        text = once(text, "    DestroyStage9,\n    Count\n", "    DestroyStage9,\n    Ladder,   // block/ladder.png (after the destroy stages: keeps every older tile number)\n    Count\n", "tile")
        text = once(text, "inline TextureTile textureForBlock(Block block) {\n",
                    "inline TextureTile textureForBlock(Block block) {\n    if (isLadder(block)) return TextureTile::Ladder;\n", "texture for ladder")
        write(path, text)
    gen = END / "generate_atlas.py"
    text = read(gen)
    if '"Ladder"' not in text:
        text = once(text, '''    *( (f"block/destroy_stage_{stage}.png", f"Destroy stage {stage}")
       for stage in range(10) ),
''', '''    *( (f"block/destroy_stage_{stage}.png", f"Destroy stage {stage}")
       for stage in range(10) ),
    ("block/ladder.png", "Ladder"),
''', "atlas list")
        if "def read_sheet" in text:
            text = once(text, "            source = png.read_rgba_png(source_path)\n",
                        "            source = read_sheet(png, source_path)\n", "reader")
        write(gen, text)
    cmake = END / "CMakeLists.txt"
    text = read(cmake)
    if " ladder" not in text:
        text = once(text, "    magenta_stained_glass end_rod\n", "    magenta_stained_glass end_rod ladder\n", "cmake textures")
        text = once(text, "add_test(NAME end_stairs_tests COMMAND end_stairs_tests)\n",
                    "add_test(NAME end_stairs_tests COMMAND end_stairs_tests)\n\n"
                    'add_executable(end_ladder_tests "${CMAKE_CURRENT_SOURCE_DIR}/../tests/EndLadderTests.cpp")\n'
                    "target_link_libraries(end_ladder_tests PRIVATE end_world)\n"
                    "target_compile_options(end_ladder_tests PRIVATE -Wall -Wextra -Wpedantic)\n"
                    "add_test(NAME end_ladder_tests COMMAND end_ladder_tests)\n", "cmake test")
        write(cmake, text)
    if not (END / "assets" / "textures" / "block" / "ladder.png").is_file():
        print("note: end/assets/textures/block/ladder.png is missing - the atlas will not build without it")


# ---- the game -----------------------------------------------------------------------------------------
APPEND_LADDER = '''// A ladder: a flat sheet 1/16 away from the wall it hangs on, looking the way it faces.
void appendLadder(std::vector<Vertex>& out, int x, int y, int z, int facing) {
    const float fx = static_cast<float>(x);
    const float fy = static_cast<float>(y);
    const float fz = static_cast<float>(z);
    constexpr float Thin = 0.0625f;
    const int tile = static_cast<int>(ed::TextureTile::Ladder);
    switch (facing & 3) {
    case 0:   // looks +x, hangs on the wall at -x
        appendCuboid(out, fx, fy, fz, fx + Thin, fy + 1.0f, fz + 1.0f, tile, 1U << 1U, 0.0f, 15.0f, 0.0f, 15.0f);
        break;
    case 1:
        appendCuboid(out, fx + 1.0f - Thin, fy, fz, fx + 1.0f, fy + 1.0f, fz + 1.0f, tile, 1U << 0U, 0.0f, 15.0f, 0.0f, 15.0f);
        break;
    case 2:
        appendCuboid(out, fx, fy, fz, fx + 1.0f, fy + 1.0f, fz + Thin, tile, 1U << 5U, 0.0f, 15.0f, 0.0f, 15.0f);
        break;
    default:
        appendCuboid(out, fx, fy, fz + 1.0f - Thin, fx + 1.0f, fy + 1.0f, fz + 1.0f, tile, 1U << 4U, 0.0f, 15.0f, 0.0f, 15.0f);
        break;
    }
}

'''

RAYCAST_OLD = '''        if (!ed::isSolidBlock(blockAt(chunks, x, y, z))) continue;
        target = {x, y, z};
'''
RAYCAST_NEW = '''        const ed::Block hitBlock = blockAt(chunks, x, y, z);
        if (!ed::isSolidBlock(hitBlock)) {
            if (!ed::isLadder(hitBlock)) continue;
            // A ladder is thin: only the part of the cell it fills can be aimed at.
            const ed::CellBox box = ed::ladderBox(hitBlock);
            const float localX = origin.x + direction.x * distance - static_cast<float>(x);
            const float localY = origin.y + direction.y * distance - static_cast<float>(y);
            const float localZ = origin.z + direction.z * distance - static_cast<float>(z);
            if (localX < box.x0 || localX > box.x1 || localY < box.y0 || localY > box.y1
                || localZ < box.z0 || localZ > box.z1) {
                continue;
            }
        }
        target = {x, y, z};
'''


def patch_game():
    path = END / "EndGame.cpp"
    text = read(path)
    if "appendLadder" in text:
        raise SystemExit("EndGame.cpp already has the ladders")
    text = once(text, "    if (ed::isRod(block)) return 0.2f;\n    if (ed::isPartialBlock(block)) return 1.5f;\n",
                "    if (ed::isRod(block)) return 0.2f;\n    if (ed::isLadder(block)) return 0.4f;\n"
                "    if (ed::isPartialBlock(block)) return 1.5f;\n", "break time")
    text = once(text, RAYCAST_OLD, RAYCAST_NEW, "raycast")
    text = once(text, "// Chorus blocks", APPEND_LADDER + "// Chorus blocks", "append ladder")
    text = once(text, "                if (block == ed::Block::Chest) {\n                    appendChest(vertices,",
                "                if (ed::isLadder(block)) {\n"
                "                    appendLadder(vertices, originX + x, y, originZ + z, ed::ladderFacing(block));\n"
                "                    continue;\n"
                "                }\n"
                "                if (block == ed::Block::Chest) {\n                    appendChest(vertices,", "mesher")
    text = once(text, "    constexpr float Offset = 0.003f;\n    std::vector<Vertex> vertices;\n",
                "    constexpr float Offset = 0.003f;\n    std::vector<Vertex> vertices;\n"
                "    if (ed::isLadder(blockAt(chunks, target.x, target.y, target.z))) return vertices;   // a thin sheet: no cracks\n",
                "cracks")
    text = once(text, "        player.setCellBoxQuery([&](int x, int y, int z, ed::CellBox* boxes) {\n"
                      "            return ed::partialBoxes(blockAt(chunks, x, y, z), boxes);\n        });\n",
                "        player.setCellBoxQuery([&](int x, int y, int z, ed::CellBox* boxes) {\n"
                "            return ed::partialBoxes(blockAt(chunks, x, y, z), boxes);\n        });\n"
                "        player.setLadderQuery([&](int x, int y, int z) {\n"
                "            return ed::isLadder(blockAt(chunks, x, y, z));\n        });\n", "player query")
    write(path, text)


if __name__ == "__main__":
    for relative, body in NEW_FILES.items():
        write(ROOT / relative, body)
    patch_chunk()
    patch_player()
    patch_city()
    patch_atlas()
    patch_game()
    print("done: re-run cmake and rebuild mini_end (ctest runs end_ladder_tests)")
