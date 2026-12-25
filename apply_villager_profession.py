#!/usr/bin/env python3
"""apply_villager_profession.py

Run from the project root AFTER apply_villager_model_fix.py:

    python3 apply_villager_profession.py            # apply
    python3 apply_villager_profession.py --revert   # restore the .profbak files

What it does (src/entities/mobs/passive/villager/):
  * Faster movement: stroll 0.5 -> 0.75, panic 0.7 -> 1.0 (constants at the top of Villager.cpp).
  * Profession system: enum VillagerModel::Profession (all 14 vanilla jobs), one skin per
    profession = base + plains + profession/<name>.png + profession_level/stone.png.
    A profession whose png is missing silently falls back to the plain villager.
  * Villager(pos, baby, profession), getProfession(), setProfession(). Babies never get one.
  * HatRim part (the 16x16 brim plate vanilla uses for the farmer's straw hat, fisherman...).
The first profession wired in is the FARMER:  Villager(pos, false, VillagerModel::Profession::Farmer)
"""
import shutil
import sys
from pathlib import Path

DIR = Path("src/entities/mobs/passive/villager")
F_MODEL_CPP = DIR / "VillagerModel.cpp"
F_MODEL_HPP = DIR / "VillagerModel.hpp"
F_VILLAGER_CPP = DIR / "Villager.cpp"
F_VILLAGER_HPP = DIR / "Villager.hpp"
ALL = (F_MODEL_CPP, F_MODEL_HPP, F_VILLAGER_CPP, F_VILLAGER_HPP)
BAK = ".profbak"


def rep(text: str, old: str, new: str, what: str) -> str:
    if text.count(old) != 1:
        raise SystemExit(f"[{what}] expected text not found exactly once - "
                         "was apply_villager_model_fix.py applied, and the files left unchanged?")
    return text.replace(old, new, 1)


# ------------------------------------------------------------------ VillagerModel.hpp
def patch_model_hpp(t: str) -> str:
    t = rep(t, "    LeftLeg,\n    PartCount\n};\n",
            """    LeftLeg,
    HatRim,      // vanilla "hat_rim": only painted by profession skins (straw hat...)
    PartCount
};

enum class Profession {
    None,
    Armorer,
    Butcher,
    Cartographer,
    Cleric,
    Farmer,
    Fisherman,
    Fletcher,
    Leatherworker,
    Librarian,
    Mason,
    Nitwit,
    Shepherd,
    Toolsmith,
    Weaponsmith,
    Count
};

// File stem of the skin in assets/textures/entity/villager/profession/ ("farmer").
const char* professionName(Profession profession);
""", "hpp enum")
    return rep(t, "const SkinModel* get();\n",
               "const SkinModel* get(Profession profession = Profession::None);\n", "hpp get")


# ------------------------------------------------------------------ VillagerModel.cpp
HAT_RIM = r"""    // Hat brim: 16x16x1 plate texOffs(30, 47), child of the hat, tilted -90 deg in
    // Villager::draw so it lies flat 5-6 px above the neck (straw hat, fisherman hat...).
    parts[VillagerModel::HatRim] = {
        {0.0f, 24.0f, 0.0f},
        {-8.0f, -8.0f, 5.0f},
        { 8.0f,  8.0f, 6.0f},
        30, 47,
        0.0f, false, 1.0f,
        VillagerModel::Hat           // parent
    };

    return parts;
}

// Vanilla BabyVillagerModel"""

OLD_ADULT_INIT = r"""    adultModel = std::make_unique<SkinModel>(adultSkin, villagerParts(), PixelScale);
    if (!adultModel || !adultModel->isValid()) {
        std::cerr << "Could not create villager model from '" << adultPath << "'\n";
        shutdown();
        return false;
    }
"""

NEW_ADULT_INIT = r"""    const std::size_t noJob = slot(VillagerModel::Profession::None);
    adultModels[noJob] = std::make_unique<SkinModel>(adultSkin, villagerParts(), PixelScale);
    if (!adultModels[noJob] || !adultModels[noJob]->isValid()) {
        std::cerr << "Could not create villager model from '" << adultPath << "'\n";
        shutdown();
        return false;
    }

    // One model per profession whose skin exists: base + plains + profession + level badge.
    // A missing png just leaves the slot empty and get() falls back to the plain villager.
    LoadedImage levelBadge;
    const bool haveBadge =
        loadPngRgba("assets/textures/entity/villager/profession_level/stone.png", levelBadge)
        && levelBadge.width == adultSkin.width && levelBadge.height == adultSkin.height;
    for (std::size_t i = 1; i < slot(VillagerModel::Profession::Count); ++i) {
        const auto profession = static_cast<VillagerModel::Profession>(i);
        const std::string path = std::string("assets/textures/entity/villager/profession/")
            + VillagerModel::professionName(profession) + ".png";
        LoadedImage jobSkin;
        if (!loadPngRgba(path.c_str(), jobSkin)
            || jobSkin.width != adultSkin.width || jobSkin.height != adultSkin.height) {
            continue;
        }
        LoadedImage skin = adultSkin;
        applyOverlay(skin, jobSkin);
        if (haveBadge && profession != VillagerModel::Profession::Nitwit) {
            applyOverlay(skin, levelBadge);          // novice (stone) badge
        }
        auto model = std::make_unique<SkinModel>(skin, villagerParts(), PixelScale);
        if (model->isValid()) adultModels[i] = std::move(model);
    }
"""


def patch_model_cpp(t: str) -> str:
    t = rep(t, "#include <iostream>\n#include <memory>\n#include <vector>\n",
            "#include <array>\n#include <cstddef>\n#include <iostream>\n#include <memory>\n"
            "#include <string>\n#include <utility>\n#include <vector>\n", "cpp includes")
    t = rep(t, "std::unique_ptr<SkinModel> adultModel;\n",
            """// One adult model per profession (index = VillagerModel::Profession).
constexpr std::size_t slot(VillagerModel::Profession p) { return static_cast<std::size_t>(p); }
std::array<std::unique_ptr<SkinModel>, slot(VillagerModel::Profession::Count)> adultModels;
""", "cpp adultModel decl")
    t = rep(t, "    return parts;\n}\n\n// Vanilla BabyVillagerModel", HAT_RIM, "cpp hat rim")
    t = rep(t, OLD_ADULT_INIT, NEW_ADULT_INIT, "cpp adult init")
    t = rep(t, "namespace VillagerModel {\n\nbool initialize() {",
            """namespace VillagerModel {

const char* professionName(Profession profession) {
    static const char* const names[] = {
        "", "armorer", "butcher", "cartographer", "cleric", "farmer", "fisherman",
        "fletcher", "leatherworker", "librarian", "mason", "nitwit", "shepherd",
        "toolsmith", "weaponsmith"};
    const std::size_t index = slot(profession);
    return index < slot(Profession::Count) ? names[index] : "";
}

bool initialize() {""", "cpp professionName")
    t = rep(t, "void shutdown() {\n    adultModel.reset();\n    babyModel.reset();\n}",
            "void shutdown() {\n    for (auto& model : adultModels) model.reset();\n    babyModel.reset();\n}",
            "cpp shutdown")
    t = rep(t, "const SkinModel* get() {\n    return adultModel.get();\n}",
            """const SkinModel* get(Profession profession) {
    const SkinModel* model = adultModels[slot(profession)].get();
    return model ? model : adultModels[slot(Profession::None)].get();
}""", "cpp get")
    return rep(t, "return babyModel ? babyModel.get() : adultModel.get();",
               "return babyModel ? babyModel.get() : adultModels[slot(Profession::None)].get();",
               "cpp getBaby")


# ------------------------------------------------------------------ Villager.hpp
def patch_villager_hpp(t: str) -> str:
    t = rep(t, "    explicit Villager(Vec3 position, bool baby = false);\n",
            """    explicit Villager(Vec3 position, bool baby = false,
                      VillagerModel::Profession profession = VillagerModel::Profession::None);

    VillagerModel::Profession getProfession() const { return professionValue; }
    // Babies never wear a profession (same as vanilla).
    void setProfession(VillagerModel::Profession value) {
        if (!isBabyFlag) professionValue = value;
    }
""", "hpp ctor")
    return rep(t, "    bool isBabyFlag = false;\n",
               "    bool isBabyFlag = false;\n"
               "    VillagerModel::Profession professionValue = VillagerModel::Profession::None;\n",
               "hpp member")


# ------------------------------------------------------------------ Villager.cpp
OLD_CONSTS = r"""namespace {
// X rotation (degrees) of the folded arms. If they point backwards in game,
// flip the sign of both values (depends on the engine's rotationXMatrix).
constexpr float AdultArmsTilt = -43.0f;   // vanilla -0.75 rad
constexpr float BabyArmsTilt = -60.0f;    // vanilla -1.0472 rad
}
"""
NEW_CONSTS = r"""namespace {
// Sign of X rotations. If the folded arms point BACKWARDS in game (or the farmer's hat
// brim ends up inside the head), set this to -1.0f: it flips all three poses at once.
constexpr float AngleSign = 1.0f;
constexpr float AdultArmsTilt = -43.0f * AngleSign;   // vanilla -0.75 rad
constexpr float BabyArmsTilt = -60.0f * AngleSign;    // vanilla -1.0472 rad
constexpr float HatRimTilt = -90.0f * AngleSign;      // vanilla -pi/2

// Walking speeds as goal speed multipliers (was 0.5 / 0.7). Raise if still too slow.
constexpr float StrollSpeed = 0.75f;
constexpr float PanicSpeed = 1.0f;
}
"""


def patch_villager_cpp(t: str) -> str:
    t = rep(t, OLD_CONSTS, NEW_CONSTS, "cpp constants")
    t = rep(t, "Villager::Villager(Vec3 position, bool baby)\n",
            "Villager::Villager(Vec3 position, bool baby, VillagerModel::Profession profession)\n",
            "cpp ctor sig")
    t = rep(t, "    , isBabyFlag(baby)\n{",
            "    , isBabyFlag(baby)\n"
            "    , professionValue(baby ? VillagerModel::Profession::None : profession)\n{",
            "cpp ctor init")
    t = rep(t, "isBabyFlag ? VillagerModel::getBaby() : VillagerModel::get();",
            "isBabyFlag ? VillagerModel::getBaby()\n"
            "                                    : VillagerModel::get(professionValue);",
            "cpp draw model")
    t = rep(t, "    angles[VillagerModel::Hat] = angles[VillagerModel::Head];\n",
            "    angles[VillagerModel::Hat] = angles[VillagerModel::Head];\n"
            "    angles[VillagerModel::HatRim] = HatRimTilt;   // child of the hat, lies flat\n",
            "cpp rim angle")
    t = rep(t, "goalSelector.add<PanicGoal>(1, *this, 0.7f);",
            "goalSelector.add<PanicGoal>(1, *this, PanicSpeed);", "cpp panic")
    return rep(t, "goalSelector.add<RandomStrollGoal>(2, *this, 0.5f);",
               "goalSelector.add<RandomStrollGoal>(2, *this, StrollSpeed);", "cpp stroll")


PATCHES = ((F_MODEL_HPP, patch_model_hpp), (F_MODEL_CPP, patch_model_cpp),
           (F_VILLAGER_HPP, patch_villager_hpp), (F_VILLAGER_CPP, patch_villager_cpp))


def read(path: Path):
    raw = path.read_bytes().decode("utf-8")
    return raw.replace("\r\n", "\n"), "\r\n" in raw


def write(path: Path, text: str, crlf: bool):
    path.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))


def revert():
    for f in ALL:
        bak = f.with_suffix(f.suffix + BAK)
        if bak.exists():
            shutil.copy2(bak, f)
            print(f"restored {f}")
        else:
            print(f"no backup for {f}")


def main():
    if "--revert" in sys.argv:
        return revert()
    for f in ALL:
        if not f.exists():
            raise SystemExit(f"{f} not found - run from the project root")
    if "babyVillagerParts" not in F_MODEL_CPP.read_text(encoding="utf-8"):
        raise SystemExit("Run apply_villager_model_fix.py first.")
    if "professionName" in F_MODEL_HPP.read_text(encoding="utf-8"):
        return print("already patched")

    out = {}
    for f, fn in PATCHES:                     # patch everything in memory first
        text, crlf = read(f)
        out[f] = (fn(text), crlf)
    for f, (text, crlf) in out.items():       # write only if every patch succeeded
        bak = f.with_suffix(f.suffix + BAK)
        if not bak.exists():
            shutil.copy2(f, bak)
        write(f, text, crlf)
        print(f"patched {f}")
    print("\nFarmer: Villager(pos, false, VillagerModel::Profession::Farmer)")


if __name__ == "__main__":
    main()
