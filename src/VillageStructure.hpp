#pragma once
// VILLAGE_V1: a village built in code (our own layout), stamped by the structure system.
#include "StructureData.hpp"

namespace village {
const structures::Kind* kind();
}

namespace structures {
// Villages assembled from the .nbt files (src/VillageData.cpp); nullptr when not generated.
const Kind* villageDataKind(const char* name);
// VILLAGE_TERRAIN: the column whose ground height moves the column (lx, lz) of a village variant.
bool villageGroundAnchor(const Variant& v, int lx, int lz, int& anchorX, int& anchorZ);
// VILLAGE_LOOT: the table of the chest at this cell of a variant, or nullptr.
const char* villageChestTable(const Variant& v, int lx, int ly, int lz);
}
