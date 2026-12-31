#!/usr/bin/env python3
"""Block particles are lit by the place they are in (sky light, torches, night vision).
Run once from the project root, after apply_particles_mc.py."""
import sys
from pathlib import Path

files = {}


def sub(path, old, new):
    text = files.get(path) or Path(path).read_text(encoding="utf-8")
    if text.count(old) != 1:
        sys.exit(f"{path}: expected text once ({old.strip()[:50]!r}); nothing changed")
    files[path] = text.replace(old, new)


H, C = "src/BlockBreakParticles.hpp", "src/BlockBreakParticles.cpp"
if "setLightSampler" in Path(H).read_text(encoding="utf-8"):
    sys.exit("already applied")

sub(H, "    using SpawnHandler = std::function<bool(BlockBreakParticle)>;\n",
    "    // PARTICLE_LIGHT: brightness (0..1) of a position; without it pieces are full bright\n"
    "    void setLightSampler(std::function<float(Vec3)> sampler) {\n"
    "        lightSampler = std::move(sampler);\n"
    "    }\n"
    "    using SpawnHandler = std::function<bool(BlockBreakParticle)>;\n")
sub(H, "    SpawnHandler spawnHandler;\n",
    "    SpawnHandler spawnHandler;\n    std::function<float(Vec3)> lightSampler; // PARTICLE_LIGHT\n")
sub(C, "        for (int index : triangleOrder) {\n",
    "        const float light = lightSampler ? lightSampler(particle.position) : 1.0f;\n"
    "        for (int index : triangleOrder) {\n")
sub(C, "particle.itemTile >= 0 ? 1.0f : particleShade,",
    "(particle.itemTile >= 0 ? 1.0f : particleShade) * light,")

sub("src/World.hpp", "    // LIGHT_ENGINE: 15-level sky and block light, kept per chunk (main thread only).\n",
    "  public:\n"
    "    // PARTICLE_LIGHT: light levels 0..15 of a block cell (main thread only)\n"
    "    int skyLightAt(int x, int y, int z) const { return lightEngine.skyLight(x, y, z); }\n"
    "    int blockLightAt(int x, int y, int z) const { return lightEngine.blockLight(x, y, z); }\n\n"
    "  private:\n"
    "    // LIGHT_ENGINE: 15-level sky and block light, kept per chunk (main thread only).\n")
# the engine's getters are not const
sub("src/World.hpp", "    LightEngine lightEngine{\n", "    mutable LightEngine lightEngine{\n")

sub("src/main.cpp", "            particleEngine.draw(projection, view, textureAtlas, uiAtlas);\n",
    """            {   // PARTICLE_LIGHT: the same light curves as the terrain shader
                const float seeing = std::max(nightVision ? 1.0f : 0.0f,
                                              statusEffects.nightVisionScale());
                breakParticles.setLightSampler([&world, atmosphereDaylight, seeing](Vec3 p) {
                    const int x = static_cast<int>(std::floor(p.x));
                    const int y = static_cast<int>(std::floor(p.y));
                    const int z = static_cast<int>(std::floor(p.z));
                    // a stairs or slab cell holds no light: look one block higher too
                    const float sky = static_cast<float>(std::max(
                        world.skyLightAt(x, y, z), world.skyLightAt(x, y + 1, z))) / 15.0f;
                    const float block = static_cast<float>(std::max(
                        world.blockLightAt(x, y, z), world.blockLightAt(x, y + 1, z))) / 15.0f;
                    const float level = std::clamp(atmosphereDaylight * sky, 0.0f, 1.0f);
                    const float curve = level / std::max(0.25f, 4.0f - 3.0f * level);
                    const float lit = std::min(1.0f, 0.039f + level + (curve - level) * 0.22f +
                                                         block / std::max(0.25f, 4.0f - 3.0f * block));
                    return lit + (std::max(lit, 0.9f) - lit) * std::min(seeing, 1.0f);
                });
            }
            particleEngine.draw(projection, view, textureAtlas, uiAtlas);
""")

for path, text in files.items():
    Path(path).write_text(text, encoding="utf-8")
print("done:", ", ".join(files))
