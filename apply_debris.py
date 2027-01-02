#!/usr/bin/env python3
# Ancient debris like Minecraft's two features. Run from the project root.
import pathlib, sys

path = pathlib.Path("nether/NetherWorld.cpp")
source = path.read_text()
if "ancientDebrisAt" in source:
    sys.exit("Already applied.")

start = source.find("    // Ancient debris: tiny, rare veins")
end = source.find("    constexpr int VeinCell = 3;", start)
head = "// Ore veins are small blobs:"
if start < 0 or end < 0 or source.count(head) != 1:
    sys.exit("nether/NetherWorld.cpp: old debris code not found. Nothing was changed.")

source = (source[:start]
          + "    if (ancientDebrisAt(seed, worldX, y, worldZ))\n"
          + "        return Block::AncientDebris;\n"
          + source[end:])

function = '''// ANCIENT_DEBRIS: per chunk, one "large" vein (size 3, y 8..24, most around 16) and
// one "small" vein (size 2, y 8..119). A block touching air is dropped.
bool ancientDebrisAt(std::uint64_t seed, int worldX, int y, int worldZ) {
    const int chunkX = floorDivide(worldX, 16);
    const int chunkZ = floorDivide(worldZ, 16);
    for (int vein = 0; vein < 2; ++vein) {
        std::uint32_t draw = 0;
        const auto random = [&](int count) { // 0 .. count-1
            return static_cast<int>(
                blockHash(seed + 0xde5b15ULL, chunkX, static_cast<int>(vein * 64 + draw++),
                          chunkZ) %
                static_cast<std::uint32_t>(count));
        };
        const bool large = vein == 0;
        const int originX = chunkX * 16 + 2 + random(12);
        const int originZ = chunkZ * 16 + 2 + random(12);
        const int originY = large ? 8 + (random(9) + random(9)) : 8 + random(112);
        const int tries = random((large ? 3 : 2) + 1);
        for (int i = 0; i < tries; ++i) {
            const auto offset = [&] { // triangular, -i .. i
                const float a = static_cast<float>(random(1000)) / 1000.0f;
                const float b = static_cast<float>(random(1000)) / 1000.0f;
                return static_cast<int>(std::lround((a - b) * static_cast<float>(i)));
            };
            const int dx = offset();
            const int dy = offset();
            const int dz = offset();
            if (originX + dx != worldX || originY + dy != y || originZ + dz != worldZ)
                continue;
            constexpr int Sides[6][3] = {{1, 0, 0},  {-1, 0, 0}, {0, 1, 0},
                                         {0, -1, 0}, {0, 0, 1},  {0, 0, -1}};
            for (const auto& side : Sides) {
                const int ny = y + side[1];
                if (ny > World::LavaSeaLevel && // lava is not air
                    densityAt(seed, worldX + side[0], ny, worldZ + side[2]) <= 0.0f)
                    return false;
            }
            return true;
        }
    }
    return false;
}

'''
source = source.replace(head, function + head)
path.with_name("NetherWorld.cpp.before_debris").write_text(path.read_text())
path.write_text(source)
print("patched nether/NetherWorld.cpp")
