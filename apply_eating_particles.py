#!/usr/bin/env python3
"""
apply_eating_particles.py - crumbs of the food flying out of the mouth while eating.

Run it from the project root (the folder that contains src/):
    python3 apply_eating_particles.py             # apply
    python3 apply_eating_particles.py --dry-run   # only check that every change matches
    python3 apply_eating_particles.py --undo      # restore the .bak files

What it changes
  src/BlockBreakParticles.hpp/.cpp  new spawnEatBurst(); draw() gets a second pass that draws
                                    pieces of the food icon from the ui atlas
  src/DroppedItems.cpp              craftItemUiTile(): public wrapper of the private craftItemTile()
  src/main.cpp                      crumbs on every bite + a bigger burst on the last bite,
                                    and breakParticles.draw() receives uiAtlas

Every file is checked first. Nothing is written unless ALL the changes match.
Each changed file gets a .bak copy (only the first time).
"""
import re
import sys
from pathlib import Path

MARK = "EATING_PARTICLES"
FILES = ["BlockBreakParticles.hpp", "BlockBreakParticles.cpp", "DroppedItems.cpp", "main.cpp"]


class PatchError(Exception):
    pass


def replace_once(text, old, new, what):
    count = text.count(old)
    if count != 1:
        raise PatchError(f"{what}: expected exactly 1 match, found {count}")
    return text.replace(old, new)


def regex_once(text, pattern, what):
    found = list(re.finditer(pattern, text, flags=re.M))
    if len(found) != 1:
        raise PatchError(f"{what}: expected exactly 1 match, found {len(found)}")
    return found[0]


# ---------------------------------------------------------------- BlockBreakParticles.hpp
def patch_hpp(t):
    t = replace_once(
        t,
        "    float sampleV{0.0f};\n};",
        "    float sampleV{0.0f};\n"
        "    int itemTile{-1};  // EATING_PARTICLES: ui atlas tile of a food item (-1 = piece of a block)\n"
        "};",
        "hpp: particle struct")
    t = replace_once(
        t,
        "    static constexpr float SizeGrowthDuration = 0.11f;\n",
        "    static constexpr float SizeGrowthDuration = 0.11f;\n"
        "    static constexpr std::size_t EatParticlesPerBite = 5;  // EATING_PARTICLES\n",
        "hpp: constants")
    t = replace_once(
        t,
        "    bool spawnBurst(Block type, Vec3 blockPosition);\n",
        "    bool spawnBurst(Block type, Vec3 blockPosition);\n"
        "    // EATING_PARTICLES: pieces of a food icon (ui atlas tile) thrown out of the mouth.\n"
        "    bool spawnEatBurst(int uiTile, Vec3 mouth, Vec3 forward,\n"
        "                       std::size_t amount = EatParticlesPerBite);\n",
        "hpp: spawnEatBurst declaration")
    t = replace_once(
        t,
        "    void draw(const Mat4& projection, const Mat4& view, GLuint atlas);\n",
        "    void draw(const Mat4& projection, const Mat4& view, GLuint atlas, GLuint uiAtlas = 0);\n",
        "hpp: draw declaration")
    t = replace_once(
        t,
        "    std::uint32_t nextRandom();\n};",
        "    std::uint32_t nextRandom();\n"
        "    void drawBatch(const Mat4& projection, const Mat4& view, GLuint atlas, bool itemBatch);\n"
        "};",
        "hpp: private section")
    return t


# ---------------------------------------------------------------- BlockBreakParticles.cpp
SPAWN_EAT = '''// EATING_PARTICLES: small pieces of the food icon thrown out of the mouth while eating.
bool BlockBreakParticles::spawnEatBurst(int uiTile, Vec3 mouth, Vec3 forward,
                                        std::size_t amount) {
    if (uiTile < 0) return false;
    const std::size_t used = std::min(particles.size(), MaximumParticles);
    amount = std::min(amount, MaximumParticles - used);
    for (std::size_t i = 0; i < amount; ++i) {
        const auto unit = [this]() {
            return static_cast<float>(nextRandom() & 0x00ffffffU) / 16777215.0f;
        };
        BlockBreakParticle particle;
        particle.type = Block::Air;
        particle.itemTile = uiTile;
        particle.position = {mouth.x + (unit() - 0.5f) * 0.12f,
                             mouth.y + (unit() - 0.5f) * 0.08f,
                             mouth.z + (unit() - 0.5f) * 0.12f};
        const float outward = 0.5f + unit() * 0.9f;
        particle.velocity = {forward.x * outward + (unit() - 0.5f) * 1.1f,
                             forward.y * outward * 0.5f + 0.6f + unit() * 1.1f,
                             forward.z * outward + (unit() - 0.5f) * 1.1f};
        const float sampledSize = 0.04f + unit() * 0.05f;
        particle.startSize = sampledSize * 1.10f;
        particle.targetSize = sampledSize * 1.25f;
        particle.size = particle.startSize;
        particle.rotationX = unit() * 6.28318530718f;
        particle.rotationY = unit() * 6.28318530718f;
        particle.angularVelocityX = (unit() - 0.5f) * 10.0f;
        particle.angularVelocityY = (unit() - 0.5f) * 10.0f;
        particle.lifetime = 0.30f + unit() * 0.35f;
        particle.sampleU = std::floor(unit() * 12.999f) / 16.0f;
        particle.sampleV = std::floor(unit() * 12.999f) / 16.0f;
        particles.push_back(particle);
    }
    return amount > 0;
}

'''

DRAW_HEAD_OLD = '''void BlockBreakParticles::draw(const Mat4& projection, const Mat4& view, GLuint atlas) {
    if (particles.empty() || program == 0 || vao == 0 || vbo == 0) return;
'''
DRAW_HEAD_NEW = '''void BlockBreakParticles::draw(const Mat4& projection, const Mat4& view, GLuint atlas,
                               GLuint uiAtlas) {
    drawBatch(projection, view, atlas, false);              // pieces of blocks: block atlas
    if (uiAtlas != 0) drawBatch(projection, view, uiAtlas, true);   // EATING_PARTICLES: food pieces
}

void BlockBreakParticles::drawBatch(const Mat4& projection, const Mat4& view, GLuint atlas,
                                    bool itemBatch) {
    if (particles.empty() || program == 0 || vao == 0 || vbo == 0) return;
'''

TILE_OLD = '''        const int tileIndex = static_cast<int>(
            Chunk::textureForBlock(particle.type, static_cast<int>(BlockFace::Left)));
        const AtlasUvRect uvRect = TextureAtlasLayout::blockTileUv(tileIndex);
'''
TILE_NEW = '''        const AtlasUvRect uvRect = particle.itemTile >= 0
            ? TextureAtlasLayout::uiTileUv(particle.itemTile)
            : TextureAtlasLayout::blockTileUv(static_cast<int>(
                  Chunk::textureForBlock(particle.type, static_cast<int>(BlockFace::Left))));
'''


def patch_cpp(t):
    t = replace_once(
        t,
        "void BlockBreakParticles::update(float deltaTime) {",
        SPAWN_EAT + "void BlockBreakParticles::update(float deltaTime) {",
        "cpp: spawnEatBurst")
    t = replace_once(t, DRAW_HEAD_OLD, DRAW_HEAD_NEW, "cpp: draw head")
    t = replace_once(
        t,
        "    for (const BlockBreakParticle& particle : particles) {\n",
        "    for (const BlockBreakParticle& particle : particles) {\n"
        "        if ((particle.itemTile >= 0) != itemBatch) continue;   // EATING_PARTICLES\n",
        "cpp: draw loop")
    t = replace_once(t, TILE_OLD, TILE_NEW, "cpp: tile lookup")
    t = replace_once(
        t,
        "appendParticleVertex(vertices, position, u, v, particleShade, alpha);",
        "appendParticleVertex(vertices, position, u, v,\n"
        "                                 particle.itemTile >= 0 ? 1.0f : particleShade, alpha);",
        "cpp: shade")
    t = replace_once(
        t,
        "    GLint previousProgram = 0;\n",
        "    if (vertices.empty()) return;\n\n    GLint previousProgram = 0;\n",
        "cpp: empty batch")
    return t


# ---------------------------------------------------------------- DroppedItems.cpp
def patch_dropped(t):
    if t.count("int craftItemTile(CraftItem item) {") != 1:
        raise PatchError("DroppedItems.cpp: craftItemTile() not found exactly once")
    return (t.rstrip("\n") + "\n\n"
            "// EATING_PARTICLES: ui atlas tile of an item for other files (-1 when it has none).\n"
            "int craftItemUiTile(CraftItem item) {\n"
            "    return craftItemTile(item);\n"
            "}\n")


# ---------------------------------------------------------------- main.cpp
def patch_main(t):
    # 1) the declaration, after the last #include at the top
    lines = t.split("\n")
    includes = [i for i, line in enumerate(lines[:300]) if line.startswith("#include")]
    if not includes:
        raise PatchError("main.cpp: no #include found at the top")
    lines.insert(includes[-1] + 1,
                 "\nint craftItemUiTile(CraftItem item);  // EATING_PARTICLES (defined in DroppedItems.cpp)")
    t = "\n".join(lines)

    # 2) the crumbs lambda, right before the HOLD_TO_EAT block
    m = regex_once(t, r"^([ \t]*)// HOLD_TO_EAT: hold the right mouse button for foodEatSeconds.*$",
                   "main.cpp: HOLD_TO_EAT comment")
    ind = m.group(1)
    before = t[:m.start()]
    for name in ("thirdPerson", "camera.forward()", "breakParticles"):
        if name not in before:
            raise PatchError(f"main.cpp: '{name}' is not used before the eating block")
    lam = (
        f"{ind}// EATING_PARTICLES: crumbs of the eaten food fly out of the mouth (first person only).\n"
        f"{ind}const auto spawnEatCrumbs = [&](CraftItem food, std::size_t amount) {{\n"
        f"{ind}    if (thirdPerson) return;\n"
        f"{ind}    const int tile = craftItemUiTile(food);\n"
        f"{ind}    if (tile < 0) return;\n"
        f"{ind}    const Vec3 f = camera.forward();\n"
        f"{ind}    const Vec3 mouth{{camera.position.x + f.x * 0.45f,\n"
        f"{ind}                     camera.position.y - 0.2f + f.y * 0.45f,\n"
        f"{ind}                     camera.position.z + f.z * 0.45f}};\n"
        f"{ind}    breakParticles.spawnEatBurst(tile, mouth, f, amount);\n"
        f"{ind}}};\n"
    )
    t = t[:m.start()] + lam + t[m.start():]

    # 3) every bite
    m = regex_once(t, r"^([ \t]*)eatBiteTimer \+= EatBiteInterval;[ \t]*$", "main.cpp: bite timer")
    t = (t[:m.end()]
         + f"\n{m.group(1)}spawnEatCrumbs(held.craftItem, BlockBreakParticles::EatParticlesPerBite);"
         + t[m.end():])

    # 4) last bite (the food is really eaten)
    m = regex_once(t, r"^([ \t]*)if \(ateFood\) \{[ \t]*// FOOD_EFFECTS[ \t]*$", "main.cpp: FOOD_EFFECTS")
    t = (t[:m.end()]
         + f"\n{m.group(1)}    spawnEatCrumbs(eatenFood, BlockBreakParticles::EatParticlesPerBite + 3);"
         + t[m.end():])

    # 5) the draw call gets the ui atlas
    old = "breakParticles.draw(projection, view, textureAtlas);"
    pos = t.find(old)
    if t.count(old) != 1:
        raise PatchError(f"main.cpp: draw call expected once, found {t.count(old)}")
    if "uiAtlas" not in t[:pos]:
        raise PatchError("main.cpp: 'uiAtlas' is not used before breakParticles.draw()")
    t = t.replace(old, "breakParticles.draw(projection, view, textureAtlas, uiAtlas);   // EATING_PARTICLES")
    return t


PATCHERS = {
    "BlockBreakParticles.hpp": patch_hpp,
    "BlockBreakParticles.cpp": patch_cpp,
    "DroppedItems.cpp": patch_dropped,
    "main.cpp": patch_main,
}


def main():
    args = sys.argv[1:]
    dry = "--dry-run" in args
    undo = "--undo" in args
    src = Path("src")
    if not src.is_dir():
        print("Run this from the project root (the folder that contains src/).")
        return 1

    if undo:
        restored = 0
        for name in FILES:
            path = src / name
            backup = path.with_name(path.name + ".bak")
            if backup.exists():
                path.write_bytes(backup.read_bytes())
                backup.unlink()
                restored += 1
                print(f"restored {path}")
        print(f"{restored} file(s) restored." if restored else "No .bak files found.")
        return 0

    results = {}
    try:
        for name in FILES:
            path = src / name
            if not path.is_file():
                raise PatchError(f"{path} not found")
            text = path.read_text(encoding="utf-8")
            if "\r" in text:
                raise PatchError(f"{path} uses Windows line endings (CRLF), not supported")
            if MARK in text:
                raise PatchError(f"{path} already has the {MARK} change")
            results[path] = PATCHERS[name](text)
    except PatchError as error:
        print(f"STOPPED, nothing was written: {error}")
        return 1

    if dry:
        print("All changes match. Nothing written (--dry-run):")
        for path in results:
            print(f"  would patch {path}")
        return 0

    for path, new_text in results.items():
        backup = path.with_name(path.name + ".bak")
        if not backup.exists():
            backup.write_bytes(path.read_bytes())
        path.write_text(new_text, encoding="utf-8")
        print(f"patched {path}   (backup: {backup.name})")
    print("Done. Rebuild, then hold right click on food while the hunger bar is not full.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
