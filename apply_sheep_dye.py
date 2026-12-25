#!/usr/bin/env python3
"""DYES (part 2): colored sheep.

Run from the project root, AFTER apply_dyes.py (it needs src/DyeColor.hpp):

    python3 apply_sheep_dye.py

  * SheepModel.hpp/.cpp  one wool / baby wool / undercoat SkinModel per dye color.
                         The grayscale wool texture is multiplied by the dye color when
                         the models are built, so no shader change is needed.
                         White keeps the original texture (undyed sheep look as before).
  * Sheep.hpp/.cpp       Sheep::woolColor(), Sheep::dye(DyeColor); draw() uses the color.

Every edited file is first copied to <file>.before_sheep_dye. Nothing is written unless
every anchor was found.
"""
import pathlib
import shutil
import sys

SHEEP = pathlib.Path("src/entities/mobs/passive/sheep")
TAG = "before_sheep_dye"

texts = {}


def load(name):
    if name not in texts:
        path = SHEEP / name
        if not path.exists():
            sys.exit("Missing %s - run this from the project root." % path)
        texts[name] = path.read_text(encoding="utf-8")
    return texts[name]


def replace_once(name, old, new):
    text = load(name)
    count = text.count(old)
    if count != 1:
        sys.exit("Anchor not found exactly once in %s (found %d):\n%s" % (name, count, old))
    texts[name] = text.replace(old, new)


SHEEP_MODEL_DECLS_OLD = """std::unique_ptr<SkinModel> skinModel;
std::unique_ptr<SkinModel> babySkinModel;
std::unique_ptr<SkinModel> woolModel;
std::unique_ptr<SkinModel> babyWoolModel;
std::unique_ptr<SkinModel> undercoatModel;
constexpr float PixelScale = 0.9375f / 16.0f;
"""

SHEEP_MODEL_DECLS_NEW = """std::unique_ptr<SkinModel> skinModel;
std::unique_ptr<SkinModel> babySkinModel;
constexpr float PixelScale = 0.9375f / 16.0f;

// DYES: one model per dye color for each wool layer.
using TintedModels = std::array<std::unique_ptr<SkinModel>, DyeColorCount>;
TintedModels woolModels;
TintedModels babyWoolModels;
TintedModels undercoatModels;

// Loads a grayscale wool texture and builds a model per dye color by multiplying the
// texture by the dye color. White keeps the original pixels. All or nothing.
bool buildTinted(TintedModels& models, const char* path, const std::vector<ModelPart>& parts) {
    LoadedImage base;
    if (!loadPngRgba(path, base)) return false;
    for (std::size_t index = 0; index < DyeColorCount; ++index) {
        LoadedImage image = base;
        if (index != static_cast<std::size_t>(DyeColor::White)) {
            const DyeRgb color = dyeColorRgb(static_cast<DyeColor>(index));
            for (std::size_t pixel = 0; pixel + 3 < image.rgba.size(); pixel += 4) {
                image.rgba[pixel] =
                    static_cast<unsigned char>(image.rgba[pixel] * color.r + 0.5f);
                image.rgba[pixel + 1] =
                    static_cast<unsigned char>(image.rgba[pixel + 1] * color.g + 0.5f);
                image.rgba[pixel + 2] =
                    static_cast<unsigned char>(image.rgba[pixel + 2] * color.b + 0.5f);
            }
        }
        auto model = std::make_unique<SkinModel>(image, parts, PixelScale);
        if (!model->isValid()) {
            for (auto& built : models) built.reset();
            return false;
        }
        models[index] = std::move(model);
    }
    return true;
}
"""

SHEEP_MODEL_INIT_OLD = """    woolModel = std::make_unique<SkinModel>("assets/textures/entity/sheep/sheep_wool.png",
                                            makeParts(true), PixelScale);
    if (!woolModel->isValid()) {
        std::cerr << "Could not load the sheep wool; drawing the bare sheep\\n";
        woolModel.reset();
    }
    babyWoolModel = std::make_unique<SkinModel>(
        "assets/textures/entity/sheep/sheep_wool_baby.png", makeParts(true, true), PixelScale);
    if (!babyWoolModel->isValid()) {
        std::cerr << "Could not load the baby sheep wool\\n";
        babyWoolModel.reset();
    }
    undercoatModel = std::make_unique<SkinModel>(
        "assets/textures/entity/sheep/sheep_wool_undercoat.png",
        makeParts(true, false, true), PixelScale);
    if (!undercoatModel->isValid()) {
        std::cerr << "Could not load the sheep wool undercoat\\n";
        undercoatModel.reset();
    }
    return true;
"""

SHEEP_MODEL_INIT_NEW = """    // DYES: tinted copies of each wool layer, one per dye color.
    if (!buildTinted(woolModels, "assets/textures/entity/sheep/sheep_wool.png",
                     makeParts(true))) {
        std::cerr << "Could not load the sheep wool; drawing the bare sheep\\n";
    }
    if (!buildTinted(babyWoolModels, "assets/textures/entity/sheep/sheep_wool_baby.png",
                     makeParts(true, true))) {
        std::cerr << "Could not load the baby sheep wool\\n";
    }
    if (!buildTinted(undercoatModels,
                     "assets/textures/entity/sheep/sheep_wool_undercoat.png",
                     makeParts(true, false, true))) {
        std::cerr << "Could not load the sheep wool undercoat\\n";
    }
    return true;
"""

SHEEP_MODEL_SHUTDOWN_OLD = """    woolModel.reset();
    babyWoolModel.reset();
    undercoatModel.reset();
}"""

SHEEP_MODEL_SHUTDOWN_NEW = """    for (auto& model : woolModels) model.reset();   // DYES
    for (auto& model : babyWoolModels) model.reset();
    for (auto& model : undercoatModels) model.reset();
}"""

SHEEP_MODEL_ACCESSORS_OLD = """const SkinModel* wool(bool baby) {
    return baby && babyWoolModel != nullptr ? babyWoolModel.get() : woolModel.get();
}

const SkinModel* undercoat() { return undercoatModel.get(); }
"""

SHEEP_MODEL_ACCESSORS_NEW = """// DYES
namespace {
std::size_t colorIndex(DyeColor color) {
    const std::size_t index = static_cast<std::size_t>(color);
    return index < DyeColorCount ? index : 0;
}
}

const SkinModel* wool(bool baby, DyeColor color) {
    const std::size_t index = colorIndex(color);
    if (baby && babyWoolModels[index] != nullptr) return babyWoolModels[index].get();
    return woolModels[index].get();
}

const SkinModel* undercoat(DyeColor color) { return undercoatModels[colorIndex(color)].get(); }
"""


def main():
    if "DYES" in load("SheepModel.cpp"):
        print("Sheep dyes were already applied. Nothing to do.")
        return
    if not pathlib.Path("src/DyeColor.hpp").exists():
        sys.exit("src/DyeColor.hpp is missing - run apply_dyes.py first.")

    # ---- SheepModel.hpp
    replace_once("SheepModel.hpp", '#include "entities/render/SkinModel.hpp"\n',
                 '#include "DyeColor.hpp"   // DYES\n#include "entities/render/SkinModel.hpp"\n')
    replace_once("SheepModel.hpp",
                 "const SkinModel* wool(bool baby = false);  // outer wool layer\n"
                 "const SkinModel* undercoat();  // inner wool layer under the outer fleece\n",
                 "// DYES: the wool layers come in every dye color (White = the original texture).\n"
                 "const SkinModel* wool(bool baby = false,\n"
                 "                      DyeColor color = DyeColor::White);  // outer wool layer\n"
                 "const SkinModel* undercoat(\n"
                 "    DyeColor color = DyeColor::White);  // inner wool layer under the outer fleece\n")

    # ---- SheepModel.cpp
    replace_once("SheepModel.cpp", "#include <iostream>\n#include <memory>\n#include <vector>\n",
                 '#include "TextureAtlas.hpp"   // DYES: loadPngRgba / LoadedImage\n\n'
                 "#include <array>\n#include <iostream>\n#include <memory>\n#include <vector>\n")
    replace_once("SheepModel.cpp", SHEEP_MODEL_DECLS_OLD, SHEEP_MODEL_DECLS_NEW)
    replace_once("SheepModel.cpp", SHEEP_MODEL_INIT_OLD, SHEEP_MODEL_INIT_NEW)
    replace_once("SheepModel.cpp", SHEEP_MODEL_SHUTDOWN_OLD, SHEEP_MODEL_SHUTDOWN_NEW)
    replace_once("SheepModel.cpp", SHEEP_MODEL_ACCESSORS_OLD, SHEEP_MODEL_ACCESSORS_NEW)

    # ---- Sheep.hpp
    replace_once("Sheep.hpp", '#include "entities/core/Entity.hpp"\n',
                 '#include "DyeColor.hpp"   // DYES\n#include "entities/core/Entity.hpp"\n')
    replace_once("Sheep.hpp", "    bool isSheared() const { return sheared; }\n",
                 "    bool isSheared() const { return sheared; }\n"
                 "    // DYES\n"
                 "    DyeColor woolColor() const { return color; }\n"
                 "    // Dyes the wool. Returns false (and changes nothing) when the sheep is shorn,\n"
                 "    // dying, or already that color, so the caller keeps the dye item.\n"
                 "    bool dye(DyeColor newColor);\n")
    replace_once("Sheep.hpp", "    float woolRegrowTimer{0.0f};\n};",
                 "    float woolRegrowTimer{0.0f};\n    DyeColor color{DyeColor::White};   // DYES\n};")

    # ---- Sheep.cpp
    replace_once("Sheep.cpp", "void Sheep::update(World& world, Vec3, float deltaTime) {",
                 "// DYES\nbool Sheep::dye(DyeColor newColor) {\n"
                 "    if (dying || sheared || color == newColor) return false;\n"
                 "    color = newColor;\n    return true;\n}\n\n"
                 "void Sheep::update(World& world, Vec3, float deltaTime) {")
    replace_once("Sheep.cpp",
                 "    const SkinModel* wool = SheepModel::wool(baby);\n"
                 "    const SkinModel* undercoat = baby ? nullptr : SheepModel::undercoat();\n",
                 "    const SkinModel* wool = SheepModel::wool(baby, color);   // DYES\n"
                 "    const SkinModel* undercoat = baby ? nullptr : SheepModel::undercoat(color);\n")

    for name, text in texts.items():
        path = SHEEP / name
        backup = path.with_name(path.name + "." + TAG)
        if not backup.exists():
            shutil.copy2(path, backup)
        path.write_text(text, encoding="utf-8")
        print("patched", path)
    print("Done. Rebuild the project.")


if __name__ == "__main__":
    main()
