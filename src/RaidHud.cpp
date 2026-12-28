#include "RaidHud.hpp"

#include "Raid.hpp"
#include "TextureAtlas.hpp"

#include <algorithm>
#include <iostream>
#include <string>

namespace {

GLuint compile(GLenum type, const char* source) {
    const GLuint shader = glCreateShader(type);
    glShaderSource(shader, 1, &source, nullptr);
    glCompileShader(shader);
    return shader;
}

GLuint load(const std::string& path, unsigned char r, unsigned char g, unsigned char b) {
    LoadedImage image;
    if (loadPngRgba(path, image))
        return createTexture(image);
    std::cerr << "Missing raid picture: " << path << '\n';
    image.width = 1;
    image.height = 1;
    image.rgba = {r, g, b, 255};
    return createTexture(image);
}

GLuint loadIcon(const std::string& name, unsigned char r, unsigned char g, unsigned char b) {
    const std::string nested = "assets/textures/gui/mob_effect/" + name;
    LoadedImage probe;
    return load(loadPngRgba(nested, probe) ? nested : "assets/textures/gui/" + name, r, g, b);
}

// RAID_END: a word drawn with 5 x 7 pixel letters (no picture file needed).
GLuint word(const char* text, unsigned char r, unsigned char g, unsigned char b) {
    constexpr const char* Letters = "VICTORYDEFA";
    constexpr unsigned char Rows[11][7] = {
        {17, 17, 17, 17, 17, 10, 4},  {31, 4, 4, 4, 4, 4, 31},      {14, 17, 16, 16, 16, 17, 14},
        {31, 4, 4, 4, 4, 4, 4},       {14, 17, 17, 17, 17, 17, 14}, {30, 17, 17, 30, 20, 18, 17},
        {17, 17, 10, 4, 4, 4, 4},     {30, 17, 17, 17, 17, 17, 30}, {31, 16, 16, 30, 16, 16, 31},
        {31, 16, 16, 30, 16, 16, 16}, {14, 17, 17, 31, 17, 17, 17}};
    const std::string value = text;
    LoadedImage image;
    image.width = static_cast<int>(value.size()) * 6;
    image.height = 7;
    image.rgba.assign(static_cast<std::size_t>(image.width) * 7 * 4, 0);
    for (std::size_t i = 0; i < value.size(); ++i) {
        const auto letter = std::string(Letters).find(value[i]);
        if (letter == std::string::npos)
            continue;
        for (int y = 0; y < 7; ++y) {
            for (int x = 0; x < 5; ++x) {
                if ((Rows[letter][y] & (16 >> x)) == 0)
                    continue;
                const std::size_t at = (static_cast<std::size_t>(y) * image.width + i * 6 + x) * 4;
                image.rgba[at] = r;
                image.rgba[at + 1] = g;
                image.rgba[at + 2] = b;
                image.rgba[at + 3] = 255;
            }
        }
    }
    return createTexture(image);
}

} // namespace

bool RaidHud::initialize() {
    const GLuint vertex = compile(GL_VERTEX_SHADER, R"(#version 330 core
uniform vec4 rect;   // x, y, width, height in clip space
uniform float uMax;  // part of the picture to draw, from the left
out vec2 uv;
void main() {
    vec2 corner = vec2(gl_VertexID & 1, gl_VertexID >> 1);
    uv = vec2(corner.x * uMax, 1.0 - corner.y);
    gl_Position = vec4(rect.xy + corner * rect.zw, 0.0, 1.0);
})");
    const GLuint fragment = compile(GL_FRAGMENT_SHADER, R"(#version 330 core
uniform sampler2D picture;
in vec2 uv;
out vec4 color;
void main() { color = texture(picture, uv); })");
    program = glCreateProgram();
    glAttachShader(program, vertex);
    glAttachShader(program, fragment);
    glLinkProgram(program);
    glDeleteShader(vertex);
    glDeleteShader(fragment);
    GLint linked = 0;
    glGetProgramiv(program, GL_LINK_STATUS, &linked);
    if (!linked)
        return false;
    glGenVertexArrays(1, &vertexArray);
    barBack = load("assets/textures/gui/boss_bar/red_background.png", 70, 10, 10);
    barFill = load("assets/textures/gui/boss_bar/red_progress.png", 220, 40, 40);
    omenIcon = loadIcon("bad_omen.png", 90, 20, 90);
    heroIcon = loadIcon("hero_of_the_village.png", 40, 160, 60);
    victoryText = word("VICTORY", 255, 215, 60);
    defeatText = word("DEFEAT", 230, 60, 60);
    return true;
}

void RaidHud::shutdown() {
    const GLuint textures[] = {barBack, barFill, omenIcon,  heroIcon,
                               victoryText, defeatText};
    glDeleteTextures(6, textures);
    glDeleteVertexArrays(1, &vertexArray);
    glDeleteProgram(program);
    program = 0;
}

void RaidHud::draw(int width, int height, const Raid& raid) const {
    if (program == 0 || width <= 0 || height <= 0 ||
        !(raid.active() || raid.hasBadOmen() || raid.isHero() || raid.showsResult()))
        return;
    GLint previousProgram = 0;
    GLint previousArray = 0;
    GLint previousTexture = 0;
    glGetIntegerv(GL_CURRENT_PROGRAM, &previousProgram);
    glGetIntegerv(GL_VERTEX_ARRAY_BINDING, &previousArray);
    glActiveTexture(GL_TEXTURE0);
    glGetIntegerv(GL_TEXTURE_BINDING_2D, &previousTexture);
    const GLboolean depth = glIsEnabled(GL_DEPTH_TEST);
    const GLboolean blend = glIsEnabled(GL_BLEND);
    const GLboolean cull = glIsEnabled(GL_CULL_FACE);
    glDisable(GL_DEPTH_TEST);
    glDisable(GL_CULL_FACE);
    glEnable(GL_BLEND);
    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
    glUseProgram(program);
    glUniform1i(glGetUniformLocation(program, "picture"), 0);
    glBindVertexArray(vertexArray);

    const float scale = static_cast<float>(std::max(1, std::min(width / 320, height / 240)));
    const auto quad = [&](GLuint texture, float x, float y, float w, float h, float part) {
        glBindTexture(GL_TEXTURE_2D, texture);
        glUniform4f(glGetUniformLocation(program, "rect"), x / width * 2.0f - 1.0f,
                    1.0f - (y + h) / height * 2.0f, w / width * 2.0f, h / height * 2.0f);
        glUniform1f(glGetUniformLocation(program, "uMax"), part);
        glDrawArrays(GL_TRIANGLE_STRIP, 0, 4);
    };
    if (raid.active()) {
        const float x = (width - 182.0f * scale) * 0.5f;
        quad(barBack, x, 12.0f * scale, 182.0f * scale, 5.0f * scale, 1.0f);
        const float part = std::clamp(raid.progress(), 0.0f, 1.0f);
        quad(barFill, x, 12.0f * scale, 182.0f * scale * part, 5.0f * scale, part);
    }
    if (raid.showsResult()) { // RAID_END: big word under the bar
        const float wide = (raid.won() ? 7.0f : 6.0f) * 6.0f * 3.0f * scale;
        quad(raid.won() ? victoryText : defeatText, (width - wide) * 0.5f, 40.0f * scale, wide,
             21.0f * scale, 1.0f);
    }
    float iconX = width - 22.0f * scale;
    const auto icon = [&](GLuint texture) {
        quad(texture, iconX, 24.0f * scale, 18.0f * scale, 18.0f * scale, 1.0f);
        iconX -= 22.0f * scale;
    };
    if (raid.hasBadOmen())
        icon(omenIcon);
    if (raid.isHero())
        icon(heroIcon);

    glBindTexture(GL_TEXTURE_2D, static_cast<GLuint>(previousTexture));
    glBindVertexArray(static_cast<GLuint>(previousArray));
    glUseProgram(static_cast<GLuint>(previousProgram));
    if (depth)
        glEnable(GL_DEPTH_TEST);
    if (cull)
        glEnable(GL_CULL_FACE);
    if (!blend)
        glDisable(GL_BLEND);
}
