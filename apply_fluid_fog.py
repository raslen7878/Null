#!/usr/bin/env python3
"""Underwater and lava fog like Minecraft's WaterFogEnvironment / LavaFogEnvironment.

 * Underwater: fog starts at -8 and ends at 96 blocks times the "water vision", which grows while
   you stay under water (about 0.25 at first, 1.0 after 30 seconds).
 * Lava: colour #991900, fog from 0.25 to 1 block (0 to 5 blocks with fire resistance).

Needs apply_vanilla_fog.py first.
Run from the project root:  python3 apply_fluid_fog.py          (apply)
                            python3 apply_fluid_fog.py --undo   (restore)
"""
import shutil
import sys
from pathlib import Path

found = list(Path("src").rglob("main.cpp"))
if len(found) != 1:
    sys.exit("Run from the project root (src/main.cpp not found).")
path = found[0]
backup = Path(str(path) + ".before_fluid_fog")

if "--undo" in sys.argv:
    if backup.is_file():
        shutil.move(backup, path)
        path.touch()
        print("restored", path)
    sys.exit()

text = path.read_text(encoding="utf-8")
if "FLUID_FOG" in text:
    sys.exit("Already applied.")
if "VANILLA_FOG" not in text:
    sys.exit("Apply apply_vanilla_fog.py first.")

EDITS = [
    ("            const float waterLight = std::max(lighting.brightness, 0.30f);\n",
     """            // FLUID_FOG: lava around the eyes, and how well the player sees under water
            bool eyeInLava = false;
            {
                Block lavaEye = Block::Air;
                eyeInLava = world.tryGetBlockAtWorld(static_cast<int>(std::floor(viewEye.x)),
                                                     static_cast<int>(std::floor(viewEye.y)),
                                                     static_cast<int>(std::floor(viewEye.z)),
                                                     lavaEye) &&
                            isAnyLava(lavaEye);
            }
            static float waterVisionSeconds = 0.0f;
            waterVisionSeconds = underwater ? waterVisionSeconds + deltaTime : 0.0f;
            float waterVision = 1.0f;
            {
                const float ticks = waterVisionSeconds * 20.0f;
                if (ticks < 600.0f) {
                    const float early = std::clamp(ticks / 100.0f, 0.0f, 1.0f);
                    const float late =
                        ticks < 100.0f ? 0.0f : std::clamp((ticks - 100.0f) / 500.0f, 0.0f, 1.0f);
                    waterVision = early * 0.6f + late * 0.4f;
                }
            }
            const float waterLight = std::max(lighting.brightness, 0.30f);
"""),
    ("            if (underwater) {\n                glClearColor(underwaterFog[0], underwaterFog[1], underwaterFog[2], 1.0f);\n",
     "            if (eyeInLava) {\n                glClearColor(0.6f, 0.098f, 0.0f, 1.0f); // FLUID_FOG: #991900\n"
     "            } else if (underwater) {\n                glClearColor(underwaterFog[0], underwaterFog[1], underwaterFog[2], 1.0f);\n"),
    ("                        underwater ? underwaterFog[0] : skyColors.horizon[0],\n"
     "                        underwater ? underwaterFog[1] : skyColors.horizon[1],\n"
     "                        underwater ? underwaterFog[2] : skyColors.horizon[2]);\n",
     "                        eyeInLava ? 0.6f : (underwater ? underwaterFog[0] : skyColors.horizon[0]),\n"
     "                        eyeInLava ? 0.098f : (underwater ? underwaterFog[1] : skyColors.horizon[1]),\n"
     "                        eyeInLava ? 0.0f : (underwater ? underwaterFog[2] : skyColors.horizon[2]));\n"),
    ("            const float fogNear = underwater ? 1.0f : fogEndPoint - fogSpan;\n"
     "            const float fogFar = underwater ? 28.0f : fogEndPoint;\n",
     "            float fogNear = fogEndPoint - fogSpan;\n"
     "            float fogFar = fogEndPoint;\n"
     "            if (eyeInLava) { // FLUID_FOG\n"
     "                fogNear = statusEffects.fireImmune() ? 0.0f : 0.25f;\n"
     "                fogFar = statusEffects.fireImmune() ? 5.0f : 1.0f;\n"
     "            } else if (underwater) {\n"
     "                fogNear = -8.0f;\n"
     "                fogFar = 96.0f * std::max(0.25f, waterVision);\n"
     "            }\n"),
]
for old, new in EDITS:
    if text.count(old) != 1:
        sys.exit(f"Code not found ({old[:60]!r}). Nothing was changed.")
    text = text.replace(old, new)
shutil.copy2(path, backup)
path.write_text(text, encoding="utf-8")
print("patched", path)
