#include "NetherSound.hpp"

#include <chrono>
#include <iostream>
#include <random>
#include <thread>

namespace {

bool expect(bool condition, const char* message) {
    if (!condition) std::cerr << "FAIL: " << message << '\n';
    return condition;
}

}

// Usage: nether_sound_tests [nether-audio-dir overworld-audio-dir]
// With the two directories, every OGG asset is decoded and played through SDL's
// silent "dummy" audio driver.
int main(int argc, char** argv) {
    using nether::Block;
    using nether::SoundEvent;
    using nether::SoundMaterial;

    bool passed = true;
    SoundMaterial material{};
    passed &= expect(nether::soundMaterialForBlock(Block::SoulSand, material)
                         && material == SoundMaterial::SoulSand
                     && nether::soundMaterialForBlock(Block::SoulSoil, material)
                         && material == SoundMaterial::SoulSoil,
                     "soul sand and soul soil have their own sounds");
    passed &= expect(nether::soundMaterialForBlock(Block::Basalt, material)
                         && material == SoundMaterial::Basalt,
                     "basalt has its own sounds");
    passed &= expect(nether::soundMaterialForBlock(Block::Gravel, material)
                         && material == SoundMaterial::Gravel,
                     "gravel has its own sounds");
    for (Block rock : {Block::Netherrack, Block::NetherQuartzOre, Block::NetherGoldOre}) {
        passed &= expect(nether::soundMaterialForBlock(rock, material)
                             && material == SoundMaterial::Netherrack,
                         "netherrack and its ores use the netherrack sounds");
    }
    for (Block stoneLike : {Block::Bedrock, Block::Glowstone, Block::Blackstone,
                            Block::WarpedWartBlock, Block::Shroomlight}) {
        passed &= expect(nether::soundMaterialForBlock(stoneLike, material)
                             && material == SoundMaterial::Stone,
                         "hard blocks use the stone sounds");
    }
    passed &= expect(nether::soundMaterialForBlock(Block::WarpedNylium, material)
                         && material == SoundMaterial::WarpedNylium
                     && nether::soundMaterialForBlock(Block::WarpedStem, material)
                         && material == SoundMaterial::WarpedStem
                     && nether::soundMaterialForBlock(Block::WarpedFungus, material)
                         && material == SoundMaterial::WarpedFungus,
                     "warped nylium, stems and fungi have their own sounds");
    for (Block plant : {Block::WarpedRoots, Block::NetherSprouts, Block::TwistingVines,
                        Block::TwistingVinesPlant}) {
        passed &= expect(nether::soundMaterialForBlock(plant, material)
                             && material == SoundMaterial::WarpedGrass,
                         "roots, sprouts and vines use the warped grass sounds");
    }
    passed &= expect(!nether::soundMaterialForBlock(Block::Air, material)
                     && !nether::soundMaterialForBlock(Block::Lava, material)
                     && !nether::soundMaterialForBlock(Block::SoulFire, material),
                     "air, lava and soul fire are silent");
    for (Block hard : {Block::BoneBlock, Block::BoneBlockX, Block::BoneBlockZ,
                       Block::BlazeSpawner}) {
        passed &= expect(nether::soundMaterialForBlock(hard, material)
                             && material == SoundMaterial::Stone,
                         "bone blocks and the blaze spawner use the stone sounds");
    }

    std::mt19937 random(1337);
    passed &= expect(nether::chooseSoundVariant(random, 0, -1) == -1
                     && nether::chooseSoundVariant(random, 1, 0) == 0,
                     "variant selection handles empty and single-variant sets");
    int previous = -1;
    bool avoidedRepeat = true;
    for (int i = 0; i < 500; ++i) {
        const int selected = nether::chooseSoundVariant(random, 4, previous);
        if (selected < 0 || selected >= 4 || selected == previous) avoidedRepeat = false;
        previous = selected;
    }
    passed &= expect(avoidedRepeat, "random sound variants avoid immediate repeats");

    nether::BlockSoundPlayer player;
    player.setMasterVolume(-1.0f);
    passed &= expect(player.masterVolume() == 0.0f, "master volume clamps to silence");
    player.setMasterVolume(1.5f);
    passed &= expect(player.masterVolume() == 1.0f, "master volume clamps to full volume");
    player.setMasterVolume(0.35f);
    passed &= expect(!player.isAvailable()
                     && player.variantCount(SoundMaterial::SoulSand, SoundEvent::Step) == 0,
                     "an uninitialized player is silent and empty");
    player.playBreak(Block::SoulSand);  // must not crash without a device
    player.playFootstep(Block::Basalt);
    passed &= expect(!player.initialize("/nonexistent/nether", "/nonexistent/audio", 0.35f)
                     && !player.isAvailable(),
                     "missing audio directories disable sound without failing");

    if (argc > 2) {
        SDL_setenv("SDL_AUDIODRIVER", "dummy", 1);
        passed &= expect(player.initialize(argv[1], argv[2], 0.35f) && player.isAvailable(),
                         "all Nether OGG assets decode and the SDL audio device opens");
        for (SoundMaterial m : {SoundMaterial::Netherrack, SoundMaterial::SoulSand,
                                SoundMaterial::SoulSoil, SoundMaterial::Basalt,
                                SoundMaterial::WarpedNylium, SoundMaterial::WarpedStem}) {
            passed &= expect(player.variantCount(m, SoundEvent::Break) >= 1
                             && player.variantCount(m, SoundEvent::Step) >= 1,
                             "every block material loads a break and a step sound");
        }
        passed &= expect(player.variantCount(SoundMaterial::WarpedGrass, SoundEvent::Break) >= 1
                         && player.variantCount(SoundMaterial::WarpedFungus,
                                                SoundEvent::Break) >= 1,
                         "warped plants load their break sounds");
        passed &= expect(player.variantCount(SoundMaterial::Stone, SoundEvent::Break) >= 1
                         && player.variantCount(SoundMaterial::Gravel, SoundEvent::Step) >= 1,
                         "stone and gravel sounds are shared from the overworld folder");
        using nether::EntityType;
        using nether::MobSound;
        passed &= expect(player.mobVariantCount(EntityType::Blaze, MobSound::Idle) >= 1
                         && player.mobVariantCount(EntityType::Blaze, MobSound::Hurt) >= 1
                         && player.mobVariantCount(EntityType::Blaze, MobSound::Death) >= 1,
                         "the blaze loads its breathing, hurt and death sounds");
        passed &= expect(player.mobVariantCount(EntityType::Blaze, MobSound::Attack) >= 1,
                         "the blaze shot uses the ghast fireball sound");
        passed &= expect(player.mobVariantCount(EntityType::WitherSkeleton, MobSound::Idle) >= 1
                         && player.mobVariantCount(EntityType::WitherSkeleton, MobSound::Hurt) >= 1
                         && player.mobVariantCount(EntityType::WitherSkeleton, MobSound::Death) >= 1
                         && player.mobVariantCount(EntityType::WitherSkeleton, MobSound::Step) >= 1,
                         "the wither skeleton loads its idle, hurt, death and step sounds");
        if (player.isAvailable()) {
            player.playBreak(Block::SoulSand);
            player.playBreak(Block::SoulSoil);
            player.playFootstep(Block::Basalt);
            player.playFootstep(Block::Netherrack);
            player.playFootstep(Block::Gravel);
            player.playBreak(Block::TwistingVines);
            player.playBreak(Block::WarpedFungus);
            player.playFootstep(Block::WarpedNylium);
            player.playFootstep(Block::Lava);  // silent
            std::this_thread::sleep_for(std::chrono::milliseconds(120));
        }
    }
    player.shutdown();
    return passed ? 0 : 1;
}
