#!/usr/bin/env python3
"""Light levels like Minecraft's for blocks the game gave no light, or the wrong one.

Needs apply_light_engine.py first (it edits src/LightRules.hpp).
Run from the project root:  python3 apply_light_values.py          (apply)
                            python3 apply_light_values.py --undo   (restore)
"""
import shutil
import sys
from pathlib import Path

found = list(Path("src").rglob("LightRules.hpp"))
if len(found) != 1:
    sys.exit("src/LightRules.hpp not found. Run apply_light_engine.py first.")
path = found[0]
backup = Path(str(path) + ".before_light_values")

if "--undo" in sys.argv:
    if backup.is_file():
        shutil.move(backup, path)
        path.touch()
        print("restored", path)
    sys.exit()

OLD = """inline unsigned char computeEmission(Block block) {
    const int level"""
NEW = """inline unsigned char computeEmission(Block block) {
    // LIGHT_VALUES: Minecraft's levels where the game had none, or another one.
    switch (block) {
    case Block::Lantern:
    case Block::OxidizedCopperLantern:
    case Block::JackOLantern:
    case Block::Fire:
        return 15;
    case Block::LitFurnace:
    case Block::LitBlastFurnace:
    case Block::LitSmoker:
        return 13;
    case Block::NetherPortalX:
    case Block::NetherPortalZ:
        return 11;
    case Block::CryingObsidian:
        return 10;
    case Block::EnchantingTable:
        return 7;
    case Block::AmethystCluster:
        return 5;
    case Block::LargeAmethystBud:
        return 4;
    case Block::MediumAmethystBud:
        return 2;
    case Block::SmallAmethystBud:
    case Block::BrewingStand:
        return 1;
    case Block::FireflyBush:
        return 2;
    case Block::OpenEyeblossom:
        return 4;
    case Block::CaveVinesLit:
    case Block::CaveVinesPlantLit:
        return 14;
    default:
        break;
    }
    if (redstone::isRedstoneTorch(block) && redstone::redstoneTorchLit(block))
        return 7;
    if (isCandleLit(block))
        return 3; // one candle; Minecraft gives 3 per candle
    const int level"""
text = path.read_text(encoding="utf-8")
if "LIGHT_VALUES" in text:
    sys.exit("Already applied.")
if text.count(OLD) != 1:
    sys.exit("Code not found. Nothing was changed.")
shutil.copy2(path, backup)
path.write_text(text.replace(OLD, NEW), encoding="utf-8")
print("patched", path)
