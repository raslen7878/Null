#!/usr/bin/env python3
"""Repair: put back the Warped Forest, fog and plant-fix changes that were lost from
nether/NetherGame.cpp and nether/CMakeLists.txt.

What happened: `--restore` of an older script copies the WHOLE file back from the
backup it made, so it also removes the changes that later scripts made to that file.
Your NetherGame.cpp currently has the sound changes but not the warped-forest
rendering (cross-shaped plants, upright side textures, mineable plants), the fog and
ambient particles, or the plant cut-out fix; CMakeLists.txt is missing the warped
texture dependencies. The other files (world generation, atlas...) are fine.

Run from the project root. It checks each piece by a marker and only applies what is
missing, in the original order (warped, fog, plant fix), so it is safe to run twice:

    python3 apply_nether_repair.py

Afterwards run apply_nether_crimson.py. Backups: <file>.before_nether_repair
(if you ever need to undo: python3 apply_nether_repair.py --restore).
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
GAME = ROOT / "nether" / "NetherGame.cpp"
CMAKE = ROOT / "nether" / "CMakeLists.txt"
SUFFIX = ".before_nether_repair"

GAME_WARPED = [
    (r'''    vec4 texel = useTexture == 1 ? texture(atlas, textureUv) : vec4(1.0);
''',
     r'''    vec4 texel = useTexture == 1 ? texture(atlas, textureUv) : vec4(1.0);
    if (texel.a < 0.1) discard;
'''),
    (r'''std::vector<Vertex> buildChunkVertices(
    const std::unordered_map<ChunkPosition, RenderChunk, ChunkPositionHash>& chunks,
    int chunkX, int chunkZ) {''',
     r'''// Texture coordinates (0..1, v pointing down the image) of a block corner on a
// face. Side faces keep the texture upright and unmirrored seen from outside.
void faceUv(int face, float cornerX, float cornerY, float cornerZ, float& u, float& v) {
    switch (face) {
    case 0: u = cornerZ; v = 1.0f - cornerY; break;         // -x
    case 1: u = 1.0f - cornerZ; v = 1.0f - cornerY; break;  // +x
    case 4: u = 1.0f - cornerX; v = 1.0f - cornerY; break;  // -z
    case 5: u = cornerX; v = 1.0f - cornerY; break;         // +z
    default: u = cornerX; v = cornerZ; break;               // top and bottom
    }
}

// Roots, fungi, sprouts and vines are two crossing vertical quads.
void appendPlantVertices(std::vector<Vertex>& vertices, int worldX, int y, int worldZ,
                         int tileIndex) {
    constexpr float cellSize = 20.0f;
    const int tileColumn = tileIndex % nether::TextureAtlasColumns;
    const int tileRow = tileIndex / nether::TextureAtlasColumns;
    struct Plane { float x0; float z0; float x1; float z1; };
    const Plane planes[2] = {{0.1f, 0.1f, 0.9f, 0.9f}, {0.9f, 0.1f, 0.1f, 0.9f}};
    const float ys[4] = {0.0f, 1.0f, 1.0f, 0.0f};
    const float us[4] = {0.0f, 0.0f, 1.0f, 1.0f};
    const float vs[4] = {1.0f, 0.0f, 0.0f, 1.0f};
    const int order[6] = {0, 1, 2, 2, 3, 0};
    for (const Plane& plane : planes) {
        const float xs[4] = {plane.x0, plane.x0, plane.x1, plane.x1};
        const float zs[4] = {plane.z0, plane.z0, plane.z1, plane.z1};
        for (int i : order) {
            const float u = (static_cast<float>(tileColumn) * cellSize + 2.0f
                             + us[i] * 15.0f)
                / (static_cast<float>(nether::TextureAtlasColumns) * cellSize);
            const float v = (static_cast<float>(tileRow) * cellSize + 2.0f
                             + vs[i] * 15.0f)
                / (static_cast<float>(nether::TextureAtlasRows) * cellSize);
            vertices.push_back({static_cast<float>(worldX) + xs[i],
                                static_cast<float>(y) + ys[i],
                                static_cast<float>(worldZ) + zs[i], u, v,
                                0.95f, 0.95f, 0.95f});
        }
    }
}

std::vector<Vertex> buildChunkVertices(
    const std::unordered_map<ChunkPosition, RenderChunk, ChunkPositionHash>& chunks,
    int chunkX, int chunkZ) {'''),
    (r'''                if (tile == nether::TextureTile::None) continue;
                const bool lowerSurface''',
     r'''                if (tile == nether::TextureTile::None) continue;
                if (nether::isPlant(block)) {
                    appendPlantVertices(vertices, originX + x, y, originZ + z,
                                        static_cast<int>(tile));
                    continue;
                }
                const bool lowerSurface'''),
    (r'''                    // Solids show their face next to air or lava; lava only
                    // shows its face next to air.
                    if (neighbour != nether::Block::Air
                        && !(nether::isLiquid(neighbour)
                             && !nether::isLiquid(block))) {
                        continue;
                    }''',
     r'''                    // A face is hidden by a full solid block, and lava hides
                    // lava; air and plants never hide anything.
                    if (nether::isSolidBlock(neighbour)
                        || (nether::isLiquid(neighbour) && nether::isLiquid(block))) {
                        continue;
                    }'''),
    (r'''                        constexpr float uOffsets[4] = {0.0f, 15.0f, 15.0f, 0.0f};
                        constexpr float vOffsets[4] = {17.0f, 17.0f, 2.0f, 2.0f};
                        const float u = (uvX + uOffsets[vertexIndex])
                            / (nether::TextureAtlasColumns * cellSize);
                        const float v = (tileRow * cellSize + vOffsets[vertexIndex])
                            / (nether::TextureAtlasRows * cellSize);
                        const float light = nether::emitsLight(block)''',
     r'''                        float faceU = 0.0f;
                        float faceV = 0.0f;
                        faceUv(face, corners[face][vertexIndex][0],
                               corners[face][vertexIndex][1],
                               corners[face][vertexIndex][2], faceU, faceV);
                        const float u = (uvX + faceU * 15.0f)
                            / (nether::TextureAtlasColumns * cellSize);
                        const float v = (static_cast<float>(tileRow) * cellSize + 2.0f
                                         + faceV * 15.0f)
                            / (nether::TextureAtlasRows * cellSize);
                        const float light = nether::emitsLight(block)'''),
    (r'''        if (!nether::isSolidBlock(blockAt(chunks, x, y, z))) continue;
        target = {x, y, z};''',
     r'''        if (!nether::isTargetable(blockAt(chunks, x, y, z))) continue;
        target = {x, y, z};'''),
    (r'''            application.breakProgress += deltaTime;
            constexpr float BreakDuration = 0.9f;
            if (application.breakProgress >= BreakDuration) {''',
     r'''            application.breakProgress += deltaTime;
            const float BreakDuration = nether::isPlant(blockAt(
                chunks, aimedBlock.x, aimedBlock.y, aimedBlock.z)) ? 0.0f : 0.9f;
            if (application.breakProgress >= BreakDuration) {'''),
    (r'''                    if (chunkIt->second.data->set(localX, aimedBlock.y, localZ,
                                                  nether::Block::Air)) {
''',
     r'''                    if (chunkIt->second.data->set(localX, aimedBlock.y, localZ,
                                                  nether::Block::Air)) {
                        // Plants standing on the broken block break with it.
                        for (int plantY = aimedBlock.y + 1;
                             plantY < nether::Chunk::Height
                             && nether::isPlant(chunkIt->second.data->get(
                                    localX, plantY, localZ));
                             ++plantY) {
                            chunkIt->second.data->set(localX, plantY, localZ,
                                                      nether::Block::Air);
                        }
'''),
]

GAME_FOG = [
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
]

PLANTFIX_COMMON = [
    (r'''                                0.95f, 0.95f, 0.95f});''',
     r'''                                2.0f, 2.0f, 2.0f});  // tint above 1: plant marker'''),
    (r'''    if (texel.a < 0.1) discard;
''',
     r'''    // Plants carry a tint above 1.0 as a marker. Their transparent texels are cut
    // out; if the atlas lost its alpha channel, pure black texels are cut out too.
    bool cutout = vertexTint.r > 1.5;
    vec3 tintColor = cutout ? vec3(0.95) : vertexTint;
    if (texel.a < 0.1
        || (cutout && max(max(texel.r, texel.g), texel.b) < 0.04)) discard;
'''),
]

PLANTFIX_VARIANTS = [
    [
            (r'''    color = vec4(mix(texel.rgb * vertexTint, fogColor, fogAmount), texel.a);''',
             r'''    color = vec4(mix(texel.rgb * tintColor, fogColor, fogAmount), texel.a);'''),
    ],
    [
            (r'''    color = vec4(texel.rgb * vertexTint, texel.a);''',
             r'''    color = vec4(texel.rgb * tintColor, texel.a);'''),
    ],
]

CMAKE_WARPED = [
    (r'''        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/blackstone_top.png"
''',
     r'''        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/blackstone_top.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/warped_nylium.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/warped_nylium_side.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/warped_stem.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/warped_stem_top.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/warped_wart_block.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/shroomlight.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/warped_fungus.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/warped_roots.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/nether_sprouts.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/twisting_vines.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/twisting_vines_plant.png"
'''),
]


def fail(message):
    print(f"ERROR: {message}")
    sys.exit(1)


def apply_all(text, patches, label, name):
    for index, (old, new) in enumerate(patches, 1):
        count = text.count(old)
        if count != 1:
            fail(f"{name}, step '{label}', patch {index}: matched {count} times (expected 1).\n"
                 "Send me this file and I will adapt the script.\n--- looking for:\n" + old[:300])
        text = text.replace(old, new)
    return text


def main():
    if "--restore" in sys.argv:
        for path in (GAME, CMAKE):
            backup = path.with_name(path.name + SUFFIX)
            if backup.is_file():
                path.write_bytes(backup.read_bytes())
                backup.unlink()
                print(f"restored {path.relative_to(ROOT)}")
        return
    if not GAME.is_file() or not CMAKE.is_file():
        fail("run this script from the project root (the folder with nether/)")
    # The other files must already contain the warped forest and the fog.
    needs = {
        "NetherChunk.hpp": "WarpedNylium",
        "NetherTextureAtlas.hpp": "WarpedStem",
        "NetherWorld.cpp": "atmosphereAt",
        "NetherSound.cpp": "SoundMaterial",
    }
    for name, marker in needs.items():
        path = ROOT / "nether" / name
        if not path.is_file() or marker not in path.read_text():
            fail(f"nether/{name} does not have what this repair expects ('{marker}'): "
                 "apply_nether_warped.py / apply_nether_fog.py / apply_nether_sound.py "
                 "are missing in that file")

    game = GAME.read_text()
    cmake = CMAKE.read_text()
    changed = []
    if "appendPlantVertices" not in game:
        game = apply_all(game, GAME_WARPED, "warped", "NetherGame.cpp")
        changed.append("NetherGame.cpp: warped forest rendering")
    if "appendAmbientParticles" not in game:
        game = apply_all(game, GAME_FOG, "fog", "NetherGame.cpp")
        changed.append("NetherGame.cpp: fog and ambient particles")
    if "tintColor" not in game:
        game = apply_all(game, PLANTFIX_COMMON, "plant fix", "NetherGame.cpp")
        for variant in PLANTFIX_VARIANTS:
            if all(game.count(old) == 1 for old, _ in variant):
                for old, new in variant:
                    game = game.replace(old, new)
                break
        else:
            fail("could not find the fragment shader colour line in NetherGame.cpp")
        changed.append("NetherGame.cpp: plant cut-out")
    if "twisting_vines_plant.png" not in cmake:
        cmake = apply_all(cmake, CMAKE_WARPED, "warped", "CMakeLists.txt")
        changed.append("CMakeLists.txt: warped texture dependencies")

    if not changed:
        print("Nothing to repair: everything is already in place.")
        return
    for path in (GAME, CMAKE):
        if path.with_name(path.name + SUFFIX).exists():
            fail("backups from an earlier run exist. Use --restore first.")
    for path, text in ((GAME, game), (CMAKE, cmake)):
        if text != path.read_text():
            path.with_name(path.name + SUFFIX).write_bytes(path.read_bytes())
            path.write_text(text)
    for line in changed:
        print("repaired", line)
    print("\nDone. Next: python3 apply_nether_crimson.py")


if __name__ == "__main__":
    main()
