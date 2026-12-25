#include "PngReader.hpp"

#include <png.h>

#include <iostream>

namespace end_dim {

bool readPngRgba(const char* path, std::vector<unsigned char>& pixels, int& width, int& height) {
    png_image image{};
    image.version = PNG_IMAGE_VERSION;
    if (png_image_begin_read_from_file(&image, path) == 0) {
        std::cerr << "Could not read " << path << ": " << image.message << '\n';
        png_image_free(&image);
        return false;
    }
    image.format = PNG_FORMAT_RGBA;
    pixels.assign(PNG_IMAGE_SIZE(image), 0);
    if (png_image_finish_read(&image, nullptr, pixels.data(), 0, nullptr) == 0) {
        std::cerr << "Could not decode " << path << ": " << image.message << '\n';
        return false;
    }
    width = static_cast<int>(image.width);
    height = static_cast<int>(image.height);
    return true;
}

}
