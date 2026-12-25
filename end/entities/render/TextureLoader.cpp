#include "TextureLoader.hpp"

#include <png.h>

#include <iostream>
#include <vector>

namespace end_dim {

GLuint loadPngTexture(const char* path, bool repeat, int* outWidth, int* outHeight) {
    png_image image{};
    image.version = PNG_IMAGE_VERSION;
    if (png_image_begin_read_from_file(&image, path) == 0) {
        std::cerr << "Could not read " << path << ": " << image.message << '\n';
        png_image_free(&image);
        return 0;
    }
    image.format = PNG_FORMAT_RGBA;
    if (outWidth != nullptr) *outWidth = static_cast<int>(image.width);
    if (outHeight != nullptr) *outHeight = static_cast<int>(image.height);
    std::vector<unsigned char> pixels(PNG_IMAGE_SIZE(image));
    if (png_image_finish_read(&image, nullptr, pixels.data(), 0, nullptr) == 0) {
        std::cerr << "Could not decode " << path << ": " << image.message << '\n';
        return 0;
    }
    GLuint texture = 0;
    glGenTextures(1, &texture);
    glBindTexture(GL_TEXTURE_2D, texture);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_NEAREST);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_NEAREST);
    const GLint wrap = repeat ? GL_REPEAT : GL_CLAMP_TO_EDGE;
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, wrap);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, wrap);
    glPixelStorei(GL_UNPACK_ALIGNMENT, 1);
    glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA8, static_cast<GLsizei>(image.width),
                 static_cast<GLsizei>(image.height), 0, GL_RGBA, GL_UNSIGNED_BYTE,
                 pixels.data());
    return texture;
}

GLuint loadPngStrip(const std::vector<std::string>& paths) {
    if (paths.empty()) return 0;
    std::vector<unsigned char> all;
    png_uint_32 frameWidth = 0;
    png_uint_32 frameHeight = 0;
    for (const std::string& path : paths) {
        png_image image{};
        image.version = PNG_IMAGE_VERSION;
        if (png_image_begin_read_from_file(&image, path.c_str()) == 0) {
            std::cerr << "Could not read " << path << ": " << image.message << '\n';
            png_image_free(&image);
            return 0;
        }
        image.format = PNG_FORMAT_RGBA;
        if (frameWidth == 0) {
            frameWidth = image.width;
            frameHeight = image.height;
        } else if (image.width != frameWidth || image.height != frameHeight) {
            std::cerr << path << " has a different size from the other frames\n";
            png_image_free(&image);
            return 0;
        }
        std::vector<unsigned char> pixels(PNG_IMAGE_SIZE(image));
        if (png_image_finish_read(&image, nullptr, pixels.data(), 0, nullptr) == 0) {
            std::cerr << "Could not decode " << path << ": " << image.message << '\n';
            return 0;
        }
        all.insert(all.end(), pixels.begin(), pixels.end());
    }
    GLuint texture = 0;
    glGenTextures(1, &texture);
    glBindTexture(GL_TEXTURE_2D, texture);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_NEAREST);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_NEAREST);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
    glPixelStorei(GL_UNPACK_ALIGNMENT, 1);
    glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA8, static_cast<GLsizei>(frameWidth),
                 static_cast<GLsizei>(frameHeight * paths.size()), 0, GL_RGBA,
                 GL_UNSIGNED_BYTE, all.data());
    return texture;
}

GLuint createTextureRgba(const unsigned char* pixels, int width, int height, bool repeat) {
    if (pixels == nullptr || width <= 0 || height <= 0) return 0;
    GLuint texture = 0;
    glGenTextures(1, &texture);
    glBindTexture(GL_TEXTURE_2D, texture);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_NEAREST);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_NEAREST);
    const GLint wrap = repeat ? GL_REPEAT : GL_CLAMP_TO_EDGE;
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, wrap);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, wrap);
    glPixelStorei(GL_UNPACK_ALIGNMENT, 1);
    glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA8, width, height, 0, GL_RGBA, GL_UNSIGNED_BYTE, pixels);
    return texture;
}

}
