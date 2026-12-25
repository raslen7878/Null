#include "SoundManager.hpp"

#include <iostream>
#include <random>
#include <chrono>
#include <thread>

namespace {

bool expect(bool condition, const char* message) {
    if (!condition) std::cerr << "FAIL: " << message << '\n';
    return condition;
}

}

int main(int argc, char** argv) {
    bool passed = true;
    SoundCategory category{};
    passed &= expect(soundCategoryForBlock(Block::Grass, category)
                         && category == SoundCategory::Grass,
                     "grass maps to grass sounds");
    passed &= expect(soundCategoryForBlock(Block::Dirt, category)
                         && category == SoundCategory::Grass,
                     "dirt maps consistently to grass sounds");
    passed &= expect(soundCategoryForBlock(Block::Leaves, category)
                         && category == SoundCategory::Grass,
                     "leaves map to grass sounds");
    passed &= expect(soundCategoryForBlock(Block::Cactus, category)
                         && category == SoundCategory::Grass,
                     "cactus maps to plant sounds");
    passed &= expect(soundCategoryForBlock(Block::Stone, category)
                         && category == SoundCategory::Stone
                     && soundCategoryForBlock(Block::Deepslate, category)
                         && category == SoundCategory::Stone,
                     "stone and deepslate map to stone sounds");
    passed &= expect(soundCategoryForBlock(Block::Sand, category)
                         && category == SoundCategory::Sand,
                     "sand maps to sand sounds");
    passed &= expect(soundCategoryForBlock(Block::Wood, category)
                         && category == SoundCategory::Wood
                     && soundCategoryForBlock(Block::CraftingTable, category)
                         && category == SoundCategory::Wood,
                     "wood and crafting tables map to wood sounds");
    passed &= expect(!soundCategoryForBlock(Block::Air, category),
                     "air has no sound category");

    std::mt19937 random(1337);
    passed &= expect(chooseSoundVariant(random, 0, -1) == -1
                     && chooseSoundVariant(random, 1, 0) == 0,
                     "variant selection handles empty and single-variant sets");
    int previous = -1;
    bool avoidedImmediateRepeat = true;
    for (int iteration = 0; iteration < 500; ++iteration) {
        const int selected = chooseSoundVariant(random, 4, previous);
        if (selected < 0 || selected >= 4 || selected == previous) {
            avoidedImmediateRepeat = false;
            break;
        }
        previous = selected;
    }
    passed &= expect(avoidedImmediateRepeat,
                     "random sound variants avoid immediate repeats");

    SoundManager manager;
    manager.setMasterVolume(-1.0f);
    passed &= expect(manager.masterVolume() == 0.0f,
                     "master volume clamps to silence");
    manager.setMasterVolume(1.5f);
    passed &= expect(manager.masterVolume() == 1.0f,
                     "master volume clamps to full volume");
    manager.setMasterVolume(0.35f);
    passed &= expect(manager.masterVolume() == 0.35f,
                     "master volume accepts a safe default");
    if (argc > 1) {
        SDL_setenv("SDL_AUDIODRIVER", "dummy", 1);
        passed &= expect(manager.initialize(argv[1], 0.35f),
                         "all local OGG assets decode and the SDL audio device initializes");
        if (manager.isAvailable()) {
            manager.playBreak(Block::Grass);
            manager.playBreak(Block::Stone);
            manager.playFootstep(Block::Sand);
            manager.playFootstep(Block::Wood);
            std::this_thread::sleep_for(std::chrono::milliseconds(80));
        }
    }
    manager.shutdown();
    return passed ? 0 : 1;
}
