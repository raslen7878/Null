#pragma once

#include "Chunk.hpp"
#include "Math.hpp"
#include "MobSound.hpp"

#include <SDL.h>

#include <array>
#include <cstdint>
#include <filesystem>
#include <random>
#include <vector>

enum class SoundCategory : std::uint8_t {
    Grass,
    Stone,
    Sand,
    Wood,
    Snow, // BIOME_EXPANSION_V9_BLOCKS
    Deepslate,
    Gravel,
    Glass,
    Coral,
    Dripstone,
    Amethyst,
    Mud,
    Wool,
    Crop,
    Lantern,
    LeafLitter,
    SweetBerries,
    ShelfMushroom,
    Copper,
    Slime,         // SLIME_FEEL
    Moss,          // PALE_SOUNDS: pale moss (flat folder blocks/moss)
    CreakingHeart, // PALE_SOUNDS (flat folder blocks/creaking_heart),
    // BAMBOO_FIX: no files -> the grass sounds
    Bamboo,
    Azalea,
    AzaleaLeaves,
    CaveVines,
    RootedDirt,
    HangingRoots,
    SporeBlossom,
    BigDripleaf,
    SmallDripleaf,
    Count
};

enum class SoundEvent : std::uint8_t { Break, Step, Place, Count };

bool soundCategoryForBlock(Block block, SoundCategory& category);
int chooseSoundVariant(std::mt19937& random, int variantCount, int previousVariant);

class SoundManager {
  public:
    SoundManager() = default;
    ~SoundManager();

    SoundManager(const SoundManager&) = delete;
    SoundManager& operator=(const SoundManager&) = delete;

    bool initialize(const std::filesystem::path& audioDirectory, float masterVolume = 0.35f);
    void shutdown();
    void setMasterVolume(float volume);
    float masterVolume() const {
        return volume;
    }

    void playBreak(Block block);
    void playFootstep(Block block);
    void playPlace(Block block);
    void playStrip();
    void playDoor(bool open);
    void playTrapdoor(bool open);
    void playBarrel(bool open);
    // NOTE_SOUND: instrument 0..15, note 0..24 (12 = the normal pitch)
    void playNote(int instrument, int note, float gain = 1.0f);
    void playComposter(const char* action);
    void playPiston(bool extend, float gain = 1.0f); // REDSTONE_PISTON_SOUND
    void playGrindstoneUse();
    void playAnvil(bool broke); // ANVIL
    void playAnvilLand();
    void playBellRing(); // BELL
    void playRaidHorn(); // RAID
    // ENCHANT_SOUND: block.enchantment_table.use (enchant1..3.ogg, pitch 0.9 .. 1.0)
    void playEnchantmentTableUse(float gain = 0.8f);
    void playBlastFurnaceActive();
    void playSmokerActive();
    void playPumpkinCarve();
    // WOOD_FENCE_ITEMS: woodType is the same number as for the doors (7 = cherry).
    void playFenceGate(bool open, int woodType);
    void playSweetBerryPick(float gain = 0.7f);
    // Positional sound: fades with distance and pans left/right relative to the listener.
    void playMobSound(MobSound sound, Vec3 source, Vec3 listener, float listenerYawDegrees,
                      float gain = 1.0f);
    // Non-positional sound (e.g. the player's own hit).
    void playGlobalSound(MobSound sound, float gain = 1.0f);
    bool isAvailable() const {
        return audioDevice != 0;
    }
    // DRIPSTONE_INTERACTION: dripping water and landing stalactites. Positional like the mob
    // sounds. The files are optional: assets/audio/environment/dripstone/drip*.ogg and land*.ogg.
    void playDripstoneDrip(Vec3 source, Vec3 listener, float listenerYawDegrees, float gain = 1.0f);
    void playStalactiteLand(Vec3 source, Vec3 listener, float listenerYawDegrees,
                            float gain = 1.0f);
    // PALE_SOUNDS: the quiet creaking of pale hanging moss (blocks/pale_hanging_moss/*.ogg).
    void playPaleHangingMoss(Vec3 source, Vec3 listener, float listenerYawDegrees,
                             float gain = 1.0f);

    // WEATHER_SOUND: rain loop (assets/audio/ambient/weather/rain*.ogg) and thunder
    // (thunder*.ogg). Both are non-positional; main.cpp sets the gain from the distance.
    void playRain(float gain = 0.5f);
    bool rainNeedsNext(); // true when no rain clip is playing (or the current one is ending)
    void playThunder(float gain = 1.0f);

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
        float gainLeft{0.0f};
        float gainRight{0.0f};
        float rate{1.0f};     // NOTE_SOUND: playback speed (1 = normal)
        double position{0.0}; // frame position of a pitched voice
    };

    static constexpr int OutputRate = 44100;
    static constexpr int MaximumChannels = 8;
    static constexpr std::size_t VoiceCount = 24;

    SDL_AudioDeviceID audioDevice{0};
    bool initializedAudioSubsystem{false};
    void* decoderLibrary{nullptr};
    float volume{0.35f};
    std::array<std::array<SampleSet, static_cast<std::size_t>(SoundCategory::Count)>,
               static_cast<std::size_t>(SoundEvent::Count)>
        samples;
    std::array<Voice, VoiceCount> voices{};
    std::array<SampleSet, static_cast<std::size_t>(MobSound::Count)> mobSamples;
    SampleSet dripSamples;            // DRIPSTONE_INTERACTION
    SampleSet rainSamples;            // WEATHER_SOUND
    SampleSet thunderSamples;         // WEATHER_SOUND
    SampleSet paleHangingMossSamples; // PALE_SOUNDS
    SampleSet stalactiteLandSamples;
    SampleSet sweetBerryPickSamples;
    SampleSet stripSamples;
    SampleSet doorOpenSamples;
    SampleSet doorCloseSamples;
    SampleSet trapdoorOpenSamples;
    SampleSet trapdoorCloseSamples;
    SampleSet fenceGateOpenSamples; // WOOD_FENCE_ITEMS
    SampleSet fenceGateCloseSamples;
    SampleSet cherryGateSamples;
    SampleSet barrelOpenSamples;
    SampleSet barrelCloseSamples;
    SampleSet composterEmptySamples;
    SampleSet composterFillSamples;
    SampleSet composterFillSuccessSamples;
    SampleSet composterReadySamples;
    SampleSet grindstoneUseSamples;
    SampleSet anvilUseSamples; // ANVIL
    SampleSet anvilBreakSamples;
    SampleSet anvilLandSamples;
    SampleSet bellUseSamples; // BELL
    SampleSet raidHornSamples; // RAID
    SampleSet enchantmentTableSamples; // ENCHANT_SOUND
    SampleSet blastFurnaceSamples;
    SampleSet smokerSamples;
    SampleSet pumpkinCarveSamples;
    SampleSet pistonOutSamples; // REDSTONE_PISTON_SOUND
    SampleSet pistonInSamples;
    std::array<SampleSet, 16> noteSamples; // NOTE_SOUND
    std::mt19937 random{std::random_device{}()};

    bool loadSamples(const std::filesystem::path& audioDirectory);
    bool loadSampleSet(SoundEvent event, SoundCategory category,
                       const std::filesystem::path& directory, const char* filePrefix);
    bool loadOgg(const std::filesystem::path& path, Sample& sample);
    void play(SoundEvent event, Block block, float eventGain);
    void loadMobSounds(const std::filesystem::path& audioDirectory);
    void startMobVoice(MobSound sound, float left, float right);
    void loadDripstoneSounds(const std::filesystem::path& audioDirectory); // DRIPSTONE_INTERACTION
    void loadWeatherSounds(const std::filesystem::path& audioDirectory);   // WEATHER_SOUND
    void loadInteractiveBlockSounds(const std::filesystem::path& audioDirectory);
    void playSampleSet(SampleSet& sampleSet, float gain);
    void playPositionalSet(SampleSet& sampleSet, float baseGain, Vec3 source, Vec3 listener,
                           float listenerYawDegrees, float gain);
    static void audioCallback(void* userData, Uint8* stream, int length);
    void mixAudio(Uint8* stream, int length);
};
