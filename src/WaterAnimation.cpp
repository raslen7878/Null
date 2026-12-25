#include "WaterAnimation.hpp"

#include "Chunk.hpp"
#include "TextureAtlasLayout.hpp"

#include <algorithm>
#include <fstream>

namespace {

constexpr int Cell = TextureAtlasLayout::BlockCellSize;
constexpr std::size_t FrameBytes = static_cast<std::size_t>(Cell) * Cell * 4;
constexpr float FrameSeconds = 0.1f; // Minecraft: 2 ticks per water frame

} // namespace

bool WaterAnimation::initialize(GLuint blockAtlas, const std::string& framesPath) {
    frames.clear();
    frameCount = 0;
    currentFrame = 0;
    timer = 0.0f;
    atlas = 0;

    std::ifstream file(framesPath, std::ios::binary | std::ios::ate);
    if (!file)
        return false;
    const std::streamsize size = file.tellg();
    if (size < static_cast<std::streamsize>(FrameBytes) ||
        static_cast<std::size_t>(size) % FrameBytes != 0) {
        return false;
    }
    frames.resize(static_cast<std::size_t>(size));
    file.seekg(0);
    file.read(reinterpret_cast<char*>(frames.data()), size);
    if (!file) {
        frames.clear();
        return false;
    }
    frameCount = static_cast<int>(static_cast<std::size_t>(size) / FrameBytes);

    const int tile = static_cast<int>(TextureTile::Water);
    cellX = (tile % TextureAtlasLayout::BlockColumns) * Cell;
    cellY = (tile / TextureAtlasLayout::BlockColumns) * Cell;
    atlas = blockAtlas;

    GLint previous = 0;
    GLint minFilter = GL_NEAREST;
    glActiveTexture(GL_TEXTURE0);
    glGetIntegerv(GL_TEXTURE_BINDING_2D, &previous);
    glBindTexture(GL_TEXTURE_2D, atlas);
    glGetTexParameteriv(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, &minFilter);
    glBindTexture(GL_TEXTURE_2D, static_cast<GLuint>(previous));
    regenerateMipmaps = minFilter != GL_NEAREST && minFilter != GL_LINEAR;
    return true;
}

void WaterAnimation::update(float deltaTime) {
    if (frameCount <= 1 || atlas == 0)
        return;
    timer += std::clamp(deltaTime, 0.0f, 0.25f);
    if (timer < FrameSeconds)
        return;
    const int steps = static_cast<int>(timer / FrameSeconds);
    timer -= static_cast<float>(steps) * FrameSeconds;
    currentFrame = (currentFrame + steps) % frameCount;
    upload();
}

void WaterAnimation::upload() const {
    GLint previous = 0;
    glActiveTexture(GL_TEXTURE0);
    glGetIntegerv(GL_TEXTURE_BINDING_2D, &previous);
    glBindTexture(GL_TEXTURE_2D, atlas);
    glTexSubImage2D(GL_TEXTURE_2D, 0, cellX, cellY, Cell, Cell, GL_RGBA, GL_UNSIGNED_BYTE,
                    frames.data() + static_cast<std::size_t>(currentFrame) * FrameBytes);
    if (regenerateMipmaps)
        glGenerateMipmap(GL_TEXTURE_2D);
    glBindTexture(GL_TEXTURE_2D, static_cast<GLuint>(previous));
}
