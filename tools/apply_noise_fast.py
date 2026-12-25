#!/usr/bin/env python3
"""NOISE_FAST: faster perlin2 / perlin3 with exactly the same values.

seededHash(seed, x, y, z) is a chain of mix32 steps (seed, x, y, z). The corners of a noise
cell share the first steps of that chain, so perlin3 (8 corners) needs 14 mixes instead of
40 and perlin2 (4 corners) 10 instead of 20. The values are bit-for-bit the same, so no
world changes (no generator version needed). Speeds up columns and caves alike.

Usage: python3 tools/apply_noise_fast.py   (project root)
Idempotent; makes src/World.cpp.before_noise_fast first.
"""
import shutil
import sys
from pathlib import Path

CPP = Path("src/World.cpp")
BACKUP = Path("src/World.cpp.before_noise_fast")
MARK = "NOISE_FAST"

P2_START = "// Gradient (Perlin) noise, roughly in [-1, 1].\nfloat perlin2(std::uint64_t seed, float x, float z) {\n"
P2_END = "float grad3(std::uint32_t h, float x, float y, float z) {\n"
P3_START = "float perlin3(std::uint64_t seed, float x, float y, float z) {\n"
P3_END = "constexpr std::uint64_t OctaveStride"

NEW_P2 = """// NOISE_FAST: the steps of seededHash, split so that corners can share them.
inline std::uint32_t hashSeedStep(std::uint64_t seed) {
    std::uint32_t h = mix32(static_cast<std::uint32_t>(seed) + 0x9e3779b9U);
    return mix32(h ^ (static_cast<std::uint32_t>(seed >> 32U) + 0x7f4a7c15U));
}
inline std::uint32_t hashXStep(std::uint32_t h, int x) {
    return mix32(h ^ (static_cast<std::uint32_t>(x) * 0x8da6b343U));
}
inline std::uint32_t hashYStep(std::uint32_t h, int y) {
    return mix32(h ^ (static_cast<std::uint32_t>(y) * 0xd8163841U));
}
inline std::uint32_t hashZStep(std::uint32_t h, int z) {
    return mix32(h ^ (static_cast<std::uint32_t>(z) * 0xcb1ab31fU));
}

// Gradient (Perlin) noise, roughly in [-1, 1].
float perlin2(std::uint64_t seed, float x, float z) {
    const float fx = std::floor(x);
    const float fz = std::floor(z);
    const int ix = static_cast<int>(fx);
    const int iz = static_cast<int>(fz);
    const float tx = x - fx;
    const float tz = z - fz;
    const float u = fade(tx);
    const float v = fade(tz);
    // Same as seededHash(seed, ix + dx, 0, iz + dz), with the shared steps done once.
    const std::uint32_t seedStep = hashSeedStep(seed);
    const std::uint32_t row0 = hashYStep(hashXStep(seedStep, ix), 0);
    const std::uint32_t row1 = hashYStep(hashXStep(seedStep, ix + 1), 0);
    const float n00 = grad2(hashZStep(row0, iz), tx, tz);
    const float n10 = grad2(hashZStep(row1, iz), tx - 1.0f, tz);
    const float n01 = grad2(hashZStep(row0, iz + 1), tx, tz - 1.0f);
    const float n11 = grad2(hashZStep(row1, iz + 1), tx - 1.0f, tz - 1.0f);
    return lerp(lerp(n00, n10, u), lerp(n01, n11, u), v) * 1.4142f;
}

"""

NEW_P3 = """float perlin3(std::uint64_t seed, float x, float y, float z) {
    const float fx = std::floor(x);
    const float fy = std::floor(y);
    const float fz = std::floor(z);
    const int ix = static_cast<int>(fx);
    const int iy = static_cast<int>(fy);
    const int iz = static_cast<int>(fz);
    const float tx = x - fx;
    const float ty = y - fy;
    const float tz = z - fz;
    const float u = fade(tx);
    const float v = fade(ty);
    const float w = fade(tz);
    // NOISE_FAST: the corner hashes share their seed, x and y steps.
    const std::uint32_t seedStep = hashSeedStep(seed);
    const std::uint32_t atX[2] = {hashXStep(seedStep, ix), hashXStep(seedStep, ix + 1)};
    const std::uint32_t atXY[2][2] = {
        {hashYStep(atX[0], iy), hashYStep(atX[0], iy + 1)},
        {hashYStep(atX[1], iy), hashYStep(atX[1], iy + 1)}};
    const auto corner = [&](int dx, int dy, int dz) {
        return grad3(hashZStep(atXY[dx][dy], iz + dz),
                     tx - static_cast<float>(dx), ty - static_cast<float>(dy),
                     tz - static_cast<float>(dz));
    };
    const float x00 = lerp(corner(0, 0, 0), corner(1, 0, 0), u);
    const float x10 = lerp(corner(0, 1, 0), corner(1, 1, 0), u);
    const float x01 = lerp(corner(0, 0, 1), corner(1, 0, 1), u);
    const float x11 = lerp(corner(0, 1, 1), corner(1, 1, 1), u);
    return lerp(lerp(x00, x10, v), lerp(x01, x11, v), w);
}

"""


def main():
    if not CPP.exists():
        print("ERROR: run from the project root")
        return 1
    text = CPP.read_text()
    if MARK in text:
        print("Already applied, nothing to do.")
        return 0
    for anchor in (P2_START, P2_END, P3_START, P3_END):
        if text.count(anchor) != 1:
            print("ERROR: anchor not found exactly once:", anchor.strip()[:60])
            return 1
    p2a, p2b = text.index(P2_START), text.index(P2_END)
    p3a, p3b = text.index(P3_START), text.index(P3_END)
    if not (p2a < p2b < p3a < p3b):
        print("ERROR: anchors in an unexpected order")
        return 1
    if not BACKUP.exists():
        shutil.copy2(CPP, BACKUP)
        print("Backup:", BACKUP)
    new = text[:p2a] + NEW_P2 + text[p2b:p3a] + NEW_P3 + text[p3b:]
    CPP.write_text(new)
    if MARK not in CPP.read_text():
        shutil.copy2(BACKUP, CPP)
        print("ERROR: verification failed, backup restored")
        return 1
    print("Faster noise applied (identical values).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
