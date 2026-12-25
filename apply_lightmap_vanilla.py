#!/usr/bin/env python3
"""Block light like Minecraft's lightmap.fsh:
 * the full curve  level / (4 - 3 * level)  (a torch makes a pool of light, not a soft glow)
 * the warm tint #FFD88C (the game used a redder orange)
 * ambient light 0.039 (#0A0A0A, the overworld's ambient_light_color)
 * the "brightness" option (notGamma), 0 = off; Minecraft's default "Moody" is 0.5.
Edit LightmapBrightness / BlockLightFactor in the shader afterwards if you want more or less.

Run from the project root:  python3 apply_lightmap_vanilla.py          (apply)
                            python3 apply_lightmap_vanilla.py --undo   (restore)
"""
import shutil
import sys
from pathlib import Path

found = list(Path("src").rglob("main.cpp"))
if len(found) != 1:
    sys.exit("Run from the project root (src/main.cpp not found).")
path = found[0]
backup = Path(str(path) + ".before_lightmap_vanilla")

if "--undo" in sys.argv:
    if backup.is_file():
        shutil.move(backup, path)
        path.touch()
        print("restored", path)
    sys.exit()

text = path.read_text(encoding="utf-8")
if "LIGHTMAP_VANILLA" in text:
    sys.exit("Already applied.")

EDITS = [
    ("    float blockBrightness = mix(blockLevel, blockCurve, 0.18) * 0.62;\n",
     "    // LIGHTMAP_VANILLA: Minecraft's full curve for block light (no face shading is mixed in)\n"
     "    const float BlockLightFactor = 1.0;\n"
     "    float blockBrightness = blockCurve * BlockLightFactor;\n"),
    ("    vec3 blockTint = mix(vec3(1.0, 0.58, 0.30), vec3(1.0),\n",
     "    vec3 blockTint = mix(vec3(1.0, 0.847, 0.549), vec3(1.0), // #FFD88C\n"),
    ("    vec3 lightColor = vec3(0.025, 0.030, 0.045)\n",
     "    vec3 lightColor = vec3(0.039)\n"),
    ("    lightColor = clamp(lightColor, vec3(0.025), vec3(1.0));\n",
     "    lightColor = clamp(lightColor, vec3(0.025), vec3(1.0));\n"
     "    // LIGHTMAP_VANILLA: Minecraft's brightness option (0 = off, 0.5 = Moody)\n"
     "    const float LightmapBrightness = 0.0;\n"
     "    {\n"
     "        float biggest = max(max(lightColor.r, lightColor.g), lightColor.b);\n"
     "        float inverted = 1.0 - biggest;\n"
     "        float scaled = 1.0 - inverted * inverted * inverted * inverted;\n"
     "        vec3 notGamma = lightColor * (scaled / max(biggest, 0.0001));\n"
     "        lightColor = mix(lightColor, notGamma, LightmapBrightness);\n"
     "    }\n"),
]
for old, new in EDITS:
    if text.count(old) != 1:
        sys.exit(f"Shader code not found ({old[:50]!r}). Nothing was changed.")
    text = text.replace(old, new)
shutil.copy2(path, backup)
path.write_text(text, encoding="utf-8")
print("patched", path)
