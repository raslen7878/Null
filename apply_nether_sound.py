#!/usr/bin/env python3
"""Nether block sounds: breaking and walking on soul sand, soul soil, basalt, gravel, stone.

Run from the project root (the folder that contains nether/ and tests/), AFTER
apply_nether_caves.py, apply_nether_biomes.py, apply_nether_deltas.py and apply_nether_warped.py:

    python3 apply_nether_sound.py            # apply
    python3 apply_nether_sound.py --restore  # undo

What it adds / changes
  nether/NetherSound.hpp/.cpp   new: sound player (SDL audio + libsndfile loaded at
                                runtime, same approach as the overworld SoundManager)
  nether/NetherGame.cpp         plays a footstep every ~1.65 blocks walked (2.15 sprinting)
                                and the break sound when a block is mined
  nether/CMakeLists.txt         links SDL2, new nether_sound library, audio directories,
                                tests nether_sound_tests and nether_sound_assets
  tests/NetherSoundTests.cpp    new tests
Sound files used
  nether/assets/audio/blocks/<netherrack|soul_sand|soul_soil|basalt>/break*.ogg and step*.ogg
      (every file starting with "break" / "step" is a variant, so step1/step2 both work)
  nether/assets/audio/blocks/warped_nylium/  warped_nylium_*, warped_stem_*, warped_grass_*
      (roots, sprouts, vines) and warped_fungus_break* files, told apart by their prefix
  <project>/assets/audio/dig/stone*.ogg and step/stone*.ogg   bedrock, glowstone, blackstone,
      wart blocks, shroomlight, and anything whose own folder is missing
  <project>/assets/audio/player/footsteps/gravel/gravel*.ogg  gravel
  Volume: 0.35 by default, or the MINI_VOXEL_MASTER_VOLUME environment variable (0 to 1).
Changed files are first copied to <file>.before_nether_sound.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SUFFIX = ".before_nether_sound"

NEW_FILES = {
    'nether/NetherSound.hpp': r'''#pragma once

#include "NetherChunk.hpp"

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
''',
    'nether/NetherSound.cpp': r'''#include "NetherSound.hpp"

#include <algorithm>
#include <cmath>
#include <cstring>
#include <dlfcn.h>
#include <iostream>
#include <limits>
#include <string>
#include <utility>

namespace nether {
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

std::size_t eventIndex(SoundEvent event) { return static_cast<std::size_t>(event); }
std::size_t materialIndex(SoundMaterial material) {
    return static_cast<std::size_t>(material);
}

}

bool soundMaterialForBlock(Block block, SoundMaterial& material) {
    switch (block) {
    case Block::Netherrack:
    case Block::NetherQuartzOre:
    case Block::NetherGoldOre:
        material = SoundMaterial::Netherrack;
        return true;
    case Block::Bedrock:
    case Block::Glowstone:
    case Block::Blackstone:
    case Block::WarpedWartBlock:
    case Block::Shroomlight:
        material = SoundMaterial::Stone;
        return true;
    case Block::SoulSand:
        material = SoundMaterial::SoulSand;
        return true;
    case Block::SoulSoil:
        material = SoundMaterial::SoulSoil;
        return true;
    case Block::Basalt:
        material = SoundMaterial::Basalt;
        return true;
    case Block::Gravel:
        material = SoundMaterial::Gravel;
        return true;
    case Block::WarpedNylium:
        material = SoundMaterial::WarpedNylium;
        return true;
    case Block::WarpedStem:
        material = SoundMaterial::WarpedStem;
        return true;
    case Block::WarpedRoots:
    case Block::NetherSprouts:
    case Block::TwistingVines:
    case Block::TwistingVinesPlant:
        material = SoundMaterial::WarpedGrass;
        return true;
    case Block::WarpedFungus:
        material = SoundMaterial::WarpedFungus;
        return true;
    case Block::Air:
    case Block::Lava:
        return false;
    }
    return false;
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

BlockSoundPlayer::~BlockSoundPlayer() {
    shutdown();
}

bool BlockSoundPlayer::initialize(const std::filesystem::path& netherAudioDirectory,
                                  const std::filesystem::path& overworldAudioDirectory,
                                  float masterVolume) {
    shutdown();
    setMasterVolume(masterVolume);

    decoderLibrary = dlopen("libsndfile.so.1", RTLD_NOW | RTLD_LOCAL);
    if (decoderLibrary == nullptr) {
        std::cerr << "Warning: libsndfile is unavailable; Nether sound is disabled\n";
        return false;
    }
    if (!loadAll(netherAudioDirectory, overworldAudioDirectory)) {
        shutdown();
        std::cerr << "Warning: no Nether sound assets could be loaded; continuing silently\n";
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
    requested.callback = &BlockSoundPlayer::audioCallback;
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

void BlockSoundPlayer::shutdown() {
    if (audioDevice != 0) {
        SDL_CloseAudioDevice(audioDevice);
        audioDevice = 0;
    }
    if (initializedAudioSubsystem) {
        SDL_QuitSubSystem(SDL_INIT_AUDIO);
        initializedAudioSubsystem = false;
    }
    for (auto& eventSamples : samples) {
        for (SampleSet& sampleSet : eventSamples) {
            sampleSet.variants.clear();
            sampleSet.previousVariant = -1;
        }
    }
    voices.fill({});
    if (decoderLibrary != nullptr) {
        dlclose(decoderLibrary);
        decoderLibrary = nullptr;
    }
}

void BlockSoundPlayer::setMasterVolume(float value) {
    volume = std::isfinite(value) ? std::clamp(value, 0.0f, 1.0f) : 0.35f;
}

std::size_t BlockSoundPlayer::variantCount(SoundMaterial material,
                                           SoundEvent event) const {
    return samples[eventIndex(event)][materialIndex(material)].variants.size();
}

bool BlockSoundPlayer::loadAll(const std::filesystem::path& netherAudioDirectory,
                               const std::filesystem::path& overworldAudioDirectory) {
    const std::filesystem::path blocks = netherAudioDirectory / "blocks";
    struct Source {
        SoundMaterial material;
        SoundEvent event;
        std::filesystem::path directory;
        const char* prefix;
    };
    const Source sources[] = {
        // Own folders with break*.ogg / step*.ogg.
        {SoundMaterial::Netherrack, SoundEvent::Break, blocks / "netherrack", "break"},
        {SoundMaterial::Netherrack, SoundEvent::Step, blocks / "netherrack", "step"},
        {SoundMaterial::SoulSand, SoundEvent::Break, blocks / "soul_sand", "break"},
        {SoundMaterial::SoulSand, SoundEvent::Step, blocks / "soul_sand", "step"},
        {SoundMaterial::SoulSoil, SoundEvent::Break, blocks / "soul_soil", "break"},
        {SoundMaterial::SoulSoil, SoundEvent::Step, blocks / "soul_soil", "step"},
        {SoundMaterial::Basalt, SoundEvent::Break, blocks / "basalt", "break"},
        {SoundMaterial::Basalt, SoundEvent::Step, blocks / "basalt", "step"},
        // The warped sounds share one folder and are told apart by their file prefix.
        {SoundMaterial::WarpedNylium, SoundEvent::Break, blocks / "warped_nylium",
         "warped_nylium_break"},
        {SoundMaterial::WarpedNylium, SoundEvent::Step, blocks / "warped_nylium",
         "warped_nylium_step"},
        {SoundMaterial::WarpedStem, SoundEvent::Break, blocks / "warped_nylium",
         "warped_stem_break"},
        {SoundMaterial::WarpedStem, SoundEvent::Step, blocks / "warped_nylium",
         "warped_stem_step"},
        {SoundMaterial::WarpedGrass, SoundEvent::Break, blocks / "warped_nylium",
         "warped_grass_break"},
        {SoundMaterial::WarpedGrass, SoundEvent::Step, blocks / "warped_nylium",
         "warped_grass_step"},
        {SoundMaterial::WarpedFungus, SoundEvent::Break, blocks / "warped_nylium",
         "warped_fungus_break"},
        // The overworld stone sounds: bedrock, glowstone, blackstone, wart blocks...
        {SoundMaterial::Stone, SoundEvent::Break, overworldAudioDirectory / "dig", "stone"},
        {SoundMaterial::Stone, SoundEvent::Step, overworldAudioDirectory / "step", "stone"},
        // Gravel has only footsteps; they double as its breaking sound.
        {SoundMaterial::Gravel, SoundEvent::Break,
         overworldAudioDirectory / "player" / "footsteps" / "gravel", "gravel"},
        {SoundMaterial::Gravel, SoundEvent::Step,
         overworldAudioDirectory / "player" / "footsteps" / "gravel", "gravel"},
    };
    bool anyLoaded = false;
    for (const Source& source : sources) {
        SampleSet& target =
            samples[eventIndex(source.event)][materialIndex(source.material)];
        target.variants.clear();
        target.previousVariant = -1;
        anyLoaded = loadDirectory(target, source.directory, source.prefix) > 0
            || anyLoaded;
    }
    return anyLoaded;
}

std::size_t BlockSoundPlayer::loadDirectory(SampleSet& target,
                                            const std::filesystem::path& directory,
                                            const std::string& prefix) {
    std::error_code error;
    if (!std::filesystem::is_directory(directory, error)) return 0;
    std::vector<std::filesystem::path> files;
    for (const auto& entry : std::filesystem::directory_iterator(directory, error)) {
        if (!entry.is_regular_file(error)) continue;
        const std::string name = entry.path().filename().string();
        if (name.size() > prefix.size() + 4 && name.compare(0, prefix.size(), prefix) == 0
            && entry.path().extension() == ".ogg") {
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

bool BlockSoundPlayer::loadOgg(const std::filesystem::path& path, Sample& sample) {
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

void BlockSoundPlayer::playBreak(Block block) {
    play(SoundEvent::Break, block, 0.75f);
}

void BlockSoundPlayer::playFootstep(Block block) {
    play(SoundEvent::Step, block, 0.35f);
}

void BlockSoundPlayer::play(SoundEvent event, Block block, float eventGain) {
    if (audioDevice == 0 || volume <= 0.0f) return;
    SoundMaterial material{};
    if (!soundMaterialForBlock(block, material)) return;
    SampleSet* sampleSet = &samples[eventIndex(event)][materialIndex(material)];
    if (sampleSet->variants.empty()) {
        // No dedicated sounds for this material: fall back to stone.
        sampleSet = &samples[eventIndex(event)][materialIndex(SoundMaterial::Stone)];
    }
    if (sampleSet->variants.empty()) return;

    const int selected = chooseSoundVariant(
        random, static_cast<int>(sampleSet->variants.size()), sampleSet->previousVariant);
    if (selected < 0) return;
    sampleSet->previousVariant = selected;
    SDL_LockAudioDevice(audioDevice);
    auto voice = std::find_if(voices.begin(), voices.end(),
                              [](const Voice& current) { return current.sample == nullptr; });
    if (voice == voices.end()) {
        voice = std::min_element(voices.begin(), voices.end(),
            [](const Voice& first, const Voice& second) {
                return first.frame > second.frame;
            });
    }
    *voice = {&sampleSet->variants[static_cast<std::size_t>(selected)], 0,
              volume * eventGain};
    SDL_UnlockAudioDevice(audioDevice);
}

void BlockSoundPlayer::audioCallback(void* userData, Uint8* stream, int length) {
    static_cast<BlockSoundPlayer*>(userData)->mixAudio(stream, length);
}

void BlockSoundPlayer::mixAudio(Uint8* stream, int length) {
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
''',
    'tests/NetherSoundTests.cpp': r'''#include "NetherSound.hpp"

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
                     && !nether::soundMaterialForBlock(Block::Lava, material),
                     "air and lava are silent");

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
''',
}

PATCHES = {
    'nether/NetherGame.cpp': [
        (r'''#include <GLFW/glfw3.h>
''',
         r'''#include <GLFW/glfw3.h>

#include "NetherSound.hpp"
'''),
        (r'''#include <cstdint>
''',
         r'''#include <cstdint>
#include <cstdlib>
'''),
        (r'''    int lastChunkX = std::numeric_limits<int>::max();
''',
         r'''    int lastChunkX = std::numeric_limits<int>::max();
    float masterVolume = 0.35f;
    if (const char* volumeText = std::getenv("MINI_VOXEL_MASTER_VOLUME")) {
        char* volumeEnd = nullptr;
        const float parsedVolume = std::strtof(volumeText, &volumeEnd);
        if (volumeEnd != volumeText && *volumeEnd == '\0' && std::isfinite(parsedVolume)) {
            masterVolume = std::clamp(parsedVolume, 0.0f, 1.0f);
        }
    }
    nether::BlockSoundPlayer blockSounds;
    blockSounds.initialize(NETHER_AUDIO_DIR, OVERWORLD_AUDIO_DIR, masterVolume);
    nether::Vec3 previousFeet = player.position();
    float footstepDistance = 0.0f;
'''),
        (r'''        player.update(input, deltaTime, application.yaw, solidAt, inLiquid);
''',
         r'''        player.update(input, deltaTime, application.yaw, solidAt, inLiquid);
        {
            // A footstep sound every couple of blocks walked on solid ground.
            const nether::Vec3 stepFeet = player.position();
            const float movedX = stepFeet.x - previousFeet.x;
            const float movedZ = stepFeet.z - previousFeet.z;
            const float moved = std::sqrt(movedX * movedX + movedZ * movedZ);
            previousFeet = stepFeet;
            if (player.grounded() && deltaTime > 0.0f && moved / deltaTime > 0.15f
                && moved < 2.0f) {
                footstepDistance += moved;
                const float stepDistance = input.sprint ? 2.15f : 1.65f;
                if (footstepDistance >= stepDistance) {
                    footstepDistance = std::fmod(footstepDistance, stepDistance);
                    blockSounds.playFootstep(blockAt(
                        chunks, static_cast<int>(std::floor(stepFeet.x)),
                        static_cast<int>(std::floor(stepFeet.y - 0.04f)),
                        static_cast<int>(std::floor(stepFeet.z))));
                }
            } else {
                footstepDistance = 0.0f;
            }
        }
'''),
        (r'''                    if (chunkIt->second.data->set(localX, aimedBlock.y, localZ,
                                                  nether::Block::Air)) {
''',
         r'''                    const nether::Block brokenBlock =
                        chunkIt->second.data->get(localX, aimedBlock.y, localZ);
                    if (chunkIt->second.data->set(localX, aimedBlock.y, localZ,
                                                  nether::Block::Air)) {
                        blockSounds.playBreak(brokenBlock);
'''),
    ],
    'nether/CMakeLists.txt': [
        (r'''pkg_check_modules(PNG REQUIRED IMPORTED_TARGET libpng)
''',
         r'''pkg_check_modules(PNG REQUIRED IMPORTED_TARGET libpng)
pkg_check_modules(SDL2 REQUIRED IMPORTED_TARGET sdl2)
'''),
        (r'''target_compile_options(nether_world PRIVATE -Wall -Wextra -Wpedantic)
''',
         r'''target_compile_options(nether_world PRIVATE -Wall -Wextra -Wpedantic)

# Block sounds (SDL audio + libsndfile loaded at runtime), same approach as the overworld.
add_library(nether_sound NetherSound.cpp)
target_include_directories(nether_sound PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}")
target_link_libraries(nether_sound PUBLIC nether_world PkgConfig::SDL2 ${CMAKE_DL_LIBS})
target_compile_options(nether_sound PRIVATE -Wall -Wextra -Wpedantic)
'''),
        (r'''target_link_libraries(mini_nether PRIVATE
    nether_world
''',
         r'''target_link_libraries(mini_nether PRIVATE
    nether_world
    nether_sound
'''),
        (r'''target_compile_definitions(mini_nether PRIVATE
    NETHER_ATLAS_PATH="${NETHER_ATLAS}"
)''',
         r'''target_compile_definitions(mini_nether PRIVATE
    NETHER_ATLAS_PATH="${NETHER_ATLAS}"
    NETHER_AUDIO_DIR="${CMAKE_CURRENT_SOURCE_DIR}/assets/audio"
    OVERWORLD_AUDIO_DIR="${CMAKE_CURRENT_SOURCE_DIR}/../assets/audio"
)'''),
        (r'''add_test(NAME nether_player_tests COMMAND nether_player_tests)
''',
         r'''add_test(NAME nether_player_tests COMMAND nether_player_tests)

add_executable(nether_sound_tests
    "${CMAKE_CURRENT_SOURCE_DIR}/../tests/NetherSoundTests.cpp"
)
target_link_libraries(nether_sound_tests PRIVATE nether_sound)
target_compile_options(nether_sound_tests PRIVATE -Wall -Wextra -Wpedantic)
add_test(NAME nether_sound_tests COMMAND nether_sound_tests)
add_test(NAME nether_sound_assets COMMAND nether_sound_tests
    "${CMAKE_CURRENT_SOURCE_DIR}/assets/audio"
    "${CMAKE_CURRENT_SOURCE_DIR}/../assets/audio")
'''),
    ],
}


# Extra sound cases used when the Crimson Forest blocks exist (apply_nether_crimson.py).
CRIMSON_SOUND_CASES = [
    (r'''    case Block::WarpedWartBlock:
    case Block::Shroomlight:''',
     r'''    case Block::WarpedWartBlock:
    case Block::NetherWartBlock:
    case Block::Shroomlight:'''),
    (r'''    case Block::WarpedNylium:
        material = SoundMaterial::WarpedNylium;''',
     r'''    case Block::WarpedNylium:
    case Block::CrimsonNylium:
        material = SoundMaterial::WarpedNylium;'''),
    (r'''    case Block::WarpedStem:
        material = SoundMaterial::WarpedStem;''',
     r'''    case Block::WarpedStem:
    case Block::CrimsonStem:
        material = SoundMaterial::WarpedStem;'''),
    (r'''    case Block::WarpedRoots:
    case Block::NetherSprouts:''',
     r'''    case Block::WarpedRoots:
    case Block::CrimsonRoots:
    case Block::NetherSprouts:'''),
    (r'''    case Block::WarpedFungus:
        material = SoundMaterial::WarpedFungus;''',
     r'''    case Block::WarpedFungus:
    case Block::CrimsonFungus:
        material = SoundMaterial::WarpedFungus;'''),
]


def fail(message):
    print(f"ERROR: {message}")
    sys.exit(1)


def restore():
    for relative in sorted(PATCHES):
        path = ROOT / relative
        backup = path.with_name(path.name + SUFFIX)
        if backup.is_file():
            path.write_bytes(backup.read_bytes())
            backup.unlink()
            print(f"restored {relative}")
    for relative in sorted(NEW_FILES):
        path = ROOT / relative
        if path.is_file():
            path.unlink()
            print(f"removed {relative}")
    print("Done.")


def main():
    if "--restore" in sys.argv:
        restore()
        return
    if not (ROOT / "nether").is_dir() or not (ROOT / "tests").is_dir():
        fail("run this script from the project root (the folder with nether/ and tests/)")
    chunk_header = ROOT / "nether" / "NetherChunk.hpp"
    if not chunk_header.is_file() or "WarpedNylium" not in chunk_header.read_text():
        fail("apply_nether_caves.py, apply_nether_biomes.py, apply_nether_deltas.py and apply_nether_warped.py "
             "must be applied first")
    existing = [r for r in sorted(PATCHES)
                if (ROOT / r).with_name(Path(r).name + SUFFIX).exists()]
    if existing:
        fail("backups already exist (" + ", ".join(existing)
             + "): this was probably applied already. Use --restore first to redo it.")

    results = {}
    for relative, replacements in PATCHES.items():
        path = ROOT / relative
        if not path.is_file():
            fail(f"missing file: {relative}")
        text = path.read_text()
        for index, (old, new) in enumerate(replacements, 1):
            count = text.count(old)
            if count != 1:
                fail(f"{relative}: patch {index} matched {count} times (expected 1). "
                     "The file differs from what this script expects; send it to me.\n"
                     "--- looking for:\n" + old[:300])
            text = text.replace(old, new)
        results[relative] = text

    for relative, content in results.items():
        path = ROOT / relative
        path.with_name(path.name + SUFFIX).write_bytes(path.read_bytes())
        path.write_text(content)
        print(f"updated {relative}")
    new_files = dict(NEW_FILES)
    if "CrimsonNylium" in chunk_header.read_text():
        sound_source = new_files["nether/NetherSound.cpp"]
        for old, replacement in CRIMSON_SOUND_CASES:
            if sound_source.count(old) != 1:
                fail("internal error: crimson sound patch does not match")
            sound_source = sound_source.replace(old, replacement)
        new_files["nether/NetherSound.cpp"] = sound_source
        print("  (crimson blocks found: crimson sounds included)")
    for relative, content in new_files.items():
        (ROOT / relative).write_text(content)
        print(f"created {relative}")

    blocks = ROOT / "nether" / "assets" / "audio" / "blocks"
    for name in ("netherrack", "soul_sand", "soul_soil", "basalt", "warped_nylium"):
        folder = blocks / name
        files = sorted(p.name for p in folder.glob("*.ogg")) if folder.is_dir() else []
        print(f"  sounds {name}: {', '.join(files) if files else 'NONE FOUND (will fall back to stone)'}")
    if not (ROOT / "assets" / "audio" / "dig").is_dir():
        print("  WARNING: <project>/assets/audio/dig not found: stone sounds will be silent")

    print("\nDone. Needs SDL2 development files (pkg-config name: sdl2) and libsndfile.so.1 at runtime.")
    print("Rebuild with cmake, then run ctest and the game. To undo: python3 apply_nether_sound.py --restore")


if __name__ == "__main__":
    main()
