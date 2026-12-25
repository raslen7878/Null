#!/usr/bin/env python3
"""More atmospheric fog: it starts much closer (about 24% of the render distance by day,
12% at night instead of 55%), so distant terrain fades into the sky colour.
Tune FOG_START_DAY / FOG_START_NIGHT below, or edit the two constants in src/main.cpp.
Run from the project root. Backup: src/main.cpp.before_more_fog"""
import os, shutil

FOG_START_DAY = 0.24     # fraction of the render distance where fog begins (daytime)
FOG_START_NIGHT = 0.12   # same at night (thicker, darker)

path = "src/main.cpp"
text = open(path, encoding="utf-8").read()
old = "            const float fogNear = underwater ? 1.0f : renderDistance * 0.55f;\n"
new = ("            // MORE_FOG: fog begins close to the player and is thicker at night.\n"
       "            constexpr float FogStartDay = %sf;\n"
       "            constexpr float FogStartNight = %sf;\n"
       "            const float fogStartFraction = FogStartNight\n"
       "                + (FogStartDay - FogStartNight) * skyColors.day;\n"
       "            const float fogNear = underwater ? 1.0f : renderDistance * fogStartFraction;\n"
       % (FOG_START_DAY, FOG_START_NIGHT))
if "MORE_FOG" in text:
    print("already applied")
else:
    assert text.count(old) == 1, "fog line not found in src/main.cpp"
    if not os.path.exists(path + ".before_more_fog"):
        shutil.copyfile(path, path + ".before_more_fog")
    open(path, "w", encoding="utf-8").write(text.replace(old, new, 1))
    print("OK: fog starts at %.0f%% (day) / %.0f%% (night) of the render distance"
          % (FOG_START_DAY * 100, FOG_START_NIGHT * 100))
