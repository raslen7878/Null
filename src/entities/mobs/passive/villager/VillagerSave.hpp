// VILLAGER-SAVE: villagers of the overworld in <world>/mobs.dat
#pragma once

#include "entities/core/EntityManager.hpp"

#include <cstdint>
#include <filesystem>
#include <string>
#include <vector>

class World;

class VillagerStore {
  public:
    // Reads <directory>/mobs.dat. A missing file is fine. After a failed read, save()
    // refuses to write, so a damaged file is never replaced.
    bool load(const std::filesystem::path& directory, std::string& error);
    // Spawns the loaded villagers whose chunk is loaded. Call every frame.
    void spawnReady(World& world, EntityManager& entities);
    // Writes the living villagers plus those still waiting for their chunk.
    bool save(const std::filesystem::path& directory, const EntityManager& entities,
              std::string& error) const;

  private:
    struct Record {
        std::uint16_t type{0};
        std::vector<std::uint8_t> data;
    };
    std::vector<Record> pending; // unknown types stay here and are written back
    bool writable{true};
};
