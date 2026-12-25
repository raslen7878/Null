#!/usr/bin/env python3
"""Rain and thunder colours like Minecraft (WeatherAttributes.java):
  rain:    sky colour blends 75% to grey (60% as bright); fog colour x (0.5, 0.5, 0.6)
  thunder: sky colour blends 94% to grey (24% as bright); fog colour x (0.25, 0.25, 0.3)
(replaces the old fixed "overcast" blend and the thunder darkening; the lightning flash stays)

Run from the project root:  python3 apply_weather_colors.py          (apply)
                            python3 apply_weather_colors.py --undo   (restore)
"""
import shutil
import sys
from pathlib import Path

found = list(Path("src").rglob("main.cpp"))
if len(found) != 1:
    sys.exit("Run from the project root (src/main.cpp not found).")
path = found[0]
backup = Path(str(path) + ".before_weather_colors")

if "--undo" in sys.argv:
    if backup.is_file():
        shutil.move(backup, path)
        path.touch()
        print("restored", path)
    sys.exit()

text = path.read_text(encoding="utf-8")
if "WEATHER_VANILLA" in text:
    sys.exit("Already applied.")

EDITS = [
    ("            const float stormCover = worldWeatherIntensity * 0.32f;\n"
     "            constexpr float OvercastSky[3] = {0.58f, 0.63f, 0.69f};\n"
     "            for (int i = 0; i < 3; ++i) {\n"
     "                skyColors.zenith[i] += (OvercastSky[i] - skyColors.zenith[i]) * stormCover;\n"
     "                skyColors.horizon[i] += (OvercastSky[i] - skyColors.horizon[i]) * stormCover;\n"
     "            }\n",
     """            // WEATHER_VANILLA: Minecraft counts the rain without the thunder, then the thunder.
            const float rainOnly = std::max(0.0f, worldWeatherIntensity - worldThunderIntensity);
            const auto blendToGrey = [](float* color, float brightness, float amount) {
                const float grey =
                    (color[0] * 0.3f + color[1] * 0.59f + color[2] * 0.11f) * brightness;
                for (int i = 0; i < 3; ++i)
                    color[i] += (grey - color[i]) * amount;
            };
            blendToGrey(skyColors.zenith, 0.6f, 0.75f * rainOnly);
            skyColors.horizon[0] *= 1.0f - 0.5f * rainOnly;
            skyColors.horizon[1] *= 1.0f - 0.5f * rainOnly;
            skyColors.horizon[2] *= 1.0f - 0.4f * rainOnly;
"""),
    ("                const float stormDarkness = worldThunderIntensity * 0.45f;\n"
     "                for (int i = 0; i < 3; ++i) {\n"
     "                    skyColors.zenith[i] *= 1.0f - stormDarkness;\n"
     "                    skyColors.horizon[i] *= 1.0f - stormDarkness * 0.8f;\n"
     "                }\n",
     "                blendToGrey(skyColors.zenith, 0.24f, 0.94f * worldThunderIntensity);\n"
     "                skyColors.horizon[0] *= 1.0f - 0.75f * worldThunderIntensity;\n"
     "                skyColors.horizon[1] *= 1.0f - 0.75f * worldThunderIntensity;\n"
     "                skyColors.horizon[2] *= 1.0f - 0.70f * worldThunderIntensity;\n"),
]
for old, new in EDITS:
    if text.count(old) != 1:
        sys.exit(f"Code not found ({old[:60]!r}). Nothing was changed.")
    text = text.replace(old, new)
shutil.copy2(path, backup)
path.write_text(text, encoding="utf-8")
print("patched", path)
