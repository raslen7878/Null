#!/usr/bin/env python3
"""apply_weather_sound.py - صوت المطر المتواصل وصوت الرعد (متأخر حسب بُعد البرق).

يحتاج أن يكون apply_thunder.py مطبّقًا قبله.
الملفات المطلوبة (اختيارية - بدونها لا يصدر صوت ولا يحدث خطأ):
    assets/audio/ambient/weather/rain1.ogg ... rain4.ogg
    assets/audio/ambient/weather/thunder1.ogg ... thunder3.ogg

الاستخدام (من مجلد المشروع):
    python3 apply_weather_sound.py
أو مع مسارات:
    python3 apply_weather_sound.py src/main.cpp src/SoundManager.cpp src/SoundManager.hpp
"""
import shutil
import sys
from pathlib import Path

args = sys.argv[1:]
main_path = Path(args[0]) if len(args) > 0 else Path("src/main.cpp")
cpp_path = Path(args[1]) if len(args) > 1 else Path("src/SoundManager.cpp")
hpp_path = Path(args[2]) if len(args) > 2 else Path("src/SoundManager.hpp")

for path in (main_path, cpp_path, hpp_path):
    if not path.exists():
        sys.exit(f"لم أجد الملف: {path}")

main_text = main_path.read_text(encoding="utf-8")
cpp_text = cpp_path.read_text(encoding="utf-8")
hpp_text = hpp_path.read_text(encoding="utf-8")

if "THUNDERSTORM" not in main_text:
    sys.exit("طبّق apply_thunder.py أولًا.")
if "WEATHER_SOUND" in main_text or "WEATHER_SOUND" in cpp_text or "WEATHER_SOUND" in hpp_text:
    sys.exit("صوت الطقس مضاف من قبل. لا شيء لفعله.")


def replace_once(source, old, new, label):
    count = source.count(old)
    if count != 1:
        sys.exit(f"فشل: المرساة '{label}' ظهرت {count} مرة (المتوقع 1). لم أعدّل شيئًا.")
    return source.replace(old, new, 1)


# ---------------------------------------------------------------- SoundManager.hpp
hpp_text = replace_once(
    hpp_text,
    "  private:\n    struct Sample {",
    """    // WEATHER_SOUND: rain loop (assets/audio/ambient/weather/rain*.ogg) and thunder
    // (thunder*.ogg). Both are non-positional; main.cpp sets the gain from the distance.
    void playRain(float gain = 0.5f);
    bool rainNeedsNext(); // true when no rain clip is playing (or the current one is ending)
    void playThunder(float gain = 1.0f);

  private:
    struct Sample {""",
    "hpp public section",
)
hpp_text = replace_once(
    hpp_text,
    "    SampleSet dripSamples;            // DRIPSTONE_INTERACTION\n",
    "    SampleSet dripSamples;            // DRIPSTONE_INTERACTION\n"
    "    SampleSet rainSamples;            // WEATHER_SOUND\n"
    "    SampleSet thunderSamples;         // WEATHER_SOUND\n",
    "hpp sample sets",
)
hpp_text = replace_once(
    hpp_text,
    "    void loadDripstoneSounds(const std::filesystem::path& audioDirectory); // DRIPSTONE_INTERACTION\n",
    "    void loadDripstoneSounds(const std::filesystem::path& audioDirectory); // DRIPSTONE_INTERACTION\n"
    "    void loadWeatherSounds(const std::filesystem::path& audioDirectory);   // WEATHER_SOUND\n",
    "hpp loader declaration",
)

# ---------------------------------------------------------------- SoundManager.cpp
cpp_text = replace_once(
    cpp_text,
    "    dripSamples.previousVariant = -1;\n",
    "    dripSamples.previousVariant = -1;\n"
    "    rainSamples.variants.clear(); // WEATHER_SOUND\n"
    "    rainSamples.previousVariant = -1;\n"
    "    thunderSamples.variants.clear();\n"
    "    thunderSamples.previousVariant = -1;\n",
    "cpp shutdown",
)
cpp_text = replace_once(
    cpp_text,
    "        loadDripstoneSounds(audioDirectory); // DRIPSTONE_INTERACTION\n",
    "        loadDripstoneSounds(audioDirectory); // DRIPSTONE_INTERACTION\n"
    "        loadWeatherSounds(audioDirectory);   // WEATHER_SOUND\n",
    "cpp loadSamples",
)
cpp_text = cpp_text.rstrip("\n") + """

// WEATHER_SOUND: assets/audio/ambient/weather/rain1-4.ogg and thunder1-3.ogg
void SoundManager::loadWeatherSounds(const std::filesystem::path& audioDirectory) {
    const std::filesystem::path directory = audioDirectory / "ambient" / "weather";
    const auto load = [&](SampleSet& sampleSet, const char* prefix) {
        sampleSet.variants.clear();
        sampleSet.previousVariant = -1;
        std::vector<std::filesystem::path> files;
        std::error_code error;
        for (std::filesystem::directory_iterator it(directory, error), end; !error && it != end;
             it.increment(error)) {
            const std::string name = it->path().filename().string();
            if (it->path().extension() == ".ogg" && name.rfind(prefix, 0) == 0)
                files.push_back(it->path());
        }
        std::sort(files.begin(), files.end());
        for (const std::filesystem::path& path : files) {
            Sample sample;
            if (loadOgg(path, sample))
                sampleSet.variants.push_back(std::move(sample));
            else
                std::cerr << "Warning: could not load sound '" << path.string() << "'\\n";
        }
    };
    load(rainSamples, "rain");
    load(thunderSamples, "thunder");
}

void SoundManager::playRain(float gain) {
    playSampleSet(rainSamples, gain);
}

void SoundManager::playThunder(float gain) {
    playSampleSet(thunderSamples, gain);
}

bool SoundManager::rainNeedsNext() {
    if (audioDevice == 0 || volume <= 0.0f || rainSamples.variants.empty())
        return false;
    bool needsNext = true;
    SDL_LockAudioDevice(audioDevice);
    for (const Voice& voice : voices) {
        if (voice.sample == nullptr)
            continue;
        for (const Sample& rain : rainSamples.variants) {
            if (voice.sample != &rain)
                continue;
            const std::size_t frames = rain.stereoPcm.size() / 2;
            if (voice.frame * 10 < frames * 9) // still before the last 10% of the clip
                needsNext = false;
        }
    }
    SDL_UnlockAudioDevice(audioDevice);
    return needsNext;
}
"""

# ---------------------------------------------------------------- main.cpp
main_text = replace_once(
    main_text,
    "                static float lightningTimer = 10.0f;\n",
    "                static float lightningTimer = 10.0f;\n"
    "                static float pendingThunder = -1.0f; // WEATHER_SOUND: seconds until thunder\n"
    "                static float pendingThunderGain = 1.0f;\n",
    "lightningTimer",
)

SOUND_BLOCK = """                worldLightningFlash = std::max(0.0f, worldLightningFlash - deltaTime * 2.4f);
                // WEATHER_SOUND: delayed thunder, then a rain loop in warm biomes.
                if (pendingThunder >= 0.0f) {
                    pendingThunder -= deltaTime;
                    if (pendingThunder < 0.0f) {
                        soundManager.playThunder(pendingThunderGain);
                        pendingThunder = -1.0f;
                    }
                }
                {
                    const int soundX = static_cast<int>(std::floor(eye.x));
                    const int soundZ = static_cast<int>(std::floor(eye.z));
                    if (worldWeatherIntensity > 0.1f && !stormCold(soundX, soundZ) &&
                        soundManager.rainNeedsNext()) {
                        const int soundY = static_cast<int>(std::floor(eye.y));
                        bool sheltered = false; // a roof or leaves above muffles the rain
                        for (int up = 1; up < 24 && !sheltered; ++up)
                            sheltered = isSolidAt(soundX, soundY + up, soundZ);
                        soundManager.playRain(worldWeatherIntensity * (sheltered ? 0.3f : 0.7f));
                    }
                }
"""
main_text = replace_once(
    main_text,
    "                worldLightningFlash = std::max(0.0f, worldLightningFlash - deltaTime * 2.4f);\n",
    SOUND_BLOCK,
    "flash decay line",
)

main_text = replace_once(
    main_text,
    "0.55f + 0.45f * nearness);\n",
    "0.55f + 0.45f * nearness);\n"
    "                            // WEATHER_SOUND: sound travels slower than light.\n"
    "                            pendingThunder = distance / 40.0f + 0.05f;\n"
    "                            pendingThunderGain = 0.6f + 0.4f * nearness;\n",
    "strike flash",
)

for path, new_text in ((main_path, main_text), (cpp_path, cpp_text), (hpp_path, hpp_text)):
    backup = path.with_name(path.name + ".before_weather_sound")
    if not backup.exists():
        shutil.copy2(path, backup)
    path.write_text(new_text, encoding="utf-8")

print("تم: أضفت صوت المطر والرعد.")
print("ضع الملفات في assets/audio/ambient/weather/ :")
print("  rain1.ogg ... rain4.ogg  و  thunder1.ogg ... thunder3.ogg")
