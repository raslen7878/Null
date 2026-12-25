#!/usr/bin/env python3
"""Rain and snow like Minecraft: columns of rain.png / snow.png around the player (WeatherRenderer.hpp).
The old rain and snow particles are switched off while the new renderer works.

First put the pictures in  assets/textures/environment/  (rain.png and snow.png).
Run from the project root:  python3 apply_weather_columns.py          (apply)
                            python3 apply_weather_columns.py --undo   (restore)
"""
import shutil
import sys
from pathlib import Path

found = list(Path("src").rglob("main.cpp"))
if len(found) != 1:
    sys.exit("Run from the project root (src/main.cpp not found).")
main = found[0]
backup = Path(str(main) + ".before_weather_columns")
header = main.parent / "WeatherRenderer.hpp"

if "--undo" in sys.argv:
    if backup.is_file():
        shutil.move(backup, main)
        main.touch()
        print("restored", main)
    header.unlink(missing_ok=True)
    sys.exit()

for name in ("rain.png", "snow.png"):
    if not Path("assets/textures/environment", name).is_file():
        sys.exit(f"Put {name} in assets/textures/environment/ first.")
text = main.read_text(encoding="utf-8")
if "WEATHER_COLUMNS" in text:
    sys.exit("Already applied.")

EDITS = [
    ('#include "SkyRenderer.hpp"\n', '#include "SkyRenderer.hpp"\n#include "WeatherRenderer.hpp" // WEATHER_COLUMNS\n'),
    ("    SkyRenderer skyRenderer;\n",
     "    WeatherRenderer weatherRenderer; // WEATHER_COLUMNS\n    weatherRenderer.initialize();\n    SkyRenderer skyRenderer;\n"),
    ("    skyRenderer.clear();\n", "    skyRenderer.clear();\n    weatherRenderer.clear(); // WEATHER_COLUMNS\n"),
    ("                    if (worldWeatherIntensity > 0.03f && !coldBiome(playerX, playerZ) &&\n",
     "                    if (!weatherRenderer.ready() && worldWeatherIntensity > 0.03f &&\n"
     "                        !coldBiome(playerX, playerZ) &&\n"),
    ("                    if (snowIntensity > 0.02f && ambientParticles.particleCount() < 380 &&\n",
     "                    if (!weatherRenderer.ready() && snowIntensity > 0.02f &&\n"
     "                        ambientParticles.particleCount() < 380 &&\n"),
    ("            particleEngine.draw(projection, view, textureAtlas, uiAtlas);\n",
     """            // WEATHER_COLUMNS: rain and snow columns around the player, like Minecraft
            if (!underwater && weatherRenderer.ready() && worldWeatherIntensity > 0.01f) {
                const auto weatherProbe = [&](int x, int z, int yLow, int yHigh) {
                    WeatherRenderer::Column column;
                    const BiomeType biome = world.biomeAtWorld(x, z);
                    if (biome == BiomeType::Desert || biome == BiomeType::Badlands)
                        return column; // no precipitation there
                    const bool cold =
                        biome == BiomeType::SnowyPlains || biome == BiomeType::IceSpikes ||
                        biome == BiomeType::SnowySlopes || biome == BiomeType::Grove ||
                        biome == BiomeType::FrozenPeaks || biome == BiomeType::JaggedPeaks ||
                        biome == BiomeType::FrozenOcean || biome == BiomeType::DeepFrozenOcean ||
                        biome == BiomeType::FrozenRiver || biome == BiomeType::SnowyTaiga;
                    column.kind = cold ? 2 : 1;
                    for (int y = yHigh; y >= yLow; --y) {
                        Block block = Block::Air;
                        if (!world.tryGetBlockAtWorld(x, y, z, block)) {
                            column.kind = 0; // chunk not loaded
                            return column;
                        }
                        if (world.isSolidAtBlock(x, y, z) || isWaterBlock(block)) {
                            column.top = y;
                            break;
                        }
                    }
                    return column;
                };
                weatherRenderer.update(camera.position, deltaTime, weatherProbe);
                weatherRenderer.draw(projection, view, camera.position,
                                     static_cast<float>(glfwGetTime()), worldWeatherIntensity,
                                     std::max(atmosphereDaylight, 0.18f));
            }
            particleEngine.draw(projection, view, textureAtlas, uiAtlas);
"""),
]
for old, new in EDITS:
    if text.count(old) != 1:
        sys.exit(f"Code not found ({old[:60]!r}). Nothing was changed.")
    text = text.replace(old, new)
shutil.copy2(main, backup)
main.write_text(text, encoding="utf-8")
header.write_text(r'''#pragma once
// WEATHER_COLUMNS: rain and snow drawn like Minecraft (WeatherEffectRenderer): a column of textured
// quad around every block of the player's neighbourhood, from the highest block above it up, that
// always faces the player. Rain falls at 3 to 4 texture heights per 32 ticks, snow drifts; the
// columns fade with distance (to half), and under roofs and trees there is none.
#include "Math.hpp"
#include "TextureAtlas.hpp" // loadPngRgba

#include <GL/glew.h>

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <functional>
#include <iostream>
#include <limits>
#include <string>
#include <vector>

class WeatherRenderer {
  public:
    static constexpr int Radius = 10; // Minecraft's default weather radius
    static constexpr int Side = Radius * 2 + 1;
    static constexpr int NoGround = std::numeric_limits<int>::min();

    struct Column {
        int kind{0};         // 0 nothing, 1 rain, 2 snow
        int top{NoGround};   // highest block that stops the rain (NoGround: none in range)
    };
    using Probe = std::function<Column(int x, int z, int yLow, int yHigh)>;

    bool ready() const { return program != 0 && rainTexture != 0 && snowTexture != 0; }

    bool initialize() {
        rainTexture = loadTexture("rain.png");
        snowTexture = loadTexture("snow.png");
        if (rainTexture == 0 || snowTexture == 0) {
            std::cerr << "rain.png / snow.png not found: using the particle weather\n";
            return false;
        }
        const char* vertexSource = R"(#version 330 core
layout(location = 0) in vec3 aPos;
layout(location = 1) in vec2 aUv;
layout(location = 2) in float aAlpha;
uniform mat4 projection;
uniform mat4 view;
out vec2 vUv;
out float vAlpha;
void main() {
    vUv = aUv;
    vAlpha = aAlpha;
    gl_Position = projection * (view * vec4(aPos, 1.0));
}
)";
        const char* fragmentSource = R"(#version 330 core
in vec2 vUv;
in float vAlpha;
uniform sampler2D weatherTexture;
uniform float brightness;
out vec4 fragColor;
void main() {
    vec4 texel = texture(weatherTexture, vUv);
    float alpha = texel.a * vAlpha;
    if (alpha < 0.02) discard;
    fragColor = vec4(texel.rgb * brightness, alpha);
}
)";
        program = compile(vertexSource, fragmentSource);
        if (program == 0) return false;
        glGenVertexArrays(1, &vao);
        glGenBuffers(1, &vbo);
        glBindVertexArray(vao);
        glBindBuffer(GL_ARRAY_BUFFER, vbo);
        glEnableVertexAttribArray(0);
        glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, sizeof(Vertex),
                              reinterpret_cast<void*>(offsetof(Vertex, x)));
        glEnableVertexAttribArray(1);
        glVertexAttribPointer(1, 2, GL_FLOAT, GL_FALSE, sizeof(Vertex),
                              reinterpret_cast<void*>(offsetof(Vertex, u)));
        glEnableVertexAttribArray(2);
        glVertexAttribPointer(2, 1, GL_FLOAT, GL_FALSE, sizeof(Vertex),
                              reinterpret_cast<void*>(offsetof(Vertex, alpha)));
        glBindVertexArray(0);
        glBindBuffer(GL_ARRAY_BUFFER, 0);
        return true;
    }

    void clear() {
        if (program != 0) glDeleteProgram(program);
        if (vao != 0) glDeleteVertexArrays(1, &vao);
        if (vbo != 0) glDeleteBuffers(1, &vbo);
        if (rainTexture != 0) glDeleteTextures(1, &rainTexture);
        if (snowTexture != 0) glDeleteTextures(1, &snowTexture);
        program = vao = vbo = rainTexture = snowTexture = 0;
    }

    // A few times a second: what falls on every column around the camera.
    void update(const Vec3& camera, float deltaTime, const Probe& probe) {
        refreshTimer -= deltaTime;
        if (refreshTimer > 0.0f && haveColumns) return;
        refreshTimer = 0.2f;
        haveColumns = true;
        const int cameraX = static_cast<int>(std::floor(camera.x));
        const int cameraY = static_cast<int>(std::floor(camera.y));
        const int cameraZ = static_cast<int>(std::floor(camera.z));
        for (int dz = -Radius; dz <= Radius; ++dz) {
            for (int dx = -Radius; dx <= Radius; ++dx) {
                const int index = (dz + Radius) * Side + dx + Radius;
                columnX[index] = cameraX + dx;
                columnZ[index] = cameraZ + dz;
                columns[index] = probe(cameraX + dx, cameraZ + dz, cameraY - Radius, cameraY + Radius + 18);
            }
        }
    }

    // `seconds`: time (20 ticks a second); `intensity` 0..1; `brightness` how lit the air is.
    void draw(const Mat4& projection, const Mat4& view, const Vec3& camera, float seconds,
              float intensity, float brightness) {
        if (!ready() || !haveColumns || intensity <= 0.01f) return;
        const int cameraX = static_cast<int>(std::floor(camera.x));
        const int cameraY = static_cast<int>(std::floor(camera.y));
        const int cameraZ = static_cast<int>(std::floor(camera.z));
        rainVertices.clear();
        snowVertices.clear();
        const float ticks = std::fmod(seconds * 20.0f, 131072.0f);
        const float radiusSquared = static_cast<float>(Radius * Radius);
        for (int index = 0; index < Side * Side; ++index) {
            const Column& column = columns[index];
            if (column.kind == 0) continue;
            const int x = columnX[index];
            const int z = columnZ[index];
            const int bottom = std::max(cameraY - Radius, column.top == NoGround ? cameraY - Radius
                                                                                 : column.top + 1);
            const int top = cameraY + Radius;
            if (top - bottom <= 0) continue;
            const float deltaX = static_cast<float>(x - cameraX);
            const float deltaZ = static_cast<float>(z - cameraZ);
            const float distance = std::sqrt(deltaX * deltaX + deltaZ * deltaZ);
            if (distance < 0.5f) continue; // the column the player stands in
            const float halfX = -deltaZ / distance * 0.5f; // the quad turns to face the player
            const float halfZ = deltaX / distance * 0.5f;
            const float relativeX = static_cast<float>(x) + 0.5f - camera.x;
            const float relativeZ = static_cast<float>(z) + 0.5f - camera.z;
            const float fade = std::min((relativeX * relativeX + relativeZ * relativeZ) / radiusSquared, 1.0f);
            const bool rain = column.kind == 1;
            const float maxAlpha = rain ? 1.0f : 0.8f;
            const float faded = (maxAlpha + (0.5f - maxAlpha) * fade) * intensity; // down to half
            const unsigned hash = hashColumn(x, z);
            float uOffset = 0.0f;
            float vOffset = 0.0f;
            if (rain) {
                const float speed = 3.0f + unit(hash, 1);
                const float tickOffset = static_cast<float>(
                    (static_cast<unsigned>(x * x * 3121 + x * 45238971) +
                     static_cast<unsigned>(z * z * 418711 + z * 13761)) & 0xFFu);
                vOffset = std::fmod(-(ticks + tickOffset) / 32.0f * speed, 32.0f);
            } else {
                uOffset = unit(hash, 2) + ticks * 0.01f * gaussian(hash, 3);
                const float v = unit(hash, 4) + ticks * gaussian(hash, 5) * 0.001f;
                vOffset = -std::fmod(ticks, 512.0f) / 512.0f + v;
            }
            const float u0 = uOffset;
            const float u1 = uOffset + 1.0f;
            const float v0 = static_cast<float>(bottom) * 0.25f + vOffset;
            const float v1 = static_cast<float>(top) * 0.25f + vOffset;
            const float x0 = static_cast<float>(x) + 0.5f - halfX;
            const float x1 = static_cast<float>(x) + 0.5f + halfX;
            const float z0 = static_cast<float>(z) + 0.5f - halfZ;
            const float z1 = static_cast<float>(z) + 0.5f + halfZ;
            const float yTop = static_cast<float>(top);
            const float yBottom = static_cast<float>(bottom);
            std::vector<Vertex>& out = rain ? rainVertices : snowVertices;
            const Vertex a{x0, yTop, z0, u0, v0, faded};
            const Vertex b{x1, yTop, z1, u1, v0, faded};
            const Vertex c{x1, yBottom, z1, u1, v1, faded};
            const Vertex d{x0, yBottom, z0, u0, v1, faded};
            out.insert(out.end(), {a, b, c, a, c, d});
        }
        if (rainVertices.empty() && snowVertices.empty()) return;

        // keep the GL state the rest of the frame relies on
        GLint previousProgram = 0, previousVao = 0, previousBuffer = 0, previousTexture = 0,
              previousActive = 0;
        GLboolean previousDepthMask = GL_TRUE, previousBlend = GL_FALSE, previousCull = GL_FALSE;
        glGetIntegerv(GL_CURRENT_PROGRAM, &previousProgram);
        glGetIntegerv(GL_VERTEX_ARRAY_BINDING, &previousVao);
        glGetIntegerv(GL_ARRAY_BUFFER_BINDING, &previousBuffer);
        glGetIntegerv(GL_ACTIVE_TEXTURE, &previousActive);
        glActiveTexture(GL_TEXTURE0);
        glGetIntegerv(GL_TEXTURE_BINDING_2D, &previousTexture);
        glGetBooleanv(GL_DEPTH_WRITEMASK, &previousDepthMask);
        previousBlend = glIsEnabled(GL_BLEND);
        previousCull = glIsEnabled(GL_CULL_FACE);

        glUseProgram(program);
        glUniformMatrix4fv(glGetUniformLocation(program, "projection"), 1, GL_FALSE, projection.value.data());
        glUniformMatrix4fv(glGetUniformLocation(program, "view"), 1, GL_FALSE, view.value.data());
        glUniform1i(glGetUniformLocation(program, "weatherTexture"), 0);
        glEnable(GL_BLEND);
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
        glDepthMask(GL_FALSE);
        glDisable(GL_CULL_FACE);
        glBindVertexArray(vao);
        glBindBuffer(GL_ARRAY_BUFFER, vbo);
        const auto drawSet = [&](const std::vector<Vertex>& vertices, GLuint texture, float light) {
            if (vertices.empty()) return;
            glUniform1f(glGetUniformLocation(program, "brightness"), light);
            glBindTexture(GL_TEXTURE_2D, texture);
            glBufferData(GL_ARRAY_BUFFER, static_cast<GLsizeiptr>(vertices.size() * sizeof(Vertex)),
                         vertices.data(), GL_STREAM_DRAW);
            glDrawArrays(GL_TRIANGLES, 0, static_cast<GLsizei>(vertices.size()));
        };
        drawSet(rainVertices, rainTexture, brightness);
        drawSet(snowVertices, snowTexture, 0.25f + 0.75f * brightness); // snow is lit stronger

        glBindBuffer(GL_ARRAY_BUFFER, static_cast<GLuint>(previousBuffer));
        glBindVertexArray(static_cast<GLuint>(previousVao));
        glBindTexture(GL_TEXTURE_2D, static_cast<GLuint>(previousTexture));
        glActiveTexture(static_cast<GLenum>(previousActive));
        glUseProgram(static_cast<GLuint>(previousProgram));
        glDepthMask(previousDepthMask);
        if (!previousBlend) glDisable(GL_BLEND);
        if (previousCull) glEnable(GL_CULL_FACE);
    }

  private:
    struct Vertex {
        float x, y, z;
        float u, v;
        float alpha;
    };

    GLuint program{0};
    GLuint vao{0};
    GLuint vbo{0};
    GLuint rainTexture{0};
    GLuint snowTexture{0};
    bool haveColumns{false};
    float refreshTimer{0.0f};
    Column columns[Side * Side]{};
    int columnX[Side * Side]{};
    int columnZ[Side * Side]{};
    std::vector<Vertex> rainVertices;
    std::vector<Vertex> snowVertices;

    static unsigned hashColumn(int x, int z) {
        unsigned h = static_cast<unsigned>(x * x * 3121 + x * 45238971) ^
                     static_cast<unsigned>(z * z * 418711 + z * 13761);
        h ^= h >> 16;
        h *= 0x7feb352du;
        h ^= h >> 15;
        h *= 0x846ca68bu;
        h ^= h >> 16;
        return h;
    }
    static float unit(unsigned hash, unsigned salt) {
        unsigned h = hash ^ (salt * 0x9e3779b9u);
        h ^= h >> 16;
        h *= 0x7feb352du;
        h ^= h >> 15;
        return static_cast<float>(h & 0xFFFFFFu) / 16777216.0f;
    }
    static float gaussian(unsigned hash, unsigned salt) {
        return (unit(hash, salt * 4 + 1) + unit(hash, salt * 4 + 2) + unit(hash, salt * 4 + 3) +
                unit(hash, salt * 4 + 4) - 2.0f) * 1.7f;
    }

    static GLuint loadTexture(const char* name) {
        LoadedImage image;
        bool loaded = false;
        const std::string file = name;
        for (const std::string& folder : {std::string("assets/textures/environment/"),
                                           std::string("../assets/textures/environment/")}) {
            if (loadPngRgba(folder + file, image)) {
                loaded = true;
                break;
            }
        }
        if (!loaded || image.width <= 0 || image.height <= 0 ||
            image.rgba.size() < static_cast<std::size_t>(image.width) * image.height * 4)
            return 0;
        GLint previous = 0;
        glGetIntegerv(GL_TEXTURE_BINDING_2D, &previous);
        GLuint texture = 0;
        glGenTextures(1, &texture);
        glBindTexture(GL_TEXTURE_2D, texture);
        glPixelStorei(GL_UNPACK_ALIGNMENT, 1);
        glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA8, image.width, image.height, 0, GL_RGBA,
                     GL_UNSIGNED_BYTE, image.rgba.data());
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_NEAREST);
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_NEAREST);
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_REPEAT);
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_REPEAT);
        glBindTexture(GL_TEXTURE_2D, static_cast<GLuint>(previous));
        return texture;
    }

    static GLuint compile(const char* vertexSource, const char* fragmentSource) {
        const auto build = [](GLenum type, const char* source) {
            const GLuint shader = glCreateShader(type);
            glShaderSource(shader, 1, &source, nullptr);
            glCompileShader(shader);
            GLint ok = 0;
            glGetShaderiv(shader, GL_COMPILE_STATUS, &ok);
            if (!ok) {
                char log[1024];
                glGetShaderInfoLog(shader, sizeof(log), nullptr, log);
                std::cerr << "weather shader error: " << log << "\n";
                glDeleteShader(shader);
                return GLuint{0};
            }
            return shader;
        };
        const GLuint vertex = build(GL_VERTEX_SHADER, vertexSource);
        const GLuint fragment = build(GL_FRAGMENT_SHADER, fragmentSource);
        if (vertex == 0 || fragment == 0) return 0;
        const GLuint linked = glCreateProgram();
        glAttachShader(linked, vertex);
        glAttachShader(linked, fragment);
        glLinkProgram(linked);
        glDeleteShader(vertex);
        glDeleteShader(fragment);
        GLint ok = 0;
        glGetProgramiv(linked, GL_LINK_STATUS, &ok);
        if (!ok) {
            glDeleteProgram(linked);
            return 0;
        }
        return linked;
    }
};
''', encoding="utf-8")
print("patched", main, "and wrote", header)
