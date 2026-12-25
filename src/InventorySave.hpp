#pragma once

#include "Inventory.hpp"

#include <filesystem>
#include <string>

bool saveInventory(const std::filesystem::path& worldDirectory, const Inventory& inventory,
                   const ItemStack& carried, std::string& error);
bool loadInventory(const std::filesystem::path& worldDirectory, Inventory& inventory,
                   ItemStack& carried, std::string& error);
