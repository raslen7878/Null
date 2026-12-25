#pragma once

// WATER_FLOW_LOOK: animates the flowing-water tile of the block atlas (like WaterAnimation).
// generate_atlas.py writes water_flow_frames.bin next to the atlas.

#include <GL/glew.h>

#include "Chunk.hpp"
#include "TextureAtlasLayout.hpp"

#include <cstddef>
#include <cstdint>
#include <fstream>
#include <iterator>
#include <string>
#include <vector>

class WaterFlowAnimation {
  public:
    // `directory` is the folder of the atlas (it holds water_flow_frames.bin).
    bool initialize(GLuint atlasTexture, const std::string& directory) {
        atlas = atlasTexture;
        tile = static_cast<int>(TextureTile::WaterFlow);
        std::ifstream input(directory + "/water_flow_frames.bin", std::ios::binary);
        if (!input)
            return false;
        const std::vector<unsigned char> bytes((std::istreambuf_iterator<char>(input)),
                                               std::istreambuf_iterator<char>());
        if (bytes.size() < 4 + CellBytes || (bytes.size() - 4) % CellBytes != 0)
            return false;
        const std::uint32_t milliseconds =
            static_cast<std::uint32_t>(bytes[0]) | static_cast<std::uint32_t>(bytes[1]) << 8 |
            static_cast<std::uint32_t>(bytes[2]) << 16 | static_cast<std::uint32_t>(bytes[3]) << 24;
        if (milliseconds == 0 || milliseconds > 5000)
            return false;
        stepSeconds = static_cast<float>(milliseconds) / 1000.0f;
        frames.assign(bytes.begin() + 4, bytes.end());
        count = frames.size() / CellBytes;
        return true;
    }

    void update(float deltaTime) {
        if (count == 0 || deltaTime <= 0.0f)
            return;
        elapsed += deltaTime;
        const std::size_t frame = static_cast<std::size_t>(elapsed / stepSeconds) % count;
        if (frame == shown)
            return;
        shown = frame;
        GLint previousActive = 0;
        GLint previousTexture = 0;
        GLint previousAlignment = 4;
        glGetIntegerv(GL_ACTIVE_TEXTURE, &previousActive);
        glActiveTexture(GL_TEXTURE0);
        glGetIntegerv(GL_TEXTURE_BINDING_2D, &previousTexture);
        glGetIntegerv(GL_UNPACK_ALIGNMENT, &previousAlignment);
        glPixelStorei(GL_UNPACK_ALIGNMENT, 1);
        glBindTexture(GL_TEXTURE_2D, atlas);
        const int column = tile % TextureAtlasLayout::BlockColumns;
        const int row = tile / TextureAtlasLayout::BlockColumns;
        glTexSubImage2D(GL_TEXTURE_2D, 0, column * Cell, row * Cell, Cell, Cell, GL_RGBA,
                        GL_UNSIGNED_BYTE, frames.data() + shown * CellBytes);
        glPixelStorei(GL_UNPACK_ALIGNMENT, previousAlignment);
        glBindTexture(GL_TEXTURE_2D, static_cast<GLuint>(previousTexture));
        glActiveTexture(static_cast<GLenum>(previousActive));
    }

  private:
    static constexpr int Cell = TextureAtlasLayout::BlockCellSize;
    static constexpr std::size_t CellBytes = static_cast<std::size_t>(Cell) * Cell * 4;

    GLuint atlas{0};
    int tile{0};
    float stepSeconds{0.05f};
    float elapsed{0.0f};
    std::size_t count{0};
    std::size_t shown{static_cast<std::size_t>(-1)};
    std::vector<unsigned char> frames;
};
