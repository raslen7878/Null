#!/usr/bin/env python3
"""REDSTONE_WITCH_POTION_V3: flattens the colours of the potion in the witch's hand to 8 clean colours
(the icon's dithering turns into noise on cubes this small). Needs apply_witch_potion_v2.py first.
Run from the project root.   Options: --dry-run   (backup: WitchModel.cpp.before_v3)"""
import shutil, sys
from pathlib import Path

MARK = "REDSTONE_WITCH_POTION_V3"
DRY = "--dry-run" in sys.argv
FUNC = r'''// REDSTONE_WITCH_POTION_V3: the icon has many close shades (dither, outline). Cubes this small turn
// that into noise, so the colours are merged into a few flat ones (k-means, PaletteColors of them).
constexpr int PaletteColors = 8;
void simplifyColours(std::vector<Voxel>& voxels) {
    const int n = static_cast<int>(voxels.size());
    if (n <= PaletteColors)
        return;
    float centre[PaletteColors][3];
    float mean[3] = {0.0f, 0.0f, 0.0f};
    for (const Voxel& v : voxels)
        for (int c = 0; c < 3; ++c)
            mean[c] += static_cast<float>(v.rgba[c]) / static_cast<float>(n);
    const auto distance = [&](const Voxel& v, const float* p) {
        float sum = 0.0f;
        for (int c = 0; c < 3; ++c) {
            const float d = static_cast<float>(v.rgba[c]) - p[c];
            sum += d * d;
        }
        return sum;
    };
    // farthest-point start: deterministic and spreads the centres over the different colours
    for (int k = 0; k < PaletteColors; ++k) {
        int best = 0;
        float bestDistance = -1.0f;
        for (int i = 0; i < n; ++i) {
            float nearest = distance(voxels[i], mean);
            for (int j = 0; j < k; ++j)
                nearest = std::min(nearest, distance(voxels[i], centre[j]));
            if (k == 0)
                nearest = -nearest; // the first centre is the colour closest to the average
            if (nearest > bestDistance) {
                bestDistance = nearest;
                best = i;
            }
        }
        for (int c = 0; c < 3; ++c)
            centre[k][c] = static_cast<float>(voxels[best].rgba[c]);
    }
    std::vector<int> owner(static_cast<std::size_t>(n), 0);
    for (int pass = 0; pass < 12; ++pass) {
        float sum[PaletteColors][3] = {};
        int count[PaletteColors] = {};
        for (int i = 0; i < n; ++i) {
            int best = 0;
            float bestDistance = distance(voxels[i], centre[0]);
            for (int k = 1; k < PaletteColors; ++k) {
                const float d = distance(voxels[i], centre[k]);
                if (d < bestDistance) {
                    bestDistance = d;
                    best = k;
                }
            }
            owner[i] = best;
            ++count[best];
            for (int c = 0; c < 3; ++c)
                sum[best][c] += static_cast<float>(voxels[i].rgba[c]);
        }
        for (int k = 0; k < PaletteColors; ++k)
            if (count[k] > 0)
                for (int c = 0; c < 3; ++c)
                    centre[k][c] = sum[k][c] / static_cast<float>(count[k]);
    }
    for (int i = 0; i < n; ++i)
        for (int c = 0; c < 3; ++c)
            voxels[i].rgba[c] = static_cast<unsigned char>(centre[owner[i]][c] + 0.5f);
}

'''

def stop(msg):
    print(f"{MARK}: nothing changed. {msg}")
    sys.exit(1)

hits = list(Path(".").glob("src/**/witch/WitchModel.cpp"))
if len(hits) != 1:
    stop(f"expected one witch/WitchModel.cpp, found {len(hits)} (run from the project root).")
p = hits[0]
t = p.read_text()
if MARK in t:
    print(f"{MARK}: already applied.")
    sys.exit(0)
if "REDSTONE_WITCH_POTION_V2" not in t:
    stop("run apply_witch_potion_v2.py first.")

a = "bool loadPotionVoxels(const char* path, std::vector<Voxel>& out) {"
if t.count(a) != 1:
    stop(f"anchor 'loadPotionVoxels' found {t.count(a)} times (expected 1).")
t = t.replace(a, FUNC + a)
b = "    return !out.empty();\n}"
if t.count(b) != 1:
    stop(f"anchor 'return !out.empty()' found {t.count(b)} times (expected 1).")
t = t.replace(b, "    simplifyColours(out); // " + MARK + "\n" + b)
if "#include <algorithm>" not in t:
    t = t.replace("#include <array>", "#include <algorithm>\n#include <array>", 1)
if DRY:
    print("[dry-run] would patch", p)
    sys.exit(0)
shutil.copy(p, str(p) + ".before_v3")
p.write_text(t)
print(f"{MARK}: done. Backup: {p}.before_v3.  Next: cbuild.")
