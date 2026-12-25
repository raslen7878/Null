#!/usr/bin/env python3
"""Adds a standalone SDL2 sound system + creature sound logic to The Veil."""
import shutil
from pathlib import Path

ROOT = Path("custom/dimension/TheVeil")
SRC = ROOT / "src"
TESTS = ROOT / "tests"
VIEWER = SRC / "VeilViewer.cpp"
CMAKE = ROOT / "CMakeLists.txt"
TAG = "before_veil_audio"

SOUNDS_HPP = r'''#pragma once

// When the Alien_Roots creature makes which sound. No SDL; header-only.
// Rules: a heavy step every full leg cycle (faster variant while rushing),
// growl when a rush starts, a low thump when it starts staring (followed by
// total silence), a screech when it retreats, creaking roots every 4-9 s while
// stalking, and a whisper that grows as the player gets closer.

#include "VeilCreatureStalker.hpp"

#include <algorithm>
#include <array>
#include <cstddef>
#include <cstdint>

namespace veil_dim {

enum class SoundId : unsigned char {
    Step, StepRush, Growl, Screech, Roots, Thump, Count
};

struct SoundFrame {
    std::array<SoundId, 4> events{};
    int count{0};
    float whisperGain{0.0f};
    bool silent{false};

    void add(SoundId id) {
        if (count < static_cast<int>(events.size())) {
            events[static_cast<std::size_t>(count++)] = id;
        }
    }
};

class CreatureSoundTracker {
public:
    static constexpr float StepLength = 6.2831853f;  // walkPhase per step
    static constexpr float MinStepGap = 0.16f;       // seconds
    static constexpr float WhisperRange = 40.0f;

    void seed(std::uint64_t value) {
        rng = value != 0 ? value : 0x2545F4914F6CDD1DULL;
    }

    SoundFrame update(StalkerBrain::Phase phase, float walkPhase, bool grounded,
                      float dt, float distance) {
        using Phase = StalkerBrain::Phase;
        SoundFrame frame;
        dt = std::min(dt, 0.05f);
        if (!started) {
            started = true;
            lastPhase = phase;
            lastWalk = walkPhase;
            rootsTimer = 4.0f + 5.0f * random01();
        }
        const bool stare = phase == Phase::Stare;
        frame.silent = stare;

        if (phase != lastPhase) {
            if (phase == Phase::Rush) frame.add(SoundId::Growl);
            if (phase == Phase::Stare) frame.add(SoundId::Thump);
            if (phase == Phase::Retreat) frame.add(SoundId::Screech);
            lastPhase = phase;
        }

        sinceStep += dt;
        stepAccum += std::max(0.0f, walkPhase - lastWalk);
        lastWalk = walkPhase;
        if (stepAccum >= StepLength) {
            stepAccum = std::fmod(stepAccum, StepLength);
            if (grounded && !stare && sinceStep >= MinStepGap) {
                frame.add(phase == Phase::Rush ? SoundId::StepRush : SoundId::Step);
                sinceStep = 0.0f;
            }
        }

        if (phase == Phase::Stalk || phase == Phase::Feint) {
            rootsTimer -= dt;
            if (rootsTimer <= 0.0f) {
                frame.add(SoundId::Roots);
                rootsTimer = 4.0f + 5.0f * random01();
            }
        }

        if (!stare) {
            const float closeness = std::clamp(1.0f - distance / WhisperRange, 0.0f, 1.0f);
            frame.whisperGain = closeness * closeness * 0.8f;
        }
        return frame;
    }

private:
    bool started{false};
    StalkerBrain::Phase lastPhase{StalkerBrain::Phase::Wander};
    float lastWalk{0.0f};
    float stepAccum{0.0f};
    float sinceStep{1.0f};
    float rootsTimer{6.0f};
    std::uint64_t rng{0x2545F4914F6CDD1DULL};

    float random01() {
        rng ^= rng >> 12;
        rng ^= rng << 25;
        rng ^= rng >> 27;
        return static_cast<float>((rng * 0x2545F4914F6CDD1DULL) >> 40) / 16777216.0f;
    }
};

}  // namespace veil_dim
'''

AUDIO_HPP = r'''#pragma once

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
            left = std::clamp(left * volume, -1.0f, 1.0f);
            right = std::clamp(right * volume, -1.0f, 1.0f);
            out[i * 2] = static_cast<std::int16_t>(left * 32767.0f);
            out[i * 2 + 1] = static_cast<std::int16_t>(right * 32767.0f);
        }
    }
};

}  // namespace veil_dim
'''

TEST_CPP = r'''#include "VeilCreatureSounds.hpp"

#include <iostream>

using namespace veil_dim;
using Phase = StalkerBrain::Phase;

namespace {
int failures = 0;
void check(bool ok, const char* what) {
    if (!ok) {
        std::cerr << "FAIL: " << what << '\n';
        ++failures;
    }
}
int count(const SoundFrame& frame, SoundId id) {
    int n = 0;
    for (int i = 0; i < frame.count; ++i) {
        if (frame.events[static_cast<std::size_t>(i)] == id) ++n;
    }
    return n;
}
}  // namespace

int main() {
    {
        CreatureSoundTracker tracker;
        tracker.seed(5);
        float walk = 0.0f;
        int steps = 0;
        int rushSteps = 0;
        for (int i = 0; i < 500; ++i) {  // 10 s stalking, 10 rad/s
            walk += 0.2f;
            const SoundFrame f = tracker.update(Phase::Stalk, walk, true, 0.02f, 20.0f);
            steps += count(f, SoundId::Step);
            rushSteps += count(f, SoundId::StepRush);
        }
        check(steps >= 14 && steps <= 16, "about one step per leg cycle");
        check(rushSteps == 0, "no rush steps while stalking");

        SoundFrame f = tracker.update(Phase::Rush, walk, true, 0.02f, 20.0f);
        check(count(f, SoundId::Growl) == 1, "growl when the rush starts");
        int rush = 0;
        int normal = 0;
        for (int i = 0; i < 100; ++i) {
            walk += 0.74f;
            f = tracker.update(Phase::Rush, walk, true, 0.02f, 10.0f);
            rush += count(f, SoundId::StepRush);
            normal += count(f, SoundId::Step);
        }
        check(rush > 0 && normal == 0, "rush uses the rush step");

        f = tracker.update(Phase::Stare, walk, true, 0.02f, 5.0f);
        check(count(f, SoundId::Thump) == 1, "thump when staring starts");
        check(f.silent && f.whisperGain == 0.0f, "whisper is muted while staring");
        int staring = 0;
        for (int i = 0; i < 200; ++i) {
            walk += 0.2f;
            f = tracker.update(Phase::Stare, walk, true, 0.02f, 5.0f);
            staring += f.count;
        }
        check(staring == 0, "total silence while staring");

        f = tracker.update(Phase::Retreat, walk, true, 0.02f, 5.0f);
        check(count(f, SoundId::Screech) == 1, "screech when retreating");
    }
    {
        CreatureSoundTracker tracker;
        tracker.seed(1);
        const float near = tracker.update(Phase::Stalk, 0.0f, true, 0.02f, 5.0f).whisperGain;
        const float mid = tracker.update(Phase::Stalk, 0.0f, true, 0.02f, 30.0f).whisperGain;
        const float far = tracker.update(Phase::Stalk, 0.0f, true, 0.02f, 100.0f).whisperGain;
        check(near > mid && mid > 0.0f && far == 0.0f, "whisper grows with closeness");
    }
    {
        CreatureSoundTracker tracker;
        tracker.seed(9);
        int roots = 0;
        for (int i = 0; i < 1500; ++i) {  // 30 s
            roots += count(tracker.update(Phase::Stalk, 0.0f, true, 0.02f, 30.0f),
                           SoundId::Roots);
        }
        check(roots >= 3 && roots <= 7, "roots creak every 4-9 seconds");
    }
    if (failures == 0) std::cout << "Creature sound tests passed.\n";
    return failures == 0 ? 0 : 1;
}
'''

INCLUDE_OLD = '#include "VeilCreatureStalker.hpp"'
INCLUDE_NEW = (INCLUDE_OLD + '\n#include "VeilCreatureSounds.hpp"\n#include "VeilAudio.hpp"')

STATE_OLD = "    veil_dim::StalkerBrain stalker;"
STATE_NEW = STATE_OLD + r'''
    veil_dim::Audio audio;
    if (!audio.initialize(VEIL_SOUND_DIR, 0.6f)) {
        std::cerr << "Audio disabled (run tools/generate_veil_sounds.py first).\n";
    }
    veil_dim::CreatureSoundTracker soundTracker;
    soundTracker.seed(seed ^ 0xC2B2AE3D27D4EB4FULL);'''

STEP_OLD = "veil_dim::stepBody(creatureBody, deltaTime, solid);"
STEP_NEW = STEP_OLD + r'''

                {
                    const float awayX = input.camera.position.x - creatureBody.x;
                    const float awayZ = input.camera.position.z - creatureBody.z;
                    const veil_dim::SoundFrame sounds = soundTracker.update(
                        stalker.phase, creatureBrain.walkPhase, creatureBody.grounded,
                        deltaTime, std::sqrt(awayX * awayX + awayZ * awayZ));
                    const veil_dim::Listener listener{
                        input.camera.position.x, input.camera.position.y,
                        input.camera.position.z, flat.x, flat.z};
                    for (int i = 0; i < sounds.count; ++i) {
                        audio.play(sounds.events[static_cast<std::size_t>(i)],
                                   creatureBody.x,
                                   creatureBody.y + creatureBody.height * 0.3f,
                                   creatureBody.z, listener);
                    }
                    audio.setWhisper(sounds.whisperGain);
                }'''

END_OLD = "    releaseCreature(alienRoots);\n"
END_NEW = "    audio.shutdown();\n" + END_OLD

CMAKE_FIND_OLD = "pkg_check_modules(PNG REQUIRED IMPORTED_TARGET libpng)"
CMAKE_FIND_NEW = CMAKE_FIND_OLD + "\npkg_check_modules(SDL2 REQUIRED IMPORTED_TARGET sdl2)"
CMAKE_LINK_OLD = "    PkgConfig::PNG\n)"
CMAKE_LINK_NEW = "    PkgConfig::PNG\n    PkgConfig::SDL2\n)"
CMAKE_DEF_OLD = 'VEIL_MODEL_DIR="${CMAKE_CURRENT_SOURCE_DIR}/models"'
CMAKE_DEF_NEW = CMAKE_DEF_OLD + '\n    VEIL_SOUND_DIR="${CMAKE_CURRENT_SOURCE_DIR}/sounds"'
CMAKE_TEST_OLD = ("add_test(NAME the_veil_creature_stalker_tests "
                  "COMMAND the_veil_creature_stalker_tests)")
CMAKE_TEST_NEW = CMAKE_TEST_OLD + '''

add_executable(the_veil_creature_sound_tests tests/VeilCreatureSoundTests.cpp)
target_link_libraries(the_veil_creature_sound_tests PRIVATE the_veil)
target_compile_options(the_veil_creature_sound_tests PRIVATE -Wall -Wextra -Wpedantic)
add_test(NAME the_veil_creature_sound_tests COMMAND the_veil_creature_sound_tests)'''


def backup(path):
    dst = path.with_name(path.name + "." + TAG)
    if not dst.exists():
        shutil.copy2(path, dst)


def replace_once(text, old, new, label):
    if text.count(old) != 1:
        raise SystemExit(f"Anchor not found exactly once ({label}). "
                         "Run the previous Veil creature scripts first.")
    return text.replace(old, new)


def main():
    for p in (VIEWER, CMAKE):
        if not p.exists():
            raise SystemExit(f"Run from the project root. Missing {p}")

    (SRC / "VeilCreatureSounds.hpp").write_text(SOUNDS_HPP, encoding="utf-8")
    (SRC / "VeilAudio.hpp").write_text(AUDIO_HPP, encoding="utf-8")
    TESTS.mkdir(exist_ok=True)
    (TESTS / "VeilCreatureSoundTests.cpp").write_text(TEST_CPP, encoding="utf-8")
    (ROOT / "sounds").mkdir(exist_ok=True)

    text = VIEWER.read_text(encoding="utf-8")
    if "VeilAudio.hpp" in text:
        print("Viewer already patched.")
    else:
        backup(VIEWER)
        text = replace_once(text, INCLUDE_OLD, INCLUDE_NEW, "include")
        text = replace_once(text, STATE_OLD, STATE_NEW, "audio state")
        text = replace_once(text, STEP_OLD, STEP_NEW, "sound update")
        text = replace_once(text, END_OLD, END_NEW, "shutdown")
        VIEWER.write_text(text, encoding="utf-8")

    cmake = CMAKE.read_text(encoding="utf-8")
    if "SDL2" not in cmake:
        backup(CMAKE)
        cmake = replace_once(cmake, CMAKE_FIND_OLD, CMAKE_FIND_NEW, "cmake find")
        cmake = replace_once(cmake, CMAKE_LINK_OLD, CMAKE_LINK_NEW, "cmake link")
        cmake = replace_once(cmake, CMAKE_DEF_OLD, CMAKE_DEF_NEW, "cmake define")
        cmake = replace_once(cmake, CMAKE_TEST_OLD, CMAKE_TEST_NEW, "cmake test")
        CMAKE.write_text(cmake, encoding="utf-8")

    print("Done. Now run tools/generate_veil_sounds.py, rebuild and run the viewer.")


if __name__ == "__main__":
    main()
