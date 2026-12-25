#!/usr/bin/env python3
"""apply_end_dragon_head.py - the dragon head on the bow of the End City ship.

    python3 apply_end_dragon_head.py

* tools/convert_end_city.py now tells a dragon head (and its facing) and a brewing stand apart:
  two new marker kinds, MarkerDragonHead and MarkerBrewingStand (EndCityData.hpp). Before, both
  were one "decor" marker. EndCityData.cpp is regenerated with the converter when the structure
  files are found (otherwise the script prints the command to run).
* EndCity::markers turns the head's facing with its piece, like chests and ladders.
* A new decoration entity DragonHeadBlock + model (end/entities/decor/dragon_head/): the real
  head of the dragon model (snout, head, horns, nostrils, jaw a little open) at 3/4 size, drawn
  with dragon.png against the wall, facing the way the original does.
* EndGame: heads appear with the shulkers when you come near a city (run apply_end_shulker.py first).

Patches end/EndCityData.hpp, end/EndCity.cpp, end/EndGame.cpp, end/CMakeLists.txt,
tools/convert_end_city.py (backups: *.before_end_dragon_head) and rewrites end/EndCityData.cpp.
Then re-run cmake and rebuild mini_end.
"""
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ROOT = ROOT if (ROOT / "end").is_dir() else ROOT.parent
END = ROOT / "end"

NEW_FILES = {
    "end/entities/decor/dragon_head/DragonHeadBlock.hpp": r"""#pragma once

#include "Entity.hpp"

namespace end_dim {

// A dragon head hanging on a wall of an End City ship. Decoration: it never moves.
class DragonHeadBlock : public Entity {
public:
    // facing: the way the snout points (0 +x, 1 -x, 2 +z, 3 -z); the wall is behind it.
    DragonHeadBlock(int cellX, int cellY, int cellZ, int facing);

    void update(float, const EntityContext&) override {}

    int facing() const { return faceDirection; }
    // Where the middle of the head is: a quarter of a block towards the wall from the cell's centre.
    Vec3 anchor() const { return pos; }

private:
    int faceDirection;
};

}
""",
    "end/entities/decor/dragon_head/DragonHeadBlock.cpp": r"""#include "DragonHeadBlock.hpp"

namespace end_dim {

DragonHeadBlock::DragonHeadBlock(int cellX, int cellY, int cellZ, int facing)
    : faceDirection(facing & 3) {
    const float dx = faceDirection == 0 ? 1.0f : (faceDirection == 1 ? -1.0f : 0.0f);
    const float dz = faceDirection == 2 ? 1.0f : (faceDirection == 3 ? -1.0f : 0.0f);
    pos = Vec3{static_cast<float>(cellX) + 0.5f - dx * 0.25f, static_cast<float>(cellY) + 0.5f,
               static_cast<float>(cellZ) + 0.5f - dz * 0.25f};
}

}
""",
    "end/entities/decor/dragon_head/DragonHeadModel.hpp": r"""#pragma once

#include "DragonHeadBlock.hpp"
#include "SkinModel.hpp"

#include <vector>

namespace end_dim {

// The 256x256 dragon.png layout the head's texture coordinates follow.
constexpr SkinSheet DragonHeadSheet{256, 256};

// Appends the head (snout, head, horns, nostrils, jaw a little open) in world space.
// With `textured` false the parts get a dark grey colour instead of a skin.
void buildDragonHeadVertices(const DragonHeadBlock& head, bool textured, std::vector<SkinVertex>& out);

}
""",
    "end/entities/decor/dragon_head/DragonHeadModel.cpp": r"""#include "DragonHeadModel.hpp"

#include <cmath>

namespace end_dim {
namespace {

// The head of the original dragon model (y down, the snout points to -z).
constexpr SkinBox UpperLip{-6, -1, -24, 12, 5, 16, 176, 44, false};
constexpr SkinBox UpperHead{-8, -8, -10, 16, 16, 16, 112, 30, false};
constexpr SkinBox ScaleRight{-5, -12, -4, 2, 4, 6, 0, 0, true};
constexpr SkinBox ScaleLeft{3, -12, -4, 2, 4, 6, 0, 0, false};
constexpr SkinBox NostrilRight{-5, -3, -22, 2, 2, 4, 112, 0, true};
constexpr SkinBox NostrilLeft{3, -3, -22, 2, 2, 4, 112, 0, false};
constexpr SkinBox Jaw{-6, 0, -16, 12, 4, 16, 176, 65, false};

constexpr float SkullScale = 0.75f;   // a dragon head block is drawn smaller than the model

}

void buildDragonHeadVertices(const DragonHeadBlock& head, bool textured, std::vector<SkinVertex>& out) {
    const float shade = textured ? 1.0f : 0.25f;
    const Vec3 anchor = head.anchor();
    const int facing = head.facing();
    const float dx = facing == 0 ? 1.0f : (facing == 1 ? -1.0f : 0.0f);
    const float dz = facing == 2 ? 1.0f : (facing == 3 ? -1.0f : 0.0f);
    // The model looks along -z: turn it to look along (dx, dz), and stand it up (y down -> y up).
    const Pose root = Pose::translation(anchor) * Pose::rotationY(std::atan2(-dx, -dz))
        * Pose::rotationZ(Pi);

    const std::size_t firstVertex = out.size();
    const auto put = [&](const Pose& pose, const SkinBox& box) {
        appendSkinBox(out, box, pose, DragonHeadSheet, shade, shade, shade);
    };
    put(root, UpperLip);
    put(root, UpperHead);
    put(root, ScaleRight);
    put(root, ScaleLeft);
    put(root, NostrilRight);
    put(root, NostrilLeft);
    // The jaw hangs a little open, like a dragon head that is not powered.
    put(root * Pose::part(Vec3{0.0f, 4.0f, -8.0f}, 0.2f, 0.0f, 0.0f), Jaw);

    for (std::size_t i = firstVertex; i < out.size(); ++i) {
        out[i].x = anchor.x + (out[i].x - anchor.x) * SkullScale;
        out[i].y = anchor.y + (out[i].y - anchor.y) * SkullScale;
        out[i].z = anchor.z + (out[i].z - anchor.z) * SkullScale;
    }
}

}
""",
}


def read(path):
    return path.read_text(encoding="utf-8")


def write(path, text):
    if path.exists():
        backup = path.with_name(path.name + ".before_end_dragon_head")
        if not backup.exists():
            shutil.copy2(path, backup)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    print(f"patched {path}")


def once(text, old, new, what):
    if text.count(old) != 1:
        raise SystemExit(f"{what}: expected exactly one match, found {text.count(old)} - nothing written")
    return text.replace(old, new, 1)


# ---- data: marker kinds, converter, city -------------------------------------------------------
def patch_data():
    path = END / "EndCityData.hpp"
    text = read(path)
    if "MarkerDragonHead" not in text:
        text = once(text, "    MarkerDecor = 5,       // brewing stand, dragon head\n",
                    "    MarkerDecor = 5,       // any other decoration\n"
                    "    MarkerDragonHead = 6,  // a dragon head on a wall or on the floor (data = the way it looks)\n"
                    "    MarkerBrewingStand = 7,\n", "kinds")
        write(path, text)

    path = END / "EndCity.cpp"
    text = read(path)
    if "MarkerDragonHead" not in text:
        text = once(text, "            if (marker.kind == MarkerChest || marker.kind == MarkerLadder) {\n",
                    "            if (marker.kind == MarkerChest || marker.kind == MarkerLadder || marker.kind == MarkerDragonHead) {\n",
                    "rotate facing")
        write(path, text)

    path = ROOT / "tools" / "convert_end_city.py"
    text = read(path)
    if "KIND_DRAGON_HEAD" not in text:
        text = once(text, "KIND_CHEST, KIND_LADDER, KIND_DECOR, KIND_OTHER = 3, 4, 5, 9\n",
                    "KIND_CHEST, KIND_LADDER, KIND_DECOR, KIND_OTHER = 3, 4, 5, 9\n"
                    "KIND_DRAGON_HEAD, KIND_BREWING_STAND = 6, 7\n", "converter kinds")
        text = once(text, '        elif name in ("brewing_stand", "dragon_wall_head", "dragon_head"):\n'
                          "            markers.append((x, y, z, KIND_DECOR, 0))\n",
                    '        elif name == "brewing_stand":\n'
                    "            markers.append((x, y, z, KIND_BREWING_STAND, 0))\n"
                    '        elif name == "dragon_wall_head":\n'
                    "            markers.append((x, y, z, KIND_DRAGON_HEAD, FACING.get(props.get(\"facing\", \"north\"), 3)))\n"
                    '        elif name == "dragon_head":\n'
                    "            # standing on the floor: rotation 0 south, 4 west, 8 north, 12 east (nearest quarter)\n"
                    "            turn = int(round(int(props.get(\"rotation\", \"0\")) / 4.0)) % 4\n"
                    "            markers.append((x, y, z, KIND_DRAGON_HEAD, (2, 1, 3, 0)[turn]))\n", "converter branch")
        write(path, text)


def regenerate():
    converter = ROOT / "tools" / "convert_end_city.py"
    for folder in (END / "assets" / "structures" / "end_city", ROOT / "structers" / "end" / "end_city",
                   ROOT / "structures" / "end" / "end_city"):
        if folder.is_dir() and any(folder.glob("*.nbt")):
            target = END / "EndCityData.cpp"
            backup = target.with_name(target.name + ".before_end_dragon_head")
            if target.exists() and not backup.exists():
                shutil.copy2(target, backup)
            result = subprocess.run([sys.executable, str(converter), str(folder), str(target)],
                                    capture_output=True, text=True)
            print(result.stdout.strip())
            if result.returncode != 0:
                print(result.stderr.strip())
                raise SystemExit("the converter failed - EndCityData.cpp was not changed (see the backup)")
            return
    print("note: the End City .nbt files were not found. Run the converter the way you always do, e.g.\n"
          "      python3 tools/convert_end_city.py <folder with ship.nbt> end/EndCityData.cpp")


# ---- build ---------------------------------------------------------------------------------------------
def patch_cmake():
    path = END / "CMakeLists.txt"
    text = read(path)
    if "dragon_head" in text:
        return
    text = once(text, "    entities/mobs/hostile/shulker/ShulkerModel.cpp\n)",
                "    entities/mobs/hostile/shulker/ShulkerModel.cpp\n"
                "    entities/decor/dragon_head/DragonHeadBlock.cpp\n"
                "    entities/decor/dragon_head/DragonHeadModel.cpp\n)", "cmake sources")
    text = once(text, '    "${CMAKE_CURRENT_SOURCE_DIR}/entities/mobs/hostile/shulker"\n)',
                '    "${CMAKE_CURRENT_SOURCE_DIR}/entities/mobs/hostile/shulker"\n'
                '    "${CMAKE_CURRENT_SOURCE_DIR}/entities/decor/dragon_head"\n)', "cmake include")
    write(path, text)


# ---- the game ---------------------------------------------------------------------------------------------
SPAWN = '''        for (std::size_t i = 0; i < pendingHeads.size();) {
            const std::array<int, 4> spot = pendingHeads[i];
            if (chunks.find({floorDivide(spot[0], ed::Chunk::Size),
                             floorDivide(spot[2], ed::Chunk::Size)}) == chunks.end()) {
                ++i;
                continue;
            }
            entities.spawn<ed::DragonHeadBlock>(spot[0], spot[1], spot[2], spot[3]);
            pendingHeads.erase(pendingHeads.begin() + static_cast<std::ptrdiff_t>(i));
        }

'''

DRAW = '''        // Dragon heads on the walls of the ships (dragon.png).
        dragonHeadVertices.clear();
        entities.forEach<ed::DragonHeadBlock>([&](ed::DragonHeadBlock& head) {
            ed::buildDragonHeadVertices(head, dragonTexture != 0, dragonHeadVertices);
        });
        if (!dragonHeadVertices.empty()) {
            if (!uploadChunk(dragonHeadMesh, dragonHeadVertices)) {
                std::cerr << "Could not upload the dragon heads\\n";
                failed = true;
                break;
            }
            glUniform1i(glGetUniformLocation(program, "useTexture"), dragonTexture != 0 ? 1 : 0);
            if (dragonTexture != 0) glBindTexture(GL_TEXTURE_2D, dragonTexture);
            glBindVertexArray(dragonHeadMesh.vao);
            glDrawArrays(GL_TRIANGLES, 0, dragonHeadMesh.vertexCount);
        }
'''


def patch_game():
    path = END / "EndGame.cpp"
    text = read(path)
    if "DragonHeadBlock" in text:
        raise SystemExit("EndGame.cpp already has the dragon heads")
    if "pendingShulkers" not in text:
        raise SystemExit("run apply_end_shulker.py first (the heads appear with the shulkers)")
    text = once(text, '#include "ShulkerModel.hpp"\n', '#include "ShulkerModel.hpp"\n#include "DragonHeadModel.hpp"\n', "include")
    text = once(text, "    RenderChunk shulkerMesh;\n",
                "    RenderChunk shulkerMesh;\n    RenderChunk dragonHeadMesh;\n    std::vector<Vertex> dragonHeadVertices;\n", "mesh")
    text = once(text, "    std::vector<std::array<int, 3>> pendingShulkers;\n",
                "    std::vector<std::array<int, 3>> pendingShulkers;\n    std::vector<std::array<int, 4>> pendingHeads;   // x, y, z, facing\n", "pending")
    text = once(text, "                            if (marker.kind == ed::MarkerSentry) {\n"
                      "                                pendingShulkers.push_back({marker.x, marker.y, marker.z});\n"
                      "                            }\n",
                "                            if (marker.kind == ed::MarkerSentry) {\n"
                "                                pendingShulkers.push_back({marker.x, marker.y, marker.z});\n"
                "                            }\n"
                "                            if (marker.kind == ed::MarkerDragonHead) {\n"
                "                                pendingHeads.push_back({marker.x, marker.y, marker.z, marker.data});\n"
                "                            }\n", "scan")
    text = once(text, "        // Shulker sounds (quieter the farther away) and bullets that reached the player.\n",
                SPAWN + "        // Shulker sounds (quieter the farther away) and bullets that reached the player.\n", "spawn")
    text = once(text, "        bulletVertices.clear();\n        entities.forEach<ed::ShulkerBullet>",
                DRAW + "        bulletVertices.clear();\n        entities.forEach<ed::ShulkerBullet>", "draw")
    text = once(text, "    destroyMesh(shulkerMesh);\n", "    destroyMesh(shulkerMesh);\n    destroyMesh(dragonHeadMesh);\n", "cleanup")
    write(path, text)


if __name__ == "__main__":
    for relative, body in NEW_FILES.items():
        write(ROOT / relative, body)
    patch_data()
    patch_cmake()
    patch_game()
    regenerate()
    print("done: re-run cmake and rebuild mini_end")
