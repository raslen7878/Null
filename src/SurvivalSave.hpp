#pragma once

#include "SurvivalStats.hpp"

#include <filesystem>
#include <string>

bool saveSurvivalStats(const std::filesystem::path& worldDirectory, const SurvivalStats& stats,
                       std::string& error);
bool loadSurvivalStats(const std::filesystem::path& worldDirectory, SurvivalStats& stats,
                       std::string& error);
