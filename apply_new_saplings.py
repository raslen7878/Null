#!/usr/bin/env python3
"""REDSTONE_NEW_SAPLINGS: jungle and acacia saplings (the two that were missing).

Run from the project root:   python3 apply_new_saplings.py [--dry-run] [--no-drops]
Needs apply_sapling_unify.py applied first (the tree shapes live there).

  Chunk.hpp      Block::JungleSapling, Block::AcaciaSapling appended after TrappedChestOpen (so no saved
                 id moves; shaped blocks have their own id ranges), BlockCount follows, and a new helper
                 isAnySapling(block) (the old range OakSapling..PaleOakSapling plus the two new ones).
                 TextureTile::JungleSaplingTexture / AcaciaSaplingTexture = atlas tiles 650, 651.
  generate_atlas.py   tiles 650, 651 from blocks/jungle_sapling.png and blocks/acacia_sapling.png
                      (BLOCK_ROWS stays 109: it holds 654 tiles).
  Chunk.cpp      the texture of the two blocks
  Inventory.cpp  placeable + names "Jungle Sapling", "Acacia Sapling"
  SoundManager.cpp, Tools.cpp   (if found) the range checks become isAnySapling(...)
  BlockInteraction.cpp   isSapling -> isAnySapling, log/leaves of both species, a tall jungle tree and
                 a flat-topped acacia tree, and (unless --no-drops) leaves drop their own sapling
                 now and then (1 in 20; jungle 1 in 40).
Afterwards:  python3 assets/textures/generate_atlas.py   then   cbuild
Backups: *.before_new_saplings. Nothing is written unless every required anchor is found.
"""
import re
import sys
from pathlib import Path

MARK = "REDSTONE_NEW_SAPLINGS"
DRY = "--dry-run" in sys.argv
DROPS = "--no-drops" not in sys.argv


def die(msg):
    print(f"{MARK}: nothing changed. {msg}")
    sys.exit(1)


def find(name, hint=None):
    cands = []
    if hint:
        cands.append(Path(hint) / name)
    cands += [Path("src") / name, Path(name)]
    for p in cands:
        if p.is_file():
            return p
    hits = [h for h in Path(".").rglob(name)
            if ".before" not in h.name and "build" not in h.parts]
    return hits[0] if len(hits) == 1 else None


def need(name, hint=None):
    p = find(name, hint)
    if not p:
        die(f"{name} not found. Run from the project root.")
    return p


def once(text, old, label):
    if text.count(old) != 1:
        die(f"anchor not found exactly once: {label}")
    return text


RANGE = re.compile(r"\b(\w+) >= Block::OakSapling && \1 <= Block::PaleOakSapling")

hpp_p = need("Chunk.hpp")
chunk_p = need("Chunk.cpp")
inv_p = need("Inventory.cpp")
bi_p = need("BlockInteraction.cpp")
atlas_p = need("generate_atlas.py", "assets/textures")
snd_p = find("SoundManager.cpp")
tools_p = find("Tools.cpp")

texts = {p: p.read_text(encoding="utf-8") for p in
         [hpp_p, chunk_p, inv_p, bi_p, atlas_p] + [q for q in (snd_p, tools_p) if q]}
if MARK in texts[hpp_p] or "JungleSapling" in texts[hpp_p]:
    print(f"{MARK}: already applied.")
    sys.exit(0)
if "REDSTONE_SAPLING_UNIFY" not in texts[bi_p]:
    die("apply_sapling_unify.py has not been applied to BlockInteraction.cpp yet.")

# ---- Chunk.hpp -----------------------------------------------------------------
t = texts[hpp_p]
if len(RANGE.findall(t)) != 1:
    die("Chunk.hpp: the sapling range check (isPlantBlock) was not found exactly once.")
t = RANGE.sub(lambda m: f"isAnySapling({m.group(1)})", t)
t = once(t, "    TrappedChestOpen\n};", "end of enum Block (TrappedChestOpen)")
t = t.replace("    TrappedChestOpen\n};",
              "    TrappedChestOpen,\n"
              "    // REDSTONE_NEW_SAPLINGS: appended so saved ids stay valid.\n"
              "    JungleSapling, AcaciaSapling\n};", 1)
OLD_COUNT = "    static_cast<std::size_t>(Block::TrappedChestOpen) + 1;   // TRAPPED_CHEST\n"
t = once(t, OLD_COUNT, "BlockCount")
t = t.replace(OLD_COUNT,
              "    static_cast<std::size_t>(Block::AcaciaSapling) + 1;   // REDSTONE_NEW_SAPLINGS (was TrappedChestOpen)\n"
              "inline bool isAnySapling(Block block) {   // REDSTONE_NEW_SAPLINGS\n"
              "    return (block >= Block::OakSapling && block <= Block::PaleOakSapling)\n"
              "        || block == Block::JungleSapling || block == Block::AcaciaSapling;\n"
              "}\n", 1)
t = once(t, "    QuartzTop\n};", "end of enum TextureTile (QuartzTop)")
t = t.replace("    QuartzTop\n};",
              "    QuartzTop,\n"
              "    // REDSTONE_NEW_SAPLINGS: atlas tiles 650..651\n"
              "    JungleSaplingTexture, AcaciaSaplingTexture\n};", 1)
texts[hpp_p] = t

# ---- generate_atlas.py ---------------------------------------------------------------
t = texts[atlas_p]
OLD_T = '    (649, "blocks/quartz_block_top.png","Quartz block top")\n)'
t = once(t, OLD_T, "tile 649 in generate_atlas.py")
t = t.replace(OLD_T,
              '    (649, "blocks/quartz_block_top.png","Quartz block top"),\n'
              '    # REDSTONE_NEW_SAPLINGS\n'
              '    (650, "blocks/jungle_sapling.png", "Jungle sapling"),\n'
              '    (651, "blocks/acacia_sapling.png", "Acacia sapling")\n)', 1)
if not re.search(r"^BLOCK_ROWS = (10[9]|1[1-9]\d)\b", t, re.M):
    die("generate_atlas.py: BLOCK_ROWS is not 109 or more (tile 651 would not fit).")
texts[atlas_p] = t

# ---- Chunk.cpp -----------------------------------------------------------------------
t = texts[chunk_p]
OLD_C = ("    if (block >= Block::OakSapling && block <= Block::PaleOakSapling)\n"
         "        return static_cast<TextureTile>(static_cast<int>(TextureTile::OakSaplingTexture)")
t = once(t, OLD_C, "sapling texture in Chunk.cpp")
t = t.replace(OLD_C,
              "    if (block == Block::JungleSapling) return TextureTile::JungleSaplingTexture;   // REDSTONE_NEW_SAPLINGS\n"
              "    if (block == Block::AcaciaSapling) return TextureTile::AcaciaSaplingTexture;\n" + OLD_C, 1)
texts[chunk_p] = t

# ---- Inventory.cpp ---------------------------------------------------------------------
t = texts[inv_p]
if len(RANGE.findall(t)) != 1:
    die("Inventory.cpp: the sapling range check was not found exactly once.")
t = RANGE.sub(lambda m: f"isAnySapling({m.group(1)})", t)
OLD_N = '    case Block::PaleOakSapling: return "Pale Oak Sapling";\n'
t = once(t, OLD_N, "sapling names in Inventory.cpp")
t = t.replace(OLD_N, OLD_N + '    case Block::JungleSapling: return "Jungle Sapling";   // REDSTONE_NEW_SAPLINGS\n'
              '    case Block::AcaciaSapling: return "Acacia Sapling";\n', 1)
texts[inv_p] = t

# ---- optional range checks -------------------------------------------------------------
for p in (snd_p, tools_p):
    if p:
        texts[p] = RANGE.sub(lambda m: f"isAnySapling({m.group(1)})", texts[p])

# ---- BlockInteraction.cpp --------------------------------------------------------------
t = texts[bi_p]
if len(RANGE.findall(t)) != 1:
    die("BlockInteraction.cpp: the isSapling range check was not found exactly once.")
t = RANGE.sub(lambda m: f"isAnySapling({m.group(1)})", t)
A = "    case Block::PaleOakSapling: return Block::PaleOakLog;\n"
t = once(t, A, "saplingLog")
t = t.replace(A, A + "    case Block::JungleSapling: return Block::JungleLog;   // REDSTONE_NEW_SAPLINGS\n"
              "    case Block::AcaciaSapling: return Block::AcaciaLog;\n", 1)
A = "    case Block::PaleOakSapling: return Block::PaleOakLeaves;\n"
t = once(t, A, "saplingLeaves")
t = t.replace(A, A + "    case Block::JungleSapling: return Block::JungleLeaves;   // REDSTONE_NEW_SAPLINGS\n"
              "    case Block::AcaciaSapling: return Block::AcaciaLeaves;\n", 1)
A = "    case Block::CherrySapling:  height = 5 + treeRand(3); break;\n"
t = once(t, A, "height switch")
t = t.replace(A, A + "    case Block::JungleSapling:  height = 6 + treeRand(4); break;   // REDSTONE_NEW_SAPLINGS\n"
              "    case Block::AcaciaSapling:  height = 4 + treeRand(2); break;\n", 1)
A = ("    } else if (sapling == Block::CherrySapling) {\n"
     "        for (int ly = top - 1; ly <= top + 1; ++ly) {")
t = once(t, A, "cherry canopy branch")
ACACIA = ("    } else if (sapling == Block::AcaciaSapling) {   // REDSTONE_NEW_SAPLINGS: a wide, flat top\n"
          "        for (int ly = top; ly <= top + 1; ++ly) {\n"
          "            const int r = ly == top ? 3 : 2;\n"
          "            for (int dx = -r; dx <= r; ++dx) {\n"
          "                for (int dz = -r; dz <= r; ++dz) {\n"
          "                    if (std::abs(dx) == r && std::abs(dz) == r) continue;\n"
          "                    leafCells.push_back({x + dx, ly, z + dz});\n"
          "                }\n"
          "            }\n"
          "        }\n")
t = t.replace(A, ACACIA + A, 1)

drops_done = False
if DROPS:
    A = ("    if (oreItem != CraftItem::None) {\n"
         "        inventory.add(oreItem, oreCount);\n"
         "    }\n"
         "    // A plant cannot hang in the air once the block under it is gone.\n")
    if t.count(A) == 1:
        CODE = ('''    {   // REDSTONE_NEW_SAPLINGS: leaves sometimes drop their own sapling
        Block sapling = Block::Air;
        int chance = 20;
        switch (actual) {
        case Block::Leaves: sapling = Block::OakSapling; break;
        case Block::SpruceLeaves: sapling = Block::SpruceSapling; break;
        case Block::BirchLeaves: sapling = Block::BirchSapling; break;
        case Block::DarkOakLeaves: sapling = Block::DarkOakSapling; break;
        case Block::CherryLeaves: sapling = Block::CherrySapling; break;
        case Block::PaleOakLeaves: sapling = Block::PaleOakSapling; break;
        case Block::AcaciaLeaves: sapling = Block::AcaciaSapling; break;
        case Block::JungleLeaves: sapling = Block::JungleSapling; chance = 40; break;
        default: break;
        }
        if (sapling != Block::Air && randomDrop(chance)) droppedItems.spawn(sapling, dropPosition);
    }
''')
        t = t.replace(A, CODE + A, 1)
        drops_done = True
texts[bi_p] = t

if DRY:
    print(f"{MARK}: would patch " + ", ".join(str(p) for p in texts)
          + ("" if drops_done or not DROPS else "") + f" (leaf drops: {'yes' if drops_done else 'no'}).")
    sys.exit(0)
for p, new in texts.items():
    bk = p.with_name(p.name + ".before_new_saplings")
    if not bk.exists():
        bk.write_bytes(p.read_bytes())
    p.write_text(new, encoding="utf-8")
print(f"{MARK}: done (leaf drops: {'yes' if drops_done else 'no'}). Now run: "
      "python3 assets/textures/generate_atlas.py   and   cbuild.")
