#pragma once

// Standalone SDL2 audio for The Veil (same design as the game's SoundManager:
// SDL callback, a pool of voices, manual mixing), without touching it.
// Expects 16-bit mono 44.1 kHz wav files made by tools/generate_veil_sounds.py;
// other formats are converted on load.

#define SDL_MAIN_HANDLED
#include <SDL.h>

#include "VeilCreatureSounds.hpp"

#include <algorithm>
#include <array>
#include <atomic>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <filesystem>
#include <iostream>
#include <random>
#include <string>
#include <vector>

#ifndef VEIL_SOUND_DIR
#define VEIL_SOUND_DIR "custom/dimension/TheVeil/sounds"
#endif

namespace veil_dim {

struct Listener {
    float x;
    float y;
    float z;
    float forwardX;  // horizontal look direction
    float forwardZ;
};

namespace audio_detail {

struct Profile {
    const char* prefix;
    int variants;
    float gain;
    float range;  // blocks until it is inaudible
};

// Order matches SoundId.
inline constexpr Profile Profiles[] = {
    {"step", 4, 0.9f, 40.0f},
    {"step_rush", 2, 1.0f, 55.0f},
    {"growl", 1, 1.0f, 90.0f},
    {"screech", 1, 1.0f, 90.0f},
    {"roots", 3, 0.7f, 35.0f},
    {"thump", 1, 1.0f, 70.0f},
    {"emergence_scream", 1, 1.25f, 110.0f},
    {"emergence_break", 1, 1.15f, 90.0f},
};

}  // namespace audio_detail

class Audio {
public:
    Audio() = default;
    ~Audio() { shutdown(); }
    Audio(const Audio&) = delete;
    Audio& operator=(const Audio&) = delete;

    bool initialize(const std::filesystem::path& directory, float master = 0.6f) {
        if (device != 0) return true;
        volume = master;
        if (SDL_InitSubSystem(SDL_INIT_AUDIO) != 0) {
            std::cerr << "SDL audio init failed: " << SDL_GetError() << '\n';
            return false;
        }
        startedSubsystem = true;
        if (!loadAll(directory)) {
            shutdown();
            return false;
        }
        SDL_AudioSpec want{};
        SDL_AudioSpec have{};
        want.freq = OutputRate;
        want.format = AUDIO_S16SYS;
        want.channels = 2;
        want.samples = 1024;
        want.callback = &Audio::callback;
        want.userdata = this;
        device = SDL_OpenAudioDevice(nullptr, 0, &want, &have, 0);
        if (device == 0) {
            std::cerr << "Could not open audio device: " << SDL_GetError() << '\n';
            shutdown();
            return false;
        }
        SDL_PauseAudioDevice(device, 0);
        return true;
    }

    void shutdown() {
        if (device != 0) {
            SDL_CloseAudioDevice(device);
            device = 0;
        }
        for (auto& set : sets) set.variants.clear();
        whisper.pcm.clear();
        voices = {};
        if (startedSubsystem) {
            SDL_QuitSubSystem(SDL_INIT_AUDIO);
            startedSubsystem = false;
        }
    }

    bool available() const { return device != 0; }

    // Positional one-shot: fades with distance, pans left/right.
    void play(SoundId id, float sx, float sy, float sz, const Listener& listener,
              float gain = 1.0f) {
        if (device == 0) return;
        const std::size_t index = static_cast<std::size_t>(id);
        if (index >= sets.size() || sets[index].variants.empty()) return;
        const audio_detail::Profile& profile = audio_detail::Profiles[index];

        const float dx = sx - listener.x;
        const float dy = sy - listener.y;
        const float dz = sz - listener.z;
        const float distance = std::sqrt(dx * dx + dy * dy + dz * dz);
        float attenuation = std::clamp(1.0f - distance / profile.range, 0.0f, 1.0f);
        attenuation *= attenuation;
        if (attenuation < 0.002f) return;

        // Right vector of the listener (same as the viewer camera): (-fz, fx).
        const float forwardLength = std::sqrt(
            listener.forwardX * listener.forwardX + listener.forwardZ * listener.forwardZ);
        const float rightX = forwardLength > 1e-4f ? -listener.forwardZ / forwardLength : 1.0f;
        const float rightZ = forwardLength > 1e-4f ? listener.forwardX / forwardLength : 0.0f;
        const float flatLength = std::sqrt(dx * dx + dz * dz);
        const float pan = flatLength > 1e-3f
            ? std::clamp((dx * rightX + dz * rightZ) / flatLength, -1.0f, 1.0f) : 0.0f;
        const float total = gain * profile.gain * attenuation;

        SampleSet& set = sets[index];
        int variant = 0;
        if (set.variants.size() > 1) {
            do {
                variant = static_cast<int>(random() % set.variants.size());
            } while (variant == set.previousVariant);
        }
        set.previousVariant = variant;

        SDL_LockAudioDevice(device);
        Voice* slot = nullptr;
        for (auto& voice : voices) {
            if (voice.sample == nullptr) { slot = &voice; break; }
        }
        if (slot == nullptr) {
            slot = &*std::max_element(voices.begin(), voices.end(),
                [](const Voice& a, const Voice& b) { return a.frame < b.frame; });
        }
        slot->sample = &set.variants[static_cast<std::size_t>(variant)];
        slot->frame = 0;
        slot->gainLeft = total * std::sqrt((1.0f - pan) * 0.5f);
        slot->gainRight = total * std::sqrt((1.0f + pan) * 0.5f);
        SDL_UnlockAudioDevice(device);
    }

    // Looping ambient whisper, not positional. 0 = silent.
    void setWhisper(float gain) { whisperTarget.store(std::clamp(gain, 0.0f, 1.0f)); }
    void setVeinHum(float gain) {
        veinHumTarget.store(std::clamp(gain, 0.0f, 1.0f));
    }

private:
    struct Sample {
        std::vector<std::int16_t> pcm;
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
    };

    static constexpr int OutputRate = 44100;
    static constexpr std::size_t VoiceCount = 24;

    SDL_AudioDeviceID device{0};
    bool startedSubsystem{false};
    float volume{0.6f};
    std::array<SampleSet, static_cast<std::size_t>(SoundId::Count)> sets;
    Sample whisper;
    std::array<Voice, VoiceCount> voices{};
    std::atomic<float> whisperTarget{0.0f};
    float whisperGain{0.0f};        // audio thread only
    std::size_t whisperFrame{0};    // audio thread only
    std::atomic<float> veinHumTarget{0.0f};
    float veinHumGain{0.0f};        // audio thread only
    float veinHumPhase{0.0f};       // audio thread only
    std::mt19937 random{std::random_device{}()};

    bool loadAll(const std::filesystem::path& directory) {
        int loaded = 0;
        for (std::size_t i = 0; i < sets.size(); ++i) {
            const audio_detail::Profile& profile = audio_detail::Profiles[i];
            for (int v = 1; v <= profile.variants; ++v) {
                const std::string name = profile.variants == 1
                    ? std::string(profile.prefix) + ".wav"
                    : std::string(profile.prefix) + std::to_string(v) + ".wav";
                Sample sample;
                if (loadWav(directory / name, sample)) {
                    sets[i].variants.push_back(std::move(sample));
                    ++loaded;
                } else {
                    std::cerr << "Missing sound: " << (directory / name) << '\n';
                }
            }
        }
        if (loadWav(directory / "whisper.wav", whisper)) ++loaded;
        if (loaded == 0) {
            std::cerr << "No sounds found in " << directory
                      << ". Run tools/generate_veil_sounds.py first.\n";
            return false;
        }
        return true;
    }

    static bool loadWav(const std::filesystem::path& path, Sample& sample) {
        SDL_AudioSpec spec{};
        Uint8* data = nullptr;
        Uint32 length = 0;
        if (SDL_LoadWAV(path.string().c_str(), &spec, &data, &length) == nullptr) {
            return false;
        }
        SDL_AudioCVT cvt;
        const int build = SDL_BuildAudioCVT(&cvt, spec.format, spec.channels, spec.freq,
                                            AUDIO_S16SYS, 1, OutputRate);
        bool ok = build >= 0;
        if (ok && build == 0) {
            sample.pcm.resize(length / 2);
            std::memcpy(sample.pcm.data(), data, sample.pcm.size() * 2);
        } else if (ok) {
            std::vector<Uint8> buffer(static_cast<std::size_t>(length) * cvt.len_mult);
            std::memcpy(buffer.data(), data, length);
            cvt.buf = buffer.data();
            cvt.len = static_cast<int>(length);
            if (SDL_ConvertAudio(&cvt) != 0) {
                ok = false;
            } else {
                sample.pcm.resize(static_cast<std::size_t>(cvt.len_cvt) / 2);
                std::memcpy(sample.pcm.data(), buffer.data(), sample.pcm.size() * 2);
            }
        }
        SDL_FreeWAV(data);
        return ok && !sample.pcm.empty();
    }

    static void callback(void* userData, Uint8* stream, int length) {
        static_cast<Audio*>(userData)->mix(stream, length);
    }

    void mix(Uint8* stream, int length) {
        auto* out = reinterpret_cast<std::int16_t*>(stream);
        const std::size_t frames = static_cast<std::size_t>(length) / (2 * sizeof(std::int16_t));
        const float target = whisperTarget.load();
        const float humTarget = veinHumTarget.load();
        for (std::size_t i = 0; i < frames; ++i) {
            float left = 0.0f;
            float right = 0.0f;
            for (auto& voice : voices) {
                if (voice.sample == nullptr) continue;
                const auto& pcm = voice.sample->pcm;
                if (voice.frame >= pcm.size()) {
                    voice.sample = nullptr;
                    continue;
                }
                const float s = static_cast<float>(pcm[voice.frame++]) / 32768.0f;
                left += s * voice.gainLeft;
                right += s * voice.gainRight;
            }
            if (!whisper.pcm.empty()) {
                whisperGain += (target - whisperGain) * 0.0004f;
                if (whisperGain > 0.0005f) {
                    const float s = static_cast<float>(whisper.pcm[whisperFrame]) / 32768.0f
                        * whisperGain * 0.7071f;
                    left += s;
                    right += s;
                }
                whisperFrame = (whisperFrame + 1) % whisper.pcm.size();
            }
            veinHumGain += (humTarget - veinHumGain) * 0.00018f;
            if (veinHumGain > 0.0002f) {
                constexpr float TwoPi = 6.28318530718f;
                const float lowTone = std::sin(veinHumPhase);
                const float overtone = std::sin(veinHumPhase * 1.47f + 0.35f);
                const float pulse = 0.78f + 0.22f
                    * std::sin(veinHumPhase * 0.025f);
                const float hum = (lowTone * 0.72f + overtone * 0.28f)
                    * pulse * veinHumGain * 0.075f;
                left += hum;
                right += hum;
                veinHumPhase += TwoPi * 57.0f / static_cast<float>(OutputRate);
                if (veinHumPhase >= TwoPi) veinHumPhase -= TwoPi;
            }
            left = std::clamp(left * volume, -1.0f, 1.0f);
            right = std::clamp(right * volume, -1.0f, 1.0f);
            out[i * 2] = static_cast<std::int16_t>(left * 32767.0f);
            out[i * 2 + 1] = static_cast<std::int16_t>(right * 32767.0f);
        }
    }
};

}  // namespace veil_dim
