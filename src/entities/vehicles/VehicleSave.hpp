#pragma once

#include <filesystem>
#include <string>

class EntityManager;

// Boats and minecarts, with their chests, in <world>/vehicles.dat.
bool saveVehicles(const std::filesystem::path& worldDirectory, const EntityManager& entities,
                  std::string& error);
// A missing file is not an error. Nothing is spawned when the file is damaged.
bool loadVehicles(const std::filesystem::path& worldDirectory, EntityManager& entities,
                  std::string& error);
