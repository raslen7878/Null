#!/usr/bin/env python3
"""Nether atmosphere: biome fog, lava fog and ambient particles.

Run from the project root (the folder that contains nether/ and tests/), after
apply_nether_warped.py (apply_nether_sound.py can be applied before or after):

    python3 apply_nether_fog.py            # apply
    python3 apply_nether_fog.py --restore  # undo, using the .before_nether_fog backups

What it adds
  Distance fog: everything fades into the fog colour, and the sky/clear colour is the
  same colour, so the world has no hard edge where chunks stop loading.
    Nether Wastes dark red, Soul Sand Valley teal, Basalt Deltas grey-violet,
    Warped Forest blue. The colour blends smoothly across biome borders and eases in
    over about half a second when you cross into another biome.
  Lava: with your eyes inside lava the view turns into a thick orange fog.
  Ambient particles (the same atmosphere, nothing is stored or updated per particle):
    Warped Forest: cyan spores drifting up;  Basalt Deltas: grey ash falling;
    Soul Sand Valley: faint teal ash falling.
Files changed
  nether/NetherWorld.hpp/.cpp   World::atmosphereAt (fog colour + particle weights)
  nether/NetherGame.cpp         fog in the shaders, fog colour per frame, particles
  tests/NetherWorldTests.cpp    atmosphere tests
Tune it in nether/NetherGame.cpp: fogStart / fogEnd (distance in blocks) and
ParticleCount; colours are in World::atmosphereAt in nether/NetherWorld.cpp.
Every changed file is first copied to <file>.before_nether_fog.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SUFFIX = ".before_nether_fog"

PATCHES = {
    'nether/NetherWorld.hpp': [
        (r'''struct SpawnPoint {''',
         r'''struct FogColor {
    float r;
    float g;
    float b;
};

// What the air looks like at a place: fog colour (blended smoothly between
// biomes) and how strongly each biome's ambient particles are present (0..1).
struct Atmosphere {
    FogColor fog;
    float valley;
    float deltas;
    float warped;
};

struct SpawnPoint {'''),
        (r'''    static SpawnPoint findSpawnPoint(std::uint64_t seed);
''',
         r'''    static SpawnPoint findSpawnPoint(std::uint64_t seed);
    static Atmosphere atmosphereAt(int worldX, int worldZ, std::uint64_t seed);
'''),
    ],
    'nether/NetherWorld.cpp': [
        (r'''Biome World::biomeAt(''',
         r'''Atmosphere World::atmosphereAt(int worldX, int worldZ, std::uint64_t seed) {
    // The weights are the same smooth fields that shape the terrain, so the fog
    // fades from one biome's colour to the next instead of switching at borders.
    const float valley = soulValleyWeight(seed, worldX, worldZ);
    const float deltas = basaltDeltasWeight(seed, worldX, worldZ);
    const float warped = warpedForestWeight(seed, worldX, worldZ);
    float r = 0.20f;  // Nether Wastes: dark red
    float g = 0.045f;
    float b = 0.04f;
    const auto blend = [&](float weight, float targetR, float targetG, float targetB) {
        r = lerp(r, targetR, weight);
        g = lerp(g, targetG, weight);
        b = lerp(b, targetB, weight);
    };
    blend(valley, 0.10f, 0.26f, 0.26f);    // Soul Sand Valley: teal
    blend(deltas, 0.30f, 0.26f, 0.32f);    // Basalt Deltas: grey-violet
    blend(warped, 0.04f, 0.13f, 0.30f);    // Warped Forest: blue
    return {{r, g, b}, valley, deltas, warped};
}

Biome World::biomeAt('''),
    ],
    'tests/NetherWorldTests.cpp': [
        (r'''    return passed ? 0 : 1;
''',
         r'''    {
        bool validAtmosphere = true;
        bool warpedFogIsBlue = true;
        bool wastesFogIsRed = true;
        bool sawBlue = false;
        bool sawRed = false;
        for (int worldZ = -300; worldZ <= 300; worldZ += 6) {
            for (int worldX = -300; worldX <= 300; worldX += 6) {
                const nether::Atmosphere atmosphere =
                    nether::World::atmosphereAt(worldX, worldZ, world.seed());
                const float channels[] = {atmosphere.fog.r, atmosphere.fog.g,
                                          atmosphere.fog.b, atmosphere.valley,
                                          atmosphere.deltas, atmosphere.warped};
                for (float channel : channels) {
                    validAtmosphere = validAtmosphere && channel >= 0.0f && channel <= 1.0f;
                }
                const nether::Biome biome =
                    nether::World::biomeAt(worldX, worldZ, world.seed());
                if (biome == nether::Biome::WarpedForest && atmosphere.warped > 0.9f) {
                    sawBlue = true;
                    warpedFogIsBlue = warpedFogIsBlue
                        && atmosphere.fog.b > atmosphere.fog.r + 0.1f;
                }
                if (biome == nether::Biome::NetherWastes
                    && atmosphere.valley + atmosphere.deltas + atmosphere.warped < 0.05f) {
                    sawRed = true;
                    wastesFogIsRed = wastesFogIsRed
                        && atmosphere.fog.r > atmosphere.fog.b + 0.1f;
                }
            }
        }
        passed &= expect(validAtmosphere, "fog colours and particle weights stay within 0..1");
        passed &= expect(sawBlue && warpedFogIsBlue, "the Warped Forest fog is blue");
        passed &= expect(sawRed && wastesFogIsRed, "the Nether Wastes fog is red");
    }
    return passed ? 0 : 1;
'''),
    ],
    'nether/NetherGame.cpp': [
        (r'''out vec3 vertexTint;
void main() {''',
         r'''out vec3 vertexTint;
out float fogDistance;
void main() {'''),
        (r'''    gl_Position = projection * view * vec4(position, 1.0);''',
         r'''    vec4 viewPosition = view * vec4(position, 1.0);
    fogDistance = length(viewPosition.xyz);
    gl_Position = projection * viewPosition;'''),
        (r'''in vec3 vertexTint;
uniform sampler2D atlas;''',
         r'''in vec3 vertexTint;
in float fogDistance;
uniform vec3 fogColor;
uniform float fogStart;
uniform float fogEnd;
uniform sampler2D atlas;'''),
        (r'''    color = vec4(texel.rgb * vertexTint, texel.a);''',
         r'''    float fogAmount = clamp((fogDistance - fogStart) / max(fogEnd - fogStart, 0.001),
                            0.0, 1.0);
    color = vec4(mix(texel.rgb * vertexTint, fogColor, fogAmount), texel.a);'''),
        (r'''Mat4 lookAt(nether::Vec3 eye, nether::Vec3 target, nether::Vec3 up) {
''',
         r'''// Ambient particles: glowing spores in warped forests, ash in the basalt deltas
// and soul sand valleys. Nothing is stored: every particle's position is a pure
// function of time, wrapped around the camera, so there is nothing to update.
void appendAmbientParticles(std::vector<Vertex>& vertices, nether::Vec3 eye,
                            nether::Vec3 forward, float time,
                            const nether::Atmosphere& atmosphere) {
    constexpr int ParticleCount = 300;
    constexpr float BoxWidth = 38.0f;
    constexpr float BoxHeight = 24.0f;
    const float horizontal = std::sqrt(forward.x * forward.x + forward.z * forward.z);
    if (horizontal < 0.0001f) return;
    const nether::Vec3 right{-forward.z / horizontal, 0.0f, forward.x / horizontal};
    const nether::Vec3 up{right.y * forward.z - right.z * forward.y,
                          right.z * forward.x - right.x * forward.z,
                          right.x * forward.y - right.y * forward.x};
    const auto hash = [](std::uint32_t value) {
        value ^= value >> 16U;
        value *= 0x7feb352dU;
        value ^= value >> 15U;
        value *= 0x846ca68bU;
        value ^= value >> 16U;
        return value;
    };
    const auto fraction = [](std::uint32_t value) {
        return static_cast<float>(value & 0x00ffffffU) / 16777216.0f;
    };
    const auto wrap = [](float value, float center, float size) {
        const float scaled = (value - center) / size;
        return center + (scaled - std::floor(scaled) - 0.5f) * size;
    };
    for (int i = 0; i < ParticleCount; ++i) {
        const std::uint32_t seed = hash(static_cast<std::uint32_t>(i) * 0x9e3779b9U + 17U);
        const float pick = fraction(seed);
        float velocityX = 0.0f;
        float velocityY = 0.0f;
        float velocityZ = 0.0f;
        float size = 0.05f;
        nether::Vec3 color{};
        if (pick < atmosphere.warped) {            // spores drift upwards
            velocityX = 0.10f; velocityY = 0.45f; velocityZ = 0.06f;
            color = {0.35f, 0.95f, 1.0f};
        } else if (pick < atmosphere.warped + atmosphere.deltas) {  // grey ash falls
            velocityX = 0.28f; velocityY = -0.55f; velocityZ = 0.12f;
            color = {0.80f, 0.80f, 0.84f};
            size = 0.045f;
        } else if (pick < atmosphere.warped + atmosphere.deltas
                              + 0.6f * atmosphere.valley) {  // faint teal ash
            velocityX = 0.20f; velocityY = -0.35f; velocityZ = 0.10f;
            color = {0.55f, 0.85f, 0.85f};
            size = 0.04f;
        } else {
            continue;
        }
        const float sway = 0.5f * std::sin(time * 0.7f
                                           + static_cast<float>(seed % 97U));
        const float x = wrap(fraction(hash(seed + 1U)) * BoxWidth + velocityX * time + sway,
                             eye.x, BoxWidth);
        const float y = wrap(fraction(hash(seed + 2U)) * BoxHeight + velocityY * time,
                             eye.y, BoxHeight);
        const float z = wrap(fraction(hash(seed + 3U)) * BoxWidth + velocityZ * time + sway,
                             eye.z, BoxWidth);
        const nether::Vec3 corners[4] = {
            {x - right.x * size - up.x * size, y - up.y * size,
             z - right.z * size - up.z * size},
            {x - right.x * size + up.x * size, y + up.y * size,
             z - right.z * size + up.z * size},
            {x + right.x * size + up.x * size, y + up.y * size,
             z + right.z * size + up.z * size},
            {x + right.x * size - up.x * size, y - up.y * size,
             z + right.z * size - up.z * size},
        };
        for (int index : {0, 1, 2, 2, 3, 0}) {
            vertices.push_back({corners[index].x, corners[index].y, corners[index].z,
                                0.0f, 0.0f, color.x, color.y, color.z});
        }
    }
}

Mat4 lookAt(nether::Vec3 eye, nether::Vec3 target, nether::Vec3 up) {
'''),
        (r'''    GLuint crackVbo = 0;
''',
         r'''    GLuint crackVbo = 0;
    RenderChunk particleMesh;
    std::vector<Vertex> particleVertices;
    nether::FogColor currentFog =
        nether::World::atmosphereAt(spawn.x, spawn.z, Seed).fog;
'''),
        (r'''        glClearColor(0.22f, 0.055f, 0.045f, 1.0f);
''',
         r'''        const nether::Atmosphere atmosphere = nether::World::atmosphereAt(
            static_cast<int>(std::floor(eye.x)), static_cast<int>(std::floor(eye.z)),
            Seed);
        {
            // Ease towards the fog of the place we are in.
            const float ease = std::min(1.0f, deltaTime * 2.0f);
            currentFog.r += (atmosphere.fog.r - currentFog.r) * ease;
            currentFog.g += (atmosphere.fog.g - currentFog.g) * ease;
            currentFog.b += (atmosphere.fog.b - currentFog.b) * ease;
        }
        const bool eyeInLava = nether::isLiquid(blockAt(
            chunks, static_cast<int>(std::floor(eye.x)),
            static_cast<int>(std::floor(eye.y)), static_cast<int>(std::floor(eye.z))));
        const nether::FogColor fog =
            eyeInLava ? nether::FogColor{0.75f, 0.27f, 0.04f} : currentFog;
        const float fogStart = eyeInLava ? 0.0f : 6.0f;
        const float fogEnd = eyeInLava
            ? 3.5f : static_cast<float>(ViewDistanceChunks * 16) - 8.0f;
        glClearColor(fog.r, fog.g, fog.b, 1.0f);
'''),
        (r'''        glUniform1i(glGetUniformLocation(program, "useTexture"), 1);
        glActiveTexture(GL_TEXTURE0);''',
         r'''        glUniform1i(glGetUniformLocation(program, "useTexture"), 1);
        glUniform3f(glGetUniformLocation(program, "fogColor"), fog.r, fog.g, fog.b);
        glUniform1f(glGetUniformLocation(program, "fogStart"), fogStart);
        glUniform1f(glGetUniformLocation(program, "fogEnd"), fogEnd);
        glActiveTexture(GL_TEXTURE0);'''),
        (r'''        if (!application.firstPerson) {
            const auto model = nether::PlayerModel::buildVertices(feet, application.yaw);''',
         r'''        if (!eyeInLava) {
            particleVertices.clear();
            appendAmbientParticles(particleVertices, eye, viewDirection,
                                   static_cast<float>(currentTime), atmosphere);
            if (!particleVertices.empty() && uploadChunk(particleMesh, particleVertices)) {
                glUniform1i(glGetUniformLocation(program, "useTexture"), 0);
                glBindVertexArray(particleMesh.vao);
                glDrawArrays(GL_TRIANGLES, 0, particleMesh.vertexCount);
            }
        }

        if (!application.firstPerson) {
            const auto model = nether::PlayerModel::buildVertices(feet, application.yaw);'''),
        (r'''    if (crackVao != 0) glDeleteVertexArrays(1, &crackVao);
''',
         r'''    if (crackVao != 0) glDeleteVertexArrays(1, &crackVao);
    if (particleMesh.vbo != 0) glDeleteBuffers(1, &particleMesh.vbo);
    if (particleMesh.vao != 0) glDeleteVertexArrays(1, &particleMesh.vao);
'''),
    ],
}


def fail(message):
    print(f"ERROR: {message}")
    sys.exit(1)


def restore():
    restored = 0
    for relative in sorted(PATCHES):
        path = ROOT / relative
        backup = path.with_name(path.name + SUFFIX)
        if backup.is_file():
            path.write_bytes(backup.read_bytes())
            backup.unlink()
            restored += 1
            print(f"restored {relative}")
    print(f"Done: {restored} file(s) restored.")


def main():
    if "--restore" in sys.argv:
        restore()
        return
    if not (ROOT / "nether").is_dir() or not (ROOT / "tests").is_dir():
        fail("run this script from the project root (the folder with nether/ and tests/)")
    world_cpp = ROOT / "nether" / "NetherWorld.cpp"
    if not world_cpp.is_file() or "warpedForestWeight" not in world_cpp.read_text():
        fail("apply_nether_warped.py (and the scripts before it) must be applied first")
    existing = [r for r in sorted(PATCHES)
                if (ROOT / r).with_name(Path(r).name + SUFFIX).exists()]
    if existing:
        fail("backups already exist (" + ", ".join(existing)
             + "): this was probably applied already. Use --restore first to redo it.")

    results = {}
    for relative, replacements in PATCHES.items():
        path = ROOT / relative
        if not path.is_file():
            fail(f"missing file: {relative}")
        text = path.read_text()
        for index, (old, new) in enumerate(replacements, 1):
            count = text.count(old)
            if count != 1:
                fail(f"{relative}: patch {index} matched {count} times (expected 1). "
                     "The file differs from what this script expects; send it to me.\n"
                     "--- looking for:\n" + old[:300])
            text = text.replace(old, new)
        results[relative] = text

    for relative, content in results.items():
        path = ROOT / relative
        path.with_name(path.name + SUFFIX).write_bytes(path.read_bytes())
        path.write_text(content)
        print(f"updated {relative}")

    print("\nDone. Rebuild and test; walk between biomes to see the fog colour change.")
    print("To undo: python3 apply_nether_fog.py --restore")


if __name__ == "__main__":
    main()
