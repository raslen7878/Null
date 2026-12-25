#!/usr/bin/env python3
"""apply_villager_model_fix.py

Run from the project root (next to apply_villager.py):

    python3 apply_villager_model_fix.py            # apply
    python3 apply_villager_model_fix.py --revert   # restore the .bak files

Patches src/entities/mobs/passive/villager/{VillagerModel.cpp,Villager.cpp}:
  * Nose moved to the face side (+Z) and to the vanilla height.
  * Jacket is 20 px tall like vanilla (was 12).
  * Folded arms: Arms/RightArm/LeftArm are three visible cuboids sharing ONE pivot,
    tilted forward. This also removes the visible=false parts that shifted the VBO
    slots in SkinModel (legs were drawn at the arm pivots).
  * Hat inflate 0.51 (vanilla).
  * Real BabyVillagerModel layout (own boxes + UVs) at full PixelScale, with the
    baby/plains.png overlay instead of the adult one.
Backups are written once as <file>.bak. The script is idempotent.
"""
import re
import shutil
import sys
from pathlib import Path

DIR = Path("src/entities/mobs/passive/villager")
MODEL = DIR / "VillagerModel.cpp"
ENTITY = DIR / "Villager.cpp"
MARK = "babyVillagerParts"

# --------------------------------------------------------------------------- #
NEW_PARTS = r"""// Skin pixels, Y up, the model faces +Z (see ModelPart.hpp).
// Vanilla values (Y down, faces -Z) were converted with y' = -y, z' = -z.
// Do NOT use visible=false here: SkinModel::initializeMesh skips hidden parts but
// SkinModel::draw still addresses the VBO by part index, which shifts every later part.

std::vector<ModelPart> villagerParts() {
    std::vector<ModelPart> parts(VillagerModel::PartCount);

    // Head  texOffs(0, 0)  8x10x8
    parts[VillagerModel::Head] = {
        {0.0f, 24.0f, 0.0f},
        {-4.0f, 0.0f, -4.0f},
        { 4.0f, 10.0f,  4.0f},
        0, 0
    };

    // Nose  texOffs(24, 0)  2x4x2, on the face side (+Z), hangs 1 px below the chin
    parts[VillagerModel::Nose] = {
        {0.0f, 26.0f, 0.0f},
        {-1.0f, -3.0f, 4.0f},
        { 1.0f,  1.0f, 6.0f},
        24, 0,
        0.0f, false, 1.0f,
        VillagerModel::Head          // parent
    };

    // Hat  texOffs(32, 0)  inflate 0.51 like vanilla
    parts[VillagerModel::Hat] = {
        {0.0f, 24.0f, 0.0f},
        {-4.0f, 0.0f, -4.0f},
        { 4.0f, 10.0f,  4.0f},
        32, 0,
        0.51f
    };

    // Body  texOffs(16, 20)
    parts[VillagerModel::Body] = {
        {0.0f, 12.0f, 0.0f},
        {-4.0f, 0.0f, -3.0f},
        { 4.0f, 12.0f,  3.0f},
        16, 20
    };

    // Jacket  texOffs(0, 38)  8x20x6: spans y 4..24 (down to the knees), pivot on the body
    parts[VillagerModel::Jacket] = {
        {0.0f, 12.0f, 0.0f},
        {-4.0f, -8.0f, -3.0f},
        { 4.0f, 12.0f,  3.0f},
        0, 38,
        0.5f
    };

    // Folded arms: three cuboids, one shared pivot, one shared pose (tilted in draw()).
    // Pivot = vanilla (0, 3, -1) -> (0, 21, +1).
    parts[VillagerModel::Arms] = {          // middle bar  texOffs(40, 38)
        {0.0f, 21.0f, 1.0f},
        {-4.0f, -6.0f, -2.0f},
        { 4.0f, -2.0f,  2.0f},
        40, 38
    };
    parts[VillagerModel::RightArm] = {      // texOffs(44, 22)
        {0.0f, 21.0f, 1.0f},
        {-8.0f, -6.0f, -2.0f},
        {-4.0f,  2.0f,  2.0f},
        44, 22
    };
    parts[VillagerModel::LeftArm] = {       // texOffs(44, 22), vanilla mirrors the UV
        {0.0f, 21.0f, 1.0f},
        { 4.0f, -6.0f, -2.0f},
        { 8.0f,  2.0f,  2.0f},
        44, 22
    };

    // Right leg  texOffs(0, 22)
    parts[VillagerModel::RightLeg] = {
        {-2.0f, 12.0f, 0.0f},
        {-2.0f, -12.0f, -2.0f},
        { 2.0f,   0.0f,  2.0f},
        0, 22
    };

    // Left leg
    parts[VillagerModel::LeftLeg] = {
        {2.0f, 12.0f, 0.0f},
        {-2.0f, -12.0f, -2.0f},
        { 2.0f,   0.0f,  2.0f},
        0, 22
    };

    return parts;
}

// Vanilla BabyVillagerModel (own boxes and a compact 64x64 UV layout).
std::vector<ModelPart> babyVillagerParts() {
    std::vector<ModelPart> parts(VillagerModel::PartCount);

    // Head  texOffs(0, 0)  8x8x7
    parts[VillagerModel::Head] = {
        {0.0f, 8.0f, 0.0f},
        {-4.0f, 0.0f, -3.5f},
        { 4.0f, 8.0f,  3.5f},
        0, 0
    };

    // Nose  texOffs(23, 0)  2x2x1, on the face side
    parts[VillagerModel::Nose] = {
        {0.0f, 10.0f, 4.0f},
        {-1.0f, -2.0f, -0.5f},
        { 1.0f,  0.0f,  0.5f},
        23, 0,
        0.0f, false, 1.0f,
        VillagerModel::Head          // parent
    };

    // Hat  texOffs(0, 30)  inflate 0.3
    parts[VillagerModel::Hat] = {
        {0.0f, 8.0f, 0.0f},
        {-4.0f, 0.0f, -3.5f},
        { 4.0f, 8.0f,  3.5f},
        0, 30,
        0.3f
    };

    // Body  texOffs(0, 15)  4x5x3
    parts[VillagerModel::Body] = {
        {0.0f, 5.25f, 0.0f},
        {-2.0f, -2.25f, -1.5f},
        { 2.0f,  2.75f,  1.5f},
        0, 15
    };

    // Outer coat (vanilla "bb_main")  texOffs(16, 21)  4x6x3, inflate 0.2
    parts[VillagerModel::Jacket] = {
        {0.0f, 0.0f, 0.0f},
        {-2.0f, 2.0f, -1.5f},
        { 2.0f, 8.0f,  1.5f},
        16, 21,
        0.2f
    };

    // Folded arms (all three tilted by the same angle in draw()).
    parts[VillagerModel::Arms] = {          // middle bar  texOffs(24, 17)
        {0.0f, 5.5976f, 1.8175f},
        {-2.0f, -1.0076f, -1.0175f},
        { 2.0f,  0.9924f,  0.9825f},
        24, 17
    };
    parts[VillagerModel::RightArm] = {      // texOffs(36, 15)
        {0.0f, 5.0975f, 0.9599f},
        {-4.0f, -1.5075f, -0.1599f},
        {-2.0f,  2.4925f,  1.8401f},
        36, 15
    };
    parts[VillagerModel::LeftArm] = {       // texOffs(16, 15)
        {0.0f, 5.0975f, 0.9599f},
        { 2.0f, -1.5075f, -0.1599f},
        { 4.0f,  2.4925f,  1.8401f},
        16, 15
    };

    // Right leg  texOffs(8, 23)  2x3x2
    parts[VillagerModel::RightLeg] = {
        {-1.0f, 2.5f, 0.0f},
        {-1.0f, -2.5f, -1.0f},
        { 1.0f,  0.5f,  1.0f},
        8, 23
    };

    // Left leg  texOffs(0, 23)
    parts[VillagerModel::LeftLeg] = {
        {1.0f, 2.5f, 0.0f},
        {-1.0f, -2.5f, -1.0f},
        { 1.0f,  0.5f,  1.0f},
        0, 23
    };

    return parts;
}

"""

OLD_BABY_INIT = r"""    if (loadPngRgba(babyPath, babySkin)
        && loadPngRgba(typePath, babyPlainsClothes)
        && babySkin.width == babyPlainsClothes.width
        && babySkin.height == babyPlainsClothes.height) {
        applyOverlay(babySkin, babyPlainsClothes);
        babyModel = std::make_unique<SkinModel>(babySkin, villagerParts(), PixelScale * 0.5f);
    }
"""

NEW_BABY_INIT = r"""    // The baby has its own 64x64 layout and its own type overlay (baby/plains.png).
    const char* babyTypePath = "assets/textures/entity/villager/baby/plains.png";
    if (loadPngRgba(babyPath, babySkin)) {
        if (loadPngRgba(babyTypePath, babyPlainsClothes)
            && babySkin.width == babyPlainsClothes.width
            && babySkin.height == babyPlainsClothes.height) {
            applyOverlay(babySkin, babyPlainsClothes);
        } else {
            std::cerr << "Warning: baby villager type overlay missing, using base skin\n";
        }
        babyModel = std::make_unique<SkinModel>(babySkin, babyVillagerParts(), PixelScale);
    }
"""

ENTITY_CONSTS = r"""#include <cmath>

namespace {
// X rotation (degrees) of the folded arms. If they point backwards in game,
// flip the sign of both values (depends on the engine's rotationXMatrix).
constexpr float AdultArmsTilt = -43.0f;   // vanilla -0.75 rad
constexpr float BabyArmsTilt = -60.0f;    // vanilla -1.0472 rad
}
"""

OLD_ARMS = "    angles[VillagerModel::Arms] = std::sin(animTime * 1.5f) * 1.5f;\n"
NEW_ARMS = r"""    // Folded arms: the three arm cuboids share one pose, tilted forward.
    const float armsTilt = isBabyFlag ? BabyArmsTilt : AdultArmsTilt;
    angles[VillagerModel::Arms] = armsTilt;
    angles[VillagerModel::RightArm] = armsTilt;
    angles[VillagerModel::LeftArm] = armsTilt;
"""
# --------------------------------------------------------------------------- #


def read(path: Path):
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    return raw.replace("\r\n", "\n"), crlf


def write(path: Path, text: str, crlf: bool):
    if crlf:
        text = text.replace("\n", "\r\n")
    path.write_bytes(text.encode("utf-8"))


def patch_model(text: str) -> str:
    if MARK in text:
        raise SkipFile
    pat = re.compile(
        r"std::vector<ModelPart> villagerParts\(\) \{.*?\n\}\n\n(?=\} // namespace)", re.S)
    if not pat.search(text):
        raise SystemExit("VillagerModel.cpp: villagerParts() block not found")
    text = pat.sub(lambda m: NEW_PARTS, text, count=1)
    if OLD_BABY_INIT not in text:
        raise SystemExit("VillagerModel.cpp: baby init block not found "
                         "(file changed since the patch was written?)")
    return text.replace(OLD_BABY_INIT, NEW_BABY_INIT, 1)


def patch_entity(text: str) -> str:
    if "AdultArmsTilt" in text:
        raise SkipFile
    if OLD_ARMS not in text or "#include <cmath>\n" not in text:
        raise SystemExit("Villager.cpp: expected lines not found")
    text = text.replace("#include <cmath>\n", ENTITY_CONSTS, 1)
    return text.replace(OLD_ARMS, NEW_ARMS, 1)


class SkipFile(Exception):
    pass


def revert():
    for f in (MODEL, ENTITY):
        bak = f.with_suffix(f.suffix + ".bak")
        if bak.exists():
            shutil.copy2(bak, f)
            print(f"restored {f}")
        else:
            print(f"no backup for {f}")


def main():
    if "--revert" in sys.argv:
        return revert()
    for f in (MODEL, ENTITY):
        if not f.exists():
            raise SystemExit(f"{f} not found - run from the project root")

    results = {}
    for f, fn in ((MODEL, patch_model), (ENTITY, patch_entity)):
        text, crlf = read(f)
        try:
            results[f] = (fn(text), crlf)
        except SkipFile:
            print(f"already patched: {f}")
    for f, (text, crlf) in results.items():       # write only if every patch succeeded
        bak = f.with_suffix(f.suffix + ".bak")
        if not bak.exists():
            shutil.copy2(f, bak)
        write(f, text, crlf)
        print(f"patched {f}")


if __name__ == "__main__":
    main()
