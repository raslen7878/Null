#pragma once

// FIRE_ANIM: animates the two fire tiles of the block atlas (like WaterAnimation).
// generate_atlas.py writes fire_frames_0.bin / fire_frames_1.bin next to the atlas.

#include <GL/glew.h>

#include "Chunk.hpp"
#include "TextureAtlasLayout.hpp"

#include <cstddef>
#include <cstdint>
#include <fstream>
#include <iterator>
#include <string>
#include <vector>

class FireAnimation {
  public:
    // `directory` is the folder of the atlas (it holds fire_frames_0.bin and _1.bin).
    bool initialize(GLuint atlasTexture, const std::string& directory) {
        atlas = atlasTexture;
        const TextureTile tiles[2] = {TextureTile::Fire, TextureTile::Fire2};
        for (int i = 0; i < 2; ++i) {
            Track& track = tracks[i];
            track.tile = static_cast<int>(tiles[i]);
            std::ifstream input(directory + "/fire_frames_" + std::to_string(i) + ".bin",
                                std::ios::binary);
            if (!input)
                continue;
            const std::vector<unsigned char> bytes((std::istreambuf_iterator<char>(input)),
                                                   std::istreambuf_iterator<char>());
            if (bytes.size() < 4 + CellBytes || (bytes.size() - 4) % CellBytes != 0)
                continue;
            const std::uint32_t milliseconds = static_cast<std::uint32_t>(bytes[0]) |
                                               static_cast<std::uint32_t>(bytes[1]) << 8 |
                                               static_cast<std::uint32_t>(bytes[2]) << 16 |
                                               static_cast<std::uint32_t>(bytes[3]) << 24;
            if (milliseconds == 0 || milliseconds > 5000)
                continue;
            track.stepSeconds = static_cast<float>(milliseconds) / 1000.0f;
            track.frames.assign(bytes.begin() + 4, bytes.end());
            track.count = track.frames.size() / CellBytes;
            ready = true;
        }
        return ready;
    }

    void update(float deltaTime) {
        if (!ready || deltaTime <= 0.0f)
            return;
        elapsed += deltaTime;
        for (Track& track : tracks) {
            if (track.count == 0)
                continue;
            const std::size_t frame =
                static_cast<std::size_t>(elapsed / track.stepSeconds) % track.count;
            if (frame == track.shown)
                continue;
            track.shown = frame;
            upload(track);
        }
    }

  private:
    static constexpr int Cell = TextureAtlasLayout::BlockCellSize;
    static constexpr std::size_t CellBytes = static_cast<std::size_t>(Cell) * Cell * 4;

    struct Track {
        int tile{0};
        float stepSeconds{0.05f};
        std::size_t count{0};
        std::size_t shown{static_cast<std::size_t>(-1)};
        std::vector<unsigned char> frames;
    };

    void upload(const Track& track) {
        GLint previousActive = 0;
        GLint previousTexture = 0;
        GLint previousAlignment = 4;
        glGetIntegerv(GL_ACTIVE_TEXTURE, &previousActive);
        glActiveTexture(GL_TEXTURE0);
        glGetIntegerv(GL_TEXTURE_BINDING_2D, &previousTexture);
        glGetIntegerv(GL_UNPACK_ALIGNMENT, &previousAlignment);
        glPixelStorei(GL_UNPACK_ALIGNMENT, 1);
        glBindTexture(GL_TEXTURE_2D, atlas);
        const int column = track.tile % TextureAtlasLayout::BlockColumns;
        const int row = track.tile / TextureAtlasLayout::BlockColumns;
        glTexSubImage2D(GL_TEXTURE_2D, 0, column * Cell, row * Cell, Cell, Cell, GL_RGBA,
                        GL_UNSIGNED_BYTE, track.frames.data() + track.shown * CellBytes);
        glPixelStorei(GL_UNPACK_ALIGNMENT, previousAlignment);
        glBindTexture(GL_TEXTURE_2D, static_cast<GLuint>(previousTexture));
        glActiveTexture(static_cast<GLenum>(previousActive));
    }

    GLuint atlas{0};
    bool ready{false};
    float elapsed{0.0f};
    Track tracks[2];
};
