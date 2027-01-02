#include "NetherSound.hpp"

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
    case Block::MagmaBlock:
    case Block::Shroomlight:
    case Block::NetherBricks:
    case Block::BoneBlock:
    case Block::BoneBlockX:
    case Block::BoneBlockZ:
    case Block::BlazeSpawner:
        material = SoundMaterial::Stone;
        return true;
    case Block::WarpedWartBlock:
    case Block::NetherWartBlock:
        material = SoundMaterial::WartBlock;
        return true;
    case Block::AncientDebris:
        material = SoundMaterial::AncientDebris;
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
    case Block::CrimsonNylium:
        material = SoundMaterial::WarpedNylium;
        return true;
    case Block::WarpedStem:
    case Block::CrimsonStem:
        material = SoundMaterial::WarpedStem;
        return true;
    case Block::WarpedRoots:
    case Block::CrimsonRoots:
    case Block::NetherSprouts:
    case Block::TwistingVines:
    case Block::TwistingVinesPlant:
        material = SoundMaterial::WarpedGrass;
        return true;
    case Block::WarpedFungus:
    case Block::CrimsonFungus:
        material = SoundMaterial::WarpedFungus;
        return true;
    case Block::Air:
    case Block::Lava:
    case Block::LavaFlow1:   // NETHER_SOUND_LAVA
    case Block::LavaFlow2:
    case Block::LavaFlow3:
    case Block::LavaFall:
    case Block::SoulFire:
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
    for (auto& typeSamples : mobSamples) {
        for (SampleSet& sampleSet : typeSamples) {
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
        {SoundMaterial::WartBlock, SoundEvent::Break, blocks / "netherwart", "break"},
        {SoundMaterial::WartBlock, SoundEvent::Step, blocks / "netherwart", "step"},
        {SoundMaterial::AncientDebris, SoundEvent::Break, blocks / "ancient_debris",
         "break"},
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

    // Mob sounds: <nether audio>/entity/<mob>/<prefix><n>.ogg
    const std::filesystem::path entityAudio = netherAudioDirectory / "entity";
    struct MobSource {
        EntityType type;
        MobSound sound;
        const char* folder;
        const char* prefix;
    };
    const MobSource mobSources[] = {
        {EntityType::Piglin, MobSound::Idle, "piglin", "idle"},
        {EntityType::Piglin, MobSound::Angry, "piglin", "angry"},
        {EntityType::Piglin, MobSound::Hurt, "piglin", "hurt"},
        {EntityType::Piglin, MobSound::Death, "piglin", "death"},
        {EntityType::Piglin, MobSound::Step, "piglin", "step"},
        {EntityType::ZombifiedPiglin, MobSound::Idle, "zombified_piglin", "zpig"},
        {EntityType::ZombifiedPiglin, MobSound::Angry, "zombified_piglin", "zpigangry"},
        {EntityType::ZombifiedPiglin, MobSound::Hurt, "zombified_piglin", "zpighurt"},
        {EntityType::ZombifiedPiglin, MobSound::Death, "zombified_piglin", "zpigdeath"},
        {EntityType::ZombifiedPiglin, MobSound::Step, "zombified_piglin", "step"},
        {EntityType::ZombifiedPiglin, MobSound::Idle, "piglin", "idle"},
        {EntityType::ZombifiedPiglin, MobSound::Angry, "piglin", "angry"},
        {EntityType::ZombifiedPiglin, MobSound::Hurt, "piglin", "hurt"},
        {EntityType::ZombifiedPiglin, MobSound::Death, "piglin", "death"},
        {EntityType::ZombifiedPiglin, MobSound::Step, "piglin", "step"},
        {EntityType::MagmaCube, MobSound::Step, "magma_cube", "jump"},
        {EntityType::MagmaCube, MobSound::Idle, "magma_cube", "big"},
        {EntityType::MagmaCube, MobSound::Hurt, "magma_cube", "small"},
        {EntityType::MagmaCube, MobSound::Death, "magma_cube", "small"},
        {EntityType::MagmaCube, MobSound::Step, "magmacube", "jump"},
        {EntityType::MagmaCube, MobSound::Idle, "magmacube", "big"},
        {EntityType::MagmaCube, MobSound::Hurt, "magmacube", "small"},
        {EntityType::MagmaCube, MobSound::Death, "magmacube", "small"},
        {EntityType::Hoglin, MobSound::Idle, "hoglin", "idle"},
        {EntityType::Hoglin, MobSound::Angry, "hoglin", "angry"},
        {EntityType::Hoglin, MobSound::Attack, "hoglin", "attack"},
        {EntityType::Hoglin, MobSound::Hurt, "hoglin", "hurt"},
        {EntityType::Hoglin, MobSound::Death, "hoglin", "death"},
        {EntityType::Hoglin, MobSound::Step, "hoglin", "step"},
        // The sound folder is spelled "gast" in this project; "ghast" works too.
        {EntityType::Ghast, MobSound::Idle, "gast", "moan"},
        {EntityType::Ghast, MobSound::Angry, "gast", "affectionate_scream"},
        {EntityType::Ghast, MobSound::Attack, "gast", "fireball"},
        {EntityType::Ghast, MobSound::Hurt, "gast", "scream"},
        {EntityType::Ghast, MobSound::Death, "gast", "death"},
        {EntityType::Ghast, MobSound::Charge, "gast", "charge"},
        {EntityType::Ghast, MobSound::Idle, "ghast", "moan"},
        {EntityType::Ghast, MobSound::Angry, "ghast", "affectionate_scream"},
        {EntityType::Ghast, MobSound::Attack, "ghast", "fireball"},
        {EntityType::Ghast, MobSound::Hurt, "ghast", "scream"},
        {EntityType::Ghast, MobSound::Death, "ghast", "death"},
        {EntityType::Ghast, MobSound::Charge, "ghast", "charge"},
        // Blaze: breathe1-4, hit1-4, death in <nether audio>/entity/blaze; the shot
        // reuses the Ghast's fireball sound (the first folder that has it wins).
        {EntityType::Blaze, MobSound::Idle, "blaze", "breathe"},
        {EntityType::Blaze, MobSound::Hurt, "blaze", "hit"},
        {EntityType::Blaze, MobSound::Death, "blaze", "death"},
        {EntityType::Blaze, MobSound::Attack, "gast", "fireball"},
        {EntityType::Blaze, MobSound::Attack, "ghast", "fireball"},
        // Wither Skeleton: idle1-3, hurt1-4, death1-2, step1-4 in <nether audio>/entity/wither_skeleton.
        {EntityType::WitherSkeleton, MobSound::Idle, "wither_skeleton", "idle"},
        {EntityType::WitherSkeleton, MobSound::Hurt, "wither_skeleton", "hurt"},
        {EntityType::WitherSkeleton, MobSound::Death, "wither_skeleton", "death"},
        {EntityType::WitherSkeleton, MobSound::Step, "wither_skeleton", "step"},
    };
    for (const MobSource& source : mobSources) {
        SampleSet& target = mobSamples[static_cast<std::size_t>(source.type)]
                                      [static_cast<std::size_t>(source.sound)];
        // Two spellings of the Ghast folder are listed: the first one found wins.
        if (target.variants.empty()) {
            target.previousVariant = -1;
            anyLoaded = loadDirectory(target, entityAudio / source.folder, source.prefix) > 0
                || anyLoaded;
        }
    }

    // The fireball blast reuses the overworld explosion sound.
    {
        SampleSet& target = mobSamples[static_cast<std::size_t>(EntityType::Fireball)]
                                      [static_cast<std::size_t>(MobSound::Explode)];
        target.variants.clear();
        target.previousVariant = -1;
        anyLoaded = loadDirectory(target, overworldAudioDirectory / "mobs" / "creeper", "explode") > 0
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
        if (name.size() >= prefix.size() + 4 && name.compare(0, prefix.size(), prefix) == 0
            && entry.path().extension() == ".ogg"
            && (prefix != "zpig" || (name[4] >= '0' && name[4] <= '9'))) {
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

std::size_t BlockSoundPlayer::mobVariantCount(EntityType type, MobSound sound) const {
    const std::size_t typeIndex = static_cast<std::size_t>(type);
    const std::size_t soundIndex = static_cast<std::size_t>(sound);
    if (typeIndex >= EntityTypeCount || soundIndex >= MobSoundCount) return 0;
    return mobSamples[typeIndex][soundIndex].variants.size();
}

void BlockSoundPlayer::playMob(EntityType type, MobSound sound, Vec3 at, Vec3 listener,
                               float listenerYawDegrees) {
    if (audioDevice == 0 || volume <= 0.0f) return;
    const std::size_t typeIndex = static_cast<std::size_t>(type);
    const std::size_t soundIndex = static_cast<std::size_t>(sound);
    if (typeIndex >= EntityTypeCount || soundIndex >= MobSoundCount) return;
    SampleSet& sampleSet = mobSamples[typeIndex][soundIndex];
    if (sampleSet.variants.empty()) return;

    const float dx = at.x - listener.x;
    const float dy = at.y - listener.y;
    const float dz = at.z - listener.z;
    const float distance = std::sqrt(dx * dx + dy * dy + dz * dz);
    constexpr float HearingDistance = 28.0f;
    if (!(distance < HearingDistance)) return;
    float closeness = 1.0f - distance / HearingDistance;
    closeness *= closeness;

    float base = 0.6f;
    switch (sound) {
    case MobSound::Idle: base = 0.55f; break;
    case MobSound::Angry: base = 0.8f; break;
    case MobSound::Attack: base = 0.8f; break;
    case MobSound::Hurt: base = 0.9f; break;
    case MobSound::Death: base = 1.0f; break;
    case MobSound::Step: base = 0.3f; break;
    case MobSound::Charge: base = 0.8f; break;
    case MobSound::Explode: base = 1.0f; break;
    case MobSound::Count: break;
    }
    const float gain = volume * base * closeness;
    if (gain < 0.005f) return;

    // Left/right position relative to where the listener looks.
    constexpr float DegreesToRadians = 0.01745329251994329577f;
    const float yaw = listenerYawDegrees * DegreesToRadians;
    const float flat = std::sqrt(dx * dx + dz * dz);
    float pan = 0.0f;
    if (flat > 0.001f) pan = (dx * -std::sin(yaw) + dz * std::cos(yaw)) / flat;
    pan = std::clamp(pan, -1.0f, 1.0f) * 0.8f;
    const float angle = (pan + 1.0f) * 0.78539816339f;
    const float left = std::min(1.2f, std::cos(angle) * 1.41421356f);
    const float right = std::min(1.2f, std::sin(angle) * 1.41421356f);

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
    *voice = {&sampleSet.variants[static_cast<std::size_t>(selected)], 0, gain, left, right};
    SDL_UnlockAudioDevice(audioDevice);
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
                        * voice.gain * (channel == 0 ? voice.left : voice.right));
                output[outputIndex++] = static_cast<std::int16_t>(clampSample(mixed));
            }
            ++voice.frame;
        }
        if (voice.frame * 2 + 1 >= sampleCount) voice = {};
    }
}

}
