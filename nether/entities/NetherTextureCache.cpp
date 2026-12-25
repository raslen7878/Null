#include "NetherTextureCache.hpp"

#include "TextureAtlas.hpp"

#include <iostream>
#include <utility>

namespace nether {

TextureCache::~TextureCache() {
    clear();
}

GLuint TextureCache::get(const std::string& path) {
    const auto found = textures.find(path);
    if (found != textures.end()) {
        return found->second;
    }

    const GLuint texture = loadTextureAtlas(path);
    if (texture == 0) {
        std::cerr << "[NetherTextureCache] Failed to load: "
                  << path << '\n';
        return 0;
    }

    textures.emplace(path, texture);
    std::cout << "[NetherTextureCache] Loaded: " << path << '\n';
    return texture;
}

void TextureCache::clear() {
    for (const auto& entry : textures) {
        if (entry.second != 0) {
            glDeleteTextures(1, &entry.second);
        }
    }

    textures.clear();
}

} // namespace nether
