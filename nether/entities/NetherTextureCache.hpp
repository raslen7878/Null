#pragma once

#include <GL/glew.h>

#include <string>
#include <unordered_map>

namespace nether {

class TextureCache {
public:
    TextureCache() = default;
    ~TextureCache();

    TextureCache(const TextureCache&) = delete;
    TextureCache& operator=(const TextureCache&) = delete;

    // Returns the cached texture, or loads it on first use.
    // Must be called while a valid OpenGL context is current.
    GLuint get(const std::string& path);

    // Call before destroying the OpenGL context.
    void clear();

private:
    std::unordered_map<std::string, GLuint> textures;
};

} // namespace nether
