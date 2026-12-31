#!/usr/bin/env python3
# Adds the swamp hut (no chest) with its witch and black cat. Shift+F8 finds the nearest one.
# Run from the project folder. Writes nothing unless every edit fits.
import os, sys

HEADER = r'''#pragma once
// SWAMP_HUT: the Minecraft swamp hut, without a chest. 7 x 7 x 9 cells, the floor is layer 3.
#include "StructureData.hpp"

namespace structures {

inline const Kind* swampHutKind() {
    enum : unsigned char { Skip, Empty, Log, Plank, Fence, Table, Pot, Pan,
                           RimW, RimE, RimN, RimS };
    constexpr int X = 7, Y = 7, Z = 9, Count = 12;
    static Block palette[4 * Count];
    static unsigned char cells[X * Y * Z]; // all Skip
    static const Variant variant{X, Y, Z, palette, Count, cells, 2, 3, 3, 4};
    static const Kind kind{"swamp_hut", &variant, 1};
    static const bool built = [] {
        for (int turn = 0; turn < 4; ++turn) {
            Block* p = palette + turn * Count;
            p[Skip] = IgnoreBlock;
            p[Empty] = Block::Air;
            p[Log] = Block::Wood; // oak log
            p[Plank] = Block::SprucePlanks;
            p[Fence] = Block::SpruceFence;
            p[Table] = Block::CraftingTable;
            p[Pot] = Block::FlowerPot;
            p[Pan] = Block::Cauldron;
            // spruce stairs (family 1); the high side looks into the roof
            p[RimW] = shapedStairsBlock(1, 1 + turn, 0);
            p[RimE] = shapedStairsBlock(1, 3 + turn, 0);
            p[RimN] = shapedStairsBlock(1, 2 + turn, 0);
            p[RimS] = shapedStairsBlock(1, 0 + turn, 0);
        }
        const auto set = [](int x, int y, int z, unsigned char what) {
            cells[(y * Z + z) * X + x] = what;
        };
        for (int y = 3; y <= 5; ++y) // air: porch and room
            for (int z = 1; z <= 7; ++z)
                for (int x = 1; x <= 5; ++x)
                    set(x, y, z, y == 3 ? Plank : Empty);
        for (int y = 4; y <= 5; ++y) {
            for (int z = 2; z <= 7; ++z) {
                set(1, y, z, Plank);
                set(5, y, z, Plank);
            }
            for (int x = 1; x <= 5; ++x) {
                set(x, y, 2, Plank);
                set(x, y, 7, Plank);
            }
            set(3, y, 2, Empty); // the door
        }
        for (int x : {1, 5})
            for (int z : {2, 7})
                for (int y = 0; y <= 5; ++y)
                    set(x, y, z, Log); // the four stilts and corner posts
        for (int x : {1, 5})
            for (int z : {4, 5})
                set(x, 5, z, Empty); // side windows
        set(2, 5, 2, Fence);
        set(1, 4, 1, Fence); // porch posts
        set(5, 4, 1, Fence);
        set(2, 4, 6, Table);
        set(4, 4, 6, Pan);
        set(4, 4, 3, Pot);
        for (int z = 2; z <= 7; ++z) // flat roof with a rim of stairs
            for (int x = 1; x <= 5; ++x)
                set(x, 6, z, Plank);
        for (int z = 1; z <= 8; ++z) {
            set(0, 6, z, RimW);
            set(6, 6, z, RimE);
        }
        for (int x = 1; x <= 5; ++x) {
            set(x, 6, 1, RimN);
            set(x, 6, 8, RimS);
        }
        return true;
    }();
    (void)built;
    return &kind;
}

} // namespace structures
'''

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

W, M = 'src/World.cpp', 'src/main.cpp'
if 'SWAMP_HUT' in load(W):
    sys.exit('Already applied.')

edit(W, '#include "StructureData.hpp"\n', '#include "StructureData.hpp"\n#include "SwampHut.hpp" // SWAMP_HUT\n')
edit(W, 'return std::strcmp(name, "village") == 0 ? village::kind() : structures::findKind(name);',
     'if (std::strcmp(name, "swamp_hut") == 0) // SWAMP_HUT\n        return structures::swampHutKind();\n'
     '    return std::strcmp(name, "village") == 0 ? village::kind() : structures::findKind(name);')
edit(W, 'enum class StructureGround { Land, Beach, SeaFloor };',
     'enum class StructureGround { Land, Beach, SeaFloor, Swamp };')
edit(W, '    {"desert_well", 6101,',
     '    {"swamp_hut", 7101, 384, 32, 0.8f, 48, 8, 16, WorldSave::MoreStructuresGeneratorVersion,\n'
     '     StructureGround::Swamp}, // SWAMP_HUT\n    {"desert_well", 6101,')
edit(W, '        } else if (rule.ground == StructureGround::SeaFloor) {',
     '        } else if (rule.ground == StructureGround::Swamp) { // SWAMP_HUT: may stand in water\n'
     '            suitable = column.biome == BiomeType::Swamp && column.height >= SeaY - 5;\n'
     '        } else if (rule.ground == StructureGround::SeaFloor) {')
edit(W, '    site.y0 = centerHeight + 1 - variant.embed;\n',
     '    if (rule.ground == StructureGround::Swamp) // SWAMP_HUT: the floor stays above the water\n'
     '        site.centerHeight = std::max(centerHeight, static_cast<int>(SeaY));\n'
     '    site.y0 = site.centerHeight + 1 - variant.embed;\n')
edit(W, '            // Ground lower than the structure: its lowest block goes down to the terrain.\n',
     '            // SWAMP_HUT: only the stilts go down to the bottom of the water\n'
     '            if (!site.fillBelow && bottomLayer == 0 && bottom == Block::Wood) {\n'
     '                for (int y = std::max(1, grid.at(localX, localZ).height + 1); y < site.y0; ++y)\n'
     '                    chunk.set(localX, y, localZ, bottom);\n'
     '            }\n'
     '            // Ground lower than the structure: its lowest block goes down to the terrain.\n')

edit(M, '"igloo", 10},\n', '"igloo", 10},\n                {GLFW_KEY_F8, &swampHutKeyWasDown, &swampHutVisited, "swamp_hut",\n'
     '                 "swamp hut", 10}, // SWAMP_HUT: Shift+F8\n')
edit(M, '    std::array<bool, 3> structureMoreKeyWasDown{};\n',
     '    bool swampHutKeyWasDown = false; // SWAMP_HUT\n'
     '    std::vector<std::pair<int, int>> swampHutVisited;\n'
     '    std::array<bool, 3> structureMoreKeyWasDown{};\n')
edit(M, 'const bool setNightKeyDown = glfwGetKey(window, GLFW_KEY_F8) == GLFW_PRESS;',
     'const bool setNightKeyDown = glfwGetKey(window, GLFW_KEY_F8) == GLFW_PRESS &&\n'
     '                                     glfwGetKey(window, GLFW_KEY_LEFT_SHIFT) != GLFW_PRESS &&\n'
     '                                     glfwGetKey(window, GLFW_KEY_RIGHT_SHIFT) != GLFW_PRESS;')
edit(M, '        // OUTPOST_PILLAGERS: pillagers live at pillager outposts (numbers of the Minecraft wiki).\n',
     '''        // SWAMP_HUT: a witch and a black cat live in every hut.
        {
            static float hutTimer = 0.0f;
            static std::vector<std::array<int, 3>> hutWait; // x, z, seconds until they may return
            hutTimer += deltaTime;
            if (hutTimer >= 1.0f) {
                hutTimer = 0.0f;
                for (auto& hut : hutWait)
                    hut[2] = std::max(0, hut[2] - 1);
                std::vector<std::array<int, 5>> huts;
                world.findStructuresNear("swamp_hut",
                                         static_cast<int>(std::floor(player.position().x)),
                                         static_cast<int>(std::floor(player.position().z)), 48, huts);
                for (const auto& hut : huts) {
                    bool waiting = false;
                    for (const auto& entry : hutWait)
                        waiting = waiting || (entry[0] == hut[0] && entry[1] == hut[1] && entry[2] > 0);
                    if (waiting)
                        continue;
                    bool witch = false;
                    bool cat = false;
                    for (const auto& entity : entityManager.entities()) {
                        const float dx = entity->position.x - static_cast<float>(hut[0]);
                        const float dz = entity->position.z - static_cast<float>(hut[1]);
                        if (entity->dead || dx * dx + dz * dz > 256.0f)
                            continue;
                        witch = witch || entity->mobType() == MobType::Witch;
                        cat = cat || entity->mobType() == MobType::Cat;
                    }
                    // anchor y is the floor layer: they stand one block above it
                    const Vec3 room{static_cast<float>(hut[0]) + 0.5f,
                                    static_cast<float>(hut[2]) + 1.0f,
                                    static_cast<float>(hut[1]) + 0.5f};
                    if (!world.isSolidAtBlock(hut[0], hut[2], hut[1]))
                        continue; // the chunk is not there yet
                    if (!witch)
                        entityManager.spawn(std::make_unique<Witch>(room));
                    if (!cat)
                        entityManager.spawn(
                            std::make_unique<Cat>(room, false, CatModel::Variant::AllBlack));
                    hutWait.erase(std::remove_if(hutWait.begin(), hutWait.end(),
                                                 [&](const std::array<int, 3>& entry) {
                                                     return entry[0] == hut[0] && entry[1] == hut[1];
                                                 }),
                                  hutWait.end());
                    hutWait.push_back({hut[0], hut[1], 120});
                }
            }
        }
        // OUTPOST_PILLAGERS: pillagers live at pillager outposts (numbers of the Minecraft wiki).
''')
for p, (s, crlf) in new.items():
    open(p, 'wb').write((s.replace('\n', '\r\n') if crlf else s).encode())
open('src/SwampHut.hpp', 'w').write(HEADER)
print('Done: swamp hut added.')
