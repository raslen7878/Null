#pragma once

#include <fstream>
#include <filesystem>
#include <iterator>
#include <regex>
#include <string>
#include <unordered_map>
#include <utility>
#include <vector>

#include "TextureAtlas.hpp"

// Minimal loader for Minecraft-style particle descriptions: {"textures":["..."]}.
struct ParticleDescription {
    std::vector<std::string> textures;

    static bool load(const std::string& path, ParticleDescription& result) {
        std::ifstream file(path);
        if (!file)
            return false;
        const std::string json{std::istreambuf_iterator<char>(file),
                               std::istreambuf_iterator<char>()};
        static const std::regex textureArray(R"("textures"\s*:\s*\[([^\]]*)\])");
        static const std::regex textureString(R"re("((?:[^"\\]|\\.)*)")re");
        std::smatch arrayMatch;
        if (!std::regex_search(json, arrayMatch, textureArray))
            return false;

        std::vector<std::string> parsed;
        const std::string arrayContents = arrayMatch[1].str();
        for (std::sregex_iterator it(arrayContents.begin(), arrayContents.end(), textureString), end;
             it != end; ++it) {
            parsed.push_back((*it)[1].str());
        }
        result.textures = std::move(parsed);
        return true;
    }
};

// Loads all particle descriptions and caches each referenced texture once. Frame order from
// each JSON is preserved so animated providers can use the same sequence as Java's SpriteSet.
class ParticleResources {
  public:
    bool reload(const std::string& descriptionsDirectory, const std::string& textureDirectory) {
        clear();
        namespace fs = std::filesystem;
        std::error_code error;
        if (!fs::is_directory(descriptionsDirectory, error))
            return false;
        for (const auto& entry : fs::directory_iterator(descriptionsDirectory, error)) {
            if (error || !entry.is_regular_file() || entry.path().extension() != ".json")
                continue;
            ParticleDescription description;
            if (!ParticleDescription::load(entry.path().string(), description))
                continue;
            auto& frameSet = descriptions_[entry.path().stem().string()];
            for (const std::string& identifier : description.textures)
                frameSet.push_back(loadTexture(normalizeTextureName(identifier), textureDirectory));
        }
        return !descriptions_.empty();
    }

    GLuint texture(const std::string& fileName, const std::string& textureDirectory) {
        return loadTexture(fileName, textureDirectory);
    }

    const std::vector<GLuint>* frames(const std::string& descriptionName) const {
        const auto found = descriptions_.find(descriptionName);
        return found == descriptions_.end() ? nullptr : &found->second;
    }

    void clear() {
        for (const auto& [name, textureId] : textures_) {
            (void)name;
            if (textureId != 0)
                glDeleteTextures(1, &textureId);
        }
        textures_.clear();
        descriptions_.clear();
    }

  private:
    std::unordered_map<std::string, GLuint> textures_;
    std::unordered_map<std::string, std::vector<GLuint>> descriptions_;

    static std::string normalizeTextureName(std::string identifier) {
        const std::size_t namespaceSeparator = identifier.find(':');
        if (namespaceSeparator != std::string::npos)
            identifier.erase(0, namespaceSeparator + 1);
        constexpr const char* ParticleDirectory = "particle/";
        if (identifier.rfind(ParticleDirectory, 0) == 0)
            identifier.erase(0, std::char_traits<char>::length(ParticleDirectory));
        if (identifier.size() < 4 || identifier.substr(identifier.size() - 4) != ".png")
            identifier += ".png";
        return identifier;
    }

    GLuint loadTexture(const std::string& fileName, const std::string& textureDirectory) {
        const auto found = textures_.find(fileName);
        if (found != textures_.end())
            return found->second;
        LoadedImage image;
        const GLuint textureId = loadPngRgba(textureDirectory + "/" + fileName, image)
                                     ? createTexture(image)
                                     : 0;
        textures_.emplace(fileName, textureId);
        return textureId;
    }
};
