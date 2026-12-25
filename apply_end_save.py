#!/usr/bin/env python3
"""apply_end_save.py - the End keeps your progress: blocks, inventory, position, fight, shulkers.

    python3 apply_end_save.py

Everything goes into worlds/end/ (next to chests.dat) and is written every 5 minutes, when you
leave, and read when you enter:

    end_blocks.dat       the blocks you changed (broken blocks, explosions, ...). Saved as the
                         difference with the generated world, chunk by chunk, so it also covers
                         chunks you walked away from.
    player_inventory.dat your inventory and armor (same format as the overworld).
    end_player.dat       position, view direction, flight, whether the dragon was defeated (the
                         gateways stay open), which end crystals are destroyed, killed shulkers.
    chests.dat           (already)

A living dragon starts again with full health when you come back. A damaged file is kept as
*.broken and the game starts that part from scratch.

New files: end/EndSave.hpp, end/EndSave.cpp, tests/EndSaveTests.cpp (a test: end_save_tests).
Patches end/EndGame.cpp and end/CMakeLists.txt (backups: *.before_end_save). Run it after
apply_end_chest_save.py (and after apply_end_shulker.py if you use the shulker). Then re-run cmake.
"""
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ROOT = ROOT if (ROOT / "end").is_dir() else ROOT.parent
END = ROOT / "end"

NEW_FILES = {
    "end/EndSave.hpp": r"""#pragma once

#include "EndChunk.hpp"
#include "EndPlayer.hpp"

#include <array>
#include <cstddef>
#include <cstdint>
#include <filesystem>
#include <map>
#include <string>
#include <utility>
#include <vector>

namespace end_dim {

// One block of a chunk that differs from what the generator makes (a broken block, a hole...).
struct BlockEdit {
    std::uint8_t x;   // cell inside the chunk
    std::uint8_t y;
    std::uint8_t z;
    Block block;
};

// A fingerprint of every block of a chunk: equal fingerprints mean equal chunks.
std::uint64_t chunkFingerprint(const Chunk& chunk);

// What the player changed in the world, chunk by chunk, as the difference with the generated world.
class WorldEdits {
public:
    // Replaces the edits of this chunk by the cells where `current` differs from `pristine`
    // (a chunk equal to its pristine version has no edits left).
    void record(const Chunk& current, const Chunk& pristine);
    // Puts the edits of the chunk back into it (right after it was generated).
    void apply(Chunk& chunk) const;
    // Forgets the edits of a chunk.
    void forget(int chunkX, int chunkZ);
    void clear() { chunks.clear(); }
    const std::vector<BlockEdit>* find(int chunkX, int chunkZ) const;
    void set(int chunkX, int chunkZ, std::vector<BlockEdit> edits);
    const std::map<std::pair<int, int>, std::vector<BlockEdit>>& all() const { return chunks; }
    std::size_t editCount() const;

private:
    std::map<std::pair<int, int>, std::vector<BlockEdit>> chunks;
};

// The rest of the End's progress that is not blocks, chests or inventory.
struct EndPlayerState {
    bool found{false};                 // load: true when a save file existed
    Vec3 position{};
    float yaw{0.0f};
    float pitch{0.0f};
    bool flying{false};
    int gatewaysOpen{0};               // > 0: the dragon was defeated
    std::uint32_t destroyedCrystals{0};   // bit i set: crystal i (pillar order) is gone
    std::vector<std::array<int, 3>> killedShulkers;   // the cells of shulkers that were killed
};

// A missing file is not an error: the edits stay empty / `found` stays false.
bool saveBlockEdits(const std::filesystem::path& worldDirectory, const WorldEdits& edits,
                    std::string& error);
bool loadBlockEdits(const std::filesystem::path& worldDirectory, WorldEdits& edits,
                    std::string& error);
bool saveEndPlayer(const std::filesystem::path& worldDirectory, const EndPlayerState& state,
                   std::string& error);
bool loadEndPlayer(const std::filesystem::path& worldDirectory, EndPlayerState& state,
                   std::string& error);

}
""",
    "end/EndSave.cpp": r"""#include "EndSave.hpp"

#include <algorithm>
#include <cmath>
#include <cstring>
#include <fstream>
#include <iterator>
#include <system_error>

namespace end_dim {
namespace {

constexpr std::array<unsigned char, 8> BlocksMagic{{'M', 'V', 'E', 'N', 'D', 'B', 'K', '1'}};
constexpr std::array<unsigned char, 8> PlayerMagic{{'M', 'V', 'E', 'N', 'D', 'P', 'L', '1'}};
constexpr std::uint32_t FileVersion = 1;
constexpr std::uint32_t MaximumChunks = 1000000;
constexpr std::uint32_t MaximumShulkers = 100000;
constexpr std::size_t CellsPerChunk =
    static_cast<std::size_t>(Chunk::Size) * Chunk::Height * Chunk::Size;

void append32(std::vector<unsigned char>& data, std::uint32_t value) {
    for (unsigned shift = 0; shift < 32; shift += 8) {
        data.push_back(static_cast<unsigned char>((value >> shift) & 0xffU));
    }
}

void appendFloat(std::vector<unsigned char>& data, float value) {
    std::uint32_t bits = 0;
    std::memcpy(&bits, &value, sizeof(bits));
    append32(data, bits);
}

bool read32(const std::vector<unsigned char>& data, std::size_t& offset, std::uint32_t& value) {
    if (offset > data.size() || data.size() - offset < 4) return false;
    value = 0;
    for (unsigned shift = 0; shift < 32; shift += 8) {
        value |= static_cast<std::uint32_t>(data[offset++]) << shift;
    }
    return true;
}

bool readFloat(const std::vector<unsigned char>& data, std::size_t& offset, float& value) {
    std::uint32_t bits = 0;
    if (!read32(data, offset, bits)) return false;
    std::memcpy(&value, &bits, sizeof(value));
    return std::isfinite(value);
}

bool writeFileAtomically(const std::filesystem::path& worldDirectory, const char* name,
                         const std::vector<unsigned char>& bytes, std::string& error) {
    std::error_code ec;
    std::filesystem::create_directories(worldDirectory, ec);
    if (ec) {
        error = "Could not create the save directory: " + ec.message();
        return false;
    }
    const auto path = worldDirectory / name;
    const auto temporary = std::filesystem::path(path.string() + ".tmp");
    {
        std::ofstream output(temporary, std::ios::binary | std::ios::trunc);
        if (!output) {
            error = std::string("Could not open a temporary file for ") + name;
            return false;
        }
        output.write(reinterpret_cast<const char*>(bytes.data()),
                     static_cast<std::streamsize>(bytes.size()));
        output.flush();
        if (!output) {
            error = std::string("Could not write ") + name;
            output.close();
            std::filesystem::remove(temporary, ec);
            return false;
        }
    }
    std::filesystem::rename(temporary, path, ec);
    if (ec) {
        error = std::string("Could not replace ") + name + ": " + ec.message();
        std::error_code ignored;
        std::filesystem::remove(temporary, ignored);
        return false;
    }
    return true;
}

// 0 = there is no file, 1 = read, -1 = it could not be read.
int readFile(const std::filesystem::path& worldDirectory, const char* name,
             std::vector<unsigned char>& bytes, std::string& error) {
    const auto path = worldDirectory / name;
    std::error_code ec;
    if (!std::filesystem::exists(path, ec)) {
        if (ec) {
            error = std::string("Could not look for ") + name + ": " + ec.message();
            return -1;
        }
        return 0;
    }
    std::ifstream input(path, std::ios::binary);
    if (!input) {
        error = std::string("Could not open ") + name;
        return -1;
    }
    bytes.assign(std::istreambuf_iterator<char>(input), std::istreambuf_iterator<char>());
    return 1;
}

bool headerOk(const std::vector<unsigned char>& bytes, const std::array<unsigned char, 8>& magic,
              std::size_t& offset) {
    if (bytes.size() < magic.size() + 4 || !std::equal(magic.begin(), magic.end(), bytes.begin())) {
        return false;
    }
    offset = magic.size();
    std::uint32_t version = 0;
    return read32(bytes, offset, version) && version == FileVersion;
}

}

std::uint64_t chunkFingerprint(const Chunk& chunk) {
    std::uint64_t hash = 1469598103934665603ULL;
    for (int y = 0; y < Chunk::Height; ++y) {
        for (int z = 0; z < Chunk::Size; ++z) {
            for (int x = 0; x < Chunk::Size; ++x) {
                hash ^= static_cast<std::uint64_t>(static_cast<unsigned char>(chunk.get(x, y, z)));
                hash *= 1099511628211ULL;
            }
        }
    }
    return hash;
}

void WorldEdits::record(const Chunk& current, const Chunk& pristine) {
    std::vector<BlockEdit> edits;
    for (int y = 0; y < Chunk::Height; ++y) {
        for (int z = 0; z < Chunk::Size; ++z) {
            for (int x = 0; x < Chunk::Size; ++x) {
                const Block block = current.get(x, y, z);
                if (block == pristine.get(x, y, z)) continue;
                edits.push_back({static_cast<std::uint8_t>(x), static_cast<std::uint8_t>(y),
                                 static_cast<std::uint8_t>(z), block});
            }
        }
    }
    set(current.chunkX(), current.chunkZ(), std::move(edits));
}

void WorldEdits::apply(Chunk& chunk) const {
    const std::vector<BlockEdit>* edits = find(chunk.chunkX(), chunk.chunkZ());
    if (edits == nullptr) return;
    for (const BlockEdit& edit : *edits) chunk.set(edit.x, edit.y, edit.z, edit.block);
}

void WorldEdits::forget(int chunkX, int chunkZ) {
    chunks.erase({chunkX, chunkZ});
}

const std::vector<BlockEdit>* WorldEdits::find(int chunkX, int chunkZ) const {
    const auto found = chunks.find({chunkX, chunkZ});
    return found == chunks.end() ? nullptr : &found->second;
}

void WorldEdits::set(int chunkX, int chunkZ, std::vector<BlockEdit> edits) {
    if (edits.empty()) {
        forget(chunkX, chunkZ);
    } else {
        chunks[{chunkX, chunkZ}] = std::move(edits);
    }
}

std::size_t WorldEdits::editCount() const {
    std::size_t total = 0;
    for (const auto& entry : chunks) total += entry.second.size();
    return total;
}

bool saveBlockEdits(const std::filesystem::path& worldDirectory, const WorldEdits& edits,
                    std::string& error) {
    std::vector<unsigned char> bytes(BlocksMagic.begin(), BlocksMagic.end());
    append32(bytes, FileVersion);
    append32(bytes, static_cast<std::uint32_t>(edits.all().size()));
    for (const auto& entry : edits.all()) {
        append32(bytes, static_cast<std::uint32_t>(entry.first.first));
        append32(bytes, static_cast<std::uint32_t>(entry.first.second));
        append32(bytes, static_cast<std::uint32_t>(entry.second.size()));
        for (const BlockEdit& edit : entry.second) {
            bytes.push_back(edit.x);
            bytes.push_back(edit.y);
            bytes.push_back(edit.z);
            bytes.push_back(static_cast<unsigned char>(edit.block));
        }
    }
    return writeFileAtomically(worldDirectory, "end_blocks.dat", bytes, error);
}

bool loadBlockEdits(const std::filesystem::path& worldDirectory, WorldEdits& edits,
                    std::string& error) {
    edits.clear();
    std::vector<unsigned char> bytes;
    const int status = readFile(worldDirectory, "end_blocks.dat", bytes, error);
    if (status <= 0) return status == 0;

    std::size_t offset = 0;
    std::uint32_t count = 0;
    if (!headerOk(bytes, BlocksMagic, offset) || !read32(bytes, offset, count)
        || count > MaximumChunks) {
        error = "Unsupported or damaged block file";
        return false;
    }
    WorldEdits loaded;
    for (std::uint32_t i = 0; i < count; ++i) {
        std::uint32_t rawX = 0;
        std::uint32_t rawZ = 0;
        std::uint32_t n = 0;
        if (!read32(bytes, offset, rawX) || !read32(bytes, offset, rawZ) || !read32(bytes, offset, n)
            || n == 0 || n > CellsPerChunk || bytes.size() - offset < static_cast<std::size_t>(n) * 4) {
            error = "Damaged block file";
            return false;
        }
        std::vector<BlockEdit> list;
        list.reserve(n);
        for (std::uint32_t k = 0; k < n; ++k) {
            const BlockEdit edit{bytes[offset], bytes[offset + 1], bytes[offset + 2],
                                 static_cast<Block>(bytes[offset + 3])};
            offset += 4;
            if (edit.x >= Chunk::Size || edit.y >= Chunk::Height || edit.z >= Chunk::Size) {
                error = "Damaged block file";
                return false;
            }
            list.push_back(edit);
        }
        loaded.set(static_cast<int>(rawX), static_cast<int>(rawZ), std::move(list));
    }
    if (offset != bytes.size()) {
        error = "Unexpected trailing data in the block file";
        return false;
    }
    edits = std::move(loaded);
    return true;
}

bool saveEndPlayer(const std::filesystem::path& worldDirectory, const EndPlayerState& state,
                   std::string& error) {
    std::vector<unsigned char> bytes(PlayerMagic.begin(), PlayerMagic.end());
    append32(bytes, FileVersion);
    appendFloat(bytes, state.position.x);
    appendFloat(bytes, state.position.y);
    appendFloat(bytes, state.position.z);
    appendFloat(bytes, state.yaw);
    appendFloat(bytes, state.pitch);
    append32(bytes, state.flying ? 1U : 0U);
    append32(bytes, static_cast<std::uint32_t>(state.gatewaysOpen));
    append32(bytes, state.destroyedCrystals);
    append32(bytes, static_cast<std::uint32_t>(state.killedShulkers.size()));
    for (const auto& cell : state.killedShulkers) {
        for (const int value : cell) append32(bytes, static_cast<std::uint32_t>(value));
    }
    return writeFileAtomically(worldDirectory, "end_player.dat", bytes, error);
}

bool loadEndPlayer(const std::filesystem::path& worldDirectory, EndPlayerState& state,
                   std::string& error) {
    state = EndPlayerState{};
    std::vector<unsigned char> bytes;
    const int status = readFile(worldDirectory, "end_player.dat", bytes, error);
    if (status <= 0) return status == 0;

    std::size_t offset = 0;
    EndPlayerState loaded;
    std::uint32_t flying = 0;
    std::uint32_t gateways = 0;
    std::uint32_t crystals = 0;
    std::uint32_t shulkers = 0;
    if (!headerOk(bytes, PlayerMagic, offset) || !readFloat(bytes, offset, loaded.position.x)
        || !readFloat(bytes, offset, loaded.position.y) || !readFloat(bytes, offset, loaded.position.z)
        || !readFloat(bytes, offset, loaded.yaw) || !readFloat(bytes, offset, loaded.pitch)
        || !read32(bytes, offset, flying) || !read32(bytes, offset, gateways)
        || !read32(bytes, offset, crystals) || !read32(bytes, offset, shulkers)
        || flying > 1 || gateways > 1000 || shulkers > MaximumShulkers
        || bytes.size() - offset != static_cast<std::size_t>(shulkers) * 12) {
        error = "Unsupported or damaged player file";
        return false;
    }
    loaded.flying = flying == 1;
    loaded.gatewaysOpen = static_cast<int>(gateways);
    loaded.destroyedCrystals = crystals;
    for (std::uint32_t i = 0; i < shulkers; ++i) {
        std::array<int, 3> cell{};
        for (int& value : cell) {
            std::uint32_t raw = 0;
            read32(bytes, offset, raw);
            value = static_cast<int>(raw);
        }
        loaded.killedShulkers.push_back(cell);
    }
    loaded.found = true;
    state = std::move(loaded);
    return true;
}

}
""",
    "tests/EndSaveTests.cpp": r"""#include "EndSave.hpp"

#include <cstdio>
#include <cstdlib>
#include <filesystem>
#include <fstream>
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
    const auto dir = std::filesystem::temp_directory_path() / "mini_end_save_test";
    std::filesystem::remove_all(dir);

    // Missing files are not errors.
    WorldEdits none;
    EndPlayerState nothing;
    std::string error;
    check(loadBlockEdits(dir, none, error) && none.all().empty(), "missing block file");
    check(loadEndPlayer(dir, nothing, error) && !nothing.found, "missing player file");

    // Differences with the pristine chunk, apply, fingerprint.
    Chunk pristine(3, -2);
    pristine.set(1, 10, 2, Block::EndStone);
    pristine.set(5, 20, 7, Block::Obsidian);
    Chunk current(3, -2);
    current.set(1, 10, 2, Block::Air);                   // broken
    current.set(5, 20, 7, Block::Obsidian);              // same
    current.set(9, 30, 9, Block::Chest);                 // added (a high block id)
    check(chunkFingerprint(current) != chunkFingerprint(pristine), "fingerprint differs");
    WorldEdits edits;
    edits.record(current, pristine);
    check(edits.editCount() == 2, "two edits");
    Chunk again(3, -2);
    again.set(1, 10, 2, Block::EndStone);
    again.set(5, 20, 7, Block::Obsidian);
    edits.apply(again);
    check(chunkFingerprint(again) == chunkFingerprint(current), "apply reproduces the chunk");
    Chunk other(4, -2);
    edits.apply(other);
    check(other.get(9, 30, 9) == Block::Air, "other chunks untouched");

    // A chunk back to its pristine state has no edits.
    edits.record(pristine, pristine);
    check(edits.all().empty(), "no edits when equal");
    edits.record(current, pristine);

    // Round trip.
    check(saveBlockEdits(dir, edits, error), "save blocks");
    WorldEdits loaded;
    check(loadBlockEdits(dir, loaded, error), "load blocks");
    check(loaded.editCount() == 2 && loaded.find(3, -2) != nullptr, "blocks round trip");
    Chunk third(3, -2);
    third.set(1, 10, 2, Block::EndStone);
    third.set(5, 20, 7, Block::Obsidian);
    loaded.apply(third);
    check(chunkFingerprint(third) == chunkFingerprint(current), "loaded edits apply");

    EndPlayerState state;
    state.position = Vec3{12.5f, 70.0f, -3.25f};
    state.yaw = 91.0f;
    state.pitch = -12.0f;
    state.flying = true;
    state.gatewaysOpen = 1;
    state.destroyedCrystals = 0x2a5;
    state.killedShulkers = {{1, 2, 3}, {-1100, 60, 900}};
    check(saveEndPlayer(dir, state, error), "save player");
    EndPlayerState back;
    check(loadEndPlayer(dir, back, error) && back.found, "load player");
    check(back.position.x == 12.5f && back.position.z == -3.25f && back.yaw == 91.0f
              && back.pitch == -12.0f && back.flying && back.gatewaysOpen == 1
              && back.destroyedCrystals == 0x2a5 && back.killedShulkers == state.killedShulkers,
          "player round trip");

    // Damaged files are refused (and leave the target empty).
    {
        std::ofstream broken(dir / "end_blocks.dat", std::ios::binary | std::ios::trunc);
        broken << "garbage";
    }
    WorldEdits bad;
    check(!loadBlockEdits(dir, bad, error) && bad.all().empty(), "garbage refused");
    std::filesystem::resize_file(dir / "end_player.dat",
                                 std::filesystem::file_size(dir / "end_player.dat") - 3);
    EndPlayerState truncated;
    check(!loadEndPlayer(dir, truncated, error) && !truncated.found, "truncated refused");

    std::filesystem::remove_all(dir);
    if (failures == 0) std::cout << "end_save_tests passed\n";
    return failures == 0 ? EXIT_SUCCESS : EXIT_FAILURE;
}
""",
}


def read(path):
    return path.read_text(encoding="utf-8")


def write(path, text):
    if path.exists():
        backup = path.with_name(path.name + ".before_end_save")
        if not backup.exists():
            shutil.copy2(path, backup)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    print(f"patched {path}")


def once(text, old, new, what):
    if text.count(old) != 1:
        raise SystemExit(f"{what}: expected exactly one match, found {text.count(old)} - nothing written")
    return text.replace(old, new, 1)


LOAD = '''    // The rest of the End's progress: changed blocks, inventory, position, fight, ...
    ed::WorldEdits worldEdits;
    ed::EndPlayerState endSaved;
    {
        const auto keepBroken = [&](const char* name) {
            std::error_code ignored;
            std::filesystem::rename(endWorldDirectory / name,
                                    endWorldDirectory / (std::string(name) + ".broken"), ignored);
        };
        std::string loadError;
        if (!ed::loadBlockEdits(endWorldDirectory, worldEdits, loadError)) {
            std::cerr << "End blocks not loaded: " << loadError << '\\n';
            keepBroken("end_blocks.dat");
            worldEdits.clear();
        } else if (worldEdits.editCount() > 0) {
            std::cout << "End blocks loaded: " << worldEdits.editCount() << " changes\\n";
        }
        loadError.clear();
        if (!ed::loadEndPlayer(endWorldDirectory, endSaved, loadError)) {
            std::cerr << "End player not loaded: " << loadError << '\\n';
            keepBroken("end_player.dat");
            endSaved = ed::EndPlayerState{};
        }
        loadError.clear();
        ItemStack carriedOnLoad;
        if (!loadInventory(endWorldDirectory, playerInventory, carriedOnLoad, loadError)) {
            std::cerr << "End inventory not loaded: " << loadError << '\\n';
            keepBroken("player_inventory.dat");
            playerInventory = Inventory{};
        }
        if (endSaved.found) {
            if (endSaved.position.y >= VoidRespawnY) player.teleport(endSaved.position);
            application.yaw = endSaved.yaw;
            application.pitch = endSaved.pitch;
            for (std::size_t i = 0; i < crystals.size() && i < 32; ++i) {
                if (((endSaved.destroyedCrystals >> i) & 1U) != 0U) crystals[i].alive = false;
            }
            std::cout << "End world loaded\\n";
        }
    }
'''

SAVING = '''    ed::EntityManager entities;
    // Saving: a chunk is only compared with its generated version when it changed since it was made.
    std::unordered_map<ChunkPosition, std::uint64_t, ChunkPositionHash> pristineHashes;
    const auto recordChunkEdits = [&](const ChunkPosition& position, const ed::Chunk& chunk) {
        const auto known = pristineHashes.find(position);
        if (known != pristineHashes.end() && known->second == ed::chunkFingerprint(chunk)) {
            worldEdits.forget(position.x, position.z);
            return;
        }
        ed::Chunk pristine(position.x, position.z);
        ed::World::generateChunkData(pristine, Seed, gatewaysOpen);
        worldEdits.record(chunk, pristine);
    };
%(killed_decl)s    const auto saveEndAll = [&]() {
        saveEndWorld();   // chests
        std::string saveError;
        for (const auto& entry : chunks) recordChunkEdits(entry.first, *entry.second.data);
        if (!ed::saveBlockEdits(endWorldDirectory, worldEdits, saveError)) {
            std::cerr << "Could not save End blocks: " << saveError << '\\n';
        }
        saveError.clear();
        if (!saveInventory(endWorldDirectory, playerInventory, ItemStack{}, saveError)) {
            std::cerr << "Could not save the End inventory: " << saveError << '\\n';
        }
        saveError.clear();
        ed::EndPlayerState state;
        state.found = true;
        state.position = player.position();
        state.yaw = application.yaw;
        state.pitch = application.pitch;
        state.flying = flying;
        state.gatewaysOpen = gatewaysOpen;
        for (std::size_t i = 0; i < crystals.size() && i < 32; ++i) {
            if (!crystals[i].alive) state.destroyedCrystals |= 1U << i;
        }
%(killed_save)s        if (!ed::saveEndPlayer(endWorldDirectory, state, saveError)) {
            std::cerr << "Could not save the End player: " << saveError << '\\n';
        }
    };
'''


def patch_cmake():
    path = END / "CMakeLists.txt"
    text = read(path)
    if "EndSave.cpp" in text:
        return
    text = once(text, "    EndCity.cpp\n    EndCityData.cpp\n)", "    EndCity.cpp\n    EndCityData.cpp\n    EndSave.cpp\n)", "cmake end_world")
    text = once(text, '    "${CMAKE_CURRENT_SOURCE_DIR}/../src/Tools.cpp"\n)',
                '    "${CMAKE_CURRENT_SOURCE_DIR}/../src/Tools.cpp"\n'
                '    "${CMAKE_CURRENT_SOURCE_DIR}/../src/InventorySave.cpp"\n)', "cmake mini_end")
    text = once(text, "add_test(NAME end_stairs_tests COMMAND end_stairs_tests)\n",
                "add_test(NAME end_stairs_tests COMMAND end_stairs_tests)\n\n"
                'add_executable(end_save_tests "${CMAKE_CURRENT_SOURCE_DIR}/../tests/EndSaveTests.cpp")\n'
                "target_link_libraries(end_save_tests PRIVATE end_world)\n"
                "target_compile_options(end_save_tests PRIVATE -Wall -Wextra -Wpedantic)\n"
                "add_test(NAME end_save_tests COMMAND end_save_tests)\n", "cmake test")
    write(path, text)


def patch_game():
    path = END / "EndGame.cpp"
    text = read(path)
    if "saveEndAll" in text:
        raise SystemExit("EndGame.cpp already patched")
    if "saveEndWorld" not in text:
        raise SystemExit("run apply_end_chest_save.py first")
    shulker = "ShulkerDeath" in text

    text = once(text, '#include "EndPlayerModel.hpp"\n', '#include "EndPlayerModel.hpp"\n#include "EndSave.hpp"\n', "include save")
    text = once(text, '#include "Chest.hpp"\n', '#include "Chest.hpp"\n#include "InventorySave.hpp"\n', "include inventory")
    if "#include <array>" not in text:
        text = once(text, "#include <algorithm>\n", "#include <algorithm>\n#include <array>\n", "include array")

    text = once(text,
                "            std::cout << \"End chests loaded: \" << chests.all().size() << '\\n';\n        }\n    }\n",
                "            std::cout << \"End chests loaded: \" << chests.all().size() << '\\n';\n        }\n    }\n" + LOAD,
                "load")
    text = once(text, '    int gatewaysOpen = std::getenv("END_GATEWAYS") != nullptr ? ed::World::GatewayCount : 0;\n',
                '    int gatewaysOpen = std::max(endSaved.gatewaysOpen,\n'
                '                                std::getenv("END_GATEWAYS") != nullptr ? ed::World::GatewayCount : 0);\n',
                "gateways")
    text = once(text, "    if (gatewaysOpen > 0) {\n        std::cout << \"END_GATEWAYS:",
                "    if (std::getenv(\"END_GATEWAYS\") != nullptr) {\n        std::cout << \"END_GATEWAYS:", "gateway message")
    text = once(text, "    bool flying = false;\n", "    bool flying = endSaved.found && endSaved.flying;\n", "flying")
    text = once(text, "    ed::EnderDragon* dragon =\n        &entities.spawn<ed::EnderDragon>(ed::Vec3{50.0f, 95.0f, 0.0f}, Seed);\n",
                "    // A defeated dragon stays defeated; a living one starts again.\n"
                "    const bool dragonDefeated = endSaved.found && endSaved.gatewaysOpen > 0;\n"
                "    ed::EnderDragon* dragon = dragonDefeated\n"
                "        ? nullptr\n"
                "        : &entities.spawn<ed::EnderDragon>(ed::Vec3{50.0f, 95.0f, 0.0f}, Seed);\n", "dragon")

    killed_decl = ""
    killed_save = ""
    if shulker:
        killed_decl = ("    std::set<std::array<int, 3>> killedShulkers(endSaved.killedShulkers.begin(),\n"
                       "                                                endSaved.killedShulkers.end());\n")
        killed_save = "        state.killedShulkers.assign(killedShulkers.begin(), killedShulkers.end());\n"
        text = once(text, "            if (shulkerEvents.death) sounds.play(ed::Sound::ShulkerDeath, std::max(0.4f, hearing));\n",
                    "            if (shulkerEvents.death) {\n"
                    "                sounds.play(ed::Sound::ShulkerDeath, std::max(0.4f, hearing));\n"
                    "                killedShulkers.insert({static_cast<int>(std::floor(at.x)),\n"
                    "                                       static_cast<int>(std::floor(at.y)),\n"
                    "                                       static_cast<int>(std::floor(at.z))});\n"
                    "            }\n", "shulker death")
        text = once(text, "            if (!realSolid(spot[0], spot[1], spot[2])) {\n",
                    "            if (!realSolid(spot[0], spot[1], spot[2]) && killedShulkers.count(spot) == 0) {\n",
                    "shulker spawn")
    text = once(text, "    ed::EntityManager entities;\n",
                SAVING % {"killed_decl": killed_decl, "killed_save": killed_save}, "saving")

    text = once(text, "            saveEndWorld();\n        }\n", "            saveEndAll();\n        }\n", "autosave call")
    text = once(text, "    saveEndWorld();\n    for (auto& entry : chunks) destroyMesh(entry.second);\n",
                "    saveEndAll();\n    for (auto& entry : chunks) destroyMesh(entry.second);\n", "exit call")
    text = once(text, "            ed::World::generateChunkData(*chunk.data, Seed, gatewaysOpen);\n",
                "            ed::World::generateChunkData(*chunk.data, Seed, gatewaysOpen);\n"
                "            pristineHashes[requested] = ed::chunkFingerprint(*chunk.data);\n"
                "            worldEdits.apply(*chunk.data);\n", "generation")
    text = once(text, "                    dirtyChunks.erase(it->first);\n                    destroyMesh(it->second);\n                    it = chunks.erase(it);\n",
                "                    dirtyChunks.erase(it->first);\n"
                "                    recordChunkEdits(it->first, *it->second.data);\n"
                "                    pristineHashes.erase(it->first);\n"
                "                    destroyMesh(it->second);\n                    it = chunks.erase(it);\n", "eviction")
    write(path, text)
    print("shulker kills are saved" if shulker else "no shulker found: kills are not saved")


if __name__ == "__main__":
    for relative, body in NEW_FILES.items():
        write(ROOT / relative, body)
    patch_cmake()
    patch_game()
    print("done: re-run cmake and rebuild mini_end (ctest runs end_save_tests)")
