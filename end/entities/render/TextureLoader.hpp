#pragma once

#include <GL/glew.h>

#include <string>
#include <vector>

namespace end_dim {

// Any PNG (palette, RGB, RGBA...) as an RGBA texture with nearest filtering.
// Returns 0 (and prints why) when the file cannot be read.
// outWidth / outHeight (optional) receive the size of the picture in pixels.
GLuint loadPngTexture(const char* path, bool repeat = false, int* outWidth = nullptr,
                      int* outHeight = nullptr);

// An RGBA picture already in memory, as a texture (nearest filtering).
GLuint createTextureRgba(const unsigned char* pixels, int width, int height, bool repeat = false);

// Several same-sized PNGs stacked into one texture, the first one on top
// (frame i occupies v in [i / n, (i + 1) / n]). Returns 0 if any is missing
// or the sizes differ.
GLuint loadPngStrip(const std::vector<std::string>& paths);

}
