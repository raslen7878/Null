#!/usr/bin/env python3
"""WATER_GEN: sea level 18, water generation, translucent water pass.

Usage: python3 tools/apply_water_gen.py   (project root; apply_water_tile.py first)
Idempotent; makes *.before_water_gen backups first.
"""
import shutil
import sys
from pathlib import Path

MARK = "WATER_GEN"

MAIN_PASS = """            entityManager.draw(program);
            {
                // WATER_GEN: translucent water, after everything opaque.
                glUseProgram(program);
                glUniformMatrix4fv(glGetUniformLocation(program, "model"), 1, GL_FALSE,
                                   model.value.data());
                glUniformMatrix4fv(glGetUniformLocation(program, "projection"), 1, GL_FALSE,
                                   projection.value.data());
                glUniformMatrix4fv(glGetUniformLocation(program, "view"), 1, GL_FALSE,
                                   view.value.data());
                glUniform1f(glGetUniformLocation(program, "daylight"), lighting.brightness);
                glUniform4f(glGetUniformLocation(program, "hurtTint"), 0.0f, 0.0f, 0.0f, 0.0f);
                glUniform1f(glGetUniformLocation(program, "fogStart"), renderDistance * 0.55f);
                glUniform1f(glGetUniformLocation(program, "fogEnd"), renderDistance - 6.0f);
                glActiveTexture(GL_TEXTURE0);
                glBindTexture(GL_TEXTURE_2D, textureAtlas);
                glEnable(GL_BLEND);
                glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
                glDepthMask(GL_FALSE);
                world.drawWater();
                glDepthMask(GL_TRUE);
                glDisable(GL_BLEND);
            }
            breakParticles.draw("""

WATER_FACES = """                    if (block == Block::Water) {
                        // WATER_GEN: translucent faces go to their own vertex list.
                        const bool covered =
                            getWorldBlock(worldX, y + 1, worldZ) == Block::Water;
                        const float waterHeight = covered ? 1.0f : 14.0f / 16.0f;
                        for (int face = 0; face < 6; ++face) {
                            const Block neighbor = getWorldBlock(
                                worldX + directions[face][0], y + directions[face][1],
                                worldZ + directions[face][2]);
                            if (!(neighbor == Block::Air || isPlantBlock(neighbor)
                                  || neighbor == Block::SnowLayer)) continue;
                            addLayerFace(waterVertices, static_cast<float>(worldX),
                                         static_cast<float>(y), static_cast<float>(worldZ),
                                         face, TextureTile::Water,
                                         blockFaceLight(static_cast<BlockFace>(face),
                                             columnSkyLight[static_cast<std::size_t>(y)]),
                                         waterHeight);
                        }
                        continue;
                    }

                    if (block == Block::SnowLayer) {
                        // BIOME_SNOW_LAYER"""

DRAW_WATER = """void World::drawWater() const {
    // WATER_GEN
    for (const auto& entry : chunks) {
        const Chunk& chunk = *entry.second;
        if (chunk.vao == 0 || chunk.waterCount == 0) continue;
        glBindVertexArray(chunk.vao);
        glDrawArrays(GL_TRIANGLES, chunk.waterFirst, chunk.waterCount);
    }
}

void World::draw(const Frustum& frustum) const {"""

EDITS = {
    "src/Chunk.hpp": [
        ("            && !isLeavesBlock(block) && block != Block::SnowLayer;",
         "            && !isLeavesBlock(block) && block != Block::SnowLayer\n"
         "            && block != Block::Water;   // WATER_GEN"),
        ("    if (block == Block::Glass) return incomingLight * 0.9f;\n",
         "    if (block == Block::Glass) return incomingLight * 0.9f;\n"
         "    if (block == Block::Water) return incomingLight * 0.8f;   // WATER_GEN\n"),
        ("        std::vector<float> vertices;\n        constexpr int directions[6][3] = {",
         "        std::vector<float> vertices;\n        std::vector<float> waterVertices;   // WATER_GEN\n"
         "        constexpr int directions[6][3] = {"),
        ("                    if (block == Block::SnowLayer) {\n                        // BIOME_SNOW_LAYER",
         WATER_FACES),
        ("                        if (neighbor == Block::Air || isPlantBlock(neighbor)\n"
         "                            || (neighbor == Block::Glass",
         "                        if (neighbor == Block::Air || isPlantBlock(neighbor)\n"
         "                            || neighbor == Block::Water   // WATER_GEN\n"
         "                            || (neighbor == Block::Glass"),
        ("        upload(vertices);\n    }\n\n    int x;",
         "        upload(vertices, waterVertices);\n    }\n\n    int x;"),
        ("    GLsizei vertexCount{0};\n",
         "    GLsizei vertexCount{0};\n    GLsizei waterFirst{0};   // WATER_GEN\n    GLsizei waterCount{0};\n"),
        ("    void upload(const std::vector<float>& vertices);",
         "    void upload(const std::vector<float>& solid, const std::vector<float>& water);"),
    ],
    "src/Chunk.cpp": [
        ("void Chunk::upload(const std::vector<float>& vertices) {\n"
         "#if defined(MINI_VOXEL_HEADLESS_TESTS)\n    (void)vertices;\n#else\n",
         "void Chunk::upload(const std::vector<float>& solid, const std::vector<float>& water) {\n"
         "#if defined(MINI_VOXEL_HEADLESS_TESTS)\n    (void)solid;\n    (void)water;\n#else\n"
         "    // WATER_GEN: solid vertices first, water after them in the same buffer.\n"
         "    std::vector<float> vertices = solid;\n"
         "    waterFirst = static_cast<GLsizei>(solid.size() / 10);\n"
         "    waterCount = static_cast<GLsizei>(water.size() / 10);\n"
         "    vertices.insert(vertices.end(), water.begin(), water.end());\n"),
        ("    vertexCount = static_cast<GLsizei>(vertices.size() / 10);",
         "    vertexCount = waterFirst;"),
    ],
    "src/World.hpp": [
        ("    void draw() const;\n",
         "    void draw() const;\n    void drawWater() const;   // WATER_GEN\n"),
    ],
    "src/World.cpp": [
        ("constexpr int CaveFloor = 5;\n",
         "constexpr int CaveFloor = 5;\n// WATER_GEN: sea level above the rock base (stored y).\n"
         "constexpr int SeaLevel = 18;\nconstexpr int SeaY = Depth + SeaLevel;\n"),
        ("            const int worldZ = chunk.z * ChunkSize + localZ;\n"
         "            const Column& column = grid.at(localX, localZ);\n            int dirtDepth = 3;\n",
         "            const int worldZ = chunk.z * ChunkSize + localZ;\n"
         "            // WATER_GEN: lake beds and beaches are sand.\n"
         "            Column column = grid.at(localX, localZ);\n"
         "            if (column.height <= SeaY + 1\n"
         "                && (column.top == Block::Grass || column.top == Block::Dirt\n"
         "                    || column.top == Block::SnowyGrass || column.top == Block::Podzol\n"
         "                    || column.top == Block::CoarseDirt)) {\n"
         "                column.top = Block::Sand;\n            }\n"
         "            int dirtDepth = 3;\n"),
        ("                chunk.set(localX, y, localZ, block);\n            }\n        }\n    }\n}\n\n"
         "// ----- sinkholes (cave entrances)",
         "                chunk.set(localX, y, localZ, block);\n            }\n"
         "            // WATER_GEN\n"
         "            for (int y = column.height + 1; y <= SeaY; ++y) {\n"
         "                chunk.set(localX, y, localZ, Block::Water);\n            }\n"
         "        }\n    }\n}\n\n// ----- sinkholes (cave entrances)"),
        ("    if (std::abs(worldX - SpawnX) <= 3 && std::abs(worldZ - SpawnZ) <= 3) return TreeKind::None;\n\n"
         "    const float roll = coordinateRandom(seed, worldX, worldZ, TreeSalt);",
         "    if (std::abs(worldX - SpawnX) <= 3 && std::abs(worldZ - SpawnZ) <= 3) return TreeKind::None;\n"
         "    if (column.height <= SeaY + 1) return TreeKind::None;   // WATER_GEN\n\n"
         "    const float roll = coordinateRandom(seed, worldX, worldZ, TreeSalt);"),
        ("        && !isPlantBlock(block) && block != Block::SnowLayer;   // BIOME_SNOW_LAYER",
         "        && !isPlantBlock(block) && block != Block::SnowLayer   // BIOME_SNOW_LAYER\n"
         "        && block != Block::Water;   // WATER_GEN"),
        ("void World::draw(const Frustum& frustum) const {", DRAW_WATER),
    ],
    "src/main.cpp": [
        ("            entityManager.draw(program);\n            breakParticles.draw(", MAIN_PASS),
    ],
    "src/BlockRaycast.cpp": [
        ("        } else if (block != Block::Air) {",
         "        } else if (block != Block::Air && block != Block::Water) {   // WATER_GEN"),
    ],
    "src/BlockInteraction.cpp": [
        ("        || (destination != Block::Air && !isPlantBlock(destination)\n"
         "            && destination != Block::SnowLayer)) {",
         "        || (destination != Block::Air && !isPlantBlock(destination)\n"
         "            && destination != Block::SnowLayer\n"
         "            && destination != Block::Water)) {   // WATER_GEN"),
    ],
}


def main():
    texts = {}
    for name in EDITS:
        path = Path(name)
        if not path.exists():
            print("ERROR: missing", name, "(run from the project root)")
            return 1
        texts[name] = path.read_text()
    if any(MARK in t for t in texts.values()):
        print("Already applied, nothing to do.")
        return 0
    if "Water = 75" not in texts["src/Chunk.hpp"]:
        print("ERROR: run tools/apply_water_tile.py first")
        return 1
    for name, edits in EDITS.items():
        for old, _ in edits:
            if texts[name].count(old) != 1:
                print("ERROR: anchor not found exactly once in", name, ":", old.strip()[:70])
                return 1
    for name in EDITS:
        backup = Path(name + ".before_water_gen")
        if not backup.exists():
            shutil.copy2(name, backup)
            print("Backup:", backup)
    for name, edits in EDITS.items():
        text = texts[name]
        for old, new in edits:
            text = text.replace(old, new, 1)
        Path(name).write_text(text)
    for name in EDITS:
        if MARK not in Path(name).read_text():
            for other in EDITS:
                shutil.copy2(other + ".before_water_gen", other)
            print("ERROR: verification failed, backups restored")
            return 1
    print("Water generation and rendering applied.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
