#!/usr/bin/env python3
"""LADDER: overworld ladders (place, climb, drop, craft, villages).  Run from the project root."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent
files = {}


def edit(name, old, new, count=1):
    text = files.setdefault(name, (ROOT / name).read_text(encoding="utf-8"))
    if text.count(old) != count:
        raise SystemExit(f"ERROR: {name}: expected {count}x {old!r}, found {text.count(old)}. Nothing written.")
    files[name] = text.replace(old, new)


def after(name, old, new):
    edit(name, old, old + new)


def before(name, old, new):
    edit(name, old, new + old)


H = "src/Chunk.hpp"
if "isLadderBlock" in (ROOT / H).read_text(encoding="utf-8"):
    raise SystemExit("already applied")

# ids go at the very end, so saved worlds keep their blocks. Facing = away from the wall.
edit(H, "    TwistingVines,\n};\n\ninline bool isWallTorch",
     "    TwistingVines,\n    LadderNorth, // LADDER\n    LadderEast,\n    LadderSouth,\n    LadderWest,\n};\n\n"
     "inline bool isLadderBlock(Block block) {\n"
     "    return block >= Block::LadderNorth && block <= Block::LadderWest;\n}\n"
     "inline bool isWallTorch")
after(H, "    TwistingVinesPlant,\n", "    Ladder, // LADDER\n")
edit(H, "    return isWallTorch(block) || isRailBlock(block) // RAILS",
        "    return isLadderBlock(block) || isWallTorch(block) || isRailBlock(block) // RAILS")

C = "src/Chunk.cpp"
before(C, "    if (block == Block::TwistingVines)\n        return TextureTile::TwistingVines;\n",
       "    if (isLadderBlock(block))\n        return TextureTile::Ladder;\n")
M = "src/TextureAtlas.cpp"
after(M, '            {TextureTile::TwistingVinesPlant, "twisting_vines_plant.png"}', ',\n            {TextureTile::Ladder, "ladder.png"}')

B = "src/BlockInteraction.cpp"
before(B, "    if (isWallTorch(block)) // WALL_TORCH\n",
       "    if (isLadderBlock(block)) // LADDER\n        return Block::LadderNorth;\n")
edit(B, "    if ((isPlantBlock(hit.blockType) && !isPointedDripstone(hit.blockType)) // DRIPSTONE_ITEM\n",
        "    if ((isPlantBlock(hit.blockType) && !isPointedDripstone(hit.blockType) &&\n"
        "         !isLadderBlock(hit.blockType)) // DRIPSTONE_ITEM / LADDER\n")
before(B, "    if (placementBlock == Block::Torch && hit.face != BlockFace::Top &&\n",
       """    if (isLadderBlock(destination)) // LADDER
        return false;
    if (isLadderBlock(placementBlock)) { // only on the side of a solid block
        int sx = 0, sz = 0;
        if (hit.face == BlockFace::Left) {
            placementBlock = Block::LadderWest;
            sx = 1;
        } else if (hit.face == BlockFace::Right) {
            placementBlock = Block::LadderEast;
            sx = -1;
        } else if (hit.face == BlockFace::Back) {
            placementBlock = Block::LadderNorth;
            sz = 1;
        } else if (hit.face == BlockFace::Front) {
            placementBlock = Block::LadderSouth;
            sz = -1;
        } else {
            return false;
        }
        if (!world.isSolidAtBlock(placeAt.x + sx, placeAt.y, placeAt.z + sz))
            return false;
    }
""")
edit(B, "        !isWallTorch(over))\n", "        (!isWallTorch(over) && !isLadderBlock(over)))\n")
# breaking the wall drops the ladder
edit(B, "    for (const auto& side : sides) {\n        const int x = hit.block.x + side.x;\n",
        """    const struct { int x, z; Block ladder; } ladders[4] = {{0, -1, Block::LadderNorth},
                                                          {1, 0, Block::LadderEast},
                                                          {0, 1, Block::LadderSouth},
                                                          {-1, 0, Block::LadderWest}};
    for (const auto& side : ladders) { // LADDER
        const int x = hit.block.x + side.x;
        const int z = hit.block.z + side.z;
        Block block = Block::Air;
        if (!world.tryGetBlockAtWorld(x, hit.block.y, z, block) || block != side.ladder)
            continue;
        if (droppedItems.spawn(Block::LadderNorth, {static_cast<float>(x) + 0.5f,
                                                    static_cast<float>(hit.block.y) + 0.5f,
                                                    static_cast<float>(z) + 0.5f}))
            world.setBlockAtWorld(x, hit.block.y, z, Block::Air);
    }
    for (const auto& side : sides) {
        const int x = hit.block.x + side.x;
""")

I = "src/Inventory.cpp"
edit(I, "    if (type >= Block::MagmaBlock && type <= Block::TwistingVines)\n",
        "    if ((type >= Block::MagmaBlock && type <= Block::TwistingVines) || isLadderBlock(type))\n")
before(I, "    case Block::TwistingVines:\n        return \"Twisting Vines\";\n",
       "    case Block::LadderNorth: // LADDER\n        return \"Ladder\";\n")

U = "src/InventoryUI.cpp"
edit(U, "    if (isRailBlock(block)) { // RAILS: thin texture icon",
        "    if (isRailBlock(block) || isLadderBlock(block)) { // RAILS: thin texture icon")

before("src/SoundManager.cpp", "    case Block::WallTorchNorth: // WALL_TORCH\n",
       "    case Block::LadderNorth: // LADDER\n    case Block::LadderEast:\n"
       "    case Block::LadderSouth:\n    case Block::LadderWest:\n")

P = "src/Player.cpp"
before(P, "    const float verticalMove = movementVelocity.y * dt;\n    if (!grounded && verticalMove < 0.0f) {\n",
       """    { // LADDER: pushing or jumping climbs, sneaking holds, otherwise a slow slide
        Block here = Block::Air;
        if (!inFluid &&
            world.tryGetBlockAtWorld(static_cast<int>(std::floor(feetPosition.x)),
                                     static_cast<int>(std::floor(feetPosition.y)),
                                     static_cast<int>(std::floor(feetPosition.z)), here) &&
            isLadderBlock(here)) {
            fallDistance = 0.0f;
            if (spaceDown || blockedX || blockedZ) {
                movementVelocity.y = 2.35f;
                grounded = false;
            } else if (sneakingFlag) {
                movementVelocity.y = 0.0f;
            } else {
                movementVelocity.y = std::max(movementVelocity.y, -3.0f);
            }
        }
    }
""")

R = "src/Crafting.hpp"
after(R, "    ItemFrame,       // ITEM_FRAME\n", "    Ladder,          // LADDER\n")
K = "src/Crafting.cpp"
edit(K, "      CraftItem::ItemFrame, ToolType::None, 1}}};\n",
        "      CraftItem::ItemFrame, ToolType::None, 1},\n"
        "     // LADDER: 7 sticks in an H\n"
        "     {CraftRecipeId::Ladder, \"Ladder\", {Block::Air, CraftItem::Stick, 7}, {},\n"
        "      CraftItem::None, ToolType::None, 3, ArmorType::None, {}, Block::LadderNorth}}};\n")
S = "RecipeIngredient{Block::Air, CraftItem::Stick, 1}"
N = "RecipeIngredient{}"
cells = ", ".join([S, N, S, S, S, S, S, N, S])
edit(K, "}}}}};\n\n#undef REDSTONE_BUTTON_PATTERN\n",
        "}}},\n     // Ladder (LADDER)\n     {3, 3, false, true,\n      {" + cells + "}}}};\n\n#undef REDSTONE_BUTTON_PATTERN\n")

V = "tools/make_villages.py"
edit(V, "        if name in CROPS:\n",
        "        if name == \"ladder\" and self.game.has(\"LadderNorth\"):  # LADDER\n"
        "            return \"Block::Ladder\" + cs.camel(facing)\n"
        "        if name in CROPS:\n")

# the mesh: declared in Chunk, built in Chunk.cpp next to the torches
edit(H, "    static void addRedstoneTorch(", "    static void addLadder(std::vector<float>& vertices, int worldX, int y, int worldZ,\n"
        "                          Block block); // LADDER\n    static void addRedstoneTorch(")
before(H, "                        if (redstone::isRedstoneTorch(block) || isWallTorch(block)) {\n",
       "                        if (isLadderBlock(block)) { // LADDER\n"
       "                            addLadder(vertices, worldX, y, worldZ, block);\n"
       "                            continue;\n"
       "                        }\n")
before(C, "void Chunk::addRedstoneTorch(", """// LADDER: a thin sheet near the wall
void Chunk::addLadder(std::vector<float>& vertices, int worldX, int y, int worldZ, Block block) {
    constexpr float Near = 0.02f, Far = 0.08f;
    float x0 = 0.0f, x1 = 1.0f, z0 = 0.0f, z1 = 1.0f;
    if (block == Block::LadderNorth) {
        z0 = 1.0f - Far;
        z1 = 1.0f - Near;
    } else if (block == Block::LadderSouth) {
        z0 = Near;
        z1 = Far;
    } else if (block == Block::LadderEast) {
        x0 = Near;
        x1 = Far;
    } else {
        x0 = 1.0f - Far;
        x1 = 1.0f - Near;
    }
    addTextureBox(vertices, worldX, y, worldZ, x0, 0.0f, z0, x1, 1.0f, z1, TextureTile::Ladder, 1.0f);
}

""")

for name, content in files.items():
    (ROOT / name).write_text(content, encoding="utf-8")
print("LADDER applied. Check that assets/textures/block/ladder.png exists, then build.")
