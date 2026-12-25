#!/usr/bin/env python3
"""Atmosphere pack: (1) night stars, (2) 3D clouds with thickness and shaded undersides,
(3) wind sway for grass/flowers and (barely) leaves, (4) biome-dependent sky/fog/water tint.
Run from the project root. Backups: <file>.before_atmosphere_pack
Files changed: src/SkyRenderer.hpp, src/Chunk.cpp, src/main.cpp"""
import os, shutil

def load(p): return open(p, encoding="utf-8").read()
def save(p, t):
    if not os.path.exists(p + ".before_atmosphere_pack"):
        shutil.copyfile(p, p + ".before_atmosphere_pack")
    open(p, "w", encoding="utf-8").write(t)
def sub(text, old, new, what):
    assert text.count(old) == 1, "anchor missing or not unique: " + what
    return text.replace(old, new, 1)

# ======================================================================
# SkyRenderer.hpp : stars + 3D clouds
# ======================================================================
path = "src/SkyRenderer.hpp"
sky = load(path)
if "STARS_AND_3D_CLOUDS" not in sky:
    sky = sub(sky, "    static constexpr float CloudCell = 12.0f;\n",
              "    static constexpr float CloudCell = 12.0f;\n"
              "    static constexpr float CloudThickness = 4.0f;   // STARS_AND_3D_CLOUDS\n", "CloudCell")
    sky = sub(sky, '        glUniform1f(uniform("cloudCell"), CloudCell);\n',
              '        glUniform1f(uniform("cloudCell"), CloudCell);\n'
              '        glUniform1f(uniform("cloudThickness"), CloudThickness);\n', "cloudCell uniform")
    sky = sub(sky, "uniform float cloudCell;\nuniform float dayAmount;\n",
              "uniform float cloudCell;\nuniform float cloudThickness;\nuniform float dayAmount;\n",
              "shader uniforms")
    sky = sub(sky, "void main() {\n    vec3 dir = normalize(camForward",
r'''float hash13(vec3 p3) {
    p3 = fract(p3 * 0.1031);
    p3 += dot(p3, p3.zyx + 31.32);
    return fract((p3.x + p3.y) * p3.z);
}
// One cloud cell is either filled or empty (blocky clouds, like Minecraft).
float cloudAt(vec2 cell) {
    float n = 0.55 * valueNoise(cell / 3.5) + 0.45 * valueNoise(cell / 1.6 + 31.7);
    return step(0.57, n);
}

void main() {
    vec3 dir = normalize(camForward''', "shader main")
    start = sky.index("    // Blocky clouds on a flat layer")
    end = sky.index("    fragmentColor = vec4(color, 1.0);")
    sky = sky[:start] + r'''    // Stars: a fixed grid on the sky sphere that turns together with the sun and moon.
    float starAmount = 1.0 - smoothstep(0.05, 0.45, dayAmount);
    if (starAmount > 0.0 && h > 0.0) {
        float sc = sunDir.x;
        float ss = sunDir.y;
        vec3 d = vec3(dir.x * sc + dir.y * ss, -dir.x * ss + dir.y * sc, dir.z);
        vec3 g = d * 70.0;
        vec3 id = floor(g);
        float r = hash13(id);
        if (r > 0.975) {
            vec3 jitter = vec3(hash13(id + 1.7), hash13(id + 5.3), hash13(id + 9.1)) - 0.5;
            float dist = length(fract(g) - 0.5 - jitter * 0.6);
            float star = smoothstep(0.16, 0.0, dist);
            float twinkle = 0.75 + 0.25 * sin(time * (1.5 + r * 3.0) + r * 40.0);
            float magnitude = 0.45 + 0.55 * hash13(id + 3.3);
            vec3 starColor = mix(vec3(0.80, 0.86, 1.0), vec3(1.0, 0.95, 0.85), hash13(id + 7.9));
            color += starColor * star * twinkle * magnitude * starAmount
                * smoothstep(0.0, 0.12, h);
        }
    }

    // 3D blocky clouds: a slab cloudThickness blocks thick made of cloudCell-sized cells.
    // The ray walks the cell grid (DDA) through the slab and stops at the first filled
    // cell; the underside and the sides are shaded differently.
    if (h > 0.015 && cameraPos.y < cloudHeight) {
        float t0 = (cloudHeight - cameraPos.y) / h;
        float t1 = (cloudHeight + cloudThickness - cameraPos.y) / h;
        vec2 o = cameraPos.xz + vec2(time * 1.6, 0.0);
        vec2 d2 = dir.xz;
        vec2 stepDir = vec2(d2.x >= 0.0 ? 1.0 : -1.0, d2.y >= 0.0 ? 1.0 : -1.0);
        vec2 safeD = d2;
        if (abs(safeD.x) < 1.0e-5) safeD.x = 1.0e-5 * stepDir.x;
        if (abs(safeD.y) < 1.0e-5) safeD.y = 1.0e-5 * stepDir.y;
        vec2 cell = floor((o + d2 * t0) / cloudCell);
        vec2 nextEdge = (cell + vec2(stepDir.x > 0.0 ? 1.0 : 0.0,
                                     stepDir.y > 0.0 ? 1.0 : 0.0)) * cloudCell;
        vec2 tMax = (nextEdge - o) / safeD;
        vec2 tDelta = cloudCell / abs(safeD);
        float tCurrent = t0;
        int axis = 2;           // 2 = entered from below
        bool hit = false;
        for (int i = 0; i < 24; ++i) {
            if (tCurrent > t1) break;
            if (cloudAt(cell) > 0.5) { hit = true; break; }
            if (tMax.x < tMax.y) {
                tCurrent = tMax.x; tMax.x += tDelta.x; cell.x += stepDir.x; axis = 0;
            } else {
                tCurrent = tMax.y; tMax.y += tDelta.y; cell.y += stepDir.y; axis = 1;
            }
        }
        if (hit) {
            float shade = axis == 2 ? 0.68 : (axis == 0 ? 0.84 : 0.93);
            float fade = smoothstep(0.015, 0.14, h);
            vec3 cloudColor = mix(vec3(0.05, 0.06, 0.11), vec3(1.0), dayAmount);
            cloudColor = mix(cloudColor, vec3(1.0, 0.66, 0.46), sunset * 0.55 * dayAmount);
            color = mix(color, cloudColor * shade, fade * 0.92);
        }
    }
''' + sky[end:]
    save(path, sky)
    print("patched", path)
else:
    print(path, "already patched")

# ======================================================================
# Chunk.cpp : wind flags (encoded in the light attribute: +2 plant base, +4 plant top,
#             +6 leaves; the world vertex shader decodes and removes them)
# ======================================================================
path = "src/Chunk.cpp"
chunk = load(path)
if "WIND_FLAGS" not in chunk:
    chunk = sub(chunk,
        "    const float baseY = static_cast<float>(y);\n"
        "    const AtlasUvRect uv = TextureAtlasLayout::blockTileUv(static_cast<int>(tile));\n",
        "    const float baseY = static_cast<float>(y);\n"
        "    // WIND_FLAGS: the vertex shader moves the top of plants in the wind (headless\n"
        "    // tests keep plain light values).\n"
        "#if defined(MINI_VOXEL_HEADLESS_TESTS)\n"
        "    const bool sways = false;\n"
        "#else\n"
        "    const bool sways = tile != TextureTile::Fire && tile != TextureTile::Fire2;\n"
        "#endif\n"
        "    const AtlasUvRect uv = TextureAtlasLayout::blockTileUv(static_cast<int>(tile));\n",
        "addPlant setup")
    chunk = sub(chunk,
        "                    uv.vTop + (uv.vBottom - uv.vTop) * v[corner], light,\n"
        "                    tint[0], tint[1], tint[2], tint[3]\n",
        "                    uv.vTop + (uv.vBottom - uv.vTop) * v[corner],\n"
        "                    light + (sways ? ((corner == 1 || corner == 2) ? 4.0f : 2.0f) : 0.0f),\n"
        "                    tint[0], tint[1], tint[2], tint[3]\n",
        "addPlant light")
    chunk = sub(chunk, "    // The 6 vertices are built in a local buffer and appended at once.\n",
        "    // WIND_FLAGS: leaves sway a tiny bit (headless tests keep plain light values).\n"
        "#if defined(MINI_VOXEL_HEADLESS_TESTS)\n"
        "    const float leafFlag = 0.0f;\n"
        "#else\n"
        "    const bool isLeafTile = tile == TextureTile::Leaves || tile == TextureTile::JungleLeaves\n"
        "        || tile == TextureTile::AcaciaLeaves || tile == TextureTile::SpruceLeaves\n"
        "        || tile == TextureTile::BirchLeaves || tile == TextureTile::CherryLeaves;\n"
        "    const float leafFlag = isLeafTile ? 6.0f : 0.0f;\n"
        "#endif\n"
        "    // The 6 vertices are built in a local buffer and appended at once.\n", "addFace setup")
    chunk = sub(chunk, "        out[5] = cornerLight[corner];\n",
                "        out[5] = cornerLight[corner] + leafFlag;\n", "addFace light")
    save(path, chunk)
    print("patched", path)
else:
    print(path, "already patched")

# ======================================================================
# main.cpp : wind in the vertex shader + biome atmosphere
# ======================================================================
path = "src/main.cpp"
main = load(path)
if "WIND_SWAY" not in main:
    main = sub(main, "uniform mat4 lightSpaceMatrix;\n",
               "uniform mat4 lightSpaceMatrix;\nuniform float windTime;   // WIND_SWAY\n", "vertex uniforms")
    main = sub(main,
        "    vec4 worldPosition = model * vec4(position, 1.0);\n"
        "    fragmentTextureCoordinates = textureCoordinates;\n"
        "    fragmentSurfaceLight = surfaceLight;\n",
        "    // WIND_SWAY: chunk meshes encode wind flags in the light value (+2 plant base,\n"
        "    // +4 plant top, +6 leaves); decode them and bend the top of plants.\n"
        "    float lightValue = surfaceLight;\n"
        "    float windAmount = 0.0;\n"
        "    if (lightValue > 5.5) { lightValue -= 6.0; windAmount = 0.35; }\n"
        "    else if (lightValue > 3.5) { lightValue -= 4.0; windAmount = 1.0; }\n"
        "    else if (lightValue > 1.5) { lightValue -= 2.0; }\n"
        "    vec3 bentPosition = position;\n"
        "    if (windAmount > 0.0) {\n"
        "        vec3 wp = (model * vec4(position, 1.0)).xyz;\n"
        "        float phase = windTime * 1.7 + wp.x * 0.55 + wp.z * 0.45;\n"
        "        float gust = sin(phase) + 0.5 * sin(phase * 2.3 + wp.z * 0.8);\n"
        "        bentPosition.x += gust * 0.05 * windAmount;\n"
        "        bentPosition.z += cos(phase * 0.9 + wp.x * 0.3) * 0.035 * windAmount;\n"
        "    }\n"
        "    vec4 worldPosition = model * vec4(bentPosition, 1.0);\n"
        "    fragmentTextureCoordinates = textureCoordinates;\n"
        "    fragmentSurfaceLight = lightValue;\n", "vertex main")
    main = sub(main,
        "                        nightVision ? 1.0f : 0.0f);   // NIGHT_VISION\n",
        "                        nightVision ? 1.0f : 0.0f);   // NIGHT_VISION\n"
        "            glUniform1f(glGetUniformLocation(program, \"windTime\"),\n"
        "                        static_cast<float>(glfwGetTime()));   // WIND_SWAY\n", "windTime uniform")

    main = sub(main,
        "            const SkyColors skyColors =\n"
        "                SkyRenderer::computeColors(lighting, dayNight.phase());\n",
r'''            // BIOME_ATMOSPHERE: sky/fog tint and water colour follow the biome around the
            // camera (5 samples, smoothed over time, so borders fade).
            struct BiomeAtmosphere { float fog[3]; float water[3]; };
            const auto atmosphereOf = [](BiomeType biome) -> BiomeAtmosphere {
                switch (biome) {
                case BiomeType::Forest:         return {{0.96f, 1.00f, 0.96f}, {0.07f, 0.25f, 0.50f}};
                case BiomeType::Desert:         return {{1.06f, 0.99f, 0.90f}, {0.07f, 0.30f, 0.45f}};
                case BiomeType::Mountains:      return {{0.95f, 0.98f, 1.03f}, {0.07f, 0.20f, 0.52f}};
                case BiomeType::Jungle:         return {{0.93f, 1.04f, 0.93f}, {0.05f, 0.30f, 0.45f}};
                case BiomeType::Savanna:        return {{1.05f, 1.00f, 0.90f}, {0.09f, 0.30f, 0.45f}};
                case BiomeType::SnowyTundra:    return {{0.94f, 0.98f, 1.06f}, {0.12f, 0.18f, 0.56f}};
                case BiomeType::Taiga:          return {{0.95f, 0.99f, 1.02f}, {0.06f, 0.20f, 0.50f}};
                case BiomeType::BirchForest:    return {{0.97f, 1.00f, 0.97f}, {0.08f, 0.24f, 0.52f}};
                case BiomeType::Badlands:       return {{1.08f, 0.98f, 0.88f}, {0.08f, 0.28f, 0.42f}};
                case BiomeType::CherryGrove:    return {{1.04f, 0.98f, 1.03f}, {0.10f, 0.26f, 0.55f}};
                case BiomeType::SnowyTaiga:     return {{0.93f, 0.98f, 1.06f}, {0.12f, 0.18f, 0.56f}};
                case BiomeType::Meadow:         return {{0.98f, 1.01f, 1.00f}, {0.08f, 0.24f, 0.52f}};
                case BiomeType::OldGrowthTaiga: return {{0.94f, 0.99f, 0.98f}, {0.06f, 0.20f, 0.48f}};
                default:                        return {{1.00f, 1.00f, 1.00f}, {0.08f, 0.24f, 0.52f}};
                }
            };
            static float atmosphereFog[3] = {1.0f, 1.0f, 1.0f};
            static float atmosphereWater[3] = {0.08f, 0.24f, 0.52f};
            static float atmosphereFogTarget[3] = {1.0f, 1.0f, 1.0f};
            static float atmosphereWaterTarget[3] = {0.08f, 0.24f, 0.52f};
            static float atmosphereTimer = 0.0f;
            static bool atmosphereReady = false;
            atmosphereTimer -= deltaTime;
            if (atmosphereTimer <= 0.0f) {
                atmosphereTimer = 0.25f;
                const int sampleX = static_cast<int>(std::floor(camera.position.x));
                const int sampleZ = static_cast<int>(std::floor(camera.position.z));
                constexpr int SampleOffsets[5][2] = {{0, 0}, {14, 0}, {-14, 0}, {0, 14}, {0, -14}};
                for (int i = 0; i < 3; ++i) {
                    atmosphereFogTarget[i] = 0.0f;
                    atmosphereWaterTarget[i] = 0.0f;
                }
                for (const auto& offset : SampleOffsets) {
                    const BiomeAtmosphere sample = atmosphereOf(
                        world.biomeAtWorld(sampleX + offset[0], sampleZ + offset[1]));
                    for (int i = 0; i < 3; ++i) {
                        atmosphereFogTarget[i] += sample.fog[i] * 0.2f;
                        atmosphereWaterTarget[i] += sample.water[i] * 0.2f;
                    }
                }
            }
            const float atmosphereBlend = atmosphereReady ? std::min(1.0f, deltaTime * 1.2f) : 1.0f;
            atmosphereReady = true;
            for (int i = 0; i < 3; ++i) {
                atmosphereFog[i] += (atmosphereFogTarget[i] - atmosphereFog[i]) * atmosphereBlend;
                atmosphereWater[i] += (atmosphereWaterTarget[i] - atmosphereWater[i]) * atmosphereBlend;
            }
            SkyColors skyColors = SkyRenderer::computeColors(lighting, dayNight.phase());
            {
                const float tintStrength = 0.3f + 0.7f * skyColors.day;   // weaker at night
                for (int i = 0; i < 3; ++i) {
                    const float factor = 1.0f + (atmosphereFog[i] - 1.0f) * tintStrength;
                    skyColors.zenith[i] = std::min(1.0f, skyColors.zenith[i] * factor);
                    skyColors.horizon[i] = std::min(1.0f, skyColors.horizon[i] * factor);
                }
            }
''', "skyColors")
    main = sub(main,
        "            const float underwaterFog[3] = {0.08f * waterLight, 0.24f * waterLight,\n"
        "                                            0.52f * waterLight};\n",
        "            const float underwaterFog[3] = {atmosphereWater[0] * waterLight,\n"
        "                                            atmosphereWater[1] * waterLight,\n"
        "                                            atmosphereWater[2] * waterLight};\n",
        "underwater fog")
    save(path, main)
    print("patched", path)
else:
    print(path, "already patched")
print("OK: atmosphere pack installed")
