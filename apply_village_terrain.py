#!/usr/bin/env python3
"""VILLAGE_BEARD: the ground is levelled around new villages (hills cut, holes filled, trees removed).

    python3 apply_village_terrain.py      (project root), then build and make a NEW world
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent
P = ROOT / "src/World.cpp"
text = P.read_text(encoding="utf-8")


def edit(old, new):
    global text
    if text.count(old) != 1:
        raise SystemExit(f"ERROR: World.cpp: expected once: {old!r}. Nothing written.")
    text = text.replace(old, new)


if "VILLAGE_BEARD" in text:
    raise SystemExit("already applied")

CODE = r'''// VILLAGE_BEARD: for every column in and around a variant, the nearest column that has blocks.
constexpr int BeardRadius = 12;

struct BeardMap {
    int width = 0;
    std::vector<int> nearX, nearZ;
    std::vector<unsigned char> distance; // above BeardRadius: too far to matter
};

const BeardMap& beardMap(const structures::Variant& v) {
    static std::mutex mutex; // chunk workers share the maps
    static std::map<const structures::Variant*, BeardMap> maps;
    const std::lock_guard<std::mutex> lock(mutex);
    BeardMap& map = maps[&v];
    if (map.width != 0)
        return map;
    map.width = v.sizeX + 2 * BeardRadius;
    const int depth = v.sizeZ + 2 * BeardRadius;
    const std::size_t cells = static_cast<std::size_t>(map.width) * static_cast<std::size_t>(depth);
    map.nearX.assign(cells, 0);
    map.nearZ.assign(cells, 0);
    map.distance.assign(cells, 255);
    std::vector<std::pair<int, int>> queue; // padded coordinates
    for (int z = 0; z < v.sizeZ; ++z)
        for (int x = 0; x < v.sizeX; ++x)
            for (int y = 0; y < v.sizeY; ++y) {
                const Block block = structures::blockAt(v, 0, x, y, z);
                if (block == structures::IgnoreBlock || block == Block::Air)
                    continue;
                const int i = (z + BeardRadius) * map.width + x + BeardRadius;
                map.distance[i] = 0;
                map.nearX[i] = x;
                map.nearZ[i] = z;
                queue.emplace_back(x + BeardRadius, z + BeardRadius);
                break;
            }
    for (std::size_t head = 0; head < queue.size(); ++head) {
        const auto [x, z] = queue[head];
        const int from = z * map.width + x;
        if (map.distance[from] >= BeardRadius)
            continue;
        for (int dz = -1; dz <= 1; ++dz)
            for (int dx = -1; dx <= 1; ++dx) {
                const int nx = x + dx, nz = z + dz;
                if (nx < 0 || nz < 0 || nx >= map.width || nz >= depth)
                    continue;
                const int to = nz * map.width + nx;
                if (map.distance[to] != 255)
                    continue;
                map.distance[to] = static_cast<unsigned char>(map.distance[from] + 1);
                map.nearX[to] = map.nearX[from];
                map.nearZ[to] = map.nearZ[from];
                queue.emplace_back(nx, nz);
            }
    }
    return map;
}

// Runs before the village is stamped. The ground may differ by one block per block of distance.
void levelVillageGround(Chunk& chunk, const ColumnGrid& grid, const StructureSite& site) {
    const structures::Variant& v = *site.variant;
    const BeardMap& map = beardMap(v);
    for (int localZ = 0; localZ < ChunkSize; ++localZ) {
        for (int localX = 0; localX < ChunkSize; ++localX) {
            int cellX = 0;
            int cellZ = 0;
            structures::toLocal(v, site.turn, chunk.x * ChunkSize + localX - site.minX,
                                chunk.z * ChunkSize + localZ - site.minZ, cellX, cellZ);
            const int px = cellX + BeardRadius;
            const int pz = cellZ + BeardRadius;
            if (px < 0 || pz < 0 || px >= map.width || pz >= v.sizeZ + 2 * BeardRadius)
                continue;
            const int i = pz * map.width + px;
            const int distance = map.distance[i];
            const int ground = grid.at(localX, localZ).height;
            if (distance > BeardRadius || ground < SeaY) // rivers and lakes stay
                continue;
            int anchorX = map.nearX[i];
            int anchorZ = map.nearZ[i];
            if (!structures::villageGroundAnchor(v, map.nearX[i], map.nearZ[i], anchorX, anchorZ))
                return; // not a village from the .nbt files
            int turnedX = 0;
            int turnedZ = 0;
            structures::toTurned(v, site.turn, anchorX, anchorZ, turnedX, turnedZ);
            const int surface = sampleColumn(site.seed, site.minX + turnedX, site.minZ + turnedZ,
                                             site.generatorVersion).height;
            const int target = site.centerHeight +
                               std::clamp(std::max(surface, SeaY) - site.centerHeight, -10, 10);
            const int level = std::clamp(ground, target - distance, target + distance);
            if (ground < 2 || ground >= ChunkHeight || level < 1 || level >= ChunkHeight)
                continue;
            const Block top = chunk.get(localX, ground, localZ);
            const Block under = chunk.get(localX, ground - 1, localZ);
            // Plants and trees go; the columns the village stands on are cleared high up.
            const int clearTo = std::min(ChunkHeight - 1, std::max(ground, level) + 24);
            for (int y = level + 1; y <= clearTo; ++y)
                chunk.set(localX, y, localZ, Block::Air);
            if (level != ground) {
                for (int y = ground; y < level; ++y)
                    chunk.set(localX, y, localZ, under);
                chunk.set(localX, level, localZ, top);
            }
        }
    }
}

void stampStructure(Chunk& chunk, const ColumnGrid& grid, const StructureSite& site) {
'''
edit("void stampStructure(Chunk& chunk, const ColumnGrid& grid, const StructureSite& site) {\n", CODE)
edit("                if (findStructureSite(seed, generatorVersion, rule, *kind, cellX, cellZ, site))\n"
     "                    stampStructure(chunk, grid, site);\n",
     "                if (findStructureSite(seed, generatorVersion, rule, *kind, cellX, cellZ, site)) {\n"
     "                    if (rule.javaSpread) // VILLAGE_BEARD: older worlds keep their terrain\n"
     "                        levelVillageGround(chunk, grid, site);\n"
     "                    stampStructure(chunk, grid, site);\n"
     "                }\n")
for header in ("map", "mutex", "vector"):
    if f"#include <{header}>\n" not in text:
        text = text.replace("#include <", f"#include <{header}>\n#include <", 1)
P.write_text(text, encoding="utf-8")
print("VILLAGE_BEARD applied")
