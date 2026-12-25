#!/usr/bin/env python3
"""apply_end_chest_save.py - End chests: facing, saving, breaking.

    python3 apply_end_chest_save.py

1. FACING   Every End City chest now faces the way it does in the original structure.
            The facing is not stored: it is looked up from the (deterministic) city plan, so
            nothing extra has to be saved. (EndCity::chestFacing, used by appendChest.)
2. SAVING   Chests are loaded from worlds/end/chests.dat when the End starts, saved every
            5 minutes and when you leave. It uses the same file format as the overworld
            (src/Chest.cpp), just in its own folder. A damaged file is kept as chests.dat.broken.
3. BREAKING Breaking a chest gives you its contents first (a chest nobody has opened yet is
            filled with its loot first); if the inventory is too full the chest stays.
4. CMAKE    end/CMakeLists.txt: END_WORLD_DIR (= <project>/worlds/end), and the atlas now depends
            on the single-chest normal.png instead of normal_left/normal_right.

Patches end/EndCity.hpp, end/EndCity.cpp, end/EndGame.cpp, end/CMakeLists.txt
(backups: *.before_end_chest_save). Run it after apply_end_chest_fix2.py.
"""
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ROOT = ROOT if (ROOT / "end").is_dir() else ROOT.parent
END = ROOT / "end"


def read(path):
    return path.read_text(encoding="utf-8")


def write(path, text):
    backup = path.with_name(path.name + ".before_end_chest_save")
    if not backup.exists():
        shutil.copy2(path, backup)
    path.write_text(text, encoding="utf-8")
    print(f"patched {path}")


def replace_once(text, old, new, what):
    if text.count(old) != 1:
        raise SystemExit(f"{what}: expected exactly one match, found {text.count(old)} - nothing written")
    return text.replace(old, new, 1)


# ---- EndCity.hpp / EndCity.cpp: where a chest looks --------------------------------------
def patch_city():
    hpp = END / "EndCity.hpp"
    text = read(hpp)
    if "chestFacing" not in text:
        text = replace_once(
            text,
            "    static std::vector<EndCityMarkerWorld> markers(const EndCityPlan& plan);\n",
            "    static std::vector<EndCityMarkerWorld> markers(const EndCityPlan& plan);\n"
            "    // The way the chest at this block faces (0 +x, 1 -x, 2 +z, 3 -z), as in the original\n"
            "    // structure; 2 for a chest that is not part of a city. Cached.\n"
            "    static int chestFacing(int x, int y, int z, std::uint64_t seed);\n",
            "EndCity.hpp")
        write(hpp, text)

    cpp = END / "EndCity.cpp"
    text = read(cpp)
    if "EndCity::chestFacing" not in text:
        func = '''int EndCity::chestFacing(int x, int y, int z, std::uint64_t seed) {
    static std::mutex lock;
    static std::map<std::tuple<std::uint64_t, int, int, int>, int> cache;
    const auto key = std::make_tuple(seed, x, y, z);
    {
        std::lock_guard<std::mutex> guard(lock);
        const auto found = cache.find(key);
        if (found != cache.end()) return found->second;
    }
    int facing = 2;
    const int cellX = floorDiv(x, CellSize);
    const int cellZ = floorDiv(z, CellSize);
    for (int dz = -1; dz <= 1; ++dz) {
        for (int dx = -1; dx <= 1; ++dx) {
            const auto plan = planInCell(cellX + dx, cellZ + dz, seed);
            if (!plan || x < plan->minX || x > plan->maxX || z < plan->minZ || z > plan->maxZ) continue;
            for (const EndCityMarkerWorld& marker : markers(*plan)) {
                if (marker.kind == MarkerChest && marker.x == x && marker.y == y && marker.z == z) {
                    facing = marker.data & 3;
                }
            }
        }
    }
    std::lock_guard<std::mutex> guard(lock);
    cache.emplace(key, facing);
    return facing;
}

'''
        text = replace_once(text, "std::shared_ptr<const EndCityPlan> EndCity::planInCell(",
                            func + "std::shared_ptr<const EndCityPlan> EndCity::planInCell(", "EndCity.cpp")
        write(cpp, text)


# ---- EndGame.cpp -----------------------------------------------------------------------------
NEW_APPEND_CHEST = r'''constexpr std::uint64_t ChestWorldSeed = 937;   // the End's world seed (main() uses the same)

// A chest as a model: body 9 px + lid 5 px, each from its own part of the tile.
// facing as in the structure files: 0 +x, 1 -x, 2 +z, 3 -z (the side with the latch).
void appendChest(std::vector<Vertex>& out, int x, int y, int z, int facing) {
    const float fx = static_cast<float>(x);
    const float fy = static_cast<float>(y);
    const float fz = static_cast<float>(z);
    // face order: -x, +x, +y, -y, -z, +z
    int tiles[6] = {
        static_cast<int>(ed::TextureTile::ChestLeftSide),
        static_cast<int>(ed::TextureTile::ChestRightSide),
        static_cast<int>(ed::TextureTile::ChestLeftTop),     // lid top
        static_cast<int>(ed::TextureTile::ChestRightTop),    // underside
        static_cast<int>(ed::TextureTile::ChestLeftSide),
        static_cast<int>(ed::TextureTile::ChestLeftSide)
    };
    constexpr int FrontFace[4] = {1, 0, 5, 4};   // +x, -x, +z, -z
    constexpr int BackFace[4] = {0, 1, 4, 5};
    tiles[FrontFace[facing & 3]] = static_cast<int>(ed::TextureTile::ChestLeftFront);   // latch
    tiles[BackFace[facing & 3]] = static_cast<int>(ed::TextureTile::ChestRightFront);   // back
    constexpr float x0 = 0.0625f, x1 = 0.9375f;       // 14 px wide
    constexpr float bodyTop = 0.5625f, lidTop = 0.875f;
    constexpr float split = 5.33f;                    // lid rows of the tile
    for (int face = 0; face < 6; ++face) {
        const unsigned mask = 1U << static_cast<unsigned>(face);
        if (face == 2) {
            appendCuboid(out, fx + x0, fy + bodyTop, fz + x0, fx + x1, fy + lidTop, fz + x1,
                         tiles[face], mask, 0.0f, 15.0f, 0.0f, 15.0f);
        } else if (face == 3) {
            appendCuboid(out, fx + x0, fy, fz + x0, fx + x1, fy + bodyTop, fz + x1,
                         tiles[face], mask, 0.0f, 15.0f, 0.0f, 15.0f);
        } else {
            appendCuboid(out, fx + x0, fy, fz + x0, fx + x1, fy + bodyTop, fz + x1,
                         tiles[face], mask, 0.0f, 15.0f, split, 15.0f);
            appendCuboid(out, fx + x0, fy + bodyTop, fz + x0, fx + x1, fy + lidTop, fz + x1,
                         tiles[face], mask, 0.0f, 15.0f, 0.0f, split);
        }
    }
}

'''

LOAD_AND_HELPERS = '''    bool previousOpenButtonDown = false;

    // End chests live in worlds/end/chests.dat: loaded now, saved every 5 minutes and on exit.
    const std::filesystem::path endWorldDirectory(END_WORLD_DIR);
    {
        std::string chestError;
        if (!loadChests(endWorldDirectory, chests, chestError)) {
            std::cerr << "End chests not loaded: " << chestError << '\\n';
            std::error_code ignored;
            std::filesystem::rename(endWorldDirectory / "chests.dat",
                                    endWorldDirectory / "chests.dat.broken", ignored);
            chests.clear();
        } else {
            std::cout << "End chests loaded: " << chests.all().size() << '\\n';
        }
    }
    constexpr float AutosaveSeconds = 300.0f;
    float autosaveTimer = 0.0f;
    const auto saveEndWorld = [&]() {
        std::string saveError;
        if (!saveChests(endWorldDirectory, chests, saveError)) {
            std::cerr << "Could not save End chests: " << saveError << '\\n';
        }
    };
    // A chest nobody has opened has no contents yet: give it its loot (the same as opening it).
    const auto ensureChestLoot = [&](int x, int y, int z) {
        if (chests.find(x, y, z) != nullptr) return;
        ChestState& chest = chests.open(x, y, z);
        const auto loot = ed::generateChestLoot(x, y, z, Seed);
        for (std::size_t i = 0; i < loot.size(); ++i) {
            chest.slots[i] = ItemStack{
                Block::Air, loot[i].count, ToolType::None, 0,
                craftItemForLoot(loot[i].item), ArmorType::None};
        }
    };
'''

BREAK_HEAD = '''                if (chunkIt != chunks.end()) {
                    bool chestBlocked = false;
                    if (blockAt(chunks, aimedBlock.x, aimedBlock.y, aimedBlock.z) == ed::Block::Chest) {
                        ensureChestLoot(aimedBlock.x, aimedBlock.y, aimedBlock.z);
                        if (chests.canRelease(aimedBlock.x, aimedBlock.y, aimedBlock.z, playerInventory)) {
                            chests.release(aimedBlock.x, aimedBlock.y, aimedBlock.z, playerInventory);
                        } else {
                            chestBlocked = true;
                            lootMessage = "Inventory full; make room to break the chest";
                            lootMessageTimer = 3.0f;
                        }
                    }
'''


def patch_game():
    path = END / "EndGame.cpp"
    text = read(path)
    if "ensureChestLoot" in text:
        raise SystemExit("EndGame.cpp already patched")

    text = replace_once(text, '#include <future>\n', '#include <filesystem>\n#include <future>\n', "include")
    text = replace_once(text, '#include <string>\n', '#include <string>\n#include <system_error>\n', "include2")
    text = replace_once(text, '#define END_AUDIO_DIR "assets/audio"\n#endif\n',
                        '#define END_AUDIO_DIR "assets/audio"\n#endif\n'
                        '#ifndef END_WORLD_DIR\n#define END_WORLD_DIR "worlds/end"\n#endif\n', "define")

    pattern = re.compile(r"void appendChest\(.*?\n}\n\n(?=// Chorus blocks)", re.S)
    if not pattern.search(text):
        raise SystemExit("appendChest not found")
    text = pattern.sub(lambda m: NEW_APPEND_CHEST, text, count=1)

    text = replace_once(
        text, "appendChest(vertices, originX + x, y, originZ + z);",
        "appendChest(vertices, originX + x, y, originZ + z,\n"
        "                            ed::EndCity::chestFacing(originX + x, y, originZ + z, ChestWorldSeed));",
        "appendChest call")
    text = replace_once(text, "constexpr std::uint64_t Seed = 937;",
                        "constexpr std::uint64_t Seed = ChestWorldSeed;", "Seed")
    text = replace_once(text, "    bool previousOpenButtonDown = false;\n", LOAD_AND_HELPERS, "load")
    text = replace_once(
        text, "        lootMessageTimer = std::max(0.0f, lootMessageTimer - deltaTime);\n",
        "        lootMessageTimer = std::max(0.0f, lootMessageTimer - deltaTime);\n"
        "        autosaveTimer += deltaTime;\n"
        "        if (autosaveTimer >= AutosaveSeconds) {\n"
        "            autosaveTimer = 0.0f;\n"
        "            saveEndWorld();\n"
        "        }\n", "autosave")
    text = replace_once(text, "                if (chunkIt != chunks.end()) {\n", BREAK_HEAD, "break head")
    text = replace_once(text, "                    if (chunkIt->second.data->set(localX, aimedBlock.y, localZ,\n",
                        "                    if (!chestBlocked && chunkIt->second.data->set(localX, aimedBlock.y, localZ,\n",
                        "break set")
    text = replace_once(text, "    for (auto& entry : chunks) destroyMesh(entry.second);\n",
                        "    saveEndWorld();\n    for (auto& entry : chunks) destroyMesh(entry.second);\n", "exit save")
    write(path, text)


def patch_cmake():
    path = END / "CMakeLists.txt"
    text = read(path)
    old = '''list(APPEND END_ATLAS_DEPENDENCIES
    "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/normal_left.png"
    "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/normal_right.png")
'''
    new = '''foreach(chest_texture
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/normal.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/../assets/textures/entity/chest/normal.png")
    if(EXISTS "${chest_texture}")
        list(APPEND END_ATLAS_DEPENDENCIES "${chest_texture}")
    endif()
endforeach()
'''
    text = replace_once(text, old, new, "cmake atlas deps")
    text = replace_once(text, '    END_AUDIO_DIR="${CMAKE_CURRENT_SOURCE_DIR}/assets/audio"\n',
                        '    END_AUDIO_DIR="${CMAKE_CURRENT_SOURCE_DIR}/assets/audio"\n'
                        '    END_WORLD_DIR="${CMAKE_CURRENT_SOURCE_DIR}/../worlds/end"\n', "cmake define")
    write(path, text)


if __name__ == "__main__":
    patch_city()
    patch_game()
    patch_cmake()
    print("done: re-run cmake and rebuild mini_end")
