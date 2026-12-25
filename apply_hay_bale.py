#!/usr/bin/env python3
"""HAY_BALE: the Hay Bale block (9 wheat -> 1 hay bale, 1 hay bale -> 9 wheat) and, if the
breeding scripts are applied, llamas and camels breed with it.

 * Block "Hay Bale" appended at the end of the Block enum (saved ids stay valid), tiles
   assets/textures/blocks/hay_block_top.png / hay_block_side.png (loaded at run time by enum index).
 * Placeable full block, hardness 0.5, grass sounds, in the creative / inventory list, in the
   crafting recipes and the recipe book (Building tab).
 * Breeding (needs apply_breeding.py + apply_breed_equines.py): right click an adult llama or
   camel with a hay bale; a baby (random coat for a llama) is born as for the other animals.

Patched: TextureAtlas.cpp, TextureAtlasLayout.hpp (rows, only if needed), Chunk.hpp, Chunk.cpp,
Inventory.cpp, SoundManager.cpp, Tools.cpp, Crafting.hpp, Crafting.cpp, RecipeBook.cpp,
Breeding.hpp/.cpp and main.cpp (feeding + baby factory).
Marker HAY_BALE, backups <file>.before_hay_bale. --dry-run only checks.
Run from the project root, then: cmake --build build
"""
import math
import re
import sys
from pathlib import Path

MARK = "HAY_BALE"
BACKUP = ".before_hay_bale"
STATE = {}

def find_root():
    here = Path(__file__).resolve().parent
    for c in (Path.cwd(), here, here.parent):
        if (c / "src" / "Inventory.hpp").exists():
            return c
    sys.exit("src/Inventory.hpp not found - run from the project root.")


def locate(root, name, preferred, required=True):
    for rel in preferred:
        if (root / rel).exists():
            return root / rel
    hits = [h for h in root.rglob(name) if "build" not in h.parts and ".git" not in h.parts]
    if len(hits) == 1:
        return hits[0]
    if not required and not hits:
        return None
    sys.exit(f"{name}: cannot find it ({len(hits)} candidates) - nothing changed.")


def once(t, anchor, label):
    n = t.count(anchor)
    if n != 1:
        raise ValueError(f"{label}: anchor found {n} times (expected 1): {anchor[:90]!r}")


def after(t, anchor, addition, label):
    once(t, anchor, label)
    return t.replace(anchor, anchor + addition, 1)


def before(t, anchor, addition, label):
    once(t, anchor, label)
    return t.replace(anchor, addition + anchor, 1)




def append_enumerator(text, header, name, label):
    """Append `name` as the last enumerator of the enum that starts with `header`."""
    found = list(re.finditer(header, text))
    if len(found) != 1:
        raise ValueError(f"{label}: enum header not found exactly once")
    start = found[0].start()
    end = text.find("\n};", start)
    if end < 0:
        raise ValueError(f"{label}: end of enum not found")
    lines = text[start:end].split("\n")
    skipped_macro = False
    for i in range(len(lines) - 1, 0, -1):
        if lines[i].strip().startswith("#"):
            skipped_macro = True   # e.g. "#undef MACRO": the macros already end with commas
            continue
        if skipped_macro:
            return (text[:start] + "\n".join(lines).rstrip("\n")
                    + f"\n    // {MARK}: appended so saved block ids stay stable.\n    {name}\n"
                    + text[end:])
        code, sep, comment = lines[i].partition("//")
        if code.strip() and not code.strip().startswith("/*") and not code.strip().endswith("*/"):
            code = code.rstrip()
            if not code.endswith(","):
                code += ","
            lines[i] = code + (("  //" + comment) if sep else "")
            lines.insert(i + 1, f"    // {MARK}: appended so saved block ids stay stable.")
            lines.insert(i + 2, f"    {name}")
            return text[:start] + "\n".join(lines) + text[end:]
    raise ValueError(f"{label}: no enumerator found")





def rep(t, old, new, label):
    once(t, old, label)
    return t.replace(old, new, 1)


def t_atlas_cpp(t):
    a = "    return true;\n}\n\nbool patchUiAtlas("
    once(t, a, "end of patchBlockAtlas")
    code = (f"    // {MARK}: hay bale tiles, by enum index. A missing file only blanks its tile.\n"
            "    {\n"
            "        const struct {\n            int tile;\n            const char* file;\n        } hayTiles[] = {\n"
            "            {static_cast<int>(TextureTile::HayBlockSide), \"hay_block_side.png\"},\n"
            "            {static_cast<int>(TextureTile::HayBlockTop), \"hay_block_top.png\"},\n"
            "        };\n"
            "        for (const auto& entry : hayTiles) {\n"
            "            LoadedImage tile;\n"
            "            const std::filesystem::path path = directory / entry.file;\n"
            "            if (!loadPngRgba(path.string(), tile)\n"
            "                || !copyAtlasTile(atlas, tile, entry.tile, TextureAtlasLayout::BlockTileSize,\n"
            "                                  TextureAtlasLayout::BlockPadding,\n"
            "                                  TextureAtlasLayout::BlockColumns)) {\n"
            "                std::cerr << \"Could not add block texture '\" << path << \"'\\n\";\n"
            "            }\n        }\n    }\n")
    return t.replace(a, code + a, 1)


def t_layout(t):
    m = re.search(r"constexpr int BlockRows = (\d+);", t)
    if m is None:
        raise ValueError("TextureAtlasLayout.hpp: BlockRows not found")
    if "block_rows" in STATE and int(m.group(1)) < STATE["block_rows"]:
        t = t.replace(m.group(0), f"constexpr int BlockRows = {STATE['block_rows']};   // {MARK} (was {m.group(1)})", 1)
    return t


def t_chunk_hpp(t):
    t = append_enumerator(t, r"enum class Block\s*(?::\s*[\w:]+\s*)?\{", "HayBlock", "Block enum")
    for name in ("HayBlockSide", "HayBlockTop"):
        t = append_enumerator(t, r"enum class TextureTile\s*(?::\s*[\w:]+\s*)?\{", name, "TextureTile enum")
    m = re.search(r"(BlockCount\s*=\s*static_cast<std::size_t>\(Block::)(\w+)(\)\s*\+\s*1)", t)
    if m:
        t = t[:m.start(2)] + "HayBlock" + t[m.end(2):]
    return t


def t_chunk_cpp(t):
    a = "    if (block == Block::Cactus) {\n"
    code = (f"    // {MARK}\n    if (block == Block::HayBlock) {{\n"
            "        return (face == static_cast<int>(BlockFace::Top)\n"
            "                || face == static_cast<int>(BlockFace::Bottom))\n"
            "            ? TextureTile::HayBlockTop : TextureTile::HayBlockSide;\n    }\n")
    return before(t, a, code, "tile lookup")


def t_inventory(t):
    a = '    case Block::Ice: return "Ice";\n'
    b = "        || type == Block::Ice\n"
    t = after(t, a, f'    case Block::HayBlock: return "Hay Bale";   // {MARK}\n', "block names")
    return after(t, b, f"        || type == Block::HayBlock   // {MARK}\n", "inventory type list")


def t_sound(t):
    a = "    case Block::Ice:\n        category = SoundCategory::Glass;\n        return true;\n"
    return after(t, a, f"    case Block::HayBlock:   // {MARK}\n        category = SoundCategory::Grass;\n        return true;\n",
                 "sound category")


def t_tools(t):
    a = "    case Block::Glass: return 0.3f;\n"
    return after(t, a, f"    case Block::HayBlock: return 0.5f;   // {MARK}\n", "hardness")


def t_crafting_hpp(t):
    start = t.index("enum class CraftRecipeId")
    end = t.index("\nCount\n};", start)
    return t[:end] + f"\n    HayBlock,   // {MARK}\n    WheatFromHayBlock," + t[end:]


def t_crafting_cpp(t):
    t = rep(t, "     CraftItem::None, ToolType::None, 1, ArmorType::None, {}, Block::Stonecutter}\n}};\n",
            "     CraftItem::None, ToolType::None, 1, ArmorType::None, {}, Block::Stonecutter},\n"
            f"    // {MARK}\n"
            "    {CraftRecipeId::HayBlock, \"Hay Bale\",\n"
            "     {Block::Air, CraftItem::Wheat, 9}, {}, CraftItem::None, ToolType::None, 1,\n"
            "     ArmorType::None, {}, Block::HayBlock},\n"
            "    {CraftRecipeId::WheatFromHayBlock, \"Wheat\",\n"
            "     {Block::HayBlock, CraftItem::None, 1}, {}, CraftItem::Wheat, ToolType::None, 9}\n"
            "}};\n", "recipes")
    return rep(t, "         RecipeIngredient{Block::Stone, CraftItem::None, 1}}}}\n}};\n",
               "         RecipeIngredient{Block::Stone, CraftItem::None, 1}}}},\n"
               f"    // {MARK}: nine wheat make a hay bale, and back\n"
               "    {3, 3, false, true,\n"
               "     {RecipeIngredient{Block::Air, CraftItem::Wheat, 1}, RecipeIngredient{Block::Air, CraftItem::Wheat, 1},\n"
               "      RecipeIngredient{Block::Air, CraftItem::Wheat, 1}, RecipeIngredient{Block::Air, CraftItem::Wheat, 1},\n"
               "      RecipeIngredient{Block::Air, CraftItem::Wheat, 1}, RecipeIngredient{Block::Air, CraftItem::Wheat, 1},\n"
               "      RecipeIngredient{Block::Air, CraftItem::Wheat, 1}, RecipeIngredient{Block::Air, CraftItem::Wheat, 1},\n"
               "      RecipeIngredient{Block::Air, CraftItem::Wheat, 1}}},\n"
               "    {1, 1, false, true, {RecipeIngredient{Block::HayBlock, CraftItem::None, 1}}}\n}};\n",
               "patterns")


def t_recipebook(t):
    return after(t, "    case CraftRecipeId::Stonecutter:\n",
                 f"    case CraftRecipeId::HayBlock:   // {MARK}\n    case CraftRecipeId::WheatFromHayBlock:\n",
                 "recipe tab")


def t_breeding_hpp(t):
    return after(t, "bool isBreedingFood(MobType type, CraftItem item);\n",
                 f"// {MARK}: llama and camel eat hay bales (a block, not an item).\n"
                 "bool tryFeedBlock(Entity& animal, Block block);\n", "Breeding.hpp")


def t_breeding_cpp(t):
    t = after(t, "    case MobType::Horse: case MobType::Donkey:   // BREED_EQUINES\n",
              f"    case MobType::Llama: case MobType::Camel:   // {MARK}\n", "isBreedable")
    a = "void update(std::vector<std::unique_ptr<Entity>>& list, World& world, float deltaTime,\n"
    code = (f"bool tryFeedBlock(Entity& animal, Block block) {{   // {MARK}\n"
            "    const MobType type = animal.mobType();\n"
            "    if (block != Block::HayBlock || (type != MobType::Llama && type != MobType::Camel)\n"
            "        || animal.dying || animal.dead) {\n        return false;\n    }\n"
            "    if (animal.isBaby()) {\n"
            "        animal.advanceGrowth(GrowthBoostSeconds);\n        animal.heartBurst = 3;\n        return true;\n    }\n"
            "    return makeLove(animal);\n}\n\n")
    return before(t, a, code, "Breeding.cpp update")


def t_main(t):
    old = ("            if (feedHeld.isCraftItem() && feedHeld.count > 0\n"
           "                && Breeding::tryFeed(*meleeTarget, feedHeld.craftItem)\n"
           "                && inventory.remove(feedSlot, 1)) {\n")
    new = ("            if (feedHeld.count > 0   // HAY_BALE: items and blocks\n"
           "                && (feedHeld.isCraftItem() ? Breeding::tryFeed(*meleeTarget, feedHeld.craftItem)\n"
           "                                           : Breeding::tryFeedBlock(*meleeTarget, feedHeld.type))\n"
           "                && inventory.remove(feedSlot, 1)) {\n")
    t = rep(t, old, new, "feeding")
    a = "        case MobType::Donkey: return std::make_unique<Donkey>(position, true);\n"
    code = (f"        case MobType::Camel: return std::make_unique<Camel>(position, true);   // {MARK}\n"
            "        case MobType::Llama: {\n"
            "            static std::mt19937 llamaFoalRandom{std::random_device{}()};\n"
            "            std::uniform_int_distribution<int> coat(0, static_cast<int>(LlamaModel::Variant::Count) - 1);\n"
            "            return std::make_unique<Llama>(position, true,\n"
            "                                           static_cast<LlamaModel::Variant>(coat(llamaFoalRandom)));\n"
            "        }\n")
    return after(t, a, code, "baby factory")


FILES = [
    ("TextureAtlas.cpp", ["src/TextureAtlas.cpp"], t_atlas_cpp),
    ("TextureAtlasLayout.hpp", ["src/TextureAtlasLayout.hpp"], t_layout),
    ("Chunk.hpp", ["src/Chunk.hpp"], t_chunk_hpp),
    ("Chunk.cpp", ["src/Chunk.cpp"], t_chunk_cpp),
    ("Inventory.cpp", ["src/Inventory.cpp"], t_inventory),
    ("SoundManager.cpp", ["src/SoundManager.cpp"], t_sound),
    ("Tools.cpp", ["src/Tools.cpp"], t_tools),
    ("Crafting.hpp", ["src/Crafting.hpp"], t_crafting_hpp),
    ("Crafting.cpp", ["src/Crafting.cpp"], t_crafting_cpp),
    ("RecipeBook.cpp", ["src/RecipeBook.cpp"], t_recipebook),
    ("Breeding.hpp", ["src/entities/core/Breeding.hpp"], t_breeding_hpp),
    ("Breeding.cpp", ["src/entities/core/Breeding.cpp"], t_breeding_cpp),
    ("main.cpp", ["src/main.cpp"], t_main),
]


def main():
    root = find_root()
    dry = "--dry-run" in sys.argv
    textures = root / "assets" / "textures" / "blocks"
    missing = [n for n in ("hay_block_top.png", "hay_block_side.png") if not (textures / n).exists()]
    if missing:
        sys.exit(f"{MARK}: nothing changed. Missing textures in assets/textures/blocks: {missing}")
    for rel, script in (("src/entities/core/Breeding.cpp", "apply_breeding.py"),):
        if not (root / rel).exists():
            sys.exit(f"{MARK}: nothing changed. {rel} is missing - apply {script} first.")
    if "BREED_EQUINES" not in (root / "src/entities/core/Breeding.cpp").read_text(encoding="utf-8"):
        sys.exit(f"{MARK}: nothing changed. Apply apply_breed_equines.py first (and apply_frog_breed.py).")
    chunk_text = locate(root, "Chunk.hpp", ["src/Chunk.hpp"]).read_text(encoding="utf-8")
    em = re.search(r"enum class TextureTile\s*(?::\s*[\w:]+\s*)?\{(.*?)\n\};", chunk_text, re.S)
    if em is not None and MARK not in chunk_text:
        body = re.sub(r"//[^\n]*|/\*.*?\*/|^[ \t]*#[^\n]*", "", em.group(1), flags=re.S | re.M)
        names = [x.strip() for x in body.split(",") if x.strip()]
        STATE["block_rows"] = math.ceil((len(names) + 2) / 6)
    plan = []
    for name, pref, fn in FILES:
        path = locate(root, name, pref)
        old = path.read_text(encoding="utf-8")
        if MARK in old:
            print(f"  {path.relative_to(root)}: already patched")
            continue
        try:
            new = fn(old)
        except ValueError as error:
            sys.exit(f"{MARK}: nothing changed. {name}: {error}\nThe file was edited? Send it to me.")
        if new != old:
            plan.append((path, old, new))
    if dry:
        print(f"{MARK}: dry run OK - {len(plan)} file(s) would be patched.")
        return
    for path, old, new in plan:
        backup = path.with_name(path.name + BACKUP)
        if not backup.exists():
            backup.write_text(old, encoding="utf-8")
        path.write_text(new, encoding="utf-8")
        print(f"  {path.relative_to(root)}: patched")
    print(f"{MARK}: done. Rebuild: cmake --build build")


main()
