#pragma once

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
