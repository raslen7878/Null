#include "EndSound.hpp"

#include <algorithm>
#include <cctype>
#include <cmath>
#include <cstring>
#include <dlfcn.h>
#include <iostream>
#include <limits>
#include <utility>

namespace end_dim {
namespace {

using FrameCount = long long;
struct DecoderFile;

struct DecoderInfo {
    FrameCount frames;
    int sampleRate;
    int channels;
    int format;
    int sections;
    int seekable;
};

using DecoderOpen = DecoderFile* (*)(const char*, int, DecoderInfo*);
using DecoderReadFrames = FrameCount (*)(DecoderFile*, short*, FrameCount);
using DecoderClose = int (*)(DecoderFile*);

constexpr int DecoderReadMode = 0x10;

int clampSample(int value) {
    return std::clamp(value,
        static_cast<int>(std::numeric_limits<std::int16_t>::min()),
        static_cast<int>(std::numeric_limits<std::int16_t>::max()));
}

std::size_t soundIndex(Sound sound) { return static_cast<std::size_t>(sound); }

}

int chooseSoundVariant(std::mt19937& random, int count, int previous) {
    if (count <= 0) return -1;
    if (count == 1) return 0;
    std::uniform_int_distribution<int> distribution(0, count - 1);
    int selected = distribution(random);
    if (selected == previous) {
        const int offset = 1 + distribution(random) % (count - 1);
        selected = (selected + offset) % count;
    }
    return selected;
}

SoundPlayer::~SoundPlayer() {
    shutdown();
}

bool SoundPlayer::initialize(const std::filesystem::path& audioDirectory,
                             float masterVolume) {
    shutdown();
    setMasterVolume(masterVolume);

    decoderLibrary = dlopen("libsndfile.so.1", RTLD_NOW | RTLD_LOCAL);
    if (decoderLibrary == nullptr) {
        std::cerr << "Warning: libsndfile is unavailable; End sound is disabled\n";
        return false;
    }
    if (!loadAll(audioDirectory)) {
        shutdown();
        std::cerr << "Warning: no End sound assets could be loaded; continuing silently\n";
        return false;
    }

    if ((SDL_WasInit(SDL_INIT_AUDIO) & SDL_INIT_AUDIO) == 0) {
        if (SDL_InitSubSystem(SDL_INIT_AUDIO) != 0) {
            std::cerr << "Warning: could not initialize SDL audio: "
                      << SDL_GetError() << "; continuing silently\n";
            shutdown();
            return false;
        }
        initializedAudioSubsystem = true;
    }

    SDL_AudioSpec requested{};
    requested.freq = OutputRate;
    requested.format = AUDIO_S16SYS;
    requested.channels = 2;
    requested.samples = 1024;
    requested.callback = &SoundPlayer::audioCallback;
    requested.userdata = this;
    SDL_AudioSpec obtained{};
    audioDevice = SDL_OpenAudioDevice(nullptr, 0, &requested, &obtained, 0);
    if (audioDevice == 0) {
        std::cerr << "Warning: could not open an audio device: "
                  << SDL_GetError() << "; continuing silently\n";
        shutdown();
        return false;
    }
    SDL_PauseAudioDevice(audioDevice, 0);
    return true;
}

void SoundPlayer::shutdown() {
    if (audioDevice != 0) {
        SDL_CloseAudioDevice(audioDevice);
        audioDevice = 0;
    }
    if (initializedAudioSubsystem) {
        SDL_QuitSubSystem(SDL_INIT_AUDIO);
        initializedAudioSubsystem = false;
    }
    for (SampleSet& sampleSet : samples) {
        sampleSet.variants.clear();
        sampleSet.previousVariant = -1;
    }
    voices.fill({});
    if (decoderLibrary != nullptr) {
        dlclose(decoderLibrary);
        decoderLibrary = nullptr;
    }
}

void SoundPlayer::setMasterVolume(float value) {
    volume = std::isfinite(value) ? std::clamp(value, 0.0f, 1.0f) : 0.35f;
}

std::size_t SoundPlayer::variantCount(Sound sound) const {
    return samples[soundIndex(sound)].variants.size();
}

bool SoundPlayer::loadAll(const std::filesystem::path& audioDirectory) {
    struct Source {
        Sound sound;
        const char* folder;
        const char* prefix;
    };
    // The folder was spelled "end_cristal" on disk, so both spellings work.
    const Source sources[] = {
        {Sound::CrystalExplosion, "end_crystal", "explode"},
        {Sound::CrystalExplosion, "end_cristal", "explode"},
        {Sound::DragonWings, "ender_dragon", "wings"},
        {Sound::DragonGrowl, "ender_dragon", "growl"},
        {Sound::DragonHit, "ender_dragon", "hit"},
        {Sound::DragonDeath, "ender_dragon", "end"},
        {Sound::EndermanIdle, "enderman", "idle"},
        {Sound::EndermanScream, "enderman", "scream"},
        {Sound::EndermanHit, "enderman", "hit"},
        {Sound::EndermanDeath, "enderman", "death"},
        {Sound::EndermanStare, "enderman", "stare"},
        {Sound::EndermanPortal, "enderman", "portal"},
        {Sound::ShulkerAmbient, "shulker", "ambient"},
        {Sound::ShulkerHurt, "shulker", "hurt"},
        {Sound::ShulkerHurtClosed, "shulker", "hurt_closed"},
        {Sound::ShulkerOpen, "shulker", "open"},
        {Sound::ShulkerClose, "shulker", "close"},
        {Sound::ShulkerDeath, "shulker", "death"},
        {Sound::ShulkerShoot, "shulker", "shoot"},
    };
    bool anyLoaded = false;
    for (const Source& source : sources) {
        SampleSet& target = samples[soundIndex(source.sound)];
        if (!target.variants.empty()) continue;   // an earlier spelling already worked
        target.previousVariant = -1;
        anyLoaded = loadDirectory(target, audioDirectory / source.folder, source.prefix) > 0
            || anyLoaded;
    }
    return anyLoaded;
}

std::size_t SoundPlayer::loadDirectory(SampleSet& target,
                                       const std::filesystem::path& directory,
                                       const std::string& prefix) {
    std::error_code error;
    if (!std::filesystem::is_directory(directory, error)) return 0;
    std::vector<std::filesystem::path> files;
    for (const auto& entry : std::filesystem::directory_iterator(directory, error)) {
        if (!entry.is_regular_file(error)) continue;
        const std::string name = entry.path().filename().string();
        if (name.size() >= prefix.size() + 4 && name.compare(0, prefix.size(), prefix) == 0
            && entry.path().extension() == ".ogg"
            && (std::isdigit(static_cast<unsigned char>(name[prefix.size()]))
                || name[prefix.size()] == '.')) {
            files.push_back(entry.path());
        }
    }
    std::sort(files.begin(), files.end());
    for (const auto& file : files) {
        Sample sample;
        if (loadOgg(file, sample)) {
            target.variants.push_back(std::move(sample));
        } else {
            std::cerr << "Warning: could not load sound '" << file.string() << "'\n";
        }
    }
    return target.variants.size();
}

bool SoundPlayer::loadOgg(const std::filesystem::path& path, Sample& sample) {
    void* openSymbol = dlsym(decoderLibrary, "sf_open");
    void* readSymbol = dlsym(decoderLibrary, "sf_readf_short");
    void* closeSymbol = dlsym(decoderLibrary, "sf_close");
    DecoderOpen open = nullptr;
    DecoderReadFrames readFrames = nullptr;
    DecoderClose close = nullptr;
    static_assert(sizeof(open) == sizeof(openSymbol));
    std::memcpy(&open, &openSymbol, sizeof(open));
    std::memcpy(&readFrames, &readSymbol, sizeof(readFrames));
    std::memcpy(&close, &closeSymbol, sizeof(close));
    if (open == nullptr || readFrames == nullptr || close == nullptr) {
        std::cerr << "Warning: libsndfile is missing required decoder functions\n";
        return false;
    }

    DecoderInfo info{};
    DecoderFile* file = open(path.c_str(), DecoderReadMode, &info);
    if (file == nullptr) return false;
    if (info.frames <= 0 || info.sampleRate <= 0 || info.channels <= 0
        || info.channels > MaximumChannels
        || static_cast<unsigned long long>(info.frames)
            > std::numeric_limits<std::size_t>::max()
                / static_cast<std::size_t>(info.channels)) {
        close(file);
        return false;
    }

    const std::size_t frameCount = static_cast<std::size_t>(info.frames);
    std::vector<std::int16_t> decoded(frameCount * static_cast<std::size_t>(info.channels));
    const FrameCount framesRead = readFrames(file, decoded.data(), info.frames);
    close(file);
    if (framesRead <= 0) return false;
    decoded.resize(static_cast<std::size_t>(framesRead)
                   * static_cast<std::size_t>(info.channels));

    const double resampleRatio = static_cast<double>(OutputRate) / info.sampleRate;
    const std::size_t outputFrames = std::max<std::size_t>(
        1, static_cast<std::size_t>(std::ceil(static_cast<double>(framesRead) * resampleRatio)));
    if (outputFrames > std::numeric_limits<std::size_t>::max() / 2) return false;
    sample.stereoPcm.resize(outputFrames * 2);
    for (std::size_t frame = 0; frame < outputFrames; ++frame) {
        const std::size_t sourceFrame = std::min(
            static_cast<std::size_t>(framesRead - 1),
            static_cast<std::size_t>(static_cast<double>(frame) / resampleRatio));
        const std::size_t sourceOffset =
            sourceFrame * static_cast<std::size_t>(info.channels);
        int left = decoded[sourceOffset];
        int right = info.channels > 1 ? decoded[sourceOffset + 1] : left;
        if (info.channels > 2) {
            int sum = 0;
            for (int channel = 0; channel < info.channels; ++channel) {
                sum += decoded[sourceOffset + static_cast<std::size_t>(channel)];
            }
            left = right = sum / info.channels;
        }
        sample.stereoPcm[frame * 2] = static_cast<std::int16_t>(left);
        sample.stereoPcm[frame * 2 + 1] = static_cast<std::int16_t>(right);
    }
    return true;
}

void SoundPlayer::play(Sound sound, float gain) {
    if (audioDevice == 0 || volume <= 0.0f || !std::isfinite(gain) || gain <= 0.0f) return;
    SampleSet& sampleSet = samples[soundIndex(sound)];
    if (sampleSet.variants.empty()) return;

    const int selected = chooseSoundVariant(
        random, static_cast<int>(sampleSet.variants.size()), sampleSet.previousVariant);
    if (selected < 0) return;
    sampleSet.previousVariant = selected;
    SDL_LockAudioDevice(audioDevice);
    auto voice = std::find_if(voices.begin(), voices.end(),
                              [](const Voice& current) { return current.sample == nullptr; });
    if (voice == voices.end()) {
        voice = std::min_element(voices.begin(), voices.end(),
            [](const Voice& first, const Voice& second) {
                return first.frame > second.frame;
            });
    }
    *voice = {&sampleSet.variants[static_cast<std::size_t>(selected)], 0,
              volume * std::min(gain, 1.0f)};
    SDL_UnlockAudioDevice(audioDevice);
}

void SoundPlayer::audioCallback(void* userData, Uint8* stream, int length) {
    static_cast<SoundPlayer*>(userData)->mixAudio(stream, length);
}

void SoundPlayer::mixAudio(Uint8* stream, int length) {
    std::memset(stream, 0, static_cast<std::size_t>(length));
    auto* output = reinterpret_cast<std::int16_t*>(stream);
    const std::size_t outputSamples = static_cast<std::size_t>(length) / sizeof(*output);
    for (Voice& voice : voices) {
        if (voice.sample == nullptr) continue;
        const std::size_t sampleCount = voice.sample->stereoPcm.size();
        std::size_t outputIndex = 0;
        while (outputIndex + 1 < outputSamples && voice.frame * 2 + 1 < sampleCount) {
            for (std::size_t channel = 0; channel < 2; ++channel) {
                const int mixed = static_cast<int>(output[outputIndex])
                    + static_cast<int>(
                        static_cast<float>(voice.sample->stereoPcm[voice.frame * 2 + channel])
                        * voice.gain);
                output[outputIndex++] = static_cast<std::int16_t>(clampSample(mixed));
            }
            ++voice.frame;
        }
        if (voice.frame * 2 + 1 >= sampleCount) voice = {};
    }
}

}
