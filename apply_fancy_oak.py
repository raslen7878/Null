#!/usr/bin/env python3
# Fancy oaks in plains, forest and flower forest (NEW worlds). Needs apply_trees.py first.
import pathlib, re, sys

S, W = "src/WorldSave.hpp", "src/World.cpp"
save = pathlib.Path(S).read_text()
world = pathlib.Path(W).read_text()
if "VanillaTreeGeneratorVersion" not in save:
    sys.exit("Run apply_trees.py first.")
if "FancyOakGeneratorVersion" in save:
    sys.exit("Already applied.")

current = re.search(r"    static constexpr std::uint32_t GeneratorVersion = (\w+);[^\n]*\n", save)
number = current and re.search(r"\b" + current.group(1) + r" = (\d+);", save)
if not number:
    sys.exit(f"{S}: GeneratorVersion not found. Nothing was changed.")
new_save = save.replace(current.group(0),
    f"    static constexpr std::uint32_t FancyOakGeneratorVersion = {int(number.group(1)) + 1}; // FANCY_OAK\n"
    "    static constexpr std::uint32_t GeneratorVersion = FancyOakGeneratorVersion;\n")

CODE = r'''            // FANCY_OAK: a tall trunk, a few rising branches and a leaf blob on each end.
            // It stays within 5 blocks of the trunk (ColumnGrid::Margin).
            if (generatorVersion >= WorldSave::FancyOakGeneratorVersion &&
                hasVanillaTrees(column.biome) && kind == TreeKind::Oak &&
                seededHash(fieldSeed(seed, 341), worldX, 0, worldZ) %
                        (column.biome == BiomeType::Plains ? 3U : 10U) ==
                    0U) {
                int draw = 1;
                const auto random = [&](int count) {
                    return static_cast<int>(seededHash(fieldSeed(seed, 341), worldX, draw++,
                                                       worldZ) %
                                            static_cast<std::uint32_t>(count));
                };
                const int height = 7 + random(4); // 7 .. 10
                if (surface + height + 3 >= ChunkHeight)
                    continue;
                const auto put = [&](int x, int y, int z, Block block) {
                    const int localX = x - minX;
                    const int localZ = z - minZ;
                    if (!inside(localX, y, localZ))
                        return;
                    const Block here = chunk.get(localX, y, localZ);
                    // Wood may replace leaves, leaves only fill air.
                    if (here == Block::Air || (block == logBlock && here == leavesBlock))
                        chunk.set(localX, y, localZ, block);
                };
                const auto blob = [&](int x, int y, int z) {
                    constexpr int radius[4] = {1, 2, 2, 1};
                    for (int layer = 0; layer < 4; ++layer) {
                        const int r = radius[layer];
                        for (int dz = -r; dz <= r; ++dz)
                            for (int dx = -r; dx <= r; ++dx)
                                if (r == 1 || dx * dx + dz * dz <= 5) // round corners
                                    put(x + dx, y + layer - 1, z + dz, leavesBlock);
                    }
                };
                for (int dy = 1; dy <= height; ++dy)
                    put(worldX, surface + dy, worldZ, logBlock);
                blob(worldX, surface + height, worldZ);
                constexpr int dirs[8][2] = {{1, 0}, {1, 1},  {0, 1},  {-1, 1},
                                            {-1, 0}, {-1, -1}, {0, -1}, {1, -1}};
                const int branches = 3 + random(3);
                const int first = random(8);
                for (int i = 0; i < branches; ++i) {
                    const int* dir = dirs[(first + i * 3) % 8]; // spread around the trunk
                    const int length = 2 + random(2);
                    const int from = height / 2 + random(height / 3 + 1);
                    int x = worldX, y = surface + from, z = worldZ;
                    for (int step = 1; step <= length; ++step) {
                        x += dir[0];
                        z += dir[1];
                        y += step % 2; // rises every other block
                        put(x, y, z, logBlock);
                    }
                    blob(x, y, z);
                }
                continue;
            }

'''
anchor = "            if (kind == TreeKind::Dead) {\n"
if world.count(anchor) != 1:
    sys.exit(f"{W}: tree code not found. Nothing was changed.")
world = world.replace(anchor, CODE + anchor)

for name, text in ((S, new_save), (W, world)):
    path = pathlib.Path(name)
    path.with_name(path.name + ".before_fancy_oak").write_text(path.read_text())
    path.write_text(text)
    print("patched", name)
