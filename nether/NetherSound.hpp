#pragma once

#include "NetherChunk.hpp"
#include "NetherPlayer.hpp"
#include "entities/EntityType.hpp"

#include <SDL.h>

#include <array>
#include <cstddef>
#include <cstdint>
#include <filesystem>
#include <random>
#include <vector>

namespace nether {

// Sounds are grouped by material. Several blocks can share one material.
enum class SoundMaterial : std::uint8_t {
    Stone,         // bedrock, glowstone, blackstone, wart blocks, shroomlight (fallback)
    Netherrack,    // netherrack and its ores
    SoulSand,
    SoulSoil,
    Basalt,
    Gravel,
    WarpedNylium,
    WarpedStem,
    WarpedGrass,   // roots, sprouts, twisting vines
    WarpedFungus,
    WartBlock,     // nether wart block and warped wart block
    AncientDebris, // only has break sounds, steps fall back to stone
    Count
};

enum class SoundEvent : std::uint8_t {
    Break,
    Step,
    Count
};

// False for blocks that make no sound (air, lava).
bool soundMaterialForBlock(Block block, SoundMaterial& material);
int chooseSoundVariant(std::mt19937& random, int variantCount, int previousVariant);

class BlockSoundPlayer {
public:
    BlockSoundPlayer() = default;
    ~BlockSoundPlayer();

    BlockSoundPlayer(const BlockSoundPlayer&) = delete;
    BlockSoundPlayer& operator=(const BlockSoundPlayer&) = delete;

    // netherAudioDirectory contains blocks/<netherrack|soul_sand|soul_soil|basalt|warped_nylium>/;
    // overworldAudioDirectory is the shared assets/audio folder (stone and gravel).
    bool initialize(const std::filesystem::path& netherAudioDirectory,
                    const std::filesystem::path& overworldAudioDirectory,
                    float masterVolume = 0.35f);
    void shutdown();
    void setMasterVolume(float volume);
    float masterVolume() const { return volume; }
    bool isAvailable() const { return audioDevice != 0; }

    void playBreak(Block block);
    void playFootstep(Block block);

    // A mob noise at a place in the world, heard from `listener` who looks
    // along `listenerYawDegrees`: it gets quieter with distance and is panned
    // left or right.
    void playMob(EntityType type, MobSound sound, Vec3 at, Vec3 listener,
                 float listenerYawDegrees);
    std::size_t mobVariantCount(EntityType type, MobSound sound) const;

    // How many sound variants were loaded (before any fallback to stone).
    std::size_t variantCount(SoundMaterial material, SoundEvent event) const;

private:
    struct Sample {
        std::vector<std::int16_t> stereoPcm;
    };

    struct SampleSet {
        std::vector<Sample> variants;
        int previousVariant{-1};
    };

    struct Voice {
        const Sample* sample{nullptr};
        std::size_t frame{0};
        float gain{0.0f};
        float left{1.0f};    // stereo position, 1 = centre
        float right{1.0f};
    };

    static constexpr int OutputRate = 44100;
    static constexpr int MaximumChannels = 8;
    static constexpr std::size_t VoiceCount = 16;

    SDL_AudioDeviceID audioDevice{0};
    bool initializedAudioSubsystem{false};
    void* decoderLibrary{nullptr};
    float volume{0.35f};
    std::array<std::array<SampleSet, static_cast<std::size_t>(SoundMaterial::Count)>,
               static_cast<std::size_t>(SoundEvent::Count)> samples;
    std::array<Voice, VoiceCount> voices{};
    std::array<std::array<SampleSet, MobSoundCount>, EntityTypeCount> mobSamples;
    std::mt19937 random{std::random_device{}()};

    bool loadAll(const std::filesystem::path& netherAudioDirectory,
                 const std::filesystem::path& overworldAudioDirectory);
    std::size_t loadDirectory(SampleSet& target, const std::filesystem::path& directory,
                              const std::string& prefix);
    bool loadOgg(const std::filesystem::path& path, Sample& sample);
    void play(SoundEvent event, Block block, float eventGain);
    static void audioCallback(void* userData, Uint8* stream, int length);
    void mixAudio(Uint8* stream, int length);
};

}
