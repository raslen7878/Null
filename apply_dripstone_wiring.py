#!/usr/bin/env python3
"""apply_dripstone_wiring.py - connects the dripstone behaviour to the game.

    python3 apply_dripstone_wiring.py --dry-run     (checks every patch, writes nothing)
    python3 apply_dripstone_wiring.py               (patches)
    python3 apply_dripstone_wiring.py --revert

Run after apply_dripstone_interaction.py (it needs DripstoneManager and dripstoneEvents()).

main.cpp
  * a DripstoneManager is created next to the FireManager and updated every frame, right after
    updateFarming(), with the player position;
  * onDrip: a water drop (the Droplet ambient particle, falling with gravity) appears under the
    tip of the stalactite and the drip sound plays where it is;
  * onStalactiteFall: the landing sound plays, a burst of dripstone debris flies up where it
    lands, and a player standing under it is hurt: stalactiteDamage(length, fall distance)
    through survival.damage(damage, inventory) (armor counts), with the hurt sound;
  * landing on the tip of a stalagmite (the cell the player's feet or body are in) makes the fall
    count 2.5 blocks longer and doubles the damage, like Minecraft. Pointed dripstone has no
    collision in this game, so this only works on short stalagmites that stand in the player's cells.

SoundManager
  * playDripstoneDrip() and playStalactiteLand(): positional, like the mob sounds. The files are
    optional and are read from  assets/audio/environment/dripstone/ :
        drip*.ogg   one is chosen at random for every drop   (drip1.ogg, drip2.ogg, ...)
        land*.ogg   one is chosen at random for every landing (land1.ogg, ...)
    Nothing is played when the folder or the files are missing (no warning).

Touches: src/main.cpp, src/SoundManager.hpp, src/SoundManager.cpp (backups: .before_dripstone_wiring)
"""
import argparse
import shutil
import sys
from pathlib import Path

MARK = "DRIPSTONE_INTERACTION"
BACKUP_SUFFIX = ".before_dripstone_wiring"


def find(name, must_contain=None):
    direct = Path("src") / name
    candidates = [direct] if direct.exists() else []
    if not candidates:
        candidates = [p for p in Path(".").rglob(name)
                      if "build" not in p.parts and not any(part.startswith(".") for part in p.parts)]
    if must_contain:
        candidates = [c for c in candidates
                      if must_contain in c.read_text(encoding="utf-8", errors="ignore")]
    return candidates[0] if len(candidates) == 1 else (candidates[0] if candidates else None)


MAIN_SETUP = '''    FireManager fires;               // FIRE
    // DRIPSTONE_INTERACTION: drops, falling stalactites and slow growth (see BlockInteraction.cpp).
    DripstoneManager dripstone;
    dripstoneEvents().onDrip = [&](int x, int y, int z, bool lava) {
        (void)lava;   // there is no lava source in the overworld yet
        // The drop starts at the bottom of the tip (5/16 of the cell up) and falls.
        const Vec3 tip{static_cast<float>(x) + 0.5f, static_cast<float>(y) + 0.3125f,
                       static_cast<float>(z) + 0.5f};
        ambientParticles.spawn(AmbientParticleKind::Droplet, tip, Vec3{0.0f, 0.0f, 0.0f},
                               0.72f, 0.86f, 1.0f, 0.05f, 3.0f);
        soundManager.playDripstoneDrip(tip, camera.position, camera.yaw);
    };
    dripstoneEvents().onStalactiteFall = [&](int x, int z, int topY, int tipY, int landingY,
                                             int length) {
        (void)topY;
        const Vec3 landing{static_cast<float>(x) + 0.5f, static_cast<float>(landingY) + 1.0f,
                           static_cast<float>(z) + 0.5f};
        soundManager.playStalactiteLand(landing, camera.position, camera.yaw);
        breakParticles.spawnBurst(Block::DripstoneBlock,
                                  Vec3{static_cast<float>(x), static_cast<float>(landingY) + 1.0f,
                                       static_cast<float>(z)});
        // The tip falls from its cell down to the landing block: it hurts whoever is in the way.
        bool hit = false;
        for (int y = tipY; y > landingY && !hit; --y) hit = player.intersectsBlock(x, y, z);
        if (!hit) return;
        const float headY = player.position().y + Player::Height;
        const float fallDistance = std::max(0.0f, static_cast<float>(tipY) - headY);
        const int damage = stalactiteDamage(length, fallDistance);
        if (damage > 0 && survival.damage(static_cast<float>(damage), inventory)) {
            soundManager.playGlobalSound(MobSound::PlayerHurt);
        }
    };
'''

OLD_FIRE = "    FireManager fires;               // FIRE\n"

OLD_LANDING = '''            const float landingDistance = player.takeLandingDistance();
            if (landingDistance > 3.0f) {
                const float fallDamage = landingDistance - 3.0f;
                if (survival.damage(fallDamage)) {
                    soundManager.playGlobalSound(
                        landingDistance >= 7.0f ? MobSound::PlayerLandBig
                                                : MobSound::PlayerLandSmall);
                }
            }
'''

NEW_LANDING = '''            float landingDistance = player.takeLandingDistance();
            float landingDamageScale = 1.0f;
            if (landingDistance > 0.0f) {   // DRIPSTONE_INTERACTION: the tip of a stalagmite
                const int feetX = static_cast<int>(std::floor(player.position().x));
                const int feetY = static_cast<int>(std::floor(player.position().y + 0.01f));
                const int feetZ = static_cast<int>(std::floor(player.position().z));
                for (int dy = 0; dy <= 1; ++dy) {
                    Block cell = Block::Air;
                    if (world.tryGetBlockAtWorld(feetX, feetY + dy, feetZ, cell)
                        && isStalagmiteTip(cell)) {
                        landingDistance += StalagmiteFallDistanceBonus;
                        landingDamageScale = StalagmiteDamageMultiplier;
                        break;
                    }
                }
            }
            if (landingDistance > 3.0f) {
                const float fallDamage = (landingDistance - 3.0f) * landingDamageScale;
                if (survival.damage(fallDamage)) {
                    soundManager.playGlobalSound(
                        landingDistance >= 7.0f ? MobSound::PlayerLandBig
                                                : MobSound::PlayerLandSmall);
                }
            }
'''

OLD_FARMING = '''        updateFarming(world,
                      static_cast<int>(std::floor(player.position().x)),
                      static_cast<int>(std::floor(player.position().y)),
                      static_cast<int>(std::floor(player.position().z)), deltaTime);
'''

NEW_FARMING = OLD_FARMING + '''        dripstone.update(world,   // DRIPSTONE_INTERACTION
                         static_cast<int>(std::floor(player.position().x)),
                         static_cast<int>(std::floor(player.position().y)),
                         static_cast<int>(std::floor(player.position().z)), deltaTime);
'''

SOUND_HPP_PUBLIC = '''    bool isAvailable() const { return audioDevice != 0; }
    // DRIPSTONE_INTERACTION: dripping water and landing stalactites. Positional like the mob
    // sounds. The files are optional: assets/audio/environment/dripstone/drip*.ogg and land*.ogg.
    void playDripstoneDrip(Vec3 source, Vec3 listener, float listenerYawDegrees, float gain = 1.0f);
    void playStalactiteLand(Vec3 source, Vec3 listener, float listenerYawDegrees, float gain = 1.0f);
'''

SOUND_HPP_MEMBERS = '''    std::array<SampleSet, static_cast<std::size_t>(MobSound::Count)> mobSamples;
    SampleSet dripSamples;            // DRIPSTONE_INTERACTION
    SampleSet stalactiteLandSamples;
'''

SOUND_HPP_METHODS = '''    void startMobVoice(MobSound sound, float left, float right);
    void loadDripstoneSounds(const std::filesystem::path& audioDirectory);   // DRIPSTONE_INTERACTION
    void playPositionalSet(SampleSet& sampleSet, float baseGain, Vec3 source, Vec3 listener,
                           float listenerYawDegrees, float gain);
'''

SOUND_CPP_CODE = '''
// ----- dripstone sounds (DRIPSTONE_INTERACTION) -----------------------------------------
//
// Optional files in assets/audio/environment/dripstone: drip*.ogg (a drop forms at a stalactite)
// and land*.ogg (a stalactite hits the ground). A missing folder or file is silent, not an error.
void SoundManager::loadDripstoneSounds(const std::filesystem::path& audioDirectory) {
    const std::filesystem::path directory = audioDirectory / "environment" / "dripstone";
    const auto load = [&](SampleSet& sampleSet, const char* prefix) {
        sampleSet.variants.clear();
        sampleSet.previousVariant = -1;
        std::vector<std::filesystem::path> files;
        std::error_code error;
        for (std::filesystem::directory_iterator it(directory, error), end; !error && it != end;
             it.increment(error)) {
            const std::string name = it->path().filename().string();
            if (it->path().extension() == ".ogg" && name.rfind(prefix, 0) == 0) {
                files.push_back(it->path());
            }
        }
        std::sort(files.begin(), files.end());
        for (const std::filesystem::path& path : files) {
            Sample sample;
            if (loadOgg(path, sample)) sampleSet.variants.push_back(std::move(sample));
            else std::cerr << "Warning: could not load sound '" << path.string() << "'\\n";
        }
    };
    load(dripSamples, "drip");
    load(stalactiteLandSamples, "land");
}

void SoundManager::playPositionalSet(SampleSet& sampleSet, float baseGain, Vec3 source,
                                     Vec3 listener, float listenerYawDegrees, float gain) {
    if (audioDevice == 0 || volume <= 0.0f || sampleSet.variants.empty()) return;
    const Vec3 delta = source - listener;
    const float distance = std::sqrt(dot(delta, delta));
    if (distance >= MobSoundRange) return;

    const float falloff = 1.0f - distance / MobSoundRange;
    const float level = gain * falloff * falloff;
    float pan = 0.0f;  // -1 = fully left, +1 = fully right
    if (distance > 0.5f) {
        const float yaw = listenerYawDegrees * 0.01745329251994329577f;
        const Vec3 right{-std::sin(yaw), 0.0f, std::cos(yaw)};  // same basis as Player
        pan = std::clamp(dot(delta, right) / distance, -1.0f, 1.0f);
    }
    const int selected = chooseSoundVariant(
        random, static_cast<int>(sampleSet.variants.size()), sampleSet.previousVariant);
    if (selected < 0) return;
    sampleSet.previousVariant = selected;
    const float base = volume * baseGain;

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
              base * level * (1.0f - 0.7f * std::max(0.0f, pan)),
              base * level * (1.0f - 0.7f * std::max(0.0f, -pan))};
    SDL_UnlockAudioDevice(audioDevice);
}

void SoundManager::playDripstoneDrip(Vec3 source, Vec3 listener, float listenerYawDegrees,
                                     float gain) {
    playPositionalSet(dripSamples, 0.7f, source, listener, listenerYawDegrees, gain);
}

void SoundManager::playStalactiteLand(Vec3 source, Vec3 listener, float listenerYawDegrees,
                                      float gain) {
    playPositionalSet(stalactiteLandSamples, 1.0f, source, listener, listenerYawDegrees, gain);
}
'''


class PatchError(Exception):
    pass


class Patch:
    def __init__(self, path):
        self.path = Path(path)
        self.text = self.path.read_text(encoding="utf-8")

    def replace(self, old, new, label):
        count = self.text.count(old)
        if count != 1:
            raise PatchError("%s: anchor '%s' found %d times (expected exactly 1)"
                             % (self.path.name, label, count))
        self.text = self.text.replace(old, new, 1)

    def write(self):
        backup = self.path.with_name(self.path.name + BACKUP_SUFFIX)
        if not backup.exists():
            shutil.copy2(self.path, backup)
        self.path.write_text(self.text, encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--revert", action="store_true")
    args = parser.parse_args()

    main_path = find("main.cpp", "updateFarming")
    hpp_path, cpp_path = find("SoundManager.hpp"), find("SoundManager.cpp")
    interaction = find("BlockInteraction.hpp")
    for label, path in (("main.cpp", main_path), ("SoundManager.hpp", hpp_path),
                        ("SoundManager.cpp", cpp_path), ("BlockInteraction.hpp", interaction)):
        if path is None:
            print("ERROR: %s not found - run from the project root" % label)
            return 1
    targets = [main_path, hpp_path, cpp_path]

    if args.revert:
        count = 0
        for path in targets:
            backup = path.with_name(path.name + BACKUP_SUFFIX)
            if backup.exists():
                shutil.copy2(backup, path)
                print("restored %s" % path)
                count += 1
        print("%d file(s) restored." % count)
        return 0

    game = Patch(main_path)
    hpp = Patch(hpp_path)
    cpp = Patch(cpp_path)
    if MARK in game.text and "playDripstoneDrip" in hpp.text:
        print("Already applied, nothing to do.")
        return 0
    if "DripstoneManager" not in interaction.read_text(encoding="utf-8"):
        print("ERROR: run apply_dripstone_interaction.py first.")
        return 1
    if "BlockInteraction.hpp" not in game.text:
        print("ERROR: main.cpp does not include BlockInteraction.hpp")
        return 1

    try:
        game.replace(OLD_FIRE, MAIN_SETUP, "FireManager line")
        game.replace(OLD_LANDING, NEW_LANDING, "fall damage")
        game.replace(OLD_FARMING, NEW_FARMING, "updateFarming call")
        hpp.replace("    bool isAvailable() const { return audioDevice != 0; }\n",
                    SOUND_HPP_PUBLIC, "isAvailable")
        hpp.replace("    std::array<SampleSet, static_cast<std::size_t>(MobSound::Count)> mobSamples;\n",
                    SOUND_HPP_MEMBERS, "mobSamples")
        hpp.replace("    void startMobVoice(MobSound sound, float left, float right);\n",
                    SOUND_HPP_METHODS, "startMobVoice")
        cpp.replace("    for (SampleSet& sampleSet : mobSamples) {\n"
                    "        sampleSet.variants.clear();\n"
                    "        sampleSet.previousVariant = -1;\n"
                    "    }\n"
                    "    voices.fill({});\n",
                    "    for (SampleSet& sampleSet : mobSamples) {\n"
                    "        sampleSet.variants.clear();\n"
                    "        sampleSet.previousVariant = -1;\n"
                    "    }\n"
                    "    dripSamples.variants.clear();   // DRIPSTONE_INTERACTION\n"
                    "    dripSamples.previousVariant = -1;\n"
                    "    stalactiteLandSamples.variants.clear();\n"
                    "    stalactiteLandSamples.previousVariant = -1;\n"
                    "    voices.fill({});\n",
                    "shutdown")
        cpp.replace("    if (anyLoaded) loadMobSounds(audioDirectory);\n",
                    "    if (anyLoaded) {\n"
                    "        loadMobSounds(audioDirectory);\n"
                    "        loadDripstoneSounds(audioDirectory);   // DRIPSTONE_INTERACTION\n"
                    "    }\n",
                    "loadSamples")
        cpp.text = cpp.text.rstrip("\n") + "\n" + SOUND_CPP_CODE
    except PatchError as error:
        print("ERROR: %s\nNothing was written." % error)
        return 1

    if args.dry_run:
        print("All patches apply cleanly. Nothing was written.")
        return 0

    for patch in (game, hpp, cpp):
        patch.write()
        print("patched %s" % patch.path)
    ok = (MARK in main_path.read_text(encoding="utf-8")
          and "playDripstoneDrip" in hpp_path.read_text(encoding="utf-8")
          and "loadDripstoneSounds" in cpp_path.read_text(encoding="utf-8"))
    if not ok:
        for path in targets:
            shutil.copy2(path.with_name(path.name + BACKUP_SUFFIX), path)
        print("ERROR: verification failed, backups restored")
        return 1
    print("Dripstone wiring applied.")
    print("Sounds (optional): put drip*.ogg and land*.ogg in assets/audio/environment/dripstone/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
