#pragma once
// VILLAGE_V1: a village built in code (our own layout), stamped by the structure system.
#include "StructureData.hpp"

namespace village {
const structures::Kind* kind();
}

namespace structures {
// Villages assembled from the .nbt files (src/VillageData.cpp); nullptr when not generated.
const Kind* villageDataKind(const char* name);
}
