#!/usr/bin/env python3
"""apply_voxel_items.py - dropped items as slabs of small cubes, standing upright.

Fixes the items lying on the ground and draws EVERY flat dropped item the way Minecraft
does: a thin slab with one small cube per opaque pixel of the item's own icon.
  * tools and armor : the icon is read from assets/textures/items/<name>.png (the name is
                      the snake_case of the enum name: WoodenPickaxe -> wooden_pickaxe.png;
                      also tried: gold_ -> golden_, TurtleShell -> turtle_helmet.png)
  * everything else (food, materials, wool, gunpowder, leather ...): the tile of ui_atlas.png
  * blocks keep their cube model.
  * If an icon cannot be found, the item keeps your hand-built cuboid model (now upright).
The names come from YOUR Tools.hpp / Inventory.hpp, so new materials work automatically.

Also fixed in DroppedItems.cpp:
  * the 66 degree tilt (1.15 rad) that laid tools / armor / materials flat;
  * the shared vertex count: every tool was drawn with the vertex count of the last model.

Run from the project root:
    python3 apply_voxel_items.py --dry-run
    python3 apply_voxel_items.py
Backups: <name>.before_voxel_items. Nothing is written unless ALL anchors are found.
"""
import argparse
import re
import shutil
import sys
from pathlib import Path

TAG = "before_voxel_items"


def enumerators(text, name):
    match = re.search(r"enum class " + name + r"\s*(?::[^{]*)?\{(.*?)\};", text, re.S)
    if not match:
        return None
    body = re.sub(r"//[^\n]*|/\*.*?\*/", "", match.group(1), flags=re.S)
    names = []
    for part in body.split(","):
        part = part.strip().split("=")[0].strip()
        if part:
            names.append(part)
    return names


def snake(name):
    return re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower()


def candidates(name):
    base = snake(name)
    result = [base]
    if base.startswith("gold_"):
        result.append("golden_" + base[len("gold_"):])
    if name == "TurtleShell":
        result = ["turtle_helmet", "turtle_shell"]
    return result


def switch_cases(enum_name, names, skip):
    lines = []
    for name in names:
        if name in skip:
            continue
        options = ", ".join(f'"{c}"' for c in candidates(name))
        lines.append(f"    case {enum_name}::{name}: return {{{options}}};")
    return "\n".join(lines)


HELPERS = '''\
// VOXEL_ITEMS-BEGIN
// Every flat item (tools, armor, materials, food, ...) is drawn as a thin slab made of
// small cubes: one per opaque pixel of its icon, like Minecraft's dropped items.
constexpr float VoxelHalfThickness = 0.5f / 16.0f;

void appendSlabQuad(std::vector<float>& vertices, const float (&corner)[4][3], float u,
                    float v, float light) {
    constexpr int order[6] = {0, 1, 2, 2, 3, 0};
    for (int index : order) {
        vertices.insert(vertices.end(), {
            corner[index][0], corner[index][1], corner[index][2], u, v, light,
            1.0f, 1.0f, 1.0f, 0.0f
        });
    }
}

// The slab for the pixels of `image` inside the region. u, v point at the centre of each
// texel of `image`, so the mesh is drawn with the texture that holds `image`.
std::vector<float> buildIconSlab(const LoadedImage& image, int regionX, int regionY,
                                 int regionWidth, int regionHeight) {
    std::vector<float> vertices;
    if (image.width <= 0 || image.height <= 0 || regionWidth <= 0 || regionHeight <= 0
        || regionX < 0 || regionY < 0 || regionX + regionWidth > image.width
        || regionY + regionHeight > image.height
        || image.rgba.size() < static_cast<std::size_t>(image.width) * image.height * 4) {
        return vertices;
    }
    const auto opaque = [&](int column, int row) {
        if (column < 0 || row < 0 || column >= regionWidth || row >= regionHeight) {
            return false;
        }
        return image.rgba[(static_cast<std::size_t>(regionY + row) * image.width
                           + static_cast<std::size_t>(regionX + column)) * 4 + 3] >= 128;
    };
    const float unit = 1.0f / static_cast<float>(std::max(regionWidth, regionHeight));
    const float t = VoxelHalfThickness;
    for (int row = 0; row < regionHeight; ++row) {
        for (int column = 0; column < regionWidth; ++column) {
            if (!opaque(column, row)) continue;
            const float u = (static_cast<float>(regionX + column) + 0.5f)
                / static_cast<float>(image.width);
            const float v = (static_cast<float>(regionY + row) + 0.5f)
                / static_cast<float>(image.height);
            const float x0 = (static_cast<float>(column)
                              - static_cast<float>(regionWidth) * 0.5f) * unit;
            const float x1 = x0 + unit;
            const float y1 = (static_cast<float>(regionHeight) * 0.5f
                              - static_cast<float>(row)) * unit;
            const float y0 = y1 - unit;
            const float front[4][3] = {{x0, y0, t}, {x1, y0, t}, {x1, y1, t}, {x0, y1, t}};
            const float back[4][3] = {{x1, y0, -t}, {x0, y0, -t}, {x0, y1, -t}, {x1, y1, -t}};
            appendSlabQuad(vertices, front, u, v, 1.0f);
            appendSlabQuad(vertices, back, u, v, 0.9f);
            if (!opaque(column - 1, row)) {
                const float quad[4][3] = {{x0, y0, -t}, {x0, y0, t}, {x0, y1, t}, {x0, y1, -t}};
                appendSlabQuad(vertices, quad, u, v, 0.8f);
            }
            if (!opaque(column + 1, row)) {
                const float quad[4][3] = {{x1, y0, t}, {x1, y0, -t}, {x1, y1, -t}, {x1, y1, t}};
                appendSlabQuad(vertices, quad, u, v, 0.8f);
            }
            if (!opaque(column, row - 1)) {
                const float quad[4][3] = {{x0, y1, t}, {x1, y1, t}, {x1, y1, -t}, {x0, y1, -t}};
                appendSlabQuad(vertices, quad, u, v, 0.95f);
            }
            if (!opaque(column, row + 1)) {
                const float quad[4][3] = {{x0, y0, -t}, {x1, y0, -t}, {x1, y0, t}, {x0, y0, t}};
                appendSlabQuad(vertices, quad, u, v, 0.7f);
            }
        }
    }
    return vertices;
}

// File names (without ".png", in assets/textures/items) of the icon of a tool / armor piece.
std::vector<std::string> toolIconNames(ToolType tool) {
    switch (tool) {
@TOOL_CASES@
    default: return {};
    }
}

std::vector<std::string> armorIconNames(ArmorType armor) {
    switch (armor) {
@ARMOR_CASES@
    default: return {};
    }
}
// VOXEL_ITEMS-END

Mat4 itemModel('''

MEMBERS = '''\
void DroppedItems::releaseVoxelModels() {
    const auto release = [](VoxelModel& model) {
        if (model.vbo != 0) glDeleteBuffers(1, &model.vbo);
        if (model.vao != 0) glDeleteVertexArrays(1, &model.vao);
        if (model.texture != 0) glDeleteTextures(1, &model.texture);
        model = VoxelModel{};
    };
    for (VoxelModel& model : toolVoxels) release(model);
    for (VoxelModel& model : armorVoxels) release(model);
    for (VoxelModel& model : craftVoxels) release(model);
}

void DroppedItems::buildVoxelModels() {
    releaseVoxelModels();
    const char* configuredAtlas = std::getenv("MINI_VOXEL_UI_ATLAS");
    const std::filesystem::path atlasPath = configuredAtlas != nullptr
        ? std::filesystem::path(configuredAtlas)
        : std::filesystem::path("assets/textures/ui_atlas.png");
    const std::filesystem::path itemDirectory = atlasPath.parent_path() / "items";

    const auto upload = [](VoxelModel& model, const std::vector<float>& vertices,
                           GLuint texture) {
        if (vertices.empty()) return false;
        glGenVertexArrays(1, &model.vao);
        glGenBuffers(1, &model.vbo);
        glBindVertexArray(model.vao);
        glBindBuffer(GL_ARRAY_BUFFER, model.vbo);
        glBufferData(GL_ARRAY_BUFFER,
                     static_cast<GLsizeiptr>(vertices.size() * sizeof(float)),
                     vertices.data(), GL_STATIC_DRAW);
        constexpr GLsizei stride = 10 * sizeof(float);
        glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, stride, nullptr);
        glEnableVertexAttribArray(0);
        glVertexAttribPointer(1, 2, GL_FLOAT, GL_FALSE, stride,
                              reinterpret_cast<void*>(3 * sizeof(float)));
        glEnableVertexAttribArray(1);
        glVertexAttribPointer(4, 1, GL_FLOAT, GL_FALSE, stride,
                              reinterpret_cast<void*>(5 * sizeof(float)));
        glEnableVertexAttribArray(4);
        glVertexAttribPointer(5, 4, GL_FLOAT, GL_FALSE, stride,
                              reinterpret_cast<void*>(6 * sizeof(float)));
        glEnableVertexAttribArray(5);
        model.count = static_cast<GLsizei>(vertices.size() / 10);
        model.texture = texture;
        return true;
    };
    // Reads the first icon file that exists and turns it into a model with its own texture.
    const auto fromFiles = [&](VoxelModel& model, const std::vector<std::string>& names) {
        for (const std::string& name : names) {
            const std::filesystem::path path = itemDirectory / (name + ".png");
            std::error_code ignored;
            if (!std::filesystem::exists(path, ignored)) continue;
            LoadedImage image;
            if (!loadPngRgba(path.string(), image)) continue;
            const std::vector<float> vertices =
                buildIconSlab(image, 0, 0, image.width, image.height);
            if (vertices.empty()) continue;
            const GLuint texture = createTexture(image);
            if (texture == 0) continue;
            if (upload(model, vertices, texture)) return;
            glDeleteTextures(1, &texture);
        }
    };

    LoadedImage atlasImage;
    std::error_code ignored;
    if (std::filesystem::exists(atlasPath, ignored) && loadPngRgba(atlasPath.string(), atlasImage)
        && atlasImage.width == TextureAtlasLayout::UiWidth
        && atlasImage.height == TextureAtlasLayout::UiHeight) {
        for (int itemId = 1; itemId < static_cast<int>(CraftItem::Count); ++itemId) {
            const int tile = craftItemTile(static_cast<CraftItem>(itemId));
            if (tile < 0) continue;
            const int column = tile % TextureAtlasLayout::UiColumns;
            const int row = tile / TextureAtlasLayout::UiColumns;
            upload(craftVoxels[static_cast<std::size_t>(itemId)],
                   buildIconSlab(atlasImage,
                                 column * TextureAtlasLayout::UiCellSize
                                     + TextureAtlasLayout::UiPadding,
                                 row * TextureAtlasLayout::UiCellSize
                                     + TextureAtlasLayout::UiPadding,
                                 TextureAtlasLayout::UiTileSize,
                                 TextureAtlasLayout::UiTileSize),
                   0);
        }
    } else {
        std::cerr << "Voxel items: ui atlas not readable, materials keep the flat model\\n";
    }
    for (int toolId = static_cast<int>(ToolType::WoodenPickaxe);
         toolId <= static_cast<int>(ToolType::NetheriteSword); ++toolId) {
        const ToolType tool = static_cast<ToolType>(toolId);
        if (toolDefinition(tool) == nullptr) continue;
        fromFiles(toolVoxels[static_cast<std::size_t>(toolId)], toolIconNames(tool));
    }
    for (int armorId = static_cast<int>(ArmorType::IronHelmet);
         armorId <= static_cast<int>(ArmorType::TurtleShell); ++armorId) {
        const ArmorType armor = static_cast<ArmorType>(armorId);
        if (armorMaximumDurability(armor) <= 0) continue;
        fromFiles(armorVoxels[static_cast<std::size_t>(armorId)], armorIconNames(armor));
    }
}

const DroppedItems::VoxelModel* DroppedItems::voxelModelFor(const DroppedItem& item) const {
    const VoxelModel* model = nullptr;
    if (item.tool != ToolType::None) {
        const std::size_t index = static_cast<std::size_t>(item.tool);
        if (index < toolVoxels.size()) model = &toolVoxels[index];
    } else if (item.armor != ArmorType::None) {
        const std::size_t index = static_cast<std::size_t>(item.armor);
        if (index < armorVoxels.size()) model = &armorVoxels[index];
    } else if (item.craftItem != CraftItem::None) {
        const std::size_t index = static_cast<std::size_t>(item.craftItem);
        if (index < craftVoxels.size()) model = &craftVoxels[index];
    }
    return model != nullptr && model->vao != 0 ? model : nullptr;
}

void DroppedItems::clearRenderer() {
    releaseVoxelModels();'''

DRAW = '''\
        if (const VoxelModel* voxel = voxelModelFor(item)) {
            // VOXEL_ITEMS: a slab of small cubes cut from the icon, standing upright.
            const float voxelScale = equipment ? 0.62f : 0.50f;
            Vec3 voxelPosition = item.position;
            voxelPosition.y += (item.grounded ? std::sin(item.age * 3.0f) * 0.035f : 0.0f)
                - ItemHalfHeight + 0.5f * voxelScale + 0.10f;
            glBindTexture(GL_TEXTURE_2D, voxel->texture != 0 ? voxel->texture : uiAtlas);
            glBindVertexArray(voxel->vao);
            for (int copy = 0; copy < copies; ++copy) {
                Vec3 copyPosition = voxelPosition;
                copyPosition.x += (static_cast<float>(copy) - (copies - 1) * 0.5f) * 0.07f;
                copyPosition.y += static_cast<float>(copy) * 0.025f;
                const Mat4 model = itemModel(
                    copyPosition, item.age * 1.8f + static_cast<float>(copy) * 0.12f,
                    voxelScale);
                glUniformMatrix4fv(glGetUniformLocation(program, "model"), 1, GL_FALSE,
                                   model.value.data());
                glDrawArrays(GL_TRIANGLES, 0, voxel->count);
            }
            continue;
        }
        if (equipment) {'''

HPP_ADD = '''std::array<GLuint, ArmorModelCount> armorVbos{};
public:
    // VOXEL_ITEMS: one slab of small cubes per flat item (see DroppedItems.cpp).
    struct VoxelModel {
        GLuint vao{0};
        GLuint vbo{0};
        GLuint texture{0};   // 0 = the UI atlas
        GLsizei count{0};
    };
private:
    std::array<VoxelModel, ToolModelCount> toolVoxels{};
    std::array<VoxelModel, ArmorModelCount> armorVoxels{};
    std::array<VoxelModel, static_cast<std::size_t>(CraftItem::Count)> craftVoxels{};
    void buildVoxelModels();
    void releaseVoxelModels();
    const VoxelModel* voxelModelFor(const DroppedItem& item) const;'''


class Edit:
    def __init__(self, label, find, replace, marker, count=1):
        self.label, self.find, self.replace = label, find, replace
        self.marker, self.count = marker, count


def apply_edit(text, edit):
    if edit.marker in text:
        return text, "skipped"
    if text.count(edit.find) != edit.count:
        return text, "missing"
    return text.replace(edit.find, edit.replace), "applied"


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    root = args.root.resolve()
    problems = []

    tools_hpp = root / "src/Tools.hpp"
    inventory_hpp = root / "src/Inventory.hpp"
    tool_names = armor_names = None
    if tools_hpp.exists():
        tool_names = enumerators(tools_hpp.read_text(encoding="utf-8"), "ToolType")
    if inventory_hpp.exists():
        armor_names = enumerators(inventory_hpp.read_text(encoding="utf-8"), "ArmorType")
    if not tool_names:
        problems.append("could not read ToolType from src/Tools.hpp")
    if not armor_names:
        problems.append("could not read ArmorType from src/Inventory.hpp")

    edits = {}
    if tool_names and armor_names:
        helpers = (HELPERS
                   .replace("@TOOL_CASES@", switch_cases("ToolType", tool_names, {"None", "Count"}))
                   .replace("@ARMOR_CASES@", switch_cases("ArmorType", armor_names, {"None", "Count"})))
        edits = {
            "src/DroppedItems.hpp": [
                Edit("voxel members", "std::array<GLuint, ArmorModelCount> armorVbos{};",
                     HPP_ADD, "struct VoxelModel {"),
            ],
            "src/DroppedItems.cpp": [
                Edit("include cstdlib", "#include <cstring>", "#include <cstdlib>\n#include <cstring>",
                     "#include <cstdlib>"),
                Edit("include iostream", "#include <fstream>", "#include <fstream>\n#include <iostream>",
                     "#include <iostream>"),
                Edit("voxel helpers",
                     "Mat4 itemModel(", helpers, "// VOXEL_ITEMS-BEGIN"),
                Edit("voxel members", "void DroppedItems::clearRenderer() {", MEMBERS,
                     "void DroppedItems::releaseVoxelModels()"),
                Edit("build at start-up",
                     "    glBindVertexArray(0);\n    const bool blockModelsReady",
                     "    buildVoxelModels();\n    glBindVertexArray(0);\n    const bool blockModelsReady",
                     "    buildVoxelModels();"),
                Edit("draw voxel items", "        if (equipment) {", DRAW,
                     "VOXEL_ITEMS: a slab of small cubes"),
                Edit("no more 66 degree tilt", "scale, 1.15f);", "scale, 0.0f);",
                     "NO-TILT-MARKER-NEVER-PRESENT", count=2),
            ],
        }

    new_contents = {}
    print("Checking anchors...")
    for relative, file_edits in edits.items():
        path = root / relative
        if not path.exists():
            problems.append(f"{relative}: file not found")
            continue
        text = original = path.read_text(encoding="utf-8")
        for edit in file_edits:
            if edit.label == "no more 66 degree tilt" and "scale, 1.15f);" not in text:
                status = "skipped"
            else:
                text, status = apply_edit(text, edit)
            print(f"  {status:8} {relative}: {edit.label}")
            if status == "missing":
                problems.append(f"{relative}: anchor '{edit.label}' not found "
                                f"{edit.count} time(s)")
        if text != original:
            new_contents[path] = text

    if problems:
        print("\nNOTHING WAS CHANGED. Problems:")
        for p in problems:
            print("  - " + p)
        print("\nSend me the files named above (current version) and I will fix the anchors.")
        return 1
    if args.dry_run:
        print(f"\nDry run OK: {len(new_contents)} file(s) would change "
              f"({len(tool_names)} tool names, {len(armor_names)} armor names read).")
        return 0
    for path, text in new_contents.items():
        backup = path.with_name(path.name + "." + TAG)
        if not backup.exists():
            shutil.copy2(path, backup)
        path.write_text(text, encoding="utf-8")
        print(f"  wrote {path.relative_to(root)}")
    print("\nDone. Rebuild:  cmake --build build")
    print("Drop a tool / armor / food: it should stand upright, spin, and be built from")
    print("small cubes of its own icon. Missing icons print nothing and keep your cuboid model.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
