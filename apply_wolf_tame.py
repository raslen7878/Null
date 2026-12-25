#!/usr/bin/env python3
"""apply_wolf_tame.py - WOLF_TAME: taming, sitting, following and breeding for the wolf.

 * Bone (right click on a wild wolf that is not angry): each bone is used up, 1 chance in 3 to tame it
   (hearts). A tamed wolf has 40 health, wears its *_tame.png skin with a red collar (wolf_collar.png, tinted)
   and starts sitting. It never hunts the player and does not bite him.
 * Right click on a tamed wolf (nothing else to do with the item in hand): it sits / stands up. A sitting wolf stays
   where it is and uses the vanilla sitting pose (also for pups).
 * A standing tamed wolf follows you (it starts when you are 10 blocks away, stops at 2) and appears next to you
   when you are 14 blocks or more away. It still strolls and looks around when close.
 * Meat and fish (raw / cooked beef, mutton, porkchop, chicken, rabbit, cod, salmon, rotten flesh) heal a hurt tamed
   wolf by their nutrition; at full health they put it in love. Two tamed wolves in love walk to each other and a
   tamed pup is born (its coat from the biome). A wild wolf ignores breeding food.
 * The tail goes up with the wolf's health, like vanilla.
Not included (the mob framework only targets the player): attacking monsters that hurt you.

Patched: Wolf.hpp/.cpp, WolfModel.hpp/.cpp, entities/core/Entity.hpp, entities/core/Breeding.cpp, main.cpp.
Marker WOLF_TAME, backups <file>.before_wolf_tame, --dry-run only checks (nothing is written, nothing half-applied:
every anchor is checked first). Run from the project root, then: cbuild
Needs: apply_breed_nautilus.py (the baby factory) and assets/textures/entity/wolf/wolf_*_tame.png, wolf_collar.png.
"""
import sys
from pathlib import Path

MARK = "WOLF_TAME"
BACKUP = ".before_wolf_tame"


def find_root():
    here = Path(__file__).resolve().parent
    for c in (Path.cwd(), here, here.parent):
        if (c / "src" / "main.cpp").exists():
            return c
    sys.exit(f"{MARK}: src/main.cpp not found - run from the project root.")


# (file, old, new): every `old` must occur exactly once.
def build_edits():
    E = []
    W = "src/entities/mobs/passive/wolf/"

    # ---------------------------------------------------------------- Entity.hpp
    E.append(("src/entities/core/Entity.hpp",
              "    std::vector<ItemStack> pendingDrops;\n",
              "    std::vector<ItemStack> pendingDrops;\n"
              f"    // {MARK}: an animal that cannot breed right now (a wild wolf) says so here.\n"
              "    virtual bool breedingBlocked() const { return false; }\n"))

    # ---------------------------------------------------------------- Breeding.cpp
    B = "src/entities/core/Breeding.cpp"
    E.append((B, '#include "entities/mobs/passive/frog/Frogspawn.hpp"\n',
              '#include "entities/mobs/passive/frog/Frogspawn.hpp"\n'
              f'#include "entities/mobs/passive/wolf/Wolf.hpp"   // {MARK}\n'))
    E.append((B, "    case MobType::Nautilus:   // BREED_NAUTILUS\n    case MobType::PolarBear:   // BREED_POLAR\n        return true;\n",
              "    case MobType::Nautilus:   // BREED_NAUTILUS\n    case MobType::PolarBear:   // BREED_POLAR\n"
              f"    case MobType::Wolf:   // {MARK} (only tamed ones: Wolf::breedingBlocked)\n        return true;\n"))
    E.append((B, "    case MobType::PolarBear:   // BREED_POLAR\n        return item == CraftItem::RawCod || item == CraftItem::RawSalmon;\n",
              "    case MobType::PolarBear:   // BREED_POLAR\n        return item == CraftItem::RawCod || item == CraftItem::RawSalmon;\n"
              f"    case MobType::Wolf: return Wolf::isFood(item);   // {MARK}\n"))
    E.append((B, "    if (!isBreedable(animal.mobType()) || animal.dying || animal.dead || animal.isBaby()\n",
              f"    if (!isBreedable(animal.mobType()) || animal.breedingBlocked()   // {MARK}\n"
              "        || animal.dying || animal.dead || animal.isBaby()\n"))
    E.append((B, "    if (animal.dying || animal.dead || !isBreedingFood(animal.mobType(), item)) return false;\n",
              "    if (animal.dying || animal.dead || animal.breedingBlocked()   // " + MARK + "\n"
              "        || !isBreedingFood(animal.mobType(), item)) {\n        return false;\n    }\n"))

    # ---------------------------------------------------------------- Wolf.hpp
    H = W + "Wolf.hpp"
    E.append((H, "    bool isAngry() const { return hasTarget(); }\n",
              "    bool isAngry() const { return hasTarget(); }\n\n"
              f"    // {MARK}: taming. One player, so the owner is always him.\n"
              "    static constexpr float WildHealth = 8.0f;\n"
              "    static constexpr float TamedHealth = 40.0f;\n"
              "    bool isTamed() const { return tamed; }\n"
              "    bool isSitting() const { return sitting; }\n"
              "    float maxHealthValue() const { return tamed ? TamedHealth : WildHealth; }\n"
              "    // A tamed wolf has full health, never hunts and (by default) starts sitting.\n"
              "    void tame(bool sit = true) {\n        tamed = true;\n        sitting = sit;\n        health = TamedHealth;\n"
              "        angerTicks = 0;\n        clearTarget();\n    }\n"
              "    void toggleSit() {\n        if (tamed) sitting = !sitting;\n    }\n"
              "    // Meat and fish: heal a tamed wolf and put it in love.\n"
              "    static bool isFood(CraftItem item);\n"
              "    bool breedingBlocked() const override { return !tamed; }\n"))
    E.append((H, "    int angerTicks{0};   // AI ticks left before the wolf calms down\n",
              "    int angerTicks{0};   // AI ticks left before the wolf calms down\n"
              "    bool tamed{false};\n    bool sitting{false};\n"))

    # ---------------------------------------------------------------- Wolf.cpp
    C = W + "Wolf.cpp"
    GOALS = f'''// {MARK}: the goals of a tamed wolf.
namespace {{

// Sitting: it stays where it is (vanilla: not in water).
class WolfSitGoal : public Goal {{
public:
    explicit WolfSitGoal(Wolf& owner) : wolf(owner) {{ setFlags(Flag::Move | Flag::Jump); }}
    bool canUse() override {{ return wolf.isTamed() && wolf.isSitting() && !wolf.dying; }}
    void start() override {{ wolf.navigation.stop(); }}
    void tick() override {{ wolf.navigation.stop(); }}
    bool requiresUpdateEveryTick() const override {{ return true; }}

private:
    Wolf& wolf;
}};

// Standing tamed wolf: walks to the player when he is 10 blocks away, stops at 2, and appears next to him
// when he is 14 or more blocks away.
class WolfFollowOwnerGoal : public Goal {{
public:
    explicit WolfFollowOwnerGoal(Wolf& owner) : wolf(owner) {{ setFlags(Flag::Move | Flag::Look); }}
    bool canUse() override {{
        return wolf.isTamed() && !wolf.isSitting() && !wolf.dying && !wolf.hasTarget()
            && AiMath::distanceSqr(wolf.position, wolf.playerFeet()) > StartDistance * StartDistance;
    }}
    bool canContinueToUse() override {{
        return wolf.isTamed() && !wolf.isSitting() && !wolf.dying
            && AiMath::distanceSqr(wolf.position, wolf.playerFeet()) > StopDistance * StopDistance;
    }}
    void start() override {{ recalc = 0; }}
    void stop() override {{ wolf.navigation.stop(); }}
    bool requiresUpdateEveryTick() const override {{ return true; }}
    void tick() override {{
        const Vec3 player = wolf.playerFeet();
        wolf.lookControl.setLookAt(player.x, player.y + 1.0f, player.z, 10.0f, 30.0f);
        if (--recalc > 0) return;
        recalc = 10;
        if (AiMath::distanceSqr(wolf.position, player) >= TeleportDistance * TeleportDistance) {{
            wolf.position = player;   // the player's own spot is always free to stand on
            wolf.velocity = Vec3{{0.0f, 0.0f, 0.0f}};
            wolf.navigation.stop();
            return;
        }}
        wolf.navigation.moveTo(player, 2, 1.0f);
    }}

private:
    static constexpr float StartDistance = 10.0f;
    static constexpr float StopDistance = 2.0f;
    static constexpr float TeleportDistance = 14.0f;
    Wolf& wolf;
    int recalc{{0}};
}};

// In love: walks to its partner (Breeding fills hasMate / matePosition and turns the wolf towards it).
class WolfMateGoal : public Goal {{
public:
    explicit WolfMateGoal(Wolf& owner) : wolf(owner) {{ setFlags(Flag::Move | Flag::Look); }}
    bool canUse() override {{
        return wolf.isTamed() && !wolf.isSitting() && wolf.hasMate && wolf.loveTimer > 0.0f && !wolf.dying;
    }}
    void stop() override {{ wolf.navigation.stop(); }}
    bool requiresUpdateEveryTick() const override {{ return true; }}
    void tick() override {{
        if (--recalc > 0) return;
        recalc = 6;
        if (AiMath::distanceSqr(wolf.position, wolf.matePosition) > 1.2f * 1.2f) {{
            wolf.navigation.moveTo(wolf.matePosition, 1, 1.0f);
        }} else {{
            wolf.navigation.stop();
        }}
    }}

private:
    Wolf& wolf;
    int recalc{{0}};
}};

}}

bool Wolf::isFood(CraftItem item) {{
    switch (item) {{
    case CraftItem::RawBeef: case CraftItem::CookedBeef:
    case CraftItem::RawMutton: case CraftItem::CookedMutton:
    case CraftItem::RawPorkchop: case CraftItem::CookedPorkchop:
    case CraftItem::RawChicken: case CraftItem::CookedChicken:
    case CraftItem::RawRabbit: case CraftItem::CookedRabbit:
    case CraftItem::RawCod: case CraftItem::CookedCod:
    case CraftItem::RawSalmon: case CraftItem::CookedSalmon:
    case CraftItem::RottenFlesh:
        return true;
    default:
        return false;
    }}
}}

'''
    E.append((C, "Wolf::Wolf(Vec3 feetPosition, bool baby, WolfModel::Variant wolfVariant)\n",
              GOALS + "Wolf::Wolf(Vec3 feetPosition, bool baby, WolfModel::Variant wolfVariant)\n"))
    E.append((C, "    goalSelector.add<FloatGoal>(1, *this);\n",
              "    goalSelector.add<FloatGoal>(1, *this);\n"
              f"    goalSelector.add<WolfSitGoal>(2, *this);   // {MARK}\n"))
    E.append((C, "    goalSelector.add<RandomStrollGoal>(8, *this, StrollModifier);\n",
              f"    goalSelector.add<WolfFollowOwnerGoal>(6, *this);   // {MARK}\n"
              f"    goalSelector.add<WolfMateGoal>(7, *this);   // {MARK}\n"
              "    goalSelector.add<RandomStrollGoal>(8, *this, StrollModifier);\n"))
    E.append((C, "    pendingSounds.push_back(died ? MobSound::WolfDeath : MobSound::WolfHurt);\n}\n",
              "    pendingSounds.push_back(died ? MobSound::WolfDeath : MobSound::WolfHurt);\n"
              f"    if (!died && tamed) sitting = false;   // {MARK}: hurt, it stands up\n}}\n"))
    E.append((C, "    if (isBaby()) {   // pups never fight (a pack alert may still have set a target)\n",
              f"    if (isBaby() || tamed) {{   // pups never fight; {MARK}: a tamed wolf never hunts the player\n"))
    E.append((C, "    const SkinModel* babyHead = isBaby() ? WolfModel::babyHead(variant) : nullptr;\n",
              f"    const SkinModel* babyHead = isBaby() ? WolfModel::babyHead(variant, tamed) : nullptr;   // {MARK}\n"))
    E.append((C, "    const SkinModel* model = WolfModel::get(baby, variant, isAngry());   // angry eyes while hunting\n",
              f"    // {MARK}: tame skin with the collar, and the sitting model\n"
              "    const SkinModel* model = WolfModel::get(baby, variant, isAngry() && !tamed, tamed, tamed && sitting);\n"))
    E.append((C, "    angles[WolfModel::Tail] = 36.0f + std::sin(walkPhase * 0.5f) * 16.0f * walkBlend;\n",
              "    angles[WolfModel::Tail] = 36.0f + std::sin(walkPhase * 0.5f) * 16.0f * walkBlend;\n"
              f"    if (tamed) {{   // {MARK}: the tail goes up with the health (vanilla: (0.55 - 0.02 * missing) * pi)\n"
              "        angles[WolfModel::Tail] =\n"
              "            (0.55f - (TamedHealth - std::clamp(health, 0.0f, TamedHealth)) * 0.02f) * 180.0f\n"
              "            + std::sin(walkPhase * 0.5f) * 16.0f * walkBlend;\n"
              "    }\n"
              "    if (tamed && sitting) {   // vanilla sitting pose (the sitting model has the matching pivots)\n"
              "        angles[WolfModel::Body] = 45.0f;\n"
              "        angles[WolfModel::Mane] = 72.0f;\n"
              "        angles[WolfModel::RightHindLeg] = 270.0f;\n"
              "        angles[WolfModel::LeftHindLeg] = 270.0f;\n"
              "        angles[WolfModel::RightFrontLeg] = 333.0f;\n"
              "        angles[WolfModel::LeftFrontLeg] = 333.0f;\n"
              "    }\n"))

    # ---------------------------------------------------------------- WolfModel.hpp
    MH = W + "WolfModel.hpp"
    E.append((MH, "const SkinModel* get(bool baby = false, Variant variant = Variant::Woods, bool angry = false);\n",
              "// WOLF_TAME: tame = the tamed skin with the collar; sitting = the sitting model (tamed only).\n"
              "const SkinModel* get(bool baby = false, Variant variant = Variant::Woods, bool angry = false,\n"
              "                     bool tame = false, bool sitting = false);\n"))
    E.append((MH, "const SkinModel* babyHead(Variant variant = Variant::Woods);\n",
              "const SkinModel* babyHead(Variant variant = Variant::Woods, bool tame = false);\n"))

    # ---------------------------------------------------------------- WolfModel.cpp
    MC = W + "WolfModel.cpp"
    E.append((MC, '#include <array>\n#include <filesystem>\n',
              '#include "TextureAtlas.hpp"   // WOLF_TAME: loadPngRgba\n\n#include <array>\n#include <filesystem>\n'))
    E.append((MC, "std::array<std::unique_ptr<SkinModel>, VariantCount> angryModels;\n",
              "std::array<std::unique_ptr<SkinModel>, VariantCount> angryModels;\n"
              f"// {MARK}: tamed wolf (skin + red collar): standing, sitting, and the pup's body and head.\n"
              "std::array<std::unique_ptr<SkinModel>, VariantCount> tameModels;\n"
              "std::array<std::unique_ptr<SkinModel>, VariantCount> tameSitModels;\n"
              "std::array<std::unique_ptr<SkinModel>, VariantCount> babyTameBodyModels;\n"
              "std::array<std::unique_ptr<SkinModel>, VariantCount> babyTameSitModels;\n"
              "std::array<std::unique_ptr<SkinModel>, VariantCount> babyTameHeadModels;\n"))
    E.append((MC, "std::vector<ModelPart> makeParts() {\n    std::vector<ModelPart> parts(WolfModel::PartCount);\n",
              f"// {MARK}: sitting = true gives the pivots of vanilla's sitting wolf (the angles are set in Wolf::draw).\n"
              "std::vector<ModelPart> makeParts(bool sitting = false) {\n    std::vector<ModelPart> parts(WolfModel::PartCount);\n"))
    E.append((MC, "    parts[WolfModel::LeftEar] = {headPivot, {1.0f, 3.0f, -1.0f}, {3.0f, 5.0f, 0.0f}, 16, 14};\n    return parts;\n}\n",
              "    parts[WolfModel::LeftEar] = {headPivot, {1.0f, 3.0f, -1.0f}, {3.0f, 5.0f, 0.0f}, 16, 14};\n"
              "    if (sitting) {   // vanilla (y down, from 24) -> here (y up): y = 24 - y, z = -z\n"
              "        parts[WolfModel::Body].pivot = {0.0f, 6.0f, 0.0f};\n"
              "        parts[WolfModel::Mane].pivot = {0.0f, 8.0f, 3.0f};\n"
              "        parts[WolfModel::Tail].pivot = {0.0f, 3.0f, -6.0f};\n"
              "        parts[WolfModel::RightHindLeg].pivot = {-1.5f, 1.3f, -2.0f};\n"
              "        parts[WolfModel::LeftHindLeg].pivot = {1.5f, 1.3f, -2.0f};\n"
              "        parts[WolfModel::RightFrontLeg].pivot = {-1.49f, 7.0f, 4.0f};\n"
              "        parts[WolfModel::LeftFrontLeg].pivot = {1.51f, 7.0f, 4.0f};\n"
              "    }\n    return parts;\n}\n"))
    E.append((MC, "std::vector<ModelPart> makeBabyBodyParts() {\n    std::vector<ModelPart> all = makeParts();\n",
              "std::vector<ModelPart> makeBabyBodyParts(bool sitting = false) {\n    std::vector<ModelPart> all = makeParts(sitting);\n"))
    TAME_HELPERS = f'''// {MARK}: tamed skins: wolf_<type>_tame.png (the pale wolf: wolf_pale_tame.png or wolf_tame.png) with the collar
// (wolf_collar.png, white shading) multiplied by the default red collar colour and drawn over it.
constexpr std::array<std::array<const char*, 2>, VariantCount> TameSkinNames{{{{
    {{{{"wolf_pale_tame.png", "wolf_tame.png"}}}},
    {{{{"wolf_spotted_tame.png", nullptr}}}},
    {{{{"wolf_snowy_tame.png", nullptr}}}},
    {{{{"wolf_black_tame.png", nullptr}}}},
    {{{{"wolf_ashen_tame.png", nullptr}}}},
    {{{{"wolf_rusty_tame.png", nullptr}}}},
    {{{{"wolf_woods_tame.png", nullptr}}}},
    {{{{"wolf_chestnut_tame.png", nullptr}}}},
    {{{{"wolf_striped_tame.png", nullptr}}}},
}}}};
constexpr int CollarColor[3] = {{176, 46, 38}};   // red dye

std::string tameSkinPathFor(std::size_t variant) {{
    for (const char* name : TameSkinNames[variant]) {{
        if (name == nullptr) continue;
        const std::string path = std::string(SkinFolder) + name;
        if (std::filesystem::exists(path)) return path;
    }}
    return {{}};
}}

// The tame skin with the collar painted on it. False if the skin cannot be read.
bool composeTameImage(const std::string& tamePath, LoadedImage& out) {{
    if (tamePath.empty() || !loadPngRgba(tamePath, out)) return false;
    LoadedImage collar;
    const std::string collarPath = std::string(SkinFolder) + "wolf_collar.png";
    if (std::filesystem::exists(collarPath) && loadPngRgba(collarPath, collar)
        && collar.width == out.width && collar.height == out.height
        && collar.rgba.size() == out.rgba.size()) {{
        for (std::size_t i = 0; i + 3 < out.rgba.size(); i += 4) {{
            if (collar.rgba[i + 3] < 128) continue;
            for (int c = 0; c < 3; ++c) {{
                out.rgba[i + c] = static_cast<unsigned char>(collar.rgba[i + c] * CollarColor[c] / 255);
            }}
            out.rgba[i + 3] = 255;
        }}
    }}
    return true;
}}

'''
    E.append((MC, "std::size_t resolve(WolfModel::Variant variant) {\n", TAME_HELPERS + "std::size_t resolve(WolfModel::Variant variant) {\n"))
    E.append((MC, "            if (angry->isValid()) angryModels[i] = std::move(angry);\n        }\n",
              "            if (angry->isValid()) angryModels[i] = std::move(angry);\n        }\n"
              f"        // {MARK}: the tamed wolf (and pup), standing and sitting\n"
              "        LoadedImage tameImage;\n"
              "        if (composeTameImage(tameSkinPathFor(i), tameImage)) {\n"
              "            auto stand = std::make_unique<SkinModel>(tameImage, makeParts(false), PixelScale);\n"
              "            auto sit = std::make_unique<SkinModel>(tameImage, makeParts(true), PixelScale);\n"
              "            if (stand->isValid() && sit->isValid()) {\n"
              "                tameModels[i] = std::move(stand);\n"
              "                tameSitModels[i] = std::move(sit);\n"
              "            }\n"
              "            auto pupStand = std::make_unique<SkinModel>(tameImage, makeBabyBodyParts(false), PixelScale * 0.5f);\n"
              "            auto pupSit = std::make_unique<SkinModel>(tameImage, makeBabyBodyParts(true), PixelScale * 0.5f);\n"
              "            auto pupHead = std::make_unique<SkinModel>(tameImage, makeBabyHeadParts(), PixelScale);\n"
              "            if (pupStand->isValid() && pupSit->isValid() && pupHead->isValid()) {\n"
              "                babyTameBodyModels[i] = std::move(pupStand);\n"
              "                babyTameSitModels[i] = std::move(pupSit);\n"
              "                babyTameHeadModels[i] = std::move(pupHead);\n"
              "            }\n"
              "        }\n"))
    E.append((MC, "    for (auto& model : angryModels) model.reset();\n}\n",
              "    for (auto& model : angryModels) model.reset();\n"
              "    for (auto& model : tameModels) model.reset();   // WOLF_TAME\n"
              "    for (auto& model : tameSitModels) model.reset();\n"
              "    for (auto& model : babyTameBodyModels) model.reset();\n"
              "    for (auto& model : babyTameSitModels) model.reset();\n"
              "    for (auto& model : babyTameHeadModels) model.reset();\n}\n"))
    E.append((MC, "const SkinModel* get(bool baby, Variant variant, bool angry) {\n    const std::size_t index = resolve(variant);\n    if (index >= VariantCount) return nullptr;\n",
              "const SkinModel* get(bool baby, Variant variant, bool angry, bool tame, bool sitting) {\n"
              "    const std::size_t index = resolve(variant);\n    if (index >= VariantCount) return nullptr;\n"
              f"    if (tame) {{   // {MARK}: the pup needs its body and its head from the same skin\n"
              "        if (baby && babyTameBodyModels[index] != nullptr && babyTameSitModels[index] != nullptr\n"
              "            && babyTameHeadModels[index] != nullptr) {\n"
              "            return sitting ? babyTameSitModels[index].get() : babyTameBodyModels[index].get();\n"
              "        }\n"
              "        if (!baby && tameModels[index] != nullptr && tameSitModels[index] != nullptr) {\n"
              "            return sitting ? tameSitModels[index].get() : tameModels[index].get();\n"
              "        }\n"
              "    }\n"))
    E.append((MC, "const SkinModel* babyHead(Variant variant) {\n    const std::size_t index = resolve(variant);\n    return index < VariantCount ? babyHeadModels[index].get() : nullptr;\n}\n",
              "const SkinModel* babyHead(Variant variant, bool tame) {\n    const std::size_t index = resolve(variant);\n"
              "    if (index >= VariantCount) return nullptr;\n"
              f"    if (tame && babyTameHeadModels[index] != nullptr && babyTameBodyModels[index] != nullptr\n"
              "        && babyTameSitModels[index] != nullptr) {   // WOLF_TAME\n"
              "        return babyTameHeadModels[index].get();\n    }\n"
              "    return babyHeadModels[index].get();\n}\n"))

    # ---------------------------------------------------------------- main.cpp
    M = "src/main.cpp"
    E.append((M, "        case MobType::Nautilus: return std::make_unique<Nautilus>(position, true);   // BREED_NAUTILUS\n        default: return nullptr;\n",
              "        case MobType::Nautilus: return std::make_unique<Nautilus>(position, true);   // BREED_NAUTILUS\n"
              f"        case MobType::Wolf: {{   // {MARK}: the pup of two tamed wolves is tamed and stands\n"
              "            auto pup = std::make_unique<Wolf>(position, true, WolfModel::variantForBiome(biome));\n"
              "            pup->tame(false);\n            return pup;\n        }\n"
              "        default: return nullptr;\n"))
    E.append((M, "        // WOLF_FEED (FISH_WORLD): cooked cod / cooked salmon heal a hurt wolf.\n        bool fedWolf = false;\n",
              "        // WOLF_FEED (FISH_WORLD): cooked cod / cooked salmon heal a hurt wolf.\n        bool fedWolf = false;\n"
              f"        // {MARK}: a bone tames a wild wolf that is not angry (1 chance in 3 per bone).\n"
              "        if (mobInFront && rightClicked && !inventoryOpen && !craftingOpen\n"
              "            && !worldMouseBlockedUntilRelease && meleeTarget != nullptr\n"
              "            && meleeTarget->mobType() == MobType::Wolf && !meleeTarget->dying) {\n"
              "            Wolf* boneWolf = static_cast<Wolf*>(meleeTarget);\n"
              "            const std::size_t boneSlot = Inventory::MainSlotCount + inventory.selectedHotbar();\n"
              "            const ItemStack& boneHeld = inventory.slot(boneSlot);\n"
              "            if (!boneWolf->isTamed() && !boneWolf->isAngry() && boneHeld.isCraftItem()\n"
              "                && boneHeld.count > 0 && boneHeld.craftItem == CraftItem::Bone\n"
              "                && inventory.remove(boneSlot, 1)) {\n"
              "                if (naturalMobSpawnRandom() % 3U == 0U) {\n"
              "                    boneWolf->tame();\n"
              "                    boneWolf->heartBurst = 7;\n"
              "                }\n"
              "                fedWolf = true;\n"
              "                shearedSheep = true;   // the click is used up\n"
              "            }\n"
              "        }\n"))
    E.append((M, "            && meleeTarget->mobType() == MobType::Wolf && !meleeTarget->dying\n            && meleeTarget->health < 8.0f) {\n",
              "            && meleeTarget->mobType() == MobType::Wolf && !meleeTarget->dying\n"
              f"            && !fedWolf   // {MARK}\n"
              "            && meleeTarget->health < static_cast<Wolf*>(meleeTarget)->maxHealthValue()) {\n"))
    E.append((M, "                && (wolfHeld.craftItem == CraftItem::CookedCod\n                    || wolfHeld.craftItem == CraftItem::CookedSalmon)) {\n                const float heal = wolfHeld.craftItem == CraftItem::CookedCod ? 10.0f : 12.0f;\n",
              "                && (wolfHeld.craftItem == CraftItem::CookedCod\n                    || wolfHeld.craftItem == CraftItem::CookedSalmon\n"
              f"                    || (static_cast<Wolf*>(meleeTarget)->isTamed()   // {MARK}\n"
              "                        && Wolf::isFood(wolfHeld.craftItem)))) {\n"
              "                const float heal = static_cast<Wolf*>(meleeTarget)->isTamed()\n"
              "                    ? static_cast<float>(foodNutrition(wolfHeld.craftItem))\n"
              "                    : (wolfHeld.craftItem == CraftItem::CookedCod ? 10.0f : 12.0f);\n"))
    E.append((M, "                    meleeTarget->health = std::min(8.0f, meleeTarget->health + heal);\n",
              "                    meleeTarget->health = std::min(static_cast<Wolf*>(meleeTarget)->maxHealthValue(),\n"
              "                                                   meleeTarget->health + heal);\n"))
    E.append((M, "        bool ateFood = false;\n        // HOLD_TO_EAT: hold the right mouse button",
              f"        // {MARK}: right click on a tamed wolf (nothing else used the click): it sits / stands up.\n"
              "        if (mobInFront && rightClicked && !inventoryOpen && !craftingOpen\n"
              "            && !worldMouseBlockedUntilRelease && meleeTarget != nullptr\n"
              "            && meleeTarget->mobType() == MobType::Wolf && !meleeTarget->dying\n"
              "            && !fedWolf && !fedAnimal && !threwSnowball && !shearedSheep\n"
              "            && static_cast<Wolf*>(meleeTarget)->isTamed()) {\n"
              "            static_cast<Wolf*>(meleeTarget)->toggleSit();\n"
              "            fedWolf = true;   // the click is used up (no eating, no placing)\n"
              "            shearedSheep = true;\n"
              "        }\n"
              "        bool ateFood = false;\n        // HOLD_TO_EAT: hold the right mouse button"))
    return E


def main():
    root = find_root()
    dry = "--dry-run" in sys.argv
    edits = build_edits()
    texts = {}
    problems = []
    for rel in sorted({e[0] for e in edits}):
        p = root / rel
        if not p.exists():
            problems.append(f"{rel}: file not found")
            continue
        texts[rel] = p.read_text(encoding="utf-8")
    if not problems and all(MARK in t for t in texts.values()):
        print(f"{MARK}: already applied.")
        return
    if not problems:
        main_text = texts["src/main.cpp"]
        if "BREED_NAUTILUS" not in texts["src/entities/core/Breeding.cpp"] or "BREED_NAUTILUS" not in main_text:
            problems.append("apply_breed_nautilus.py (and the breeding scripts before it) must be applied first")
        if "SKELETON" not in main_text:
            problems.append("note: main.cpp has no SKELETON marker (apply_skeleton.py gives the Bone item)")
    if not problems:
        for rel, old, _new in edits:
            n = texts[rel].count(old)
            if n != 1:
                problems.append(f"{rel}: anchor found {n} times: {old.strip().splitlines()[0][:70]!r}")
    if problems:
        sys.exit(f"{MARK}: nothing changed.\n  " + "\n  ".join(problems))
    # the three needed skins must exist (a missing one only keeps the wild skin, but warn)
    skins = root / "assets/textures/entity/wolf"
    if not (skins / "wolf_collar.png").exists():
        print(f"{MARK}: warning: {skins}/wolf_collar.png missing - tamed wolves will have no collar.")
    if dry:
        print(f"{MARK}: dry run OK ({len(edits)} edits in {len(texts)} files).")
        return
    for rel, old, new in edits:
        texts[rel] = texts[rel].replace(old, new, 1)
    for rel, text in texts.items():
        p = root / rel
        backup = p.with_name(p.name + BACKUP)
        if not backup.exists():
            backup.write_text(p.read_text(encoding="utf-8"), encoding="utf-8")
        p.write_text(text, encoding="utf-8")
    print(f"{MARK}: done ({len(edits)} edits in {len(texts)} files). Now: cbuild")


main()
