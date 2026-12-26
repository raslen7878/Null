// TIME-SAVE: the time of day and the day count in <world>/time.txt
#pragma once

#include "DayNightCycle.hpp"

#include <filesystem>
#include <fstream>

inline void loadTime(const std::filesystem::path& directory, DayNightCycle& cycle) {
    std::ifstream file(directory / "time.txt");
    float phase = 0.0f;
    unsigned long long days = 0;
    if (file >> phase >> days && phase >= 0.0f && phase < 1.0f)
        cycle.restore(phase, days);
}

inline bool saveTime(const std::filesystem::path& directory, const DayNightCycle& cycle) {
    std::error_code code;
    std::filesystem::create_directories(directory, code);
    std::ofstream file(directory / "time.txt", std::ios::trunc);
    file.precision(9);
    file << cycle.phase() << ' ' << cycle.days() << '\n';
    return static_cast<bool>(file.flush());
}
