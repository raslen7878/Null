#pragma once

#include <vector>

namespace end_dim {

// Reads any PNG (palette, gray, RGB...) as 8-bit RGBA, rows from the top.
// Returns false (and prints why) when the file cannot be read.
bool readPngRgba(const char* path, std::vector<unsigned char>& pixels, int& width, int& height);

}
