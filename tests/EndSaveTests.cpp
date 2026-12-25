#include "EndSave.hpp"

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
