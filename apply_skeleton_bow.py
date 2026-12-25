#!/usr/bin/env python3
"""apply_skeleton_bow.py - SKELETON_BOW: the skeleton holds a bow (assets/textures/items/bow.png).

Run it AFTER apply_skeleton.py. It rewrites SkeletonModel.hpp/.cpp (the bow icon is composed into the
skeleton skin at run time and drawn as a thin box that follows the right arm) and patches
Skeleton.cpp so the bow stays upright in the hand. If bow.png cannot be read the skeleton simply has
no bow (a note is printed when the game starts). Idempotent (marker SKELETON_BOW), backup
<file>.before_skeleton_bow, --dry-run only checks. Run from the project root, then: cbuild
"""
import sys
from pathlib import Path

MARK = "SKELETON_BOW"
BACKUP = ".before_skeleton_bow"
NEW_FILES = {'SkeletonModel.hpp': '#pragma once\n\n#include "entities/render/SkinModel.hpp"\n\n// SKELETON: the skeleton skin (64 x 32, like the zombie\'s layout but with thin 2 px limbs)\n// with the bow in its right hand (SKELETON_BOW), and the arrow\n// (assets/textures/entity/arrow/arrow.png).\nnamespace SkeletonModel {\n\n// Bow: a flat box that follows the right arm. It is missing when bow.png cannot be read.\nenum Part { Head, Body, RightArm, LeftArm, RightLeg, LeftLeg, Bow, PartCount };\n\n// Call while the OpenGL context is current.\nbool initialize();\nvoid shutdown();\nconst SkinModel* get();\nconst SkinModel* getArrow();   // one thin box, one part\n\n}\n', 'SkeletonModel.cpp': '#include "entities/mobs/hostile/skeleton/SkeletonModel.hpp"\n\n#include "TextureAtlas.hpp"\n\n#include <iostream>\n#include <memory>\n#include <vector>\n\n// SKELETON_BOW\nnamespace {\n\nconstexpr float PixelScale = 0.9375f / 16.0f;   // same proportions as the zombie\nconstexpr float ArrowPixelScale = 1.0f / 12.0f;   // the arrow box is 12 px long = 1 block\nconstexpr const char* SkinPath = "assets/textures/entity/skeleton/skeleton.png";\nconstexpr const char* BowPath = "assets/textures/items/bow.png";\n// The bow box is 1 x 16 x 16 px. Its UV area (34 x 32 px) is put under the 64 x 32 skin:\n// at u = 0, v = 32. The two big side faces are the bow icon, the thin edges are dark wood.\nconstexpr int BowU = 0;\nconstexpr int BowV = 32;\nstd::unique_ptr<SkinModel> skeletonModel;\nstd::unique_ptr<SkinModel> arrowModel;\n\nstd::vector<ModelPart> skeletonParts(bool withBow) {\n    std::vector<ModelPart> parts(SkeletonModel::PartCount);\n    parts[SkeletonModel::Head] = {\n        {0.0f, 24.0f, 0.0f}, {-4.0f, 0.0f, -4.0f}, {4.0f, 8.0f, 4.0f}, 0, 0};\n    parts[SkeletonModel::Body] = {\n        {0.0f, 12.0f, 0.0f}, {-4.0f, 0.0f, -2.0f}, {4.0f, 12.0f, 2.0f}, 16, 16};\n    parts[SkeletonModel::RightArm] = {\n        {-5.0f, 22.0f, 0.0f}, {-1.0f, -10.0f, -1.0f}, {1.0f, 2.0f, 1.0f}, 40, 16};\n    parts[SkeletonModel::LeftArm] = {\n        {5.0f, 22.0f, 0.0f}, {-1.0f, -10.0f, -1.0f}, {1.0f, 2.0f, 1.0f}, 40, 16};\n    parts[SkeletonModel::RightLeg] = {\n        {-2.0f, 12.0f, 0.0f}, {-1.0f, -12.0f, -1.0f}, {1.0f, 0.0f, 1.0f}, 0, 16};\n    parts[SkeletonModel::LeftLeg] = {\n        {2.0f, 12.0f, 0.0f}, {-1.0f, -12.0f, -1.0f}, {1.0f, 0.0f, 1.0f}, 0, 16};\n    if (withBow) {\n        // In the right hand (the end of the arm), centred on it, following the arm.\n        ModelPart bow = {{-5.0f, 12.0f, 0.0f}, {-0.5f, -8.0f, -8.0f}, {0.5f, 8.0f, 8.0f},\n                         BowU, BowV};\n        bow.parent = SkeletonModel::RightArm;\n        parts[SkeletonModel::Bow] = bow;\n    } else {\n        parts.pop_back();\n    }\n    return parts;\n}\n\nstd::vector<ModelPart> arrowParts() {\n    std::vector<ModelPart> parts(1);\n    // Centred on its pivot; the long side is +Z (the flight direction).\n    parts[0] = {{0.0f, 0.0f, 0.0f}, {-0.5f, -0.5f, -6.0f}, {0.5f, 0.5f, 6.0f}, 0, 0};\n    return parts;\n}\n\nvoid putPixel(LoadedImage& image, int x, int y, const unsigned char* rgba) {\n    unsigned char* target = &image.rgba[(static_cast<std::size_t>(y) * image.width + x) * 4];\n    for (int c = 0; c < 4; ++c) target[c] = rgba[c];\n}\n\n// The skeleton skin on top, the bow\'s UV area below it. False if a file cannot be read.\nbool buildSkinWithBow(LoadedImage& out) {\n    LoadedImage skin;\n    LoadedImage icon;\n    if (!loadPngRgba(SkinPath, skin) || skin.width != 64 || skin.height != 32) return false;\n    if (!loadPngRgba(BowPath, icon) || icon.width != 16 || icon.height != 16) return false;\n    out.width = 64;\n    out.height = 64;\n    out.rgba.assign(static_cast<std::size_t>(64) * 64 * 4, 0);\n    for (int y = 0; y < 32; ++y) {\n        for (int x = 0; x < 64; ++x) {\n            putPixel(out, x, y, &skin.rgba[(static_cast<std::size_t>(y) * 64 + x) * 4]);\n        }\n    }\n    const unsigned char wood[4] = {84, 56, 28, 255};\n    for (int y = BowV; y < BowV + 32; ++y) {\n        for (int x = BowU; x < BowU + 34; ++x) putPixel(out, x, y, wood);\n    }\n    // Left (-X) face at (u, v + 16) and right (+X) face at (u + 17, v + 16): the same icon,\n    // each one seen from the outside.\n    for (int face = 0; face < 2; ++face) {\n        const int startX = BowU + (face == 0 ? 0 : 17);\n        for (int y = 0; y < 16; ++y) {\n            for (int x = 0; x < 16; ++x) {\n                putPixel(out, startX + x, BowV + 16 + y,\n                         &icon.rgba[(static_cast<std::size_t>(y) * 16 + x) * 4]);\n            }\n        }\n    }\n    return true;\n}\n\n}\n\nnamespace SkeletonModel {\n\nbool initialize() {\n    shutdown();\n    LoadedImage withBow;\n    if (buildSkinWithBow(withBow)) {\n        skeletonModel = std::make_unique<SkinModel>(withBow, skeletonParts(true), PixelScale);\n    } else {\n        std::cerr << "Skeleton bow texture unavailable: the skeleton has no bow in its hand\\n";\n        skeletonModel = std::make_unique<SkinModel>(SkinPath, skeletonParts(false), PixelScale);\n    }\n    if (!skeletonModel->isValid()) {\n        std::cerr << "Could not load skeleton skin \'" << SkinPath << "\'\\n";\n        skeletonModel.reset();\n    }\n    const char* arrowPath = "assets/textures/entity/arrow/arrow.png";\n    arrowModel = std::make_unique<SkinModel>(arrowPath, arrowParts(), ArrowPixelScale);\n    if (!arrowModel->isValid()) {\n        std::cerr << "Could not load arrow skin \'" << arrowPath << "\'\\n";\n        arrowModel.reset();\n    }\n    return skeletonModel != nullptr;\n}\n\nvoid shutdown() {\n    skeletonModel.reset();\n    arrowModel.reset();\n}\n\nconst SkinModel* get() { return skeletonModel.get(); }\nconst SkinModel* getArrow() { return arrowModel.get(); }\n\n}\n'}


def find_root():
    here = Path(__file__).resolve().parent
    for c in (Path.cwd(), here, here.parent):
        if (c / "src" / "entities" / "mobs" / "hostile" / "skeleton" / "Skeleton.cpp").exists():
            return c
    sys.exit("src/entities/mobs/hostile/skeleton/Skeleton.cpp not found: run apply_skeleton.py first, "
             "from the project root.")


def once(t, anchor, label):
    n = t.count(anchor)
    if n != 1:
        raise ValueError(f"{label}: anchor found {n} times (expected 1): {anchor[:90]!r}")


def t_skeleton_cpp(t):
    old = "    angles[SkeletonModel::Head] = pitch;\n"
    once(t, old, "Skeleton.cpp draw")
    return t.replace(
        old,
        old + f"    // {MARK}: keep the bow upright in the hand whatever the arm does (the arm pose and the\n"
              "    // bow's own turn add up to a fixed -225 degrees around X).\n"
              "    angles[SkeletonModel::Bow] = -225.0f - angles[SkeletonModel::RightArm];\n", 1)


def main():
    root = find_root()
    dry = "--dry-run" in sys.argv
    folder = root / "src/entities/mobs/hostile/skeleton"
    cpp = folder / "Skeleton.cpp"
    old = cpp.read_text(encoding="utf-8")
    model = (folder / "SkeletonModel.cpp").read_text(encoding="utf-8")
    if MARK in old and MARK in model:
        print(f"{MARK}: already applied.")
        return
    try:
        new = t_skeleton_cpp(old) if MARK not in old else old
    except ValueError as error:
        sys.exit(f"{MARK}: nothing changed. {error}\nSkeleton.cpp was edited? Send it to me.")
    if not (root / "assets/textures/items/bow.png").exists():
        print("  note: assets/textures/items/bow.png is missing - the skeleton will have no bow")
    if dry:
        print(f"{MARK}: dry run OK.")
        return
    for path, text in [(cpp, new)] + [(folder / n, c) for n, c in NEW_FILES.items()]:
        backup = path.with_name(path.name + BACKUP)
        if path.exists() and not backup.exists():
            backup.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
        path.write_text(text, encoding="utf-8")
        print(f"  {path.relative_to(root)}: written")
    print(f"{MARK}: done. Now: cbuild")


main()
