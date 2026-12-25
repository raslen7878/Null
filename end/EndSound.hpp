#pragma once

#include <SDL.h>

#include <array>
#include <cstddef>
#include <cstdint>
#include <filesystem>
#include <random>
#include <string>
#include <vector>

namespace end_dim {

enum class Sound : std::uint8_t {
    CrystalExplosion,   // assets/audio/end_crystal/explode*.ogg
    DragonWings,        // assets/audio/ender_dragon/wings*.ogg
    DragonGrowl,        // growl*.ogg
    DragonHit,          // hit*.ogg
    DragonDeath,        // end.ogg
    EndermanIdle,       // assets/audio/enderman/idle*.ogg
    EndermanScream,     // scream*.ogg
    EndermanHit,        // hit*.ogg
    EndermanDeath,      // death.ogg
    EndermanStare,      // stare.ogg
    EndermanPortal,     // portal*.ogg (teleporting)
    ShulkerAmbient,     // assets/audio/shulker/ambient*.ogg
    ShulkerHurt,        // hurt*.ogg
    ShulkerHurtClosed,  // hurt_closed*.ogg
    ShulkerOpen,        // open*.ogg
    ShulkerClose,       // close*.ogg
    ShulkerDeath,       // death*.ogg
    ShulkerShoot,       // shoot*.ogg
    Count
};

// A random variant in [0, count) that differs from the previous one when it can.
int chooseSoundVariant(std::mt19937& random, int count, int previous);

class SoundPlayer {
public:
    SoundPlayer() = default;
    ~SoundPlayer();

    SoundPlayer(const SoundPlayer&) = delete;
    SoundPlayer& operator=(const SoundPlayer&) = delete;

    // audioDirectory holds one folder per sound group (end_crystal/, ...).
    // Without libsndfile or an audio device the game simply runs silently.
    bool initialize(const std::filesystem::path& audioDirectory,
                    float masterVolume = 0.35f);
    void shutdown();
    void setMasterVolume(float volume);
    float masterVolume() const { return volume; }
    bool isAvailable() const { return audioDevice != 0; }

    // gain 0..1 scales this one sound (use it for distance).
    void play(Sound sound, float gain = 1.0f);

    std::size_t variantCount(Sound sound) const;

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
    };

    static constexpr int OutputRate = 44100;
    static constexpr int MaximumChannels = 8;
    static constexpr std::size_t VoiceCount = 16;

    SDL_AudioDeviceID audioDevice{0};
    bool initializedAudioSubsystem{false};
    void* decoderLibrary{nullptr};
    float volume{0.35f};
    std::array<SampleSet, static_cast<std::size_t>(Sound::Count)> samples;
    std::array<Voice, VoiceCount> voices{};
    std::mt19937 random{std::random_device{}()};

    bool loadAll(const std::filesystem::path& audioDirectory);
    std::size_t loadDirectory(SampleSet& target, const std::filesystem::path& directory,
                              const std::string& prefix);
    bool loadOgg(const std::filesystem::path& path, Sample& sample);
    static void audioCallback(void* userData, Uint8* stream, int length);
    void mixAudio(Uint8* stream, int length);
};

}
