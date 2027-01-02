#!/usr/bin/env python3
# Chest shape like Minecraft: 14 x 14 x 14 with a latch that sticks out.
# Run from the project folder. Writes nothing unless every edit fits.
import re, sys

new = {}

def load(p):
    if p not in new:
        s = open(p, 'rb').read().decode()
        new[p] = [s.replace('\r\n', '\n'), '\r\n' in s]
    return new[p][0]

def edit(p, old, repl):
    s = load(p)
    if s.count(old) != 1:
        sys.exit(f'STOP, nothing changed: {p}: expected once, found {s.count(old)}: {old!r}')
    new[p][0] = s.replace(old, repl)

H, A = 'src/Chunk.hpp', 'src/ChestAnimation.hpp'
if 'CHEST_SHAPE' in load(H):
    sys.exit('Already applied.')

edit(H, 'static bool occludesAmbientLight(Block block) {\n',
     'static bool occludesAmbientLight(Block block) {\n'
     '        if (block == Block::Chest || redstone::isTrappedChest(block)) // CHEST_SHAPE\n'
     '            return false;\n')

# the faces of the blocks around a chest must be drawn: there are gaps now
text = load(H)
text, count = re.subn(r'\|\| isBellBlock\(neighbor\)([ \t]*)// BELL\n',
                      lambda m: '|| isBellBlock(neighbor)' + m.group(1) + '// BELL\n' +
                      '                            || neighbor == Block::Chest ||\n' +
                      '                            redstone::isTrappedChest(neighbor) // CHEST_SHAPE\n',
                      text)
if count < 1:
    sys.exit('STOP, nothing changed: src/Chunk.hpp: neighbour list not found')
new[H][0] = text

edit(H, '                    if (block == Block::FlowerPot) {\n                        addFlowerPot(',
     '''                    if (block == Block::Chest || redstone::isTrappedChest(block)) { // CHEST_SHAPE
                        TextureTile tiles[6];
                        for (int face = 0; face < 6; ++face)
                            tiles[face] = cachedTexture(block, face);
                        addChest(vertices, worldX, y, worldZ, tiles,
                                 blockFaceLight(BlockFace::Top,
                                                columnSkyLight[static_cast<std::size_t>(y)]));
                        continue;
                    }

                    if (block == Block::FlowerPot) {
                        addFlowerPot(''')
edit(H, '    static void addFlowerPot(std::vector<float>& vertices, int worldX, int y, int worldZ,',
     '    static void addChest(std::vector<float>& vertices, int worldX, int y, int worldZ,\n'
     '                         const TextureTile* tiles, float light); // CHEST_SHAPE\n'
     '    static void addFlowerPot(std::vector<float>& vertices, int worldX, int y, int worldZ,')

C = 'src/Chunk.cpp'
edit(C, 'void Chunk::addFlowerPot(', '''// CHEST_SHAPE: a 14 x 14 x 14 box and the latch on its front (+z).
void Chunk::addChest(std::vector<float>& vertices, int worldX, int y, int worldZ,
                     const TextureTile* tiles, float light) {
    constexpr float corners[6][4][3] = {
        {{0, 0, 0}, {0, 1, 0}, {0, 1, 1}, {0, 0, 1}}, {{1, 0, 1}, {1, 1, 1}, {1, 1, 0}, {1, 0, 0}},
        {{0, 1, 1}, {0, 1, 0}, {1, 1, 0}, {1, 1, 1}}, {{0, 0, 0}, {0, 0, 1}, {1, 0, 1}, {1, 0, 0}},
        {{1, 0, 0}, {1, 1, 0}, {0, 1, 0}, {0, 0, 0}}, {{0, 0, 1}, {0, 1, 1}, {1, 1, 1}, {1, 0, 1}}};
    constexpr float uvs[4][2] = {{0, 0}, {0, 1}, {1, 1}, {1, 0}};
    constexpr float shade[6] = {0.6f, 0.6f, 1.0f, 0.5f, 0.8f, 0.8f};
    constexpr int order[6] = {0, 1, 2, 2, 3, 0};
    // from / to in sixteenths; (u0, v0)-(u1, v1): the part of the picture
    const auto box = [&](float x0, float y0, float z0, float x1, float y1, float z1, float u0,
                         float v0, float u1, float v1) {
        for (int face = 0; face < 6; ++face) {
            const AtlasUvRect uv = TextureAtlasLayout::blockTileUv(static_cast<int>(tiles[face]));
            for (int corner : order) {
                const float* c = corners[face][corner];
                const float u = u0 + (u1 - u0) * uvs[corner][0];
                const float v = v0 + (v1 - v0) * uvs[corner][1];
                vertices.insert(vertices.end(),
                                {static_cast<float>(worldX) + (c[0] > 0 ? x1 : x0) / 16.0f,
                                 static_cast<float>(y) + (c[1] > 0 ? y1 : y0) / 16.0f,
                                 static_cast<float>(worldZ) + (c[2] > 0 ? z1 : z0) / 16.0f,
                                 uv.u0 + (uv.u1 - uv.u0) * u,
                                 uv.vBottom + (uv.vTop - uv.vBottom) * v, light * shade[face], 1.0f,
                                 1.0f, 1.0f, 0.0f});
            }
        }
    };
    box(1, 0, 1, 15, 14, 15, 0.0f, 0.0f, 1.0f, 1.0f);
    box(7, 7, 15, 9, 11, 16, 7.0f / 16.0f, 7.0f / 16.0f, 9.0f / 16.0f, 11.0f / 16.0f);
}

void Chunk::addFlowerPot(''')

# the opening lid sits at the same height as the closed chest
edit(A, '{{0, 10, -7}, {-7, 0, 0}, {7, 5, 14}, 0, 0}', '{{0, 9, -7}, {-7, 0, 0}, {7, 5, 14}, 0, 0}')
edit(A, '{{0, 10, -7}, {-1, -2, 14}, {1, 2, 15}, 0, 0}', '{{0, 9, -7}, {-1, -2, 14}, {1, 2, 15}, 0, 0}')

for p, (s, crlf) in new.items():
    open(p, 'wb').write((s.replace('\n', '\r\n') if crlf else s).encode())
print(f'Done: new chest shape ({count} neighbour lists).')
