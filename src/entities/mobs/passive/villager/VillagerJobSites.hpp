// VILLAGER-JOB-SITES: one job-site block belongs to one villager
#pragma once

#include <algorithm>
#include <utility>
#include <vector>

namespace villager_jobs {

struct Cell {
    int x{0};
    int y{0};
    int z{0};
    bool operator==(const Cell& other) const {
        return x == other.x && y == other.y && z == other.z;
    }
};

inline std::vector<std::pair<Cell, const void*>>& claims() {
    static std::vector<std::pair<Cell, const void*>> list;
    return list;
}

inline bool claimedByOther(const Cell& cell, const void* owner) {
    return std::any_of(claims().begin(), claims().end(), [&](const auto& claim) {
        return claim.first == cell && claim.second != owner;
    });
}

inline void release(const void* owner) {
    auto& list = claims();
    list.erase(std::remove_if(list.begin(), list.end(),
                              [owner](const auto& claim) { return claim.second == owner; }),
               list.end());
}

inline void claim(const Cell& cell, const void* owner) {
    release(owner);
    claims().emplace_back(cell, owner);
}

} // namespace villager_jobs
