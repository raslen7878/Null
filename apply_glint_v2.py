#!/usr/bin/env python3
"""
apply_glint_v2.py

Makes the enchantment glint look like the game's: instead of thin streaks that appear only
where the glint texture is bright (which on your 128x128 texture is almost nowhere), the
whole glint texture is ADDED over the item, one glint texel per item pixel, turned by
10 degrees and scrolling like the game (periods 27.5 s and 7.5 s).

Changes:
  src/InventoryUI.cpp   fragment shader + additive blending for glint batches;
                        armor icons use enchanted_glint_item.png (the game does the same)
  src/HandRenderer.hpp  the held item uses the same shader maths + additive blending

Tune the strength with the constant GLINT_STRENGTH (0.8) in both shaders.

Usage (folder that contains src/):  python apply_glint_v2.py [path/to/src] [--dry-run]
Backups: *.bak_glint_v2. Safe to run twice.
"""
import shutil
import sys
from pathlib import Path

MARKER = "ENCHANT_GLINT_V2"


def replace_once(text, old, new, label):
    count = text.count(old)
    if count != 1:
        raise SystemExit(f"[FAIL] {label}: expected 1 match, found {count}")
    return text.replace(old, new, 1)


def glsl(texture, out_name, indent="        "):
    lines = f"""// ENCHANT_GLINT_V2: like the game, the whole glint texture is added over the item,
// one glint texel per item pixel, turned by 10 degrees and slowly scrolling.
vec2 itemPixel = uv * vec2(textureSize({texture[0]}, 0));
vec2 glintUv = itemPixel / 128.0;
glintUv = vec2(0.98480775 * glintUv.x - 0.17364818 * glintUv.y,
               0.17364818 * glintUv.x + 0.98480775 * glintUv.y);
float glintTicks = glintTime * 4000.0;
glintUv += vec2(-mod(glintTicks, 110000.0) / 110000.0, mod(glintTicks, 30000.0) / 30000.0);
vec3 pattern = texture({texture[1]}, fract(glintUv)).rgb;
const float GLINT_STRENGTH = 0.8;
""".splitlines()
    return "".join(indent + line + "\n" for line in lines)


# --------------------------------------------------------------------------- InventoryUI.cpp
def patch_ui(text):
    if MARKER in text:
        return text
    old_shader = (
        "        vec2 glintUv = fract(gl_FragCoord.xy / 64.0\n"
        "            + vec2(glintTime * 0.035, -glintTime * 0.025));\n"
        "        vec3 pattern = texture(glint, glintUv).rgb;\n"
        "        float brightness = dot(pattern, vec3(0.299, 0.587, 0.114));\n"
        "        float shine = smoothstep(0.22, 0.62, brightness);\n"
        "        outputColor = vec4(0.62, 0.42, 0.96, base.a * shine * 0.72);\n")
    new_shader = glsl(("atlas", "glint"), "outputColor") \
        + "        outputColor = vec4(pattern, base.a * GLINT_STRENGTH);\n"
    text = replace_once(text, old_shader, new_shader, "InventoryUI fragment shader")
    text = replace_once(
        text,
        "    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);\n"
        "    glUseProgram(program);\n"
        "    glUniform2f(glGetUniformLocation(program, \"viewport\"),\n",
        "    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);\n"
        "    if (glintTexture != 0) glBlendFunc(GL_SRC_ALPHA, GL_ONE);   // ENCHANT_GLINT_V2: additive\n"
        "    glUseProgram(program);\n"
        "    glUniform2f(glGetUniformLocation(program, \"viewport\"),\n",
        "InventoryUI flush blending")
    return replace_once(
        text,
        "    if (enchanted && assets->enchantedGlintArmor != 0) {\n"
        "        addGlintQuad(x, y, size, texture, assets->enchantedGlintArmor,\n",
        "    if (enchanted && assets->enchantedGlintItem != 0) {   // ENCHANT_GLINT_V2: icons use the item glint\n"
        "        addGlintQuad(x, y, size, texture, assets->enchantedGlintItem,\n",
        "armor icon glint")


# --------------------------------------------------------------------------- HandRenderer.hpp
def patch_hand(text):
    if MARKER in text:
        return text
    old_shader = (
        "        vec2 glintUv = fract(gl_FragCoord.xy / 64.0\n"
        "            + vec2(glintTime * 0.035, -glintTime * 0.025));\n"
        "        vec3 pattern = texture(glintTex, glintUv).rgb;\n"
        "        float brightness = dot(pattern, vec3(0.299, 0.587, 0.114));\n"
        "        float shine = smoothstep(0.22, 0.62, brightness);\n"
        "        fragmentColor = vec4(0.62, 0.42, 0.96, shine * 0.72);\n")
    new_shader = glsl(("tex", "glintTex"), "fragmentColor") \
        + "        fragmentColor = vec4(pattern, GLINT_STRENGTH);\n"
    text = replace_once(text, old_shader, new_shader, "HandRenderer fragment shader")
    return replace_once(
        text,
        "            glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);\n"
        "            glDepthFunc(GL_LEQUAL);\n",
        "            glBlendFunc(GL_SRC_ALPHA, GL_ONE);   // ENCHANT_GLINT_V2: additive\n"
        "            glDepthFunc(GL_LEQUAL);\n",
        "HandRenderer blending")


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    dry = "--dry-run" in sys.argv
    src = Path(args[0]) if args else Path("src")
    jobs = [("InventoryUI.cpp", patch_ui), ("HandRenderer.hpp", patch_hand)]
    results = {}
    for name, fn in jobs:
        path = src / name
        if not path.is_file():
            raise SystemExit(f"[FAIL] not found: {path}")
        original = path.read_text(encoding="utf-8")
        patched = fn(original)               # raises before anything is written
        if patched == original:
            print(f"[skip] {name}: already patched")
        else:
            results[path] = (original, patched)
    for path, (original, patched) in results.items():
        if dry:
            print(f"[dry-run] {path.name}: OK")
            continue
        shutil.copyfile(path, str(path) + ".bak_glint_v2")
        path.write_text(patched, encoding="utf-8")
        print(f"[ok] patched {path}")
    if results and not dry:
        print("Done. Rebuild; the glint now follows the game's look.")


if __name__ == "__main__":
    main()
