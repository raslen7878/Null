#!/usr/bin/env python3
"""apply_end_city_v3.py - magenta stained glass windows and end rod lamps for the End City.

New blocks: MagentaGlass (translucent, drawn in its own pass) and EndRod (a thin glowing stick).
- windows of every tower become glass
- end rods: in the corners of every room, on the corner posts of the decks,
  on top of every spire and on the bridge posts

Needs apply_end_city.py and apply_end_city_v2.py first.
Run from the project root:  python3 apply_end_city_v3.py
Backups: <file>.before_end_city_v3
"""

import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE if (HERE / "end").is_dir() else HERE.parent
END = ROOT / "end"
TESTS = ROOT / "tests"
SUFFIX = ".before_end_city_v3"


def replace_once(text, old, new, label):
    count = text.count(old)
    if count != 1:
        raise SystemExit(f"[{label}] expected exactly 1 match, found {count}. Nothing was written.")
    return text.replace(old, new)


APPEND_END_ROD = r'''// An end rod: a thin glowing stick, a block tall, on a small base plate.
void appendEndRod(std::vector<Vertex>& out, int x, int y, int z, int tileIndex) {
    const float fx = static_cast<float>(x);
    const float fy = static_cast<float>(y);
    const float fz = static_cast<float>(z);
    appendCuboid(out, fx + 0.4375f, fy + 0.0625f, fz + 0.4375f, fx + 0.5625f, fy + 1.0f, fz + 0.5625f,
                 tileIndex, 0x3FU, 2.0f, 4.0f, 0.0f, 15.0f);
    appendCuboid(out, fx + 0.3125f, fy, fz + 0.3125f, fx + 0.6875f, fy + 0.0625f, fz + 0.6875f,
                 tileIndex, 0x3FU, 2.0f, 6.0f, 2.0f, 6.0f);
}

'''


def patch_chunk(text):
    text = replace_once(
        text,
        "    EndStoneBricks     // End City floors, foundations and bridges\n};",
        "    EndStoneBricks,    // End City floors, foundations and bridges\n"
        "    MagentaGlass,      // End City windows (translucent)\n"
        "    EndRod             // End City lamps (a thin stick)\n};",
        "EndChunk.hpp enum")
    return replace_once(
        text,
        "inline bool hidesFaces(Block block) { return isSolidBlock(block) && !isChorus(block); }",
        "inline bool hidesFaces(Block block) {\n"
        "    return isSolidBlock(block) && !isChorus(block)\n"
        "        && block != Block::MagentaGlass && block != Block::EndRod;\n}",
        "EndChunk.hpp hidesFaces")


def patch_atlas_hpp(text):
    text = replace_once(
        text,
        "    EndStoneBricks,\n    DestroyStage0,",
        "    EndStoneBricks,\n    MagentaGlass,\n    EndRod,\n    DestroyStage0,",
        "EndTextureAtlas enum")
    return replace_once(
        text,
        "    case Block::EndStoneBricks: return TextureTile::EndStoneBricks;\n",
        "    case Block::EndStoneBricks: return TextureTile::EndStoneBricks;\n"
        "    case Block::MagentaGlass: return TextureTile::MagentaGlass;\n"
        "    case Block::EndRod: return TextureTile::EndRod;\n",
        "EndTextureAtlas switch")


def patch_generate_atlas(text):
    return replace_once(
        text,
        '    ("block/end_stone_bricks.png", "End stone bricks"),\n',
        '    ("block/end_stone_bricks.png", "End stone bricks"),\n'
        '    ("block/magenta_stained_glass.png", "Magenta stained glass"),\n'
        '    ("block/end_rod.png", "End rod"),\n',
        "generate_atlas.py")


def patch_cmake(text):
    return replace_once(
        text,
        "    purpur_block purpur_pillar purpur_pillar_top end_stone_bricks\n",
        "    purpur_block purpur_pillar purpur_pillar_top end_stone_bricks\n"
        "    magenta_stained_glass end_rod\n",
        "CMake textures")


def patch_game(text):
    text = replace_once(
        text,
        "    case ed::Block::EndStoneBricks: return 1.5f;\n",
        "    case ed::Block::EndStoneBricks: return 1.5f;\n"
        "    case ed::Block::MagentaGlass: return 0.4f;\n"
        "    case ed::Block::EndRod: return 0.2f;\n",
        "EndGame breakDuration")
    # The end rod mesh.
    text = replace_once(
        text,
        "std::vector<Vertex> buildChunkVertices(const ChunkMap& chunks, int chunkX, int chunkZ) {\n",
        APPEND_END_ROD
        + "std::vector<Vertex> buildChunkVertices(const ChunkMap& chunks, int chunkX, int chunkZ) {\n",
        "EndGame appendEndRod")
    text = replace_once(
        text,
        "                if (ed::isChorus(block)) {\n"
        "                    appendChorus(vertices, chunks, block, originX + x, y, originZ + z);\n"
        "                    continue;\n"
        "                }\n",
        "                if (ed::isChorus(block)) {\n"
        "                    appendChorus(vertices, chunks, block, originX + x, y, originZ + z);\n"
        "                    continue;\n"
        "                }\n"
        "                if (block == ed::Block::EndRod) {\n"
        "                    appendEndRod(vertices, originX + x, y, originZ + z,\n"
        "                                 static_cast<int>(ed::textureForBlock(block)));\n"
        "                    continue;\n"
        "                }\n",
        "EndGame rod in mesher")
    # Glass: the faces between two glass blocks are not drawn.
    text = replace_once(
        text,
        "                    if (ed::hidesFaces(neighbour)) continue;\n",
        "                    if (ed::hidesFaces(neighbour)) continue;\n"
        "                    if (block == ed::Block::MagentaGlass && neighbour == block) continue;\n",
        "EndGame glass faces")
    # Shader: two passes over the chunks, opaque texels first, translucent ones blended after.
    text = replace_once(
        text,
        "uniform float alphaScale;    // makes textured beams fainter (mode 4)\n",
        "uniform float alphaScale;    // makes textured beams fainter (mode 4)\n"
        "uniform int alphaPass;       // 0 = everything, 1 = only opaque texels, 2 = only translucent ones\n",
        "EndGame shader uniform")
    text = replace_once(
        text,
        "    color = vec4(mix(texel.rgb * vertexTint, fogColor, fogAmount), texel.a);\n",
        "    if (useTexture == 1) {\n"
        "        if (alphaPass == 1 && texel.a < 0.99) discard;\n"
        "        if (alphaPass == 2 && texel.a >= 0.99) discard;\n"
        "    }\n"
        "    color = vec4(mix(texel.rgb * vertexTint, fogColor, fogAmount), texel.a);\n",
        "EndGame shader body")
    text = replace_once(
        text,
        "        for (const auto& entry : chunks) {\n"
        "            glBindVertexArray(entry.second.vao);\n"
        "            glDrawArrays(GL_TRIANGLES, 0, entry.second.vertexCount);\n"
        "        }\n",
        "        glUniform1i(glGetUniformLocation(program, \"alphaPass\"), 1);\n"
        "        for (const auto& entry : chunks) {\n"
        "            glBindVertexArray(entry.second.vao);\n"
        "            glDrawArrays(GL_TRIANGLES, 0, entry.second.vertexCount);\n"
        "        }\n"
        "        // Stained glass: the translucent texels, blended over everything drawn so far.\n"
        "        glUniform1i(glGetUniformLocation(program, \"alphaPass\"), 2);\n"
        "        glEnable(GL_BLEND);\n"
        "        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);\n"
        "        glDepthMask(GL_FALSE);\n"
        "        for (const auto& entry : chunks) {\n"
        "            glBindVertexArray(entry.second.vao);\n"
        "            glDrawArrays(GL_TRIANGLES, 0, entry.second.vertexCount);\n"
        "        }\n"
        "        glDepthMask(GL_TRUE);\n"
        "        glDisable(GL_BLEND);\n"
        "        glUniform1i(glGetUniformLocation(program, \"alphaPass\"), 0);\n",
        "EndGame chunk passes")
    return text


def patch_city(text):
    text = replace_once(
        text,
        "                    b.put(t.x + side * radius, floorY + rel, t.z + off, Block::Air);\n"
        "                    b.put(t.x + off, floorY + rel, t.z + side * radius, Block::Air);\n",
        "                    b.put(t.x + side * radius, floorY + rel, t.z + off, Block::MagentaGlass);\n"
        "                    b.put(t.x + off, floorY + rel, t.z + side * radius, Block::MagentaGlass);\n",
        "EndCity windows")
    text = replace_once(
        text,
        "        // Doors: three wide, three high.\n",
        "        // Lamps: an end rod in every corner of a room.\n"
        "        if (radius >= BranchRadius) {\n"
        "            for (int sx : {-1, 1}) {\n"
        "                for (int sz : {-1, 1}) {\n"
        "                    b.put(t.x + sx * (radius - 1), floorY + 1, t.z + sz * (radius - 1), Block::EndRod);\n"
        "                }\n"
        "            }\n"
        "        }\n"
        "        // Doors: three wide, three high.\n",
        "EndCity room lamps")
    text = replace_once(
        text,
        "                b.put(t.x + dx, deck + 2, t.z + dz, Block::PurpurPillar);\n",
        "                b.put(t.x + dx, deck + 2, t.z + dz, Block::PurpurPillar);\n"
        "                b.put(t.x + dx, deck + 3, t.z + dz, Block::EndRod);\n",
        "EndCity corner lamps")
    text = replace_once(
        text,
        "    for (int y = t.y0; y <= deck + 3; ++y) b.put(t.x, y, t.z, Block::PurpurPillar);   // pillar and spire\n",
        "    for (int y = t.y0; y <= deck + 3; ++y) b.put(t.x, y, t.z, Block::PurpurPillar);   // pillar and spire\n"
        "    b.put(t.x, deck + 4, t.z, Block::EndRod);\n",
        "EndCity spire lamp")
    return replace_once(
        text,
        "            if (post) b.put(cx + s * px, bridge.y + 2, cz + s * pz, Block::PurpurPillar);\n",
        "            if (post) {\n"
        "                b.put(cx + s * px, bridge.y + 2, cz + s * pz, Block::PurpurPillar);\n"
        "                b.put(cx + s * px, bridge.y + 3, cz + s * pz, Block::EndRod);\n"
        "            }\n",
        "EndCity bridge lamps")


def patch_tests(text):
    text = replace_once(
        text,
        "    const std::size_t count = std::min<std::size_t>(plans.size(), 3);\n",
        "    check(end_dim::textureForBlock(Block::MagentaGlass) != end_dim::TextureTile::None\n"
        "              && end_dim::textureForBlock(Block::EndRod) != end_dim::TextureTile::None,\n"
        "          \"glass and rods have textures\");\n"
        "    check(!end_dim::hidesFaces(Block::MagentaGlass) && !end_dim::hidesFaces(Block::EndRod)\n"
        "              && end_dim::hidesFaces(Block::PurpurBlock),\n"
        "          \"glass and rods do not hide the faces next to them\");\n\n"
        "    const std::size_t count = std::min<std::size_t>(plans.size(), 3);\n",
        "tests blocks")
    text = replace_once(
        text,
        '            check(at(t.x, deck + 3, t.z) == Block::PurpurPillar, "a spire in the middle");\n',
        '            check(at(t.x, deck + 3, t.z) == Block::PurpurPillar, "a spire in the middle");\n'
        '            check(at(t.x, deck + 4, t.z) == Block::EndRod, "a lamp on the spire");\n'
        '            check(at(t.x + rt, deck + 3, t.z + rt) == Block::EndRod, "lamps on the corner posts");\n'
        '            check(at(t.x + r0 - 1, t.y0 + 1, t.z + r0 - 1) == Block::EndRod, "a lamp in the corner of a room");\n'
        '            check(at(t.x + r0, t.y0 + 4, t.z + r0 - 2) == Block::MagentaGlass, "stained glass windows");\n',
        "tests towers")
    return replace_once(
        text,
        '            check(at(mx, b.y - 1, mz) == Block::Air, "nothing under the bridge");\n',
        '            check(at(mx, b.y - 1, mz) == Block::Air, "nothing under the bridge");\n'
        '            check(at(b.x + 2 * px, b.y + 3, b.z + 2 * pz) == Block::EndRod, "lamps on the bridge posts");\n',
        "tests bridges")


def main():
    city_header = END / "EndCity.hpp"
    if not city_header.is_file() or "EndCityPlan" not in city_header.read_text(encoding="utf-8"):
        raise SystemExit("Run apply_end_city.py and apply_end_city_v2.py first.")
    if "MagentaGlass" in (END / "EndChunk.hpp").read_text(encoding="utf-8"):
        print("End City v3 is already applied. Nothing to do.")
        return
    for name in ("magenta_stained_glass", "end_rod"):
        if not (END / "assets" / "textures" / "block" / f"{name}.png").is_file():
            raise SystemExit(f"Missing texture: end/assets/textures/block/{name}.png")

    patches = [
        (END / "EndChunk.hpp", patch_chunk),
        (END / "EndTextureAtlas.hpp", patch_atlas_hpp),
        (END / "generate_atlas.py", patch_generate_atlas),
        (END / "CMakeLists.txt", patch_cmake),
        (END / "EndGame.cpp", patch_game),
        (END / "EndCity.cpp", patch_city),
        (TESTS / "EndCityTests.cpp", patch_tests),
    ]
    # Compute everything first: if any patch fails, nothing is written.
    results = [(path, function(path.read_text(encoding="utf-8"))) for path, function in patches]
    for path, _ in results:
        backup = path.with_name(path.name + SUFFIX)
        if not backup.exists():
            shutil.copy2(path, backup)
    for path, content in results:
        path.write_text(content, encoding="utf-8")
        print(f"patched {path.relative_to(ROOT)}")

    print("\nDone. Build and test:")
    print("  cmake -S . -B build_asan && cmake --build build_asan --target end_city_tests end_world_tests mini_end")
    print("  ctest --test-dir build_asan -R end_")
    print("Then: END_GATEWAYS=1 ./build_asan/end/mini_end, press F, fly ~1100+ blocks out.")


if __name__ == "__main__":
    sys.exit(main())
