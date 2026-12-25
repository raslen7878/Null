#!/usr/bin/env python3
"""WOLF_COLLAR_DYE: right click a TAMED wolf while holding a dye -> its collar gets that colour (16 colours,
vanilla RGB values), one dye is used up. The same colour as now (or no dye in hand) keeps the old behaviour
(the click makes the wolf sit / stand). Pups, sitting and standing wolves all show the new collar.
Needs apply_wolf_tame (WOLF_TAME) already applied.  Run from the project root:
    python3 apply_wolf_collar_dye.py [--dry-run]     then cbuild.
 * Wolf.hpp: `collarColor()` / `setCollarColor()` (index in the DyeColor order, default 14 = red).
 * WolfModel.hpp/.cpp: get()/babyHead() take the collar colour; the coloured skins are made the first time
   a colour is used (the red one stays as it is), and are released in shutdown().
 * Wolf.cpp: draw passes the colour.   * main.cpp: the dye click.
Idempotent (marker WOLF_COLLAR_DYE), backups <file>.before_wolf_collar_dye. Nothing is written unless every edit applies."""
import shutil, sys
from pathlib import Path

MARK = "WOLF_COLLAR_DYE"
dry = "--dry-run" in sys.argv
def die(m): sys.exit(f"{MARK}: {m} Nothing changed.")

def find(name, must):
    c = [h for h in Path(".").rglob(name) if h.parts[0] not in ("build", "build_asan") and ".before" not in h.name
         and must in h.read_text(encoding="utf-8", errors="ignore")]
    if len(c) != 1: die(f"{name}: expected one file, found {len(c)} - run from the project root.")
    return c[0]

files = {"Wolf.hpp": find("Wolf.hpp", "WOLF_TAME"), "Wolf.cpp": find("Wolf.cpp", "WOLF_TAME"),
         "WolfModel.hpp": find("WolfModel.hpp", "WOLF_TAME"), "WolfModel.cpp": find("WolfModel.cpp", "WOLF_TAME"),
         "main.cpp": find("main.cpp", "WOLF_TAME")}
text = {k: p.read_text(encoding="utf-8") for k, p in files.items()}
if any(MARK in t for t in text.values()): die("already applied.")

def edit(key, old, new):
    n = text[key].count(old)
    if n != 1: die(f"{key}: anchor found {n} times (expected 1): {old.strip()[:70]!r}")
    text[key] = text[key].replace(old, new)

T = f"// {MARK}"
# ---- Wolf.hpp
edit("Wolf.hpp", "    bool breedingBlocked() const override { return !tamed; }\n",
     "    bool breedingBlocked() const override { return !tamed; }\n"
     f"    {T}: collar colour = index in the DyeColor order (14 = red, the default)\n"
     "    int collarColor() const { return collar; }\n"
     "    void setCollarColor(int color) { if (color >= 0 && color < 16) collar = color; }\n")
edit("Wolf.hpp", "    bool sitting{false};\n", f"    bool sitting{{false}};\n    int collar{{14}};   {T}\n")
# ---- Wolf.cpp
edit("Wolf.cpp", "WolfModel::babyHead(variant, tamed) : nullptr;",
     f"WolfModel::babyHead(variant, tamed, collar) : nullptr;   {T}\n   ")
edit("Wolf.cpp", "WolfModel::get(baby, variant, isAngry() && !tamed, tamed, tamed && sitting);",
     f"WolfModel::get(baby, variant, isAngry() && !tamed, tamed, tamed && sitting,\n                                          collar);   {T}")
# ---- WolfModel.hpp
edit("WolfModel.hpp", "bool tame = false, bool sitting = false);",
     f"bool tame = false, bool sitting = false,\n                     int collarColor = 14);   {T}")
edit("WolfModel.hpp", "const SkinModel* babyHead(Variant variant = Variant::Woods, bool tame = false);",
     f"const SkinModel* babyHead(Variant variant = Variant::Woods, bool tame = false,\n                          int collarColor = 14);   {T}")
# ---- WolfModel.cpp
edit("WolfModel.cpp", "#include <memory>\n", "#include <map>\n#include <memory>\n")
edit("WolfModel.cpp", "bool composeTameImage(const std::string& tamePath, LoadedImage& out) {",
     f"bool composeTameImage(const std::string& tamePath, LoadedImage& out, const int* tint = CollarColor) {{   {T}")
edit("WolfModel.cpp", "collar.rgba[i + c] * CollarColor[c] / 255", "collar.rgba[i + c] * tint[c] / 255")
edit("WolfModel.cpp", "std::size_t resolve(WolfModel::Variant variant) {",
     f"""{T}: the 16 dye colours (vanilla values, DyeColor order) and the coloured tame skins, made when first used.
constexpr int DefaultCollar = 14;
constexpr int DyeRgbTable[16][3] = {{
    {{249, 255, 254}}, {{249, 128, 29}}, {{199, 78, 189}}, {{58, 179, 218}}, {{254, 216, 61}}, {{128, 199, 31}},
    {{243, 139, 170}}, {{71, 79, 82}}, {{157, 157, 151}}, {{22, 156, 156}}, {{137, 50, 184}}, {{60, 68, 170}},
    {{131, 84, 50}}, {{94, 124, 22}}, {{176, 46, 38}}, {{29, 29, 33}}}};
struct TameSet {{
    std::unique_ptr<SkinModel> stand, sit, pupBody, pupSit, pupHead;
}};
std::map<int, TameSet> customTameSets;   // key: variant * 16 + colour

const TameSet* customTameSet(std::size_t variant, int color) {{
    const int key = static_cast<int>(variant) * 16 + color;
    auto found = customTameSets.find(key);
    if (found != customTameSets.end()) return &found->second;
    TameSet set;   // stays empty if the skin cannot be read: the red one is used instead
    LoadedImage image;
    if (composeTameImage(tameSkinPathFor(variant), image, DyeRgbTable[color])) {{
        auto stand = std::make_unique<SkinModel>(image, makeParts(false), PixelScale);
        auto sit = std::make_unique<SkinModel>(image, makeParts(true), PixelScale);
        auto pupBody = std::make_unique<SkinModel>(image, makeBabyBodyParts(false), PixelScale * 0.5f);
        auto pupSit = std::make_unique<SkinModel>(image, makeBabyBodyParts(true), PixelScale * 0.5f);
        auto pupHead = std::make_unique<SkinModel>(image, makeBabyHeadParts(), PixelScale);
        if (stand->isValid() && sit->isValid()) {{
            set.stand = std::move(stand);
            set.sit = std::move(sit);
        }}
        if (pupBody->isValid() && pupSit->isValid() && pupHead->isValid()) {{
            set.pupBody = std::move(pupBody);
            set.pupSit = std::move(pupSit);
            set.pupHead = std::move(pupHead);
        }}
    }}
    return &customTameSets.emplace(key, std::move(set)).first->second;
}}

std::size_t resolve(WolfModel::Variant variant) {{""")
edit("WolfModel.cpp", "    for (auto& model : babyTameHeadModels) model.reset();\n",
     f"    for (auto& model : babyTameHeadModels) model.reset();\n    customTameSets.clear();   {T}\n")
edit("WolfModel.cpp", "const SkinModel* get(bool baby, Variant variant, bool angry, bool tame, bool sitting) {",
     f"const SkinModel* get(bool baby, Variant variant, bool angry, bool tame, bool sitting, int collarColor) {{   {T}")
edit("WolfModel.cpp", "    if (tame) {   // WOLF_TAME: the pup needs its body and its head from the same skin\n",
     f"""    if (tame && collarColor != DefaultCollar && collarColor >= 0 && collarColor < 16) {{   {T}
        const TameSet* set = customTameSet(index, collarColor);
        if (baby && set->pupBody && set->pupSit && set->pupHead) {{
            return sitting ? set->pupSit.get() : set->pupBody.get();
        }}
        if (!baby && set->stand && set->sit) return sitting ? set->sit.get() : set->stand.get();
    }}
    if (tame) {{   // WOLF_TAME: the pup needs its body and its head from the same skin
""")
edit("WolfModel.cpp", "const SkinModel* babyHead(Variant variant, bool tame) {",
     f"const SkinModel* babyHead(Variant variant, bool tame, int collarColor) {{   {T}")
edit("WolfModel.cpp", "    if (tame && babyTameHeadModels[index] != nullptr && babyTameBodyModels[index] != nullptr\n",
     f"""    if (tame && collarColor != DefaultCollar && collarColor >= 0 && collarColor < 16) {{   {T}
        const TameSet* set = customTameSet(index, collarColor);
        if (set->pupBody && set->pupSit && set->pupHead) return set->pupHead.get();
    }}
    if (tame && babyTameHeadModels[index] != nullptr && babyTameBodyModels[index] != nullptr
""")
# ---- main.cpp
edit("main.cpp", "        // WOLF_TAME: right click on a tamed wolf (nothing else used the click): it sits / stands up.\n",
     f"""        // {MARK}: a dye on a tamed wolf changes the colour of its collar (the same colour: it sits as before).
        if (mobInFront && rightClicked && !inventoryOpen && !craftingOpen
            && !worldMouseBlockedUntilRelease && meleeTarget != nullptr
            && meleeTarget->mobType() == MobType::Wolf && !meleeTarget->dying
            && !fedWolf && !fedAnimal && !threwSnowball && !shearedSheep
            && static_cast<Wolf*>(meleeTarget)->isTamed()) {{
            const std::size_t collarSlot = Inventory::MainSlotCount + inventory.selectedHotbar();
            const ItemStack& collarHeld = inventory.slot(collarSlot);
            if (collarHeld.isCraftItem() && collarHeld.count > 0 && isDyeItem(collarHeld.craftItem)) {{
                const int newCollar = static_cast<int>(dyeColorOf(collarHeld.craftItem));
                Wolf* collarWolf = static_cast<Wolf*>(meleeTarget);
                if (newCollar != collarWolf->collarColor() && inventory.remove(collarSlot, 1)) {{
                    collarWolf->setCollarColor(newCollar);
                    collarWolf->pendingSounds.push_back(MobSound::WolfSay);
                    fedWolf = true;   // the click is used up (the wolf does not sit)
                    shearedSheep = true;
                }}
            }}
        }}
        // WOLF_TAME: right click on a tamed wolf (nothing else used the click): it sits / stands up.
""")

print(f"{MARK}: all {len(files)} files ok" + (" (dry run, nothing written)" if dry else ""))
if not dry:
    for k, p in files.items():
        shutil.copy2(p, str(p) + ".before_wolf_collar_dye"); p.write_text(text[k], encoding="utf-8"); print("  patched", p)
