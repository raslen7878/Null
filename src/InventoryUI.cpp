#include "BannerShape.hpp" // BANNER
#include "InventoryUI.hpp"
#include "BoatTypes.hpp"
#include <filesystem>
#include "AnvilMenu.hpp"
#include "NetheriteUpgrade.hpp"
#include "LoomMenu.hpp" // LOOM
#include "CompassIcon.hpp" // COMPASS

#include "Cartography.hpp"  // CARTOGRAPHY
#include "LegacyRandom.hpp" // ENCHANT_UI_V2
#include "RecipeBook.hpp"
#include "UiAssets.hpp"

#include "DroppedItems.hpp"
#include "FenceIcons.hpp"  // WOOD_FENCE_ITEMS
#include "BlockIconMap.hpp" // BLOCK_ICONS
#include "ShapedShape.hpp" // SHAPED_BLOCKS
#include "SignIcons.hpp"   // WOOD_SIGN_ITEMS
#include "TextureAtlas.hpp"
#include "TextureAtlasLayout.hpp"
#include <algorithm>

#include <algorithm>
#include <array>
#include <cctype>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <string>
#include <string_view>
#include <vector>

namespace {

constexpr float VertexStride = 9.0f;

// Everything is laid out in "GUI pixels" of the vanilla 176x166 inventory
// texture and multiplied by an integer scale, like Minecraft's GUI scale.
struct Rect {
    float x;
    float y;
    float width;
    float height;
    bool contains(float px, float py) const {
        return px >= x && px < x + width && py >= y && py < y + height;
    }
};

struct Layout {
    float s{1.0f};
    Rect panel{};
    Rect book{};
};

bool stackHasEnchantments(const ItemStack& item) {
    return item.efficiencyLevel != 0 || item.unbreakingLevel != 0 || item.mending ||
           std::any_of(item.extraEnchantments.begin(), item.extraEnchantments.end(),
                       [](std::uint8_t level) { return level != 0; });
}

// ENCHANT_TOOLTIP_V2: tooltips like the game. Text may hold '\n' (new line) and a colour
// marker: the char 0x01 followed by one letter (b aqua, e yellow, d light purple, c red,
// 7 gray, f white) that colours the rest of its line.
std::string tooltipColorPrefix(char code) {
    return std::string(1, '\x01') + code;
}

bool tooltipColor(char code, float& red, float& green, float& blue) {
    switch (code) {
    case 'b':
        red = 0.333f;
        green = 1.0f;
        blue = 1.0f;
        return true;
    case 'e':
        red = 1.0f;
        green = 1.0f;
        blue = 0.333f;
        return true;
    case 'd':
        red = 1.0f;
        green = 0.333f;
        blue = 1.0f;
        return true;
    case 'c':
        red = 1.0f;
        green = 0.333f;
        blue = 0.333f;
        return true;
    case '7':
        red = 0.667f;
        green = 0.667f;
        blue = 0.667f;
        return true;
    case 'f':
        red = 1.0f;
        green = 1.0f;
        blue = 1.0f;
        return true;
    default:
        return false;
    }
}

// Number of lines of a tooltip text (0 for an empty text).
int tooltipLineCount(const std::string& text) {
    if (text.empty())
        return 0;
    return 1 + static_cast<int>(std::count(text.begin(), text.end(), '\n'));
}

// The name shown in a tooltip: aqua when the item is enchanted, yellow for an enchanted book.
std::string tooltipItemName(const ItemStack& item) {
    std::string name = itemDisplayName(item);
    if (name.empty())
        return name;
    if (item.isCraftItem() && item.craftItem == CraftItem::EnchantedBook) {
        return tooltipColorPrefix('e') + name;
    }
    if (stackHasEnchantments(item))
        return tooltipColorPrefix('b') + name;
    return name;
}

// Enchantments (one gray line each), then the durability: the lines under the item name.
std::string durabilityTooltip(const ItemStack& item) {
    int maximum = 0;
    bool hasDurability = false;
    if (item.isTool()) {
        const ToolDefinition* definition = toolDefinition(item.tool);
        maximum = definition != nullptr ? definition->maximumDurability : 0;
        hasDurability = true;
    } else if (item.isArmor()) {
        maximum = armorMaximumDurability(item.armor);
        hasDurability = true;
    } else if (item.isCraftItem() && item.craftItem == CraftItem::FlintAndSteel) {
        maximum = 64;
        hasDurability = true;
    } else if (item.isCraftItem() && item.craftItem == CraftItem::Bow) { // BOW_BAR
        maximum = 384;
        hasDurability = true;
    }

    std::string result;
    const auto addLine = [&result](const std::string& line) {
        if (!result.empty())
            result += '\n';
        result += line;
    };
    static constexpr const char* Roman[] = {"", "I", "II", "III", "IV", "V"};
    const auto enchantment = [&addLine](const char* name, int level) {
        if (level <= 0)
            return;
        addLine(std::string(name) + ' ' + Roman[std::min(level, 5)]);
    };
    enchantment("Unbreaking", item.unbreakingLevel);
    enchantment("Efficiency", item.efficiencyLevel);
    if (item.mending)
        addLine("Mending");
    static constexpr const char* EnchantmentNames[] = {
        "Fortune", "Silk Touch", "Sharpness", "Protection", "Power", "Fire Aspect", "Knockback",
        "Feather Falling", "Flame", "Infinity", "Punch", "Loyalty", "Impaling", "Riptide", "Respiration", "Thorns", "Looting"}; /* REDSTONE_TRIDENT_RIPTIDE */ // REDSTONE_TRIDENT_ENCHANTS
    for (std::size_t index = 0; index < item.extraEnchantments.size() &&
         index < sizeof(EnchantmentNames) / sizeof(EnchantmentNames[0]); ++index) { // REDSTONE_TRIDENT_ENCHANTS
        enchantment(EnchantmentNames[index], item.extraEnchantments[index]);
    }
    if (hasDurability) {
        addLine("Durability: " + std::to_string(item.durability) + "/" + std::to_string(maximum));
    }
    return result;
}

// The recipe book (147 wide) sits left of the 176-wide panel; when it is open the
// pair is centred together, exactly like Minecraft shifts the inventory.
Layout makeLayout(int width, int height, bool bookOpen) {
    Layout layout;
    const float scale = std::clamp(std::floor(std::min((static_cast<float>(width) - 8.0f) / 385.0f,
                                                       static_cast<float>(height) / 190.0f)),
                                   1.0f, 6.0f);
    layout.s = scale;
    const float panelWidth = 176.0f * scale;
    const float panelHeight = 166.0f * scale;
    const float bookWidth = 147.0f * scale;
    const float gap = 2.0f * scale;
    const float top = (static_cast<float>(height) - panelHeight) * 0.5f;
    const float groupWidth = bookOpen ? bookWidth + gap + panelWidth : panelWidth;
    const float left = (static_cast<float>(width) - groupWidth) * 0.5f;
    layout.book = {left, top, bookWidth, panelHeight};
    layout.panel = {bookOpen ? left + bookWidth + gap : left, top, panelWidth, panelHeight};
    return layout;
}

Rect guiRect(const Layout& layout, float x, float y, float w, float h) {
    return {layout.panel.x + x * layout.s, layout.panel.y + y * layout.s, w * layout.s,
            h * layout.s};
}

Rect mainSlotRect(const Layout& layout, int index) {
    return guiRect(layout, 7.0f + 18.0f * (index % 9), 83.0f + 18.0f * (index / 9), 18.0f, 18.0f);
}

Rect armorSlotRect(const Layout& layout, int index) {
    return guiRect(layout, 7.0f, 7.0f + 18.0f * static_cast<float>(index), 18.0f, 18.0f);
}

Rect furnaceSlotRect(const Layout& layout, int index) {
    switch (index) {
    case 0:
        return guiRect(layout, 55.0f, 16.0f, 18.0f, 18.0f); // input
    case 1:
        return guiRect(layout, 55.0f, 52.0f, 18.0f, 18.0f); // fuel
    default:
        return guiRect(layout, 115.0f, 34.0f, 18.0f, 18.0f); // output
    }
}

Rect brewingStandSlotRect(const Layout& layout, int index) {
    switch (index) {
    case 0:
        return guiRect(layout, 56.0f, 51.0f, 18.0f, 18.0f);
    case 1:
        return guiRect(layout, 79.0f, 51.0f, 18.0f, 18.0f);
    case 2:
        return guiRect(layout, 102.0f, 51.0f, 18.0f, 18.0f);
    case 3:
        return guiRect(layout, 16.0f, 16.0f, 18.0f, 18.0f);
    default:
        return guiRect(layout, 79.0f, 16.0f, 18.0f, 18.0f);
    }
}

// STONECUTTER_GRID: 12 recipes are visible, as a grid of 4 columns x 3 rows (Minecraft).
constexpr int StonecutterVisibleRecipes = 12;

Rect stonecutterSlotRect(const Layout& layout, int index) {
    switch (index) {
    case 0:
        return guiRect(layout, 19.0f, 32.0f, 18.0f, 18.0f); // input   STONECUTTER_SLOTS
    case 1:
        return guiRect(layout, 142.0f, 32.0f, 18.0f, 18.0f); // output (item at 143, 33)
    default: {                                               // recipe cells, 16 x 18
        const int cell = index - 2;
        return guiRect(layout, 52.0f + 16.0f * static_cast<float>(cell % 4),
                       14.0f + 18.0f * static_cast<float>(cell / 4), 16.0f, 18.0f);
    }
    }
}

Rect furnaceFlameRect(const Layout& layout) {
    return guiRect(layout, 56.0f, 36.0f, 14.0f, 14.0f);
}

Rect furnaceArrowRect(const Layout& layout) {
    return guiRect(layout, 79.0f, 34.0f, 24.0f, 16.0f);
}

Rect chestSlotRect(const Layout& layout, int index) {
    return guiRect(layout, 7.0f + 18.0f * static_cast<float>(index % 9),
                   17.0f + 18.0f * static_cast<float>(index / 9), 18.0f, 18.0f);
}

Rect hotbarSlotRect(const Layout& layout, int column) {
    return guiRect(layout, 7.0f + 18.0f * column, 141.0f, 18.0f, 18.0f);
}

Rect gridCellRect(const Layout& layout, int gridSize, int row, int column) {
    const float originX = gridSize == 3 ? 29.0f : 97.0f;
    const float originY = gridSize == 3 ? 16.0f : 17.0f;
    return guiRect(layout, originX + 18.0f * column, originY + 18.0f * row, 18.0f, 18.0f);
}

Rect outputRect(const Layout& layout, int gridSize) {
    return gridSize == 3 ? guiRect(layout, 123.0f, 34.0f, 18.0f, 18.0f)
                         : guiRect(layout, 153.0f, 27.0f, 18.0f, 18.0f);
}

Rect arrowRect(const Layout& layout, int gridSize) {
    return gridSize == 3 ? guiRect(layout, 95.0f, 34.5f, 16.0f, 17.0f)
                         : guiRect(layout, 135.0f, 26.5f, 16.0f, 17.0f);
}

Rect bookButtonRect(const Layout& layout, int gridSize) {
    return gridSize == 3 ? guiRect(layout, 5.0f, 49.0f, 20.0f, 18.0f)
                         : guiRect(layout, 104.0f, 61.0f, 20.0f, 18.0f);
}

Rect bookGuiRect(const Layout& layout, float x, float y, float w, float h) {
    return {layout.book.x + x * layout.s, layout.book.y + y * layout.s, w * layout.s, h * layout.s};
}

Rect tabRect(const Layout& layout, int index) {
    return bookGuiRect(layout, -30.0f, 6.0f + 28.0f * static_cast<float>(index), 31.0f, 27.0f);
}
Rect searchRect(const Layout& layout) {
    return bookGuiRect(layout, 22.0f, 14.0f, 82.0f, 14.0f);
}
Rect filterRect(const Layout& layout) {
    return bookGuiRect(layout, 110.0f, 13.0f, 26.0f, 16.0f);
}
Rect recipeSlotRect(const Layout& layout, int slot) {
    return bookGuiRect(layout, 11.0f + 25.0f * static_cast<float>(slot % RecipeBookColumns),
                       44.0f + 25.0f * static_cast<float>(slot / RecipeBookColumns), 25.0f, 25.0f);
}
Rect pageBackRect(const Layout& layout) {
    return bookGuiRect(layout, 38.0f, 146.0f, 12.0f, 17.0f);
}
Rect pageForwardRect(const Layout& layout) {
    return bookGuiRect(layout, 93.0f, 146.0f, 12.0f, 17.0f);
}

// The ingredient a recipe wants in grid cell `cell` (for the ghost preview).
bool ghostIngredient(CraftRecipeId id, int gridSize, int cell, ItemStack& out) {
    if (!craftRecipeFitsGrid(id, gridSize))
        return false;
    const CraftPattern& pattern = craftRecipePattern(id);
    const RecipeIngredient* ingredient = nullptr;
    if (pattern.shapeless) {
        int seen = 0;
        for (int index = 0; index < pattern.width * pattern.height; ++index) {
            if (pattern.cells[static_cast<std::size_t>(index)].quantity <= 0)
                continue;
            if (seen++ == cell) {
                ingredient = &pattern.cells[static_cast<std::size_t>(index)];
                break;
            }
        }
    } else {
        const int row = cell / gridSize;
        const int column = cell % gridSize;
        if (row < pattern.height && column < pattern.width) {
            ingredient = &pattern.cells[static_cast<std::size_t>(row * pattern.width + column)];
        }
    }
    if (ingredient == nullptr || ingredient->quantity <= 0)
        return false;
    out = ingredient->craftItem != CraftItem::None
              ? ItemStack{Block::Air, 1, ToolType::None, 0, ingredient->craftItem}
              : ItemStack{ingredient->block, 1};
    return true;
}

// RECIPE_BOOK_UI: what a recipe makes, as a stack (tools, armor, items and blocks).
ItemStack recipeOutputStack(const CraftRecipe& recipe) {
    if (recipe.outputTool != ToolType::None) {
        const ToolDefinition* definition = toolDefinition(recipe.outputTool);
        return {Block::Air, 1, recipe.outputTool,
                definition != nullptr ? definition->maximumDurability : 1};
    }
    if (recipe.outputArmor != ArmorType::None)
        return {Block::Air, 1, ToolType::None, 0, CraftItem::None, recipe.outputArmor};
    if (recipe.outputItem != CraftItem::None)
        return {Block::Air, 1, ToolType::None, 0, recipe.outputItem};
    return {recipe.outputBlock, 1};
}

GLuint compile(GLenum type, const char* source) {
    const GLuint shader = glCreateShader(type);
    glShaderSource(shader, 1, &source, nullptr);
    glCompileShader(shader);
    GLint succeeded = GL_FALSE;
    glGetShaderiv(shader, GL_COMPILE_STATUS, &succeeded);
    if (succeeded == GL_FALSE) {
        glDeleteShader(shader);
        return 0;
    }
    return shader;
}

} // namespace

bool InventoryUI::initialize() {
    constexpr const char* vertexSource = R"(#version 330 core
layout (location = 0) in vec2 position;
layout (location = 1) in vec2 textureCoordinates;
layout (location = 2) in vec4 vertexColor;
layout (location = 3) in float textured;
uniform vec2 viewport;
out vec2 uv;
out vec4 color;
out float useTexture;
void main() {
    vec2 clip = vec2(position.x / viewport.x * 2.0 - 1.0,
                     1.0 - position.y / viewport.y * 2.0);
    gl_Position = vec4(clip, 0.0, 1.0);
    uv = textureCoordinates;
    color = vertexColor;
    useTexture = textured;
})";
    constexpr const char* fragmentSource = R"(#version 330 core
in vec2 uv;
in vec4 color;
in float useTexture;
uniform sampler2D atlas;
uniform sampler2D glint;
uniform int glintPass;
uniform float glintTime;
out vec4 outputColor;
void main() {
    vec4 base = color * (useTexture > 0.5 ? texture(atlas, uv) : vec4(1.0));
    if (glintPass != 0) {
        // ENCHANT_GLINT_V2: like the game, the whole glint texture is added over the item,
        // one glint texel per item pixel, turned by 10 degrees and slowly scrolling.
        vec2 itemPixel = uv * vec2(textureSize(atlas, 0));
        vec2 glintUv = itemPixel / 128.0;
        glintUv = vec2(0.98480775 * glintUv.x - 0.17364818 * glintUv.y,
                       0.17364818 * glintUv.x + 0.98480775 * glintUv.y);
        float glintTicks = glintTime * 4000.0;
        glintUv += vec2(-mod(glintTicks, 110000.0) / 110000.0, mod(glintTicks, 30000.0) / 30000.0);
        vec3 pattern = texture(glint, fract(glintUv)).rgb;
        const float GLINT_STRENGTH = 0.8;
        outputColor = vec4(pattern, base.a * GLINT_STRENGTH);
    } else {
        outputColor = base;
    }
})";
    const GLuint vertex = compile(GL_VERTEX_SHADER, vertexSource);
    if (vertex == 0)
        return false;
    const GLuint fragment = compile(GL_FRAGMENT_SHADER, fragmentSource);
    if (fragment == 0) {
        glDeleteShader(vertex);
        return false;
    }
    program = glCreateProgram();
    glAttachShader(program, vertex);
    glAttachShader(program, fragment);
    glLinkProgram(program);
    glDeleteShader(vertex);
    glDeleteShader(fragment);
    GLint linked = GL_FALSE;
    glGetProgramiv(program, GL_LINK_STATUS, &linked);
    if (linked == GL_FALSE) {
        clear();
        return false;
    }
    glGenVertexArrays(1, &vao);
    glGenBuffers(1, &vbo);
    vertices.reserve(40000);
    glBindVertexArray(vao);
    glBindBuffer(GL_ARRAY_BUFFER, vbo);
    glBufferData(GL_ARRAY_BUFFER, 1, nullptr, GL_DYNAMIC_DRAW);
    constexpr GLsizei stride = static_cast<GLsizei>(9 * sizeof(float));
    glVertexAttribPointer(0, 2, GL_FLOAT, GL_FALSE, stride, nullptr);
    glEnableVertexAttribArray(0);
    glVertexAttribPointer(1, 2, GL_FLOAT, GL_FALSE, stride,
                          reinterpret_cast<void*>(2 * sizeof(float)));
    glEnableVertexAttribArray(1);
    glVertexAttribPointer(2, 4, GL_FLOAT, GL_FALSE, stride,
                          reinterpret_cast<void*>(4 * sizeof(float)));
    glEnableVertexAttribArray(2);
    glVertexAttribPointer(3, 1, GL_FLOAT, GL_FALSE, stride,
                          reinterpret_cast<void*>(8 * sizeof(float)));
    glEnableVertexAttribArray(3);
    return true;
}

void InventoryUI::clear() {
    for (int index = 0; index < CartographyTextureCount; ++index) { // CARTOGRAPHY
        if (cartographyTextures[index] != 0)
            glDeleteTextures(1, &cartographyTextures[index]);
        cartographyTextures[index] = 0;
    }
    cartographyTried = false;
    for (GLuint& texture : merchantTextures) {   // VILLAGER_TRADES
        if (texture != 0) glDeleteTextures(1, &texture);
        texture = 0;
    }
    merchantTried = false;
    for (int index = 0; index < 2; ++index) {
        if (extraItemTextures[index] != 0) glDeleteTextures(1, &extraItemTextures[index]);
        extraItemTextures[index] = 0;
        extraItemTried[index] = false;
    }
    if (nautilusPanel != 0) {
        glDeleteTextures(1, &nautilusPanel);
        nautilusPanel = 0;
    }
    nautilusPanelTried = false;
    if (hopperPanel != 0) { // HOPPER_POLISH
        glDeleteTextures(1, &hopperPanel);
        hopperPanel = 0;
    }
    hopperPanelTried = false;
    if (enchantBookTarget != 0) { // ENCHANT_UI_V2
        glDeleteTextures(1, &enchantBookTarget);
        enchantBookTarget = 0;
    }
    enchantBookTargetSize[0] = enchantBookTargetSize[1] = 0;
    glintBatches.clear();
    if (vbo != 0)
        glDeleteBuffers(1, &vbo);
    if (vao != 0)
        glDeleteVertexArrays(1, &vao);
    if (program != 0)
        glDeleteProgram(program);
    vbo = vao = program = 0;
}

namespace {

void appendQuad(std::vector<float>& out, float x, float y, float width, float height, float red,
                float green, float blue, float alpha, bool textured, float u0, float v0, float u1,
                float v1) {
    constexpr int order[6] = {0, 1, 2, 2, 3, 0};
    const float corners[4][4] = {{x, y, u0, v0},
                                 {x, y + height, u0, v1},
                                 {x + width, y + height, u1, v1},
                                 {x + width, y, u1, v0}};
    for (int index : order) {
        const float* corner = corners[index];
        out.insert(out.end(), {corner[0], corner[1], corner[2], corner[3], red, green, blue, alpha,
                               textured ? 1.0f : 0.0f});
    }
}

// ---- isometric cube icons (pure 2D, no depth buffer needed) ----
// Vanilla draws a 16x16 item inside the 18x18 slot.
constexpr float IconInset = 1.0f / 18.0f;
constexpr float IconSpan = 16.0f / 18.0f;
constexpr float TopShade = 1.0f;
constexpr float LeftShade = 0.80f;
constexpr float RightShade = 0.60f;

struct Pt {
    float x;
    float y;
};

struct Uv {
    float u0;
    float v0;
    float u1;
    float v1;
};

// A cube seen from the usual 2:1 isometric angle, fitted into a slot.
struct IsoGeometry {
    Pt t, r, b, l; // corners of the top rhombus
    float h;       // height of the vertical edges

    static IsoGeometry make(float x, float y, float size) {
        const float span = size * IconSpan;
        const float a = span / 2.1f;
        const float h = a * 1.1f;
        const float cx = x + size * 0.5f;
        const float y0 = y + (size - (a + h)) * 0.5f;
        return {{cx, y0}, {cx + a, y0 + a * 0.5f}, {cx, y0 + a}, {cx - a, y0 + a * 0.5f}, h};
    }
    // s: 0..1 along the face (left to right), q: 0..1 from the top edge downwards.
    Pt onLeft(float s, float q) const {
        return {l.x + (b.x - l.x) * s, l.y + (b.y - l.y) * s + h * q};
    }
    Pt onRight(float s, float q) const {
        return {b.x + (r.x - b.x) * s, b.y + (r.y - b.y) * s + h * q};
    }
};

// Corners are given as top-left, top-right, bottom-right, bottom-left of the
// texture; the winding matches appendQuad.
void appendPoly(std::vector<float>& out, const Pt (&p)[4], Uv uv, float red, float green,
                float blue, float alpha, bool textured) {
    const float uvs[4][2] = {{uv.u0, uv.v0}, {uv.u1, uv.v0}, {uv.u1, uv.v1}, {uv.u0, uv.v1}};
    constexpr int sequence[4] = {0, 3, 2, 1};
    constexpr int order[6] = {0, 1, 2, 2, 3, 0};
    for (int index : order) {
        const int corner = sequence[index];
        out.insert(out.end(), {p[corner].x, p[corner].y, uvs[corner][0], uvs[corner][1], red, green,
                               blue, alpha, textured ? 1.0f : 0.0f});
    }
}

void appendTop(std::vector<float>& out, const IsoGeometry& g, Uv uv, float alpha, float red,
               float green, float blue, bool textured) {
    const Pt p[4] = {g.t, g.r, g.b, g.l};
    appendPoly(out, p, uv, red * TopShade, green * TopShade, blue * TopShade, alpha, textured);
}

// A rectangular piece of the left (front) face: s0..s1 across, q0..q1 down.
void appendLeft(std::vector<float>& out, const IsoGeometry& g, float s0, float s1, float q0,
                float q1, Uv uv, float alpha, float red, float green, float blue, bool textured) {
    const Pt p[4] = {g.onLeft(s0, q0), g.onLeft(s1, q0), g.onLeft(s1, q1), g.onLeft(s0, q1)};
    appendPoly(out, p, uv, red * LeftShade, green * LeftShade, blue * LeftShade, alpha, textured);
}

void appendRight(std::vector<float>& out, const IsoGeometry& g, float s0, float s1, float q0,
                 float q1, Uv uv, float alpha, float red, float green, float blue, bool textured) {
    const Pt p[4] = {g.onRight(s0, q0), g.onRight(s1, q0), g.onRight(s1, q1), g.onRight(s0, q1)};
    appendPoly(out, p, uv, red * RightShade, green * RightShade, blue * RightShade, alpha,
               textured);
}

// WOOD_FENCE_MODELS: a box inside the unit cube drawn by `cube` (x, y, z in 0..1).
IsoGeometry isoBox(const IsoGeometry& cube, float x0, float y0, float z0, float x1, float y1,
                   float z1) {
    const auto point = [&cube](float x, float y, float z) {
        return Pt{cube.t.x + x * (cube.r.x - cube.t.x) + z * (cube.l.x - cube.t.x),
                  cube.t.y + x * (cube.r.y - cube.t.y) + z * (cube.l.y - cube.t.y) +
                      (1.0f - y) * cube.h};
    };
    return {point(x0, y1, z0), point(x1, y1, z0), point(x1, y1, z1), point(x0, y1, z1),
            (y1 - y0) * cube.h};
}

// The isometric icon of a fence or a fence gate: the same boxes as in the world, drawn back to
// front, with the planks texture of the wood.
void appendFenceIcon(std::vector<float>& out, const IsoGeometry& cube, Block block, float alpha) {
    BlockBox boxes[MaxShapeBoxes];
    const int count = fenceItemBoxes(block, boxes);
    std::sort(boxes, boxes + count, [](const BlockBox& a, const BlockBox& b) {
        const float da = a.minX + a.maxX + a.minZ + a.maxZ;
        const float db = b.minX + b.maxX + b.minZ + b.maxZ;
        return da != db ? da < db : a.minY < b.minY;
    });
    const AtlasUvRect tile =
        TextureAtlasLayout::blockTileUv(static_cast<int>(Chunk::textureForBlock(block, 0)));
    const auto acrossU = [&tile](float t) { return tile.u0 + (tile.u1 - tile.u0) * t; };
    const auto fromTopV = [&tile](float t) { return tile.vTop + (tile.vBottom - tile.vTop) * t; };
    const auto heightV = [&tile](float y) { return tile.vBottom + (tile.vTop - tile.vBottom) * y; };
    for (int index = 0; index < count; ++index) {
        const BlockBox& b = boxes[index];
        const IsoGeometry g = isoBox(cube, b.minX, b.minY, b.minZ, b.maxX, b.maxY, b.maxZ);
        appendTop(out, g, Uv{acrossU(b.minX), fromTopV(b.minZ), acrossU(b.maxX), fromTopV(b.maxZ)},
                  alpha, 1.0f, 1.0f, 1.0f, true);
        appendLeft(out, g, 0.0f, 1.0f, 0.0f, 1.0f,
                   Uv{acrossU(b.minX), heightV(b.maxY), acrossU(b.maxX), heightV(b.minY)}, alpha,
                   1.0f, 1.0f, 1.0f, true);
        appendRight(
            out, g, 0.0f, 1.0f, 0.0f, 1.0f,
            Uv{acrossU(1.0f - b.maxZ), heightV(b.maxY), acrossU(1.0f - b.minZ), heightV(b.minY)},
            alpha, 1.0f, 1.0f, 1.0f, true);
    }
}

} // namespace

// SHAPED_BLOCKS: a slab, a stair or a wall in the inventory: the boxes of the item shape drawn
// back to front in the same isometric view as a cube. The texture is mapped by position.
static void appendShapedIcon(std::vector<float>& out, const IsoGeometry& g, Block block,
                             float alpha) {
    BlockBox boxes[MaxShapeBoxes];
    const int count = shapedItemBoxes(block, boxes);
    std::sort(boxes, boxes + count, [](const BlockBox& a, const BlockBox& b) {
        if (a.minY != b.minY)
            return a.minY < b.minY;
        return a.minX + a.minZ < b.minX + b.minZ;
    });
    const auto at = [&](float x, float y, float z) {
        return Pt{g.t.x + x * (g.r.x - g.t.x) + z * (g.l.x - g.t.x),
                  g.t.y + x * (g.r.y - g.t.y) + z * (g.l.y - g.t.y) + (1.0f - y) * g.h};
    };
    const auto tile = [&](int face) {
        return TextureAtlasLayout::blockTileUv(
            static_cast<int>(Chunk::textureForBlock(block, face)));
    };
    for (int index = 0; index < count; ++index) {
        const BlockBox& b = boxes[index];
        { // top
            const AtlasUvRect r = tile(2);
            const float du = r.u1 - r.u0;
            const float dv = r.vBottom - r.vTop;
            const Pt p[4] = {at(b.minX, b.maxY, b.minZ), at(b.maxX, b.maxY, b.minZ),
                             at(b.maxX, b.maxY, b.maxZ), at(b.minX, b.maxY, b.maxZ)};
            const Uv uv{r.u0 + du * b.minX, r.vTop + dv * b.minZ, r.u0 + du * b.maxX,
                        r.vTop + dv * b.maxZ};
            appendPoly(out, p, uv, TopShade, TopShade, TopShade, alpha, true);
        }
        { // front (+z), the left side of the icon
            const AtlasUvRect r = tile(5);
            const float du = r.u1 - r.u0;
            const float dv = r.vBottom - r.vTop;
            const Pt p[4] = {at(b.minX, b.maxY, b.maxZ), at(b.maxX, b.maxY, b.maxZ),
                             at(b.maxX, b.minY, b.maxZ), at(b.minX, b.minY, b.maxZ)};
            const Uv uv{r.u0 + du * b.minX, r.vTop + dv * (1.0f - b.maxY), r.u0 + du * b.maxX,
                        r.vTop + dv * (1.0f - b.minY)};
            appendPoly(out, p, uv, LeftShade, LeftShade, LeftShade, alpha, true);
        }
        { // right (+x), the right side of the icon
            const AtlasUvRect r = tile(1);
            const float du = r.u1 - r.u0;
            const float dv = r.vBottom - r.vTop;
            const Pt p[4] = {at(b.maxX, b.maxY, b.maxZ), at(b.maxX, b.maxY, b.minZ),
                             at(b.maxX, b.minY, b.minZ), at(b.maxX, b.minY, b.maxZ)};
            const Uv uv{r.u0 + du * (1.0f - b.maxZ), r.vTop + dv * (1.0f - b.maxY),
                        r.u0 + du * (1.0f - b.minZ), r.vTop + dv * (1.0f - b.minY)};
            appendPoly(out, p, uv, RightShade, RightShade, RightShade, alpha, true);
        }
    }
}

void InventoryUI::addQuad(float x, float y, float width, float height, float red, float green,
                          float blue, float alpha, bool textured, float u0, float v0, float u1,
                          float v1) {
    appendQuad(vertices, x, y, width, height, red, green, blue, alpha, textured, u0, v0, u1, v1);
}

void InventoryUI::addGlintQuad(float x, float y, float size, GLuint baseTexture,
                               GLuint glintTexture, float u0, float v0, float u1, float v1) {
    if (baseTexture == 0 || glintTexture == 0)
        return;
    std::vector<float> quad;
    appendQuad(quad, x, y, size, size, 1.0f, 1.0f, 1.0f, iconAlpha, true, u0, v0, u1, v1);
    glintBatches.emplace_back(baseTexture, glintTexture, std::move(quad));
}

void InventoryUI::addArmorIcon(float x, float y, float size, ArmorType armor, int durability,
                               bool enchanted) {
    if (assets == nullptr || !isValidArmorType(armor)) {
        return;
    }

    const auto index = static_cast<std::size_t>(armor);
    if (index >= assets->armorItems.size()) {
        return;
    }

    GLuint texture = assets->armorItems[index];
    if (texture == 0) {
        std::size_t fallback = 0;
        if (isHelmet(armor))
            fallback = static_cast<std::size_t>(ArmorType::IronHelmet);
        else if (isChestplate(armor))
            fallback = static_cast<std::size_t>(ArmorType::IronChestplate);
        else if (isLeggings(armor))
            fallback = static_cast<std::size_t>(ArmorType::IronLeggings);
        else if (isBoots(armor))
            fallback = static_cast<std::size_t>(ArmorType::IronBoots);
        if (fallback < assets->armorItems.size())
            texture = assets->armorItems[fallback];
    }
    if (texture == 0) {
        return;
    }

    std::vector<float> quad;
    appendQuad(quad, x, y, size, size, 1.0f, 1.0f, 1.0f, iconAlpha, true, 0.0f, 0.0f, 1.0f, 1.0f);
    const int maximumDurability = armorMaximumDurability(armor);
    if (durability > 0 && durability < maximumDurability) {
        const float fraction = std::clamp(
            static_cast<float>(durability) / static_cast<float>(maximumDurability), 0.0f, 1.0f);
        const float unit = size / 18.0f;
        const float barX = x + 3.0f * unit;
        const float barY = y + 14.0f * unit;
        appendQuad(quad, barX, barY, 13.0f * unit, 2.0f * unit, 0.02f, 0.02f, 0.02f, 1.0f, false,
                   0.0f, 0.0f, 0.0f, 0.0f);
        appendQuad(quad, barX, barY, 13.0f * unit * fraction, unit, 1.0f - fraction, fraction,
                   0.08f, 1.0f, false, 0.0f, 0.0f, 0.0f, 0.0f);
    }

    armorBatches.emplace_back(texture, std::move(quad));
    if (enchanted &&
        assets->enchantedGlintItem != 0) { // ENCHANT_GLINT_V2: icons use the item glint
        addGlintQuad(x, y, size, texture, assets->enchantedGlintItem, 0.0f, 0.0f, 1.0f, 1.0f);
    }
}
void InventoryUI::addCount(float x, float y, int count, float scale) {
    constexpr std::array<std::uint16_t, 10> digits{
        {0b111101101101111, 0b010110010010111, 0b111001111100111, 0b111001111001111,
         0b101101111001001, 0b111100111001111, 0b111100111101111, 0b111001001001001,
         0b111101111101111, 0b111101111001111}};
    if (!shouldDisplayStackCount(count))
        return;
    const std::string text = std::to_string(count);
    const float digitWidth = 3.0f * scale;
    const float spacing = scale;
    const float start = x - text.size() * (digitWidth + spacing) + spacing;
    for (int pass = 0; pass < 2; ++pass) {
        float cursor = start + (pass == 0 ? scale : 0.0f);
        for (char character : text) {
            const std::uint16_t mask = digits[static_cast<std::size_t>(character - '0')];
            for (int bit = 0; bit < 15; ++bit) {
                if ((mask & (1U << (14 - bit))) == 0)
                    continue;
                addQuad(cursor + (bit % 3) * scale, y + (bit / 3) * scale, scale, scale,
                        pass == 0 ? 0.0f : 1.0f, pass == 0 ? 0.0f : 1.0f, pass == 0 ? 0.0f : 1.0f,
                        1.0f, false);
            }
            cursor += digitWidth + spacing;
        }
    }
}

float InventoryUI::textWidthLine(const std::string& text, float scale) const {
    if (assets == nullptr || !assets->hasFont()) {
        return static_cast<float>(text.size()) * 6.0f * scale;
    }
    float total = 0.0f;
    for (unsigned char code : text) {
        if (assets->advance[code] <= 0.0f && code != ' ') {
            code = static_cast<unsigned char>('?');
        }
        total += assets->advance[code];
    }
    return total * scale;
}

void InventoryUI::addStackCount(float boxX, float boxY, float scale, int count) {
    const std::string text = std::to_string(count);
    if (assets != nullptr && assets->hasFont()) {
        addText(boxX + 18.0f * scale - textWidth(text, scale), boxY + 10.0f * scale, text.c_str(),
                scale);
    } else {
        addCount(boxX + 17.0f * scale, boxY + 11.0f * scale, count, scale);
    }
}

// ENCHANT_TOOLTIP_V2: '\n' starts a new line 10 GUI px lower; a colour marker (see
// tooltipColor) recolours the rest of its line. Plain text takes the single-line path.
void InventoryUI::addText(float x, float y, const char* text, float scale, float red, float green,
                          float blue, bool shadow) {
    if (text == nullptr)
        return;
    float lineY = y;
    const char* cursor = text;
    while (true) {
        const char* end = cursor;
        while (*end != '\0' && *end != '\n')
            ++end;
        const char* begin = cursor;
        float lineRed = red;
        float lineGreen = green;
        float lineBlue = blue;
        if (end - begin >= 2 && *begin == '\x01') {
            tooltipColor(begin[1], lineRed, lineGreen, lineBlue);
            begin += 2;
        }
        if (end > begin) {
            const std::string line(begin, end);
            addTextLine(x, lineY, line.c_str(), scale, lineRed, lineGreen, lineBlue, shadow);
        }
        if (*end == '\0')
            break;
        cursor = end + 1;
        lineY += 10.0f * scale;
    }
}

float InventoryUI::textWidth(const std::string& text, float scale) const {
    float widest = 0.0f;
    std::size_t from = 0;
    while (true) {
        const std::size_t end = text.find('\n', from);
        std::string line =
            text.substr(from, end == std::string::npos ? std::string::npos : end - from);
        if (line.size() >= 2 && line[0] == '\x01')
            line.erase(0, 2);
        widest = std::max(widest, textWidthLine(line, scale));
        if (end == std::string::npos)
            break;
        from = end + 1;
    }
    return widest;
}

void InventoryUI::addTextLine(float x, float y, const char* text, float scale, float red,
                              float green, float blue, bool shadow) {
    if (text == nullptr)
        return;
    if (assets != nullptr && assets->hasFont()) {
        const auto glyphAdvance = [&](unsigned char code) {
            return assets->advance[code] > 0.0f || code == ' '
                       ? assets->advance[code]
                       : assets->advance[static_cast<unsigned char>('?')];
        };
        const auto drawRun = [&](float offsetX, float offsetY, float r, float g, float b) {
            float cursor = x + offsetX;
            for (const unsigned char* c = reinterpret_cast<const unsigned char*>(text); *c != '\0';
                 ++c) {
                unsigned char code = *c;
                if (assets->advance[code] <= 0.0f && code != ' ') {
                    code = static_cast<unsigned char>('?');
                }
                const float advance = glyphAdvance(code);
                if (code != ' ' && advance > 1.0f) {
                    const float glyph = advance - 1.0f;
                    const float column = static_cast<float>(code % 16);
                    const float row = static_cast<float>(code / 16);
                    appendQuad(textVertices, cursor, y + offsetY, glyph * scale, 8.0f * scale, r, g,
                               b, 1.0f, true, column / 16.0f, row / 16.0f,
                               (column + glyph / 8.0f) / 16.0f, (row + 1.0f) / 16.0f);
                }
                cursor += advance * scale;
            }
        };
        if (shadow)
            drawRun(scale, scale, red * 0.25f, green * 0.25f, blue * 0.25f);
        drawRun(0.0f, 0.0f, red, green, blue);
        return;
    }
    const auto rowsFor = [](char character) {
        using Rows = std::array<std::uint8_t, 7>;
        switch (static_cast<char>(std::toupper(static_cast<unsigned char>(character)))) {
        case 'A':
            return Rows{{14, 17, 17, 31, 17, 17, 17}};
        case 'B':
            return Rows{{30, 17, 17, 30, 17, 17, 30}};
        case 'C':
            return Rows{{14, 17, 16, 16, 16, 17, 14}};
        case 'D':
            return Rows{{30, 17, 17, 17, 17, 17, 30}};
        case 'E':
            return Rows{{31, 16, 16, 30, 16, 16, 31}};
        case 'F':
            return Rows{{31, 16, 16, 30, 16, 16, 16}};
        case 'G':
            return Rows{{14, 17, 16, 23, 17, 17, 15}};
        case 'H':
            return Rows{{17, 17, 17, 31, 17, 17, 17}};
        case 'I':
            return Rows{{14, 4, 4, 4, 4, 4, 14}};
        case 'J':
            return Rows{{7, 2, 2, 2, 2, 18, 12}};
        case 'K':
            return Rows{{17, 18, 20, 24, 20, 18, 17}};
        case 'L':
            return Rows{{16, 16, 16, 16, 16, 16, 31}};
        case 'M':
            return Rows{{17, 27, 21, 21, 17, 17, 17}};
        case 'N':
            return Rows{{17, 25, 21, 19, 17, 17, 17}};
        case 'O':
            return Rows{{14, 17, 17, 17, 17, 17, 14}};
        case 'P':
            return Rows{{30, 17, 17, 30, 16, 16, 16}};
        case 'Q':
            return Rows{{14, 17, 17, 17, 21, 18, 13}};
        case 'R':
            return Rows{{30, 17, 17, 30, 20, 18, 17}};
        case 'S':
            return Rows{{15, 16, 16, 14, 1, 1, 30}};
        case 'T':
            return Rows{{31, 4, 4, 4, 4, 4, 4}};
        case 'U':
            return Rows{{17, 17, 17, 17, 17, 17, 14}};
        case 'V':
            return Rows{{17, 17, 17, 17, 17, 10, 4}};
        case 'W':
            return Rows{{17, 17, 17, 21, 21, 21, 10}};
        case 'X':
            return Rows{{17, 17, 10, 4, 10, 17, 17}};
        case 'Y':
            return Rows{{17, 17, 10, 4, 4, 4, 4}};
        case 'Z':
            return Rows{{31, 1, 2, 4, 8, 16, 31}};
        case '0':
            return Rows{{14, 17, 19, 21, 25, 17, 14}};
        case '1':
            return Rows{{4, 12, 4, 4, 4, 4, 14}};
        case '2':
            return Rows{{14, 17, 1, 2, 4, 8, 31}};
        case '3':
            return Rows{{30, 1, 1, 14, 1, 1, 30}};
        case '4':
            return Rows{{2, 6, 10, 18, 31, 2, 2}};
        case '5':
            return Rows{{31, 16, 16, 30, 1, 1, 30}};
        case '6':
            return Rows{{14, 16, 16, 30, 17, 17, 14}};
        case '7':
            return Rows{{31, 1, 2, 4, 8, 8, 8}};
        case '8':
            return Rows{{14, 17, 17, 14, 17, 17, 14}};
        case '9':
            return Rows{{14, 17, 17, 15, 1, 1, 14}};
        case '/':
            return Rows{{1, 2, 2, 4, 8, 8, 16}};
        case ':':
            return Rows{{0, 4, 4, 0, 4, 4, 0}};
        case ' ':
            return Rows{};
        default:
            return Rows{{31, 17, 1, 2, 4, 0, 4}};
        }
    };
    const float characterAdvance = 6.0f * scale;
    float cursor = x;
    for (const char* character = text; *character != '\0'; ++character) {
        const auto rows = rowsFor(*character);
        for (std::size_t row = 0; row < rows.size(); ++row) {
            for (int column = 0; column < 5; ++column) {
                if ((rows[row] & (1U << (4 - column))) == 0)
                    continue;
                if (shadow) {
                    addQuad(cursor + column * scale + scale, y + row * scale + scale, scale, scale,
                            0.0f, 0.0f, 0.0f, 0.9f, false);
                }
                addQuad(cursor + column * scale, y + row * scale, scale, scale, red, green, blue,
                        1.0f, false);
            }
        }
        cursor += characterAdvance;
    }
}

void InventoryUI::addSlot(float x, float y, float size, bool selected) {
    if (selected) {
        addQuad(x - 3, y - 3, size + 6, size + 6, 0.84f, 0.84f, 0.84f, 1.0f, false);
        addQuad(x - 1, y - 1, size + 2, size + 2, 0.96f, 0.96f, 0.96f, 1.0f, false);
    } else {
        addQuad(x, y, size, size, 0.20f, 0.20f, 0.20f, 1.0f, false);
        addQuad(x + 1, y + 1, size - 2, size - 2, 0.56f, 0.56f, 0.56f, 1.0f, false);
    }
    const AtlasUvRect slotUv = TextureAtlasLayout::uiTileUv(static_cast<int>(UiTextureTile::Slot));
    addQuad(x, y, size, size, 1.0f, 1.0f, 1.0f, 1.0f, true, slotUv.u0, slotUv.vBottom, slotUv.u1,
            slotUv.vTop);
}

void InventoryUI::addSlotHover(float x, float y, float size) {
    const float inset = size / 18.0f;
    addQuad(x + inset, y + inset, size - 2.0f * inset, size - 2.0f * inset, 1.0f, 1.0f, 1.0f, 0.5f,
            false);
}

void InventoryUI::addInsetSlot(float x, float y, float size) {
    const float edge = std::max(1.0f, size / 18.0f);
    addQuad(x, y, size, size, 0.545f, 0.545f, 0.545f, 1.0f, false);
    addQuad(x, y, size, edge, 0.216f, 0.216f, 0.216f, 1.0f, false);
    addQuad(x, y, edge, size, 0.216f, 0.216f, 0.216f, 1.0f, false);
    addQuad(x, y + size - edge, size, edge, 1.0f, 1.0f, 1.0f, 1.0f, false);
    addQuad(x + size - edge, y, edge, size, 1.0f, 1.0f, 1.0f, 1.0f, false);
}

void InventoryUI::addPanel(float x, float y, float width, float height, float unit) {
    addQuad(x, y, width, height, 0.0f, 0.0f, 0.0f, 1.0f, false);
    addQuad(x + unit, y + unit, width - 2.0f * unit, height - 2.0f * unit, 0.776f, 0.776f, 0.776f,
            1.0f, false);
    addQuad(x + unit, y + unit, width - 2.0f * unit, 2.0f * unit, 1.0f, 1.0f, 1.0f, 1.0f, false);
    addQuad(x + unit, y + unit, 2.0f * unit, height - 2.0f * unit, 1.0f, 1.0f, 1.0f, 1.0f, false);
    addQuad(x + unit, y + height - 3.0f * unit, width - 2.0f * unit, 2.0f * unit, 0.333f, 0.333f,
            0.333f, 1.0f, false);
    addQuad(x + width - 3.0f * unit, y + unit, 2.0f * unit, height - 2.0f * unit, 0.333f, 0.333f,
            0.333f, 1.0f, false);
}

void InventoryUI::addBlockIcon(float x, float y, float size, Block block) {
    // Keep every inventory block icon inside the same visual footprint. Some PNGs use
    // nearly the whole atlas tile while others have transparent padding already.
    constexpr float displayScale = 0.875f; // 14/16, like Minecraft blocks
    const float displaySize = size * displayScale;
    x += (size - displaySize) * 0.5f;
    y += (size - displaySize) * 0.5f;
    size = displaySize;
    if (const int iconTile = isBannerDesign(block) ? -1 : blockIconUiTile(isComposterBlock(block) ? Block::Composter : block); iconTile >= 0) { // BLOCK_ICONS
        const AtlasUvRect icon = TextureAtlasLayout::uiTileUv(iconTile);
        addQuad(x, y, size, size, 1.0f, 1.0f, 1.0f, iconAlpha, true, icon.u0, icon.vTop,
                icon.u1, icon.vBottom);
        return;
    }
    if (isRailBlock(block) || isLadderBlock(block)) { // RAILS: thin texture icon (RAIL_ICON_FIX: block atlas), not an
                              // isometric cube
        const AtlasUvRect icon = TextureAtlasLayout::blockTileUv(
            static_cast<int>(Chunk::textureForBlock(block, static_cast<int>(BlockFace::Top))));
        appendQuad(blockVertices, x, y, size, size, 1.0f, 1.0f, 1.0f, iconAlpha, true, icon.u0,
                   icon.vTop, icon.u1, icon.vBottom);
        return;
    }
    if (isBannerBlock(block)) { // BANNER: a flat icon: cloth on a pole
        addBannerFlat(x, y, size, bannerColor(block), bannerItemLayers(block));
        return;
    }
    if (redstone::isRepeater(block) || redstone::isRedstoneTorch(block)) {
        const UiTextureTile itemTile = redstone::isRepeater(block)
                                           ? UiTextureTile::RepeaterItem
                                           : UiTextureTile::RedstoneTorchItem;
        const AtlasUvRect icon = TextureAtlasLayout::uiTileUv(static_cast<int>(itemTile));
        addQuad(x, y, size, size, 1.0f, 1.0f, 1.0f, iconAlpha, true, icon.u0, icon.vTop, icon.u1,
                icon.vBottom);
        return;
    }
    if (const int signTile = signItemUiTile(block); signTile >= 0) { // WOOD_SIGN_ITEMS
        // A sign is a flat icon, like in Minecraft.
        const AtlasUvRect r = TextureAtlasLayout::uiTileUv(signTile);
        addQuad(x, y, size, size, 1.0f, 1.0f, 1.0f, iconAlpha, true, r.u0, r.vTop, r.u1, r.vBottom);
        return;
    }
    if (fenceItemIndex(block) >= 0) { // WOOD_FENCE_MODELS: a 3D fence / gate, like Minecraft
        // The shape is slimmer than a cube, so it is drawn a bit bigger to fill the slot.
        appendFenceIcon(blockVertices,
                        IsoGeometry::make(x - size * 0.175f, y - size * 0.175f, size * 1.35f),
                        block, iconAlpha);
        return;
    }
    if (redstone::isRedstonePressurePlate(block)) { // REDSTONE_PRESSURE_PLATE_ICON
        constexpr float inset = 0.0625f;
        constexpr float thickness = 0.0625f;
        const IsoGeometry g = isoBox(IsoGeometry::make(x, y, size), inset, 0.0f, inset,
                                     1.0f - inset, thickness, 1.0f - inset);
        const AtlasUvRect r =
            TextureAtlasLayout::blockTileUv(static_cast<int>(Chunk::textureForBlock(block, 0)));
        const Uv fullUv{r.u0, r.vTop, r.u1, r.vBottom};
        const Uv sideUv{r.u0, r.vTop, r.u1, r.vTop + (r.vBottom - r.vTop) * thickness};
        appendTop(blockVertices, g, fullUv, iconAlpha, 1.0f, 1.0f, 1.0f, true);
        appendLeft(blockVertices, g, 0.0f, 1.0f, 0.0f, 1.0f, sideUv, iconAlpha, 1.0f, 1.0f, 1.0f,
                   true);
        appendRight(blockVertices, g, 0.0f, 1.0f, 0.0f, 1.0f, sideUv, iconAlpha, 1.0f, 1.0f, 1.0f,
                    true);
        return;
    }
    if (isOakTrapdoorBlock(block) ||
        redstone::isDaylightSensor(block)) { // DOOR_ITEMS / REDSTONE_POLISH: a thin slab
        const float slab = redstone::isDaylightSensor(block) ? 0.375f : 0.1875f;
        const AtlasUvRect r =
            TextureAtlasLayout::blockTileUv(static_cast<int>(Chunk::textureForBlock(block, 0)));
        IsoGeometry g = IsoGeometry::make(x, y, size);
        // Keep the slab in the middle of the slot: the cube is 'h' high, the slab only 'h * slab'.
        const float shift = g.h * (1.0f - slab) * 0.5f;
        g.t.y += shift;
        g.r.y += shift;
        g.b.y += shift;
        g.l.y += shift;
        g.h *= slab;
        const AtlasUvRect rTop = TextureAtlasLayout::blockTileUv(
            static_cast<int>(Chunk::textureForBlock(block, 2))); // the top has its own picture
        const Uv topUv{rTop.u0, rTop.vTop, rTop.u1, rTop.vBottom};
        const Uv sideUv{r.u0, r.vTop, r.u1, r.vTop + (r.vBottom - r.vTop) * slab};
        appendTop(blockVertices, g, topUv, iconAlpha, 1.0f, 1.0f, 1.0f, true);
        appendLeft(blockVertices, g, 0.0f, 1.0f, 0.0f, 1.0f, sideUv, iconAlpha, 1.0f, 1.0f, 1.0f,
                   true);
        appendRight(blockVertices, g, 0.0f, 1.0f, 0.0f, 1.0f, sideUv, iconAlpha, 1.0f, 1.0f, 1.0f,
                    true);
        return;
    }
    if (isPointedDripstone(block)) { // DRIPSTONE_ITEM: a flat sprite, not a cube
        const AtlasUvRect spriteUv = TextureAtlasLayout::blockTileUv(
            static_cast<int>(Chunk::textureForBlock(Block::PointedDripstoneUpTip, 0)));
        const float spriteInset = size * IconInset;
        const float spriteSpan = size * IconSpan;
        const Pt spriteCorners[4] = {{x + spriteInset, y + spriteInset},
                                     {x + spriteInset + spriteSpan, y + spriteInset},
                                     {x + spriteInset + spriteSpan, y + spriteInset + spriteSpan},
                                     {x + spriteInset, y + spriteInset + spriteSpan}};
        appendPoly(blockVertices, spriteCorners,
                   Uv{spriteUv.u0, spriteUv.vTop, spriteUv.u1, spriteUv.vBottom}, 1.0f, 1.0f, 1.0f,
                   iconAlpha, true);
        return;
    }
    if (!Inventory::isValidBlock(block))
        return;
    const IsoGeometry g = IsoGeometry::make(x, y, size);
    if (isShapedFamilyBlock(block)) { // SHAPED_BLOCKS
        appendShapedIcon(blockVertices, g, block, iconAlpha);
        return;
    }
    const auto faceUv = [&](int face) {
        const AtlasUvRect r =
            TextureAtlasLayout::blockTileUv(static_cast<int>(Chunk::textureForBlock(block, face)));
        return Uv{r.u0, r.vTop, r.u1, r.vBottom};
    };
    // ICON_TINT: the grass top and the oak leaves are grey textures. In the world they are
    // multiplied by the biome colour; here we use the Plains colour (same as World.cpp).
    float topTint[3] = {1.0f, 1.0f, 1.0f};
    float sideTint[3] = {1.0f, 1.0f, 1.0f};
    if (block == Block::Grass) {
        topTint[0] = 0.57f;
        topTint[1] = 0.74f;
        topTint[2] = 0.35f;
    } else if (block == Block::Leaves) {
        topTint[0] = sideTint[0] = 0.47f;
        topTint[1] = sideTint[1] = 0.67f;
        topTint[2] = sideTint[2] = 0.18f;
    }
    // Face numbers: 2 = top, 5 = front (+z, left side), 1 = +x (right side).
    appendTop(blockVertices, g, faceUv(2), iconAlpha, topTint[0], topTint[1], topTint[2], true);
    appendLeft(blockVertices, g, 0.0f, 1.0f, 0.0f, 1.0f, faceUv(5), iconAlpha, sideTint[0],
               sideTint[1], sideTint[2], true);
    appendRight(blockVertices, g, 0.0f, 1.0f, 0.0f, 1.0f, faceUv(1), iconAlpha, sideTint[0],
                sideTint[1], sideTint[2], true);
}

void InventoryUI::addToolIcon(float x, float y, float size, const ItemStack& item) {
    if (!item.isTool())
        return;
    UiTextureTile tile = UiTextureTile::WoodenAxe;
    switch (item.tool) {
    case ToolType::WoodenPickaxe:
        tile = UiTextureTile::WoodenPickaxe;
        break;
    case ToolType::WoodenShovel:
        tile = UiTextureTile::WoodenShovel;
        break;
    case ToolType::WoodenHoe:
        tile = UiTextureTile::WoodenHoe;
        break;
    case ToolType::WoodenSword:
        tile = UiTextureTile::WoodenSword;
        break;
    case ToolType::StonePickaxe:
        tile = UiTextureTile::StonePickaxe;
        break;
    case ToolType::StoneAxe:
        tile = UiTextureTile::StoneAxe;
        break;
    case ToolType::StoneShovel:
        tile = UiTextureTile::StoneShovel;
        break;
    case ToolType::StoneHoe:
        tile = UiTextureTile::StoneHoe;
        break;
    case ToolType::StoneSword:
        tile = UiTextureTile::StoneSword;
        break;
    case ToolType::IronPickaxe:
        tile = UiTextureTile::IronPickaxe;
        break;
    case ToolType::IronAxe:
        tile = UiTextureTile::IronAxe;
        break;
    case ToolType::IronSword:
        tile = UiTextureTile::IronSword;
        break;
    case ToolType::IronShovel:
        tile = UiTextureTile::IronShovel;
        break;
    case ToolType::IronHoe:
        tile = UiTextureTile::IronHoe;
        break;
    case ToolType::DiamondPickaxe:
        tile = UiTextureTile::DiamondPickaxe;
        break;
    case ToolType::DiamondAxe:
        tile = UiTextureTile::DiamondAxe;
        break;
    case ToolType::DiamondSword:
        tile = UiTextureTile::DiamondSword;
        break;
    case ToolType::DiamondShovel:
        tile = UiTextureTile::DiamondShovel;
        break;
    case ToolType::DiamondHoe:
        tile = UiTextureTile::DiamondHoe;
        break;
    case ToolType::GoldPickaxe:
        tile = UiTextureTile::GoldenPickaxe;
        break;
    case ToolType::GoldAxe:
        tile = UiTextureTile::GoldenAxe;
        break;
    case ToolType::GoldShovel:
        tile = UiTextureTile::GoldenShovel;
        break;
    case ToolType::GoldHoe:
        tile = UiTextureTile::GoldenHoe;
        break;
    case ToolType::GoldSword:
        tile = UiTextureTile::GoldenSword;
        break;
    case ToolType::CopperPickaxe:
        tile = UiTextureTile::CopperPickaxe;
        break;
    case ToolType::CopperAxe:
        tile = UiTextureTile::CopperAxe;
        break;
    case ToolType::CopperShovel:
        tile = UiTextureTile::CopperShovel;
        break;
    case ToolType::CopperHoe:
        tile = UiTextureTile::CopperHoe;
        break;
    case ToolType::CopperSword:
        tile = UiTextureTile::CopperSword;
        break;
    case ToolType::NetheritePickaxe:
        tile = UiTextureTile::NetheritePickaxe;
        break;
    case ToolType::NetheriteAxe:
        tile = UiTextureTile::NetheriteAxe;
        break;
    case ToolType::NetheriteShovel:
        tile = UiTextureTile::NetheriteShovel;
        break;
    case ToolType::NetheriteHoe:
        tile = UiTextureTile::NetheriteHoe;
        break;
    case ToolType::NetheriteSword:
        tile = UiTextureTile::NetheriteSword;
        break;
    case ToolType::Shears:
        tile = UiTextureTile::Shears;
        break;
    case ToolType::Brush:
        tile = UiTextureTile::Brush;
        break;
    // SPEARS
    case ToolType::WoodenSpear:
        tile = UiTextureTile::WoodenSpear;
        break;
    case ToolType::StoneSpear:
        tile = UiTextureTile::StoneSpear;
        break;
    case ToolType::CopperSpear:
        tile = UiTextureTile::CopperSpear;
        break;
    case ToolType::IronSpear:
        tile = UiTextureTile::IronSpear;
        break;
    case ToolType::GoldSpear:
        tile = UiTextureTile::GoldenSpear;
        break;
    case ToolType::DiamondSpear:
        tile = UiTextureTile::DiamondSpear;
        break;
    default:
        break;
    }
    const int tileIndex = static_cast<int>(tile);
    const AtlasUvRect uv = TextureAtlasLayout::uiTileUv(tileIndex);
    addQuad(x, y, size, size, 1.0f, 1.0f, 1.0f, 1.0f, true, uv.u0, uv.vTop, uv.u1, uv.vBottom);
    const bool enchanted = item.efficiencyLevel != 0 || item.unbreakingLevel != 0 || item.mending ||
                           std::any_of(item.extraEnchantments.begin(), item.extraEnchantments.end(),
                                       [](std::uint8_t level) { return level != 0; });
    if (enchanted && assets != nullptr && assets->enchantedGlintItem != 0) {
        addGlintQuad(x, y, size, uiTextureAtlas, assets->enchantedGlintItem, uv.u0, uv.vTop, uv.u1,
                     uv.vBottom);
    }

    const ToolDefinition* definition = toolDefinition(item.tool);
    if (definition == nullptr || definition->maximumDurability <= 0)
        return;
    if (item.durability >= definition->maximumDurability)
        return; // full: no bar
    const float fraction =
        std::clamp(static_cast<float>(item.durability) / definition->maximumDurability, 0.0f, 1.0f);
    // Same geometry as vanilla: a 13x2 bar at (2, 13) of the 16x16 item.
    const float unit = size / 18.0f;
    const float barX = x + 3.0f * unit;
    const float barY = y + 14.0f * unit;
    addQuad(barX, barY, 13.0f * unit, 2.0f * unit, 0.02f, 0.02f, 0.02f, 1.0f, false);
    addQuad(barX, barY, 13.0f * unit * fraction, unit, 1.0f - fraction, fraction, 0.08f, 1.0f,
            false);
}

void InventoryUI::addCraftItemIcon(float x, float y, float size, CraftItem item, int durability) {
    if (item == CraftItem::Emerald || item == CraftItem::Beetroot) {   // VILLAGER_TRADES
        const GLuint texture = extraItemTexture(item);
        if (texture != 0) {
            std::vector<float> quad;
            appendQuad(quad, x, y, size, size, 1.0f, 1.0f, 1.0f, iconAlpha, true,
                       0.0f, 0.0f, 1.0f, 1.0f);
            armorBatches.emplace_back(texture, std::move(quad));
            return;
        }
    }
    if (item == CraftItem::None)
        return;
    if (item == CraftItem::ChestMinecart) { // CHEST_MINECART
        const AtlasUvRect r = TextureAtlasLayout::uiTileUv(320);
        addQuad(x, y, size, size, 1.0f, 1.0f, 1.0f, iconAlpha, true, r.u0, r.vTop, r.u1, r.vBottom);
        return;
    }
    if (isBoatItem(item)) { // BOAT
        const AtlasUvRect uv = TextureAtlasLayout::uiTileUv(boatUiTile(item));
        addQuad(x, y, size, size, 1.0f, 1.0f, 1.0f, iconAlpha, true, uv.u0, uv.vTop, uv.u1,
                uv.vBottom);
        return;
    }
    if (item == CraftItem::Minecart) {
        const AtlasUvRect icon =
            TextureAtlasLayout::uiTileUv(static_cast<int>(UiTextureTile::MinecartIcon));
        addQuad(x, y, size, size, 1.0f, 1.0f, 1.0f, iconAlpha, true, icon.u0, icon.vTop, icon.u1,
                icon.vBottom);
        return;
    }
    if (item == CraftItem::Sugar || item == CraftItem::SugarCane) {
        const float inset = size * 0.04f;
        x += inset;
        y += inset;
        size *= 0.92f;
    }
    if (item == CraftItem::Shield) {
        constexpr std::array<std::string_view, 16> pixels{
            {".....DDDDDD.....", "....DIIIIIIID...", "...DIWWWWWWIID..", "..DIWWLWWWWIID..",
             "..DIWWLWWBWIID..", "..DIWWLCCBWIID..", "..DIWWLCCBWIID..", "..DIWWLWWBWIID..",
             "..DIWWLWWBWIID..", "..DIWWLWWBWIID..", "...DIWWWWWIID...", "...DIIWWWWIID...",
             "....DIIWWIID....", ".....DIIWID.....", "......DWWD......", ".......DD......."}};
        constexpr std::array<std::array<float, 3>, 4> colors{{{{0.20f, 0.18f, 0.16f}},
                                                              {{0.72f, 0.76f, 0.75f}},
                                                              {{0.49f, 0.29f, 0.15f}},
                                                              {{0.79f, 0.51f, 0.27f}}}};
        constexpr std::array<std::array<float, 3>, 5> palette{
            {colors[0], colors[1], colors[2], colors[3], {{0.30f, 0.21f, 0.13f}}}};
        const auto colorFor = [&palette](char pixel) -> const std::array<float, 3>* {
            switch (pixel) {
            case 'D':
                return &palette[0];
            case 'I':
                return &palette[1];
            case 'W':
                return &palette[2];
            case 'L':
                return &palette[3];
            case 'B':
                return &palette[4];
            case 'C':
                return &palette[1];
            default:
                return nullptr;
            }
        };
        const float pixelSize = size / 16.0f;
        for (std::size_t row = 0; row < pixels.size(); ++row) {
            const std::string_view line = pixels[row];
            const float rowX = x + (16.0f - static_cast<float>(line.size())) * pixelSize * 0.5f;
            for (std::size_t column = 0; column < line.size();) {
                const char pixel = line[column];
                if (pixel == '.') {
                    ++column;
                    continue;
                }
                std::size_t end = column + 1;
                while (end < line.size() && line[end] == pixel)
                    ++end;
                const auto* color = colorFor(pixel);
                if (color != nullptr) {
                    addQuad(rowX + static_cast<float>(column) * pixelSize,
                            y + static_cast<float>(row) * pixelSize,
                            static_cast<float>(end - column) * pixelSize, pixelSize, (*color)[0],
                            (*color)[1], (*color)[2], iconAlpha, false);
                }
                column = end;
            }
        }
        return;
    }
    if (item == CraftItem::SweetBerries) {
        const AtlasUvRect r =
            TextureAtlasLayout::uiTileUv(static_cast<int>(UiTextureTile::SweetBerries));
        addQuad(x, y, size, size, 1.0f, 1.0f, 1.0f, iconAlpha, true, r.u0, r.vTop, r.u1, r.vBottom);
        return;
    }
    if (item == CraftItem::CocoaBeans) {
        const AtlasUvRect r =
            TextureAtlasLayout::uiTileUv(static_cast<int>(UiTextureTile::CocoaBeans));
        addQuad(x, y, size, size, 1.0f, 1.0f, 1.0f, iconAlpha, true, r.u0, r.vTop, r.u1, r.vBottom);
        return;
    } // COCOA
    if (item == CraftItem::Cookie) {
        const AtlasUvRect r =
            TextureAtlasLayout::uiTileUv(static_cast<int>(UiTextureTile::Cookie));
        addQuad(x, y, size, size, 1.0f, 1.0f, 1.0f, iconAlpha, true, r.u0, r.vTop, r.u1, r.vBottom);
        return;
    } // COCOA_RECIPES
    if (item == CraftItem::Bow) {
        const AtlasUvRect r = TextureAtlasLayout::uiTileUv(static_cast<int>(UiTextureTile::Bow));
        addQuad(x, y, size, size, 1.0f, 1.0f, 1.0f, iconAlpha, true, r.u0, r.vTop, r.u1, r.vBottom);
        return;
    } // PLAYER_BOW
    if (item == CraftItem::Arrow) {
        const AtlasUvRect r = TextureAtlasLayout::uiTileUv(static_cast<int>(UiTextureTile::Arrow));
        addQuad(x, y, size, size, 1.0f, 1.0f, 1.0f, iconAlpha, true, r.u0, r.vTop, r.u1, r.vBottom);
        return;
    } // SKELETON
    if (item == CraftItem::Bone || item == CraftItem::BoneMeal) {
        const AtlasUvRect r = TextureAtlasLayout::uiTileUv(static_cast<int>(
            item == CraftItem::Bone ? UiTextureTile::Bone : UiTextureTile::WhiteDye));
        addQuad(x, y, size, size, 1.0f, 1.0f, 1.0f, iconAlpha, true, r.u0, r.vTop, r.u1, r.vBottom);
        return;
    } // SKELETON
    if (isDyeItem(item)) { // DYES
        const AtlasUvRect r = TextureAtlasLayout::uiTileUv(
            static_cast<int>(UiTextureTile::WhiteDye) + static_cast<int>(dyeColorOf(item)));
        addQuad(x, y, size, size, 1.0f, 1.0f, 1.0f, iconAlpha, true, r.u0, r.vTop, r.u1, r.vBottom);
        return;
    }
    if (item == CraftItem::InkSac) {
        const AtlasUvRect r = TextureAtlasLayout::uiTileUv(static_cast<int>(UiTextureTile::InkSac));
        addQuad(x, y, size, size, 1.0f, 1.0f, 1.0f, iconAlpha, true, r.u0, r.vTop, r.u1, r.vBottom);
        return;
    } // FISH_ITEMS
    if (item == CraftItem::CookedSalmon) {
        const AtlasUvRect r =
            TextureAtlasLayout::uiTileUv(static_cast<int>(UiTextureTile::CookedSalmon));
        addQuad(x, y, size, size, 1.0f, 1.0f, 1.0f, iconAlpha, true, r.u0, r.vTop, r.u1, r.vBottom);
        return;
    } // FISH_ITEMS
    if (item == CraftItem::CookedCod) {
        const AtlasUvRect r =
            TextureAtlasLayout::uiTileUv(static_cast<int>(UiTextureTile::CookedCod));
        addQuad(x, y, size, size, 1.0f, 1.0f, 1.0f, iconAlpha, true, r.u0, r.vTop, r.u1, r.vBottom);
        return;
    } // FISH_ITEMS
    if (item == CraftItem::TropicalFish) {
        const AtlasUvRect r =
            TextureAtlasLayout::uiTileUv(static_cast<int>(UiTextureTile::TropicalFish));
        addQuad(x, y, size, size, 1.0f, 1.0f, 1.0f, iconAlpha, true, r.u0, r.vTop, r.u1, r.vBottom);
        return;
    } // FISH_ITEMS
    if (item == CraftItem::RawSalmon) {
        const AtlasUvRect r =
            TextureAtlasLayout::uiTileUv(static_cast<int>(UiTextureTile::RawSalmon));
        addQuad(x, y, size, size, 1.0f, 1.0f, 1.0f, iconAlpha, true, r.u0, r.vTop, r.u1, r.vBottom);
        return;
    } // FISH_ITEMS
    if (item == CraftItem::RawCod) {
        const AtlasUvRect r = TextureAtlasLayout::uiTileUv(static_cast<int>(UiTextureTile::RawCod));
        addQuad(x, y, size, size, 1.0f, 1.0f, 1.0f, iconAlpha, true, r.u0, r.vTop, r.u1, r.vBottom);
        return;
    } // FISH_ITEMS
    // ITEM_ICONS: the newer items draw their own UI atlas tile.
    {
        bool hasNewTile = true;
        UiTextureTile newTile = UiTextureTile::Stick;
        if (item == CraftItem::RawChicken)
            newTile = UiTextureTile::RawChicken;
        else if (item == CraftItem::CookedChicken)
            newTile = UiTextureTile::CookedChicken;
        else if (item == CraftItem::Feather)
            newTile = UiTextureTile::Feather;
        else if (item == CraftItem::Egg)
            newTile = UiTextureTile::Egg;
        else if (item == CraftItem::NautilusShell)
            newTile = UiTextureTile::NautilusShell;
        else if (item == CraftItem::Pufferfish)
            newTile = UiTextureTile::Pufferfish;
        else if (item == CraftItem::Saddle)
            newTile = UiTextureTile::Saddle;
        else
            hasNewTile = false;
        if (hasNewTile) {
            const AtlasUvRect r = TextureAtlasLayout::uiTileUv(static_cast<int>(newTile));
            addQuad(x, y, size, size, 1.0f, 1.0f, 1.0f, iconAlpha, true, r.u0, r.vTop, r.u1,
                    r.vBottom);
            return;
        }
    }
    if (item == CraftItem::MelonSeeds || item == CraftItem::PumpkinSeeds) { // MELON_STEMS
        const AtlasUvRect r =
            TextureAtlasLayout::uiTileUv(item == CraftItem::MelonSeeds ? 318 : 319);
        addQuad(x, y, size, size, 1.0f, 1.0f, 1.0f, iconAlpha, true, r.u0, r.vTop, r.u1, r.vBottom);
        return;
    }
    if (item == CraftItem::Beetroot || item == CraftItem::BeetrootSeeds) { // BEETROOT_SEEDS
        const AtlasUvRect r = TextureAtlasLayout::uiTileUv(item == CraftItem::Beetroot ? 311 : 312);
        addQuad(x, y, size, size, 1.0f, 1.0f, 1.0f, iconAlpha, true, r.u0, r.vTop, r.u1, r.vBottom);
        return;
    }
    // Small items with square icons.
    if (item == CraftItem::Snowball || item == CraftItem::ClayBall || item == CraftItem::Brick ||
        item == CraftItem::FlowerPot || item == CraftItem::BrewingStand // BREWING_STAND_ICONS
        || item == CraftItem::Hopper                                    // HOPPER_BLOCK
        || item == CraftItem::HoneyBottle                               // HONEY_BOTTLE
        || item == CraftItem::PrismarineShard                           // PRISMARINE
        || item == CraftItem::PrismarineCrystals                        // PRISMARINE
        || item == CraftItem::Quartz                                    // REDSTONE_COMPARATOR
        || item == CraftItem::Comparator                                // REDSTONE_COMPARATOR
        || isDoorItem(item)) {                                          // WOOD_DOORS
        const AtlasUvRect r = TextureAtlasLayout::uiTileUv(static_cast<int>(
            item == CraftItem::Snowball          ? UiTextureTile::Snowball
            : item == CraftItem::ClayBall        ? UiTextureTile::ClayBall
            : item == CraftItem::Brick           ? UiTextureTile::Brick
            : item == CraftItem::FlowerPot       ? UiTextureTile::FlowerPot
            : item == CraftItem::BrewingStand    ? UiTextureTile::BrewingStand
            : item == CraftItem::Hopper          ? UiTextureTile::Hopper          // HOPPER_BLOCK
            : item == CraftItem::HoneyBottle     ? UiTextureTile::HoneyBottle     // HONEY_BOTTLE
            : item == CraftItem::PrismarineShard ? UiTextureTile::PrismarineShard // PRISMARINE
            : item == CraftItem::PrismarineCrystals
                ? UiTextureTile::PrismarineCrystals                     // PRISMARINE
            : item == CraftItem::Quartz     ? UiTextureTile::Quartz     // REDSTONE_COMPARATOR
            : item == CraftItem::Comparator ? UiTextureTile::Comparator // REDSTONE_COMPARATOR
                                            : doorItemUiTile(item)));
        const float iconSize = item == CraftItem::Brick ? size * 0.9f : size;
        const float iconOffset = (size - iconSize) * 0.5f;
        addQuad(x + iconOffset, y + iconOffset, iconSize, iconSize, 1.0f, 1.0f, 1.0f, iconAlpha,
                true, r.u0, r.vTop, r.u1, r.vBottom);
        return;
    }
    if (item == CraftItem::DriedKelp || item == CraftItem::Kelp) {
        const UiTextureTile tile =
            item == CraftItem::DriedKelp ? UiTextureTile::DriedKelp : UiTextureTile::Kelp;
        const AtlasUvRect r = TextureAtlasLayout::uiTileUv(static_cast<int>(tile));
        addQuad(x, y, size, size, 1.0f, 1.0f, 1.0f, iconAlpha, true, r.u0, r.vTop, r.u1, r.vBottom);
        return;
    }
    const IsoGeometry g = IsoGeometry::make(x, y, size);
    if (isPlanksItem(item)) {
        const UiTextureTile tile = item == CraftItem::JunglePlanks    ? UiTextureTile::JunglePlanks
                                   : item == CraftItem::AcaciaPlanks  ? UiTextureTile::AcaciaPlanks
                                   : item == CraftItem::BirchPlanks   ? UiTextureTile::BirchPlanks
                                   : item == CraftItem::DarkOakPlanks ? UiTextureTile::DarkOakPlanks
                                   : isExtraPlanksItem(item) ? extraPlanksUiTile(item) // WOOD_DOORS
                                                             : UiTextureTile::WoodenPlanks;
        const AtlasUvRect r = TextureAtlasLayout::uiTileUv(static_cast<int>(tile));
        const Uv uv{r.u0, r.vTop, r.u1, r.vBottom};
        appendTop(vertices, g, uv, iconAlpha, 1.0f, 1.0f, 1.0f, true);
        appendLeft(vertices, g, 0.0f, 1.0f, 0.0f, 1.0f, uv, iconAlpha, 1.0f, 1.0f, 1.0f, true);
        appendRight(vertices, g, 0.0f, 1.0f, 0.0f, 1.0f, uv, iconAlpha, 1.0f, 1.0f, 1.0f, true);
    } else if (item == CraftItem::Wool || isDyedWoolItem(item)) {
        const AtlasUvRect r = TextureAtlasLayout::uiTileUv(
            isDyedWoolItem(item)
                ? static_cast<int>(UiTextureTile::WhiteWool) + static_cast<int>(woolItemColor(item))
                : static_cast<int>(UiTextureTile::Wool));
        const Uv uv{r.u0, r.vTop, r.u1, r.vBottom};
        appendTop(vertices, g, uv, iconAlpha, 1.0f, 1.0f, 1.0f, true);
        appendLeft(vertices, g, 0.0f, 1.0f, 0.0f, 1.0f, uv, iconAlpha, 1.0f, 1.0f, 1.0f, true);
        appendRight(vertices, g, 0.0f, 1.0f, 0.0f, 1.0f, uv, iconAlpha, 1.0f, 1.0f, 1.0f, true);
    } else if (item == CraftItem::Stick || item == CraftItem::DriedKelp ||
               item == CraftItem::Kelp || item == CraftItem::Coal || item == CraftItem::RawIron ||
               item == CraftItem::RawCopper || item == CraftItem::CopperIngot ||
               item == CraftItem::RawGold || item == CraftItem::GoldIngot ||
               item == CraftItem::Wheat || item == CraftItem::Carrot || item == CraftItem::Potato ||
               item == CraftItem::Diamond || item == CraftItem::IronIngot ||
               item == CraftItem::Charcoal || item == CraftItem::RawBeef ||
               item == CraftItem::CookedBeef || item == CraftItem::RawMutton ||
               item == CraftItem::CookedMutton || item == CraftItem::RawPorkchop ||
               item == CraftItem::CookedPorkchop || item == CraftItem::RawChicken ||
               item == CraftItem::CookedChicken || item == CraftItem::RawRabbit ||
               item == CraftItem::CookedRabbit || item == CraftItem::Bread ||
               item == CraftItem::BakedPotato || item == CraftItem::PoisonousPotato ||
               item == CraftItem::RabbitFoot || item == CraftItem::RottenFlesh ||
               item == CraftItem::WheatSeeds || item == CraftItem::Apple ||
               item == CraftItem::Bed || isDyedBedItem(item) || item == CraftItem::Flint ||
               item == CraftItem::FlintAndSteel || item == CraftItem::Gunpowder ||
               item == CraftItem::Leather || item == CraftItem::Bucket ||
               item == CraftItem::WaterBucket || item == CraftItem::LavaBucket  // LAVA_BUCKET
               || item == CraftItem::TadpoleBucket                              // TADPOLE_BUCKET
               || item == CraftItem::CodBucket                                  // FISH_BUCKET
               || item == CraftItem::SalmonBucket                               // FISH_BUCKET
               || item == CraftItem::PufferfishBucket                           // FISH_BUCKET
               || item == CraftItem::TropicalFishBucket                         // FISH_BUCKET
               || item == CraftItem::AxolotlBucket                              // AXOLOTL_BUCKET
               || item == CraftItem::ArmadilloScute || item == CraftItem::Paper || item == CraftItem::RabbitHide || item == CraftItem::PumpkinPie || item == CraftItem::RabbitStew || item == CraftItem::Clock || item == CraftItem::TotemOfUndying || item == CraftItem::AncientDebris || item == CraftItem::NetheriteScrap || item == CraftItem::NetheriteIngot || item == CraftItem::GlowInkSac || item == CraftItem::OminousBottle || item == CraftItem::ArmorStand || item == CraftItem::Lead || item == CraftItem::ItemFrame || isBannerPatternItem(item) // CARTOGRAPHY_TABLE
               || item == CraftItem::Compass                                    // MAPS
               || item == CraftItem::EmptyMap                                   // MAPS
               || item == CraftItem::FilledMap                                  // MAPS
               || item == CraftItem::TurtleScute                                // TURTLE_SCUTE
               || item == CraftItem::LapisLazuli || item == CraftItem::RedstoneDust ||
               item == CraftItem::EmptyGlassBottle || item == CraftItem::NetherWart ||
               item == CraftItem::WaterBottle || item == CraftItem::AwkwardPotion ||
               item == CraftItem::Sugar || item == CraftItem::SugarCane ||
               item == CraftItem::SpeedPotion || item == CraftItem::MelonSlice ||
               item == CraftItem::GoldNugget || item == CraftItem::CopperNugget ||
               item == CraftItem::IronNugget || item == CraftItem::Book ||
               item == CraftItem::GlisteringMelonSlice || item == CraftItem::HealingPotion ||
               item == CraftItem::MagmaCream || item == CraftItem::GoldenCarrot // GOLDEN_CARROT
               || item == CraftItem::NightVisionPotion                          // POTIONS_2
               || item == CraftItem::RegenerationPotion ||
               item == CraftItem::WaterBreathingPotion                                // POTIONS_3
               || item == CraftItem::JumpBoostPotion || item == CraftItem::MilkBucket // MILK_BUCKET
               || item == CraftItem::String                                           // SPIDER_LOOT
               || item == CraftItem::SpiderEye || item == CraftItem::GoldenApple // GOLDEN_APPLE
               || item == CraftItem::GlowstoneDust                               // GLOWSTONE_DUST
               || item == CraftItem::FermentedSpiderEye // FERMENTED_SPIDER_EYE
               || item == CraftItem::SlownessPotion ||
               isSplashPotion(item) || item == CraftItem::PoisonPotion /* REDSTONE_POISON_POTION */ || item == CraftItem::StrengthPotion /* REDSTONE_STRENGTH_POTION */ || item == CraftItem::Trident /* REDSTONE_TRIDENT_ITEM */ // REDSTONE_SPLASH_POTIONS
               || item == CraftItem::HarmingPotion || item == CraftItem::WeaknessPotion ||
               item == CraftItem::InvisibilityPotion // INVISIBILITY
               || item == CraftItem::PhantomMembrane || item == CraftItem::BlazeRod ||
               item == CraftItem::GhastTear /* REDSTONE_BLAZE_GHAST_ITEMS */ || item == CraftItem::BlazePowder /* REDSTONE_BLAZE_POWDER */ ||
               item == CraftItem::SlowFallingPotion // REDSTONE_SLOW_FALLING
               || item == CraftItem::FireResistancePotion) {
        // Sugar and sugar cane use their item sprites from the same atlas.

        const UiTextureTile tile =
            item == CraftItem::DriedKelp                    ? UiTextureTile::DriedKelp
            : item == CraftItem::Kelp                       ? UiTextureTile::Kelp
            : item == CraftItem::Coal                       ? UiTextureTile::Coal
            : item == CraftItem::RawIron                    ? UiTextureTile::RawIron
            : item == CraftItem::RawCopper                  ? UiTextureTile::RawCopper
            : item == CraftItem::CopperIngot                ? UiTextureTile::CopperIngot
            : item == CraftItem::RawGold                    ? UiTextureTile::RawGold
            : item == CraftItem::GoldIngot                  ? UiTextureTile::GoldIngot
            : item == CraftItem::Wheat                      ? UiTextureTile::Wheat
            : item == CraftItem::Carrot                     ? UiTextureTile::Carrot
            : item == CraftItem::Potato                     ? UiTextureTile::Potato
            : item == CraftItem::Diamond                    ? UiTextureTile::Diamond
            : item == CraftItem::IronIngot                  ? UiTextureTile::IronIngot
            : item == CraftItem::Charcoal                   ? UiTextureTile::Charcoal
            : item == CraftItem::RawBeef                    ? UiTextureTile::RawBeef
            : item == CraftItem::CookedBeef                 ? UiTextureTile::CookedBeef
            : item == CraftItem::RawMutton                  ? UiTextureTile::RawMutton
            : item == CraftItem::CookedMutton               ? UiTextureTile::CookedMutton
            : item == CraftItem::RawPorkchop                ? UiTextureTile::RawBeef
            : item == CraftItem::CookedPorkchop             ? UiTextureTile::CookedBeef
            : item == CraftItem::RawChicken                 ? UiTextureTile::RawMutton
            : item == CraftItem::CookedChicken              ? UiTextureTile::CookedMutton
            : item == CraftItem::RawRabbit                  ? UiTextureTile::RawRabbit
            : item == CraftItem::CookedRabbit               ? UiTextureTile::CookedRabbit
            : item == CraftItem::Bread                      ? UiTextureTile::Bread
            : item == CraftItem::BakedPotato                ? UiTextureTile::BakedPotato
            : item == CraftItem::PoisonousPotato            ? UiTextureTile::PoisonousPotato
            : item == CraftItem::RabbitFoot                 ? UiTextureTile::RabbitFoot
            : item == CraftItem::RottenFlesh                ? UiTextureTile::RottenFlesh
            : item == CraftItem::WheatSeeds                 ? UiTextureTile::WheatSeeds
            : item == CraftItem::Apple                      ? UiTextureTile::Apple
            : item == CraftItem::Bed || isDyedBedItem(item) ? UiTextureTile::Bed
            : item == CraftItem::Flint                      ? UiTextureTile::Flint
            : item == CraftItem::FlintAndSteel              ? UiTextureTile::FlintAndSteel
            : item == CraftItem::Gunpowder                  ? UiTextureTile::Gunpowder
            : item == CraftItem::Leather                    ? UiTextureTile::Leather
            : item == CraftItem::Bucket                     ? UiTextureTile::Bucket
            : item == CraftItem::WaterBucket                ? UiTextureTile::WaterBucket
            : item == CraftItem::LavaBucket       ? UiTextureTile::LavaBucket    // LAVA_BUCKET
            : item == CraftItem::TadpoleBucket    ? UiTextureTile::TadpoleBucket // TADPOLE_BUCKET
            : item == CraftItem::CodBucket        ? UiTextureTile::CodBucket     // FISH_BUCKET
            : item == CraftItem::SalmonBucket     ? UiTextureTile::SalmonBucket  // FISH_BUCKET
            : item == CraftItem::PufferfishBucket ? UiTextureTile::PufferfishBucket // FISH_BUCKET
            : item == CraftItem::TropicalFishBucket
                ? UiTextureTile::TropicalFishBucket                            // FISH_BUCKET
            : item == CraftItem::AxolotlBucket  ? UiTextureTile::AxolotlBucket // AXOLOTL_BUCKET
            : item == CraftItem::ArmadilloScute ? UiTextureTile::ArmadilloScute
            : item == CraftItem::RabbitHide ? UiTextureTile::RabbitHide
            : item == CraftItem::PumpkinPie ? UiTextureTile::PumpkinPie
            : item == CraftItem::RabbitStew ? UiTextureTile::RabbitStew
            : item == CraftItem::AncientDebris ? UiTextureTile::AncientDebris
            : item == CraftItem::NetheriteScrap ? UiTextureTile::NetheriteScrap
            : item == CraftItem::NetheriteIngot ? UiTextureTile::NetheriteIngot
            : item == CraftItem::GlowInkSac ? UiTextureTile::GlowInkSac
            : item == CraftItem::OminousBottle ? UiTextureTile::OminousBottle
            : item == CraftItem::ArmorStand ? UiTextureTile::ArmorStand
            : item == CraftItem::Lead ? UiTextureTile::Lead
            : item == CraftItem::ItemFrame ? UiTextureTile::ItemFrame
            : item == CraftItem::TotemOfUndying ? UiTextureTile::Totem
            : item == CraftItem::Clock ? UiTextureTile::Clock
            : isBannerPatternItem(item) // BANNER_PATTERN_ITEMS
                ? static_cast<UiTextureTile>(static_cast<int>(UiTextureTile::BannerPatternItem) +
                                             bannerPatternItemIndex(item))
            : item == CraftItem::Paper          ? UiTextureTile::Paper // CARTOGRAPHY_TABLE
            : item == CraftItem::Compass      ? static_cast<UiTextureTile>(compassUiTile()) // MAPS
            : item == CraftItem::EmptyMap     ? UiTextureTile::EmptyMap                     // MAPS
            : item == CraftItem::FilledMap    ? UiTextureTile::FilledMap                    // MAPS
            : isBoatItem(item) ? static_cast<UiTextureTile>(boatUiTile(item)) // BOAT
            : item == CraftItem::Minecart     ? UiTextureTile::MinecartIcon                 // RAILS
            : item == CraftItem::TurtleScute  ? UiTextureTile::TurtleScute // TURTLE_SCUTE
            : item == CraftItem::LapisLazuli  ? UiTextureTile::LapisLazuli
            : item == CraftItem::RedstoneDust ? UiTextureTile::RedstoneDust
            : item == CraftItem::EmptyGlassBottle ? UiTextureTile::EmptyGlassBottle
            : item == CraftItem::NetherWart       ? UiTextureTile::NetherWart
            : item == CraftItem::WaterBottle      ? UiTextureTile::WaterBottle
            // This project keeps potion appearance blue; brewing changes its name/state only.
            : item == CraftItem::AwkwardPotion        ? UiTextureTile::AwkwardPotion
            : item == CraftItem::Sugar                ? UiTextureTile::Sugar
            : item == CraftItem::SugarCane            ? UiTextureTile::SugarCane
            : item == CraftItem::SpeedPotion          ? UiTextureTile::SpeedPotion
            : item == CraftItem::MelonSlice           ? UiTextureTile::MelonSlice
            : item == CraftItem::GoldNugget           ? UiTextureTile::GoldNugget
            : item == CraftItem::CopperNugget         ? UiTextureTile::CopperNugget
            : item == CraftItem::IronNugget           ? UiTextureTile::IronNugget
            : item == CraftItem::Book                 ? UiTextureTile::Book
            : item == CraftItem::EnchantedBook        ? UiTextureTile::EnchantedBook
            : item == CraftItem::GlisteringMelonSlice ? UiTextureTile::GlisteringMelonSlice
            : item == CraftItem::HealingPotion        ? UiTextureTile::HealingPotion
            : item == CraftItem::MagmaCream           ? UiTextureTile::MagmaCream
            : item == CraftItem::FireResistancePotion ? UiTextureTile::FireResistancePotion
            : item == CraftItem::GoldenCarrot         ? UiTextureTile::GoldenCarrot // GOLDEN_CARROT
            : item == CraftItem::NightVisionPotion  ? UiTextureTile::NightVisionPotion // POTIONS_2
            : item == CraftItem::RegenerationPotion ? UiTextureTile::RegenerationPotion
            : item == CraftItem::WaterBreathingPotion
                ? UiTextureTile::WaterBreathingPotion // POTIONS_3
            : item == CraftItem::JumpBoostPotion ? UiTextureTile::JumpBoostPotion
            : item == CraftItem::MilkBucket      ? UiTextureTile::MilkBucket // MILK_BUCKET
            : item == CraftItem::String          ? UiTextureTile::String     // SPIDER_LOOT
            : item == CraftItem::SpiderEye       ? UiTextureTile::SpiderEye
            : item == CraftItem::GoldenApple     ? UiTextureTile::GoldenApple   // GOLDEN_APPLE
            : item == CraftItem::GlowstoneDust   ? UiTextureTile::GlowstoneDust // GLOWSTONE_DUST
            : item == CraftItem::FermentedSpiderEye
                ? UiTextureTile::FermentedSpiderEye // FERMENTED_SPIDER_EYE
            : item == CraftItem::SlownessPotion ? UiTextureTile::SlownessPotion
            : item == CraftItem::SplashSpeedPotion
                ? UiTextureTile::SplashSpeedPotion // REDSTONE_SPLASH_ICONS
            : item == CraftItem::SplashFireResistancePotion
                ? UiTextureTile::SplashFireResistancePotion // REDSTONE_SPLASH_ICONS
            : item == CraftItem::SplashNightVisionPotion
                ? UiTextureTile::SplashNightVisionPotion // REDSTONE_SPLASH_ICONS
            : item == CraftItem::SplashRegenerationPotion
                ? UiTextureTile::SplashRegenerationPotion // REDSTONE_SPLASH_ICONS
            : item == CraftItem::SplashWaterBreathingPotion
                ? UiTextureTile::SplashWaterBreathingPotion // REDSTONE_SPLASH_ICONS
            : item == CraftItem::SplashJumpBoostPotion
                ? UiTextureTile::SplashJumpBoostPotion // REDSTONE_SPLASH_ICONS
            : item == CraftItem::SplashSlownessPotion
                ? UiTextureTile::SplashSlownessPotion // REDSTONE_SPLASH_ICONS
            : item == CraftItem::SplashInvisibilityPotion
                ? UiTextureTile::SplashInvisibilityPotion // REDSTONE_SPLASH_ICONS
            : item == CraftItem::SplashWeaknessPotion
                ? UiTextureTile::SplashWeaknessPotion // REDSTONE_SPLASH_ICONS
            : item == CraftItem::SplashHarmingPotion
                ? UiTextureTile::SplashHarmingPotion // REDSTONE_SPLASH_ICONS
            : item == CraftItem::SplashHealingPotion
                ? UiTextureTile::SplashHealingPotion // REDSTONE_SPLASH_ICONS
            : item == CraftItem::PoisonPotion ? UiTextureTile::PoisonPotion   // REDSTONE_POISON_POTION
            : item == CraftItem::SplashPoisonPotion ? UiTextureTile::SplashPoisonPotion   // REDSTONE_POISON_POTION
            : item == CraftItem::StrengthPotion ? UiTextureTile::StrengthPotion   // REDSTONE_STRENGTH_POTION
            : item == CraftItem::SplashStrengthPotion ? UiTextureTile::SplashStrengthPotion   // REDSTONE_STRENGTH_POTION
            : item == CraftItem::Trident ? UiTextureTile::Trident   // REDSTONE_TRIDENT_ITEM
            : item == CraftItem::HarmingPotion  ? UiTextureTile::HarmingPotion
            : item == CraftItem::WeaknessPotion ? UiTextureTile::WeaknessPotion
            : item == CraftItem::InvisibilityPotion
                ? UiTextureTile::InvisibilityPotion // INVISIBILITY
            : item == CraftItem::PhantomMembrane     ? UiTextureTile::PhantomMembrane
            : item == CraftItem::BlazeRod            ? UiTextureTile::BlazeRod   // REDSTONE_BLAZE_GHAST_ITEMS
            : item == CraftItem::GhastTear           ? UiTextureTile::GhastTear   // REDSTONE_BLAZE_GHAST_ITEMS
            : item == CraftItem::BlazePowder         ? UiTextureTile::BlazePowder   // REDSTONE_BLAZE_POWDER
            : item == CraftItem::SlowFallingPotion   ? UiTextureTile::SlowFallingPotion
            : item == CraftItem::HorseArmorLeather   ? UiTextureTile::HorseArmorLeather
            : item == CraftItem::HorseArmorCopper    ? UiTextureTile::HorseArmorCopper
            : item == CraftItem::HorseArmorIron      ? UiTextureTile::HorseArmorIron
            : item == CraftItem::HorseArmorGold      ? UiTextureTile::HorseArmorGold
            : item == CraftItem::HorseArmorDiamond   ? UiTextureTile::HorseArmorDiamond
            : item == CraftItem::HorseArmorNetherite ? UiTextureTile::HorseArmorNetherite
                                                     : UiTextureTile::Stick;
        const AtlasUvRect uv = TextureAtlasLayout::uiTileUv(static_cast<int>(tile));
        addQuad(x, y, size, size, 1.0f, 1.0f, 1.0f, 1.0f, true, uv.u0, uv.vTop, uv.u1, uv.vBottom);
        if (item == CraftItem::EnchantedBook && assets != nullptr &&
            assets->enchantedGlintItem != 0) {
            addGlintQuad(x, y, size, uiTextureAtlas, assets->enchantedGlintItem, uv.u0, uv.vTop,
                         uv.u1, uv.vBottom);
        }
    } else if (item == CraftItem::CraftingTable) {
        addBlockIcon(x, y, size, Block::CraftingTable);
    } else if (item == CraftItem::Furnace) {
        addBlockIcon(x, y, size, Block::Furnace);
    } else if (item == CraftItem::Chest && assets != nullptr && assets->chest != 0) {
        // Cut from the chest entity texture (64x64): lid is 5 rows, body 10 rows.
        const auto uv = [](float a, float b, float c, float d) {
            return Uv{a / 64.0f, b / 64.0f, c / 64.0f, d / 64.0f};
        };
        constexpr float Lid = 5.0f / 15.0f;
        appendTop(chestVertices, g, uv(14, 0, 28, 14), iconAlpha, 1.0f, 1.0f, 1.0f, true);
        appendLeft(chestVertices, g, 0.0f, 1.0f, 0.0f, Lid, uv(14, 14, 28, 19), iconAlpha, 1.0f,
                   1.0f, 1.0f, true);
        appendLeft(chestVertices, g, 0.0f, 1.0f, Lid, 1.0f, uv(14, 33, 28, 43), iconAlpha, 1.0f,
                   1.0f, 1.0f, true);
        appendRight(chestVertices, g, 0.0f, 1.0f, 0.0f, Lid, uv(28, 14, 42, 19), iconAlpha, 1.0f,
                    1.0f, 1.0f, true);
        appendRight(chestVertices, g, 0.0f, 1.0f, Lid, 1.0f, uv(28, 33, 42, 43), iconAlpha, 1.0f,
                    1.0f, 1.0f, true);
        appendLeft(chestVertices, g, 6.0f / 14.0f, 8.0f / 14.0f, 3.0f / 15.0f, 7.0f / 15.0f,
                   uv(1, 1, 3, 5), iconAlpha, 1.0f, 1.0f, 1.0f, true);
    } else {
        // No chest texture available: plain shaded brown cube.
        const Uv none{0.0f, 0.0f, 0.0f, 0.0f};
        appendTop(vertices, g, none, iconAlpha, 0.63f, 0.37f, 0.18f, false);
        appendLeft(vertices, g, 0.0f, 1.0f, 0.0f, 1.0f, none, iconAlpha, 0.55f, 0.32f, 0.14f,
                   false);
        appendRight(vertices, g, 0.0f, 1.0f, 0.0f, 1.0f, none, iconAlpha, 0.55f, 0.32f, 0.14f,
                    false);
    }

    const int barMaximum = item == CraftItem::Bow ? 384 : 64; // BOW_BAR
    if ((item == CraftItem::FlintAndSteel || item == CraftItem::Bow) && durability > 0 &&
        durability < barMaximum) {
        const float fraction = static_cast<float>(durability) / static_cast<float>(barMaximum);
        const float unit = size / 18.0f;
        const float barX = x + 3.0f * unit;
        const float barY = y + 14.0f * unit;
        addQuad(barX, barY, 13.0f * unit, 2.0f * unit, 0.02f, 0.02f, 0.02f, 1.0f, false);
        addQuad(barX, barY, 13.0f * unit * fraction, unit, 1.0f - fraction, fraction, 0.08f, 1.0f,
                false);
    }
}

int InventoryUI::slotSize(int width, int height) {
    return std::clamp(std::min(width / 20, height / 14), 7, 48);
}

int InventoryUI::gameHotbarSlotSize(int width, int height) {
    // Minecraft's integer GUI scale: the biggest one that leaves 320x240 units.
    const int guiScale = std::max(1, std::min(width / 320, height / 240));
    return 18 * guiScale;
}

float InventoryUI::hotbarY(int height, int size, bool inventoryOpen) {
    (void)inventoryOpen;
    // The hotbar texture touches the bottom edge: slot box = 2 units above it.
    return static_cast<float>(height) - static_cast<float>(size) * (20.0f / 18.0f);
}

int InventoryUI::slotAt(int width, int height, double cursorX, double cursorY, bool inventoryOpen,
                        bool recipeBookOpen) const {
    if (width <= 0 || height <= 0)
        return -1;
    const float x = static_cast<float>(cursorX);
    const float y = static_cast<float>(cursorY);
    if (!inventoryOpen) {
        const int size = gameHotbarSlotSize(width, height);
        const float gap = static_cast<float>(size) * (2.0f / 18.0f);
        const float left = (width - (9.0f * size + 8.0f * gap)) * 0.5f;
        const float y0 = hotbarY(height, size, false);
        for (int column = 0; column < 9; ++column) {
            const float slotX = left + column * (size + gap);
            if (x >= slotX && x < slotX + size && y >= y0 && y < y0 + size) {
                return static_cast<int>(Inventory::MainSlotCount) + column;
            }
        }
        return -1;
    }
    const Layout layout = makeLayout(width, height, recipeBookOpen);
    for (int index = 0; index < static_cast<int>(Inventory::MainSlotCount); ++index) {
        if (mainSlotRect(layout, index).contains(x, y))
            return index;
    }
    for (int column = 0; column < static_cast<int>(Inventory::HotbarSlotCount); ++column) {
        if (hotbarSlotRect(layout, column).contains(x, y)) {
            return static_cast<int>(Inventory::MainSlotCount) + column;
        }
    }
    return -1;
}

int InventoryUI::armorSlotAt(int width, int height, double cursorX, double cursorY,
                             bool inventoryOpen, bool recipeBookOpen) const {
    if (width <= 0 || height <= 0 || !inventoryOpen)
        return -1;
    const Layout layout = makeLayout(width, height, recipeBookOpen);
    const float x = static_cast<float>(cursorX);
    const float y = static_cast<float>(cursorY);
    for (int index = 0; index < static_cast<int>(ArmorSlotCount); ++index) {
        if (armorSlotRect(layout, index).contains(x, y))
            return index;
    }
    return -1;
}

bool InventoryUI::panelContains(int width, int height, double cursorX, double cursorY,
                                bool recipeBookOpen) const {
    if (width <= 0 || height <= 0)
        return false;
    const Layout layout = makeLayout(width, height, recipeBookOpen);
    const float x = static_cast<float>(cursorX);
    const float y = static_cast<float>(cursorY);
    return layout.panel.contains(x, y) || (recipeBookOpen && (layout.book.contains(x, y) ||
                              (x >= layout.book.x - 30.0f * layout.s && x < layout.book.x &&
                               y >= layout.book.y &&
                               y < layout.book.y + layout.book.height)));
}

int InventoryUI::craftingSlotAt(int width, int height, double cursorX, double cursorY,
                                bool inventoryOpen, bool craftingOpen, int craftingGridSize,
                                bool recipeBookOpen) const {
    if (width <= 0 || height <= 0 || (!inventoryOpen && !craftingOpen) ||
        (craftingGridSize != 2 && craftingGridSize != 3))
        return -1;
    const Layout layout = makeLayout(width, height, recipeBookOpen);
    const float x = static_cast<float>(cursorX);
    const float y = static_cast<float>(cursorY);
    for (int row = 0; row < craftingGridSize; ++row) {
        for (int column = 0; column < craftingGridSize; ++column) {
            if (gridCellRect(layout, craftingGridSize, row, column).contains(x, y)) {
                return row * craftingGridSize + column;
            }
        }
    }
    return -1;
}

bool InventoryUI::craftingOutputAt(int width, int height, double cursorX, double cursorY,
                                   int craftingGridSize, bool recipeBookOpen) const {
    if (width <= 0 || height <= 0 || (craftingGridSize != 2 && craftingGridSize != 3))
        return false;
    const Layout layout = makeLayout(width, height, recipeBookOpen);
    return outputRect(layout, craftingGridSize)
        .contains(static_cast<float>(cursorX), static_cast<float>(cursorY));
}

bool InventoryUI::toggleRecipeBookButtonAt(int width, int height, double cursorX, double cursorY,
                                           int craftingGridSize, bool& recipeBookOpen) const {
    if (width <= 0 || height <= 0 || (craftingGridSize != 2 && craftingGridSize != 3))
        return false;
    const Layout layout = makeLayout(width, height, recipeBookOpen);
    if (!bookButtonRect(layout, craftingGridSize)
             .contains(static_cast<float>(cursorX), static_cast<float>(cursorY))) {
        return false;
    }
    recipeBookOpen = !recipeBookOpen;
    return true;
}

int InventoryUI::recipeAt(int width, int height, double cursorX, double cursorY,
                          bool recipeBookOpen, std::size_t recipeCount, int page) const {
    if (width <= 0 || height <= 0 || !recipeBookOpen)
        return -1;
    const Layout layout = makeLayout(width, height, true);
    for (int slot = 0; slot < RecipesPerPage; ++slot) {
        if (!recipeSlotRect(layout, slot)
                 .contains(static_cast<float>(cursorX), static_cast<float>(cursorY))) {
            continue;
        }
        const int index = std::max(0, page) * RecipesPerPage + slot;
        return index < static_cast<int>(recipeCount) ? index : -1;
    }
    return -1;
}

int InventoryUI::recipeTabAt(int width, int height, double cursorX, double cursorY,
                             bool recipeBookOpen) const {
    if (width <= 0 || height <= 0 || !recipeBookOpen)
        return -1;
    const Layout layout = makeLayout(width, height, true);
    for (int tab = 0; tab < RecipeBookTabCount; ++tab) {
        if (tabRect(layout, tab)
                .contains(static_cast<float>(cursorX), static_cast<float>(cursorY))) {
            return RecipeBookTabOrder[tab];
        }
    }
    return -1;
}

bool InventoryUI::recipeFilterButtonAt(int width, int height, double cursorX, double cursorY,
                                       bool recipeBookOpen) const {
    if (width <= 0 || height <= 0 || !recipeBookOpen)
        return false;
    return filterRect(makeLayout(width, height, true))
        .contains(static_cast<float>(cursorX), static_cast<float>(cursorY));
}

bool InventoryUI::recipeSearchBoxAt(int width, int height, double cursorX, double cursorY,
                                    bool recipeBookOpen) const {
    if (width <= 0 || height <= 0 || !recipeBookOpen)
        return false;
    return searchRect(makeLayout(width, height, true))
        .contains(static_cast<float>(cursorX), static_cast<float>(cursorY));
}

int InventoryUI::recipePageButtonAt(int width, int height, double cursorX, double cursorY,
                                    bool recipeBookOpen, int pageCount, int page) const {
    if (width <= 0 || height <= 0 || !recipeBookOpen || pageCount <= 1)
        return 0;
    const Layout layout = makeLayout(width, height, true);
    const float x = static_cast<float>(cursorX);
    const float y = static_cast<float>(cursorY);
    if (page > 0 && pageBackRect(layout).contains(x, y))
        return -1;
    if (page < pageCount - 1 && pageForwardRect(layout).contains(x, y))
        return 1;
    return 0;
}

void InventoryUI::draw(int width, int height, const Inventory& inventory, const ItemStack& carried,
                       double cursorX, double cursorY, bool inventoryOpen, bool craftingOpen,
                       int craftingGridSize, const std::array<ItemStack, 9>& craftingGrid,
                       const RecipeBookState& recipeBook, const std::vector<CraftRecipeId>& recipes,
                       GLuint atlas, GLuint uiAtlas, GLuint modelProgram,
                       const DroppedItems& models, const SurvivalStats& survival, int armorPoints,
                       const StatusEffects& effects) {
    if (width <= 0 || height <= 0 || program == 0)
        return;
    (void)modelProgram; // blocks are no longer drawn through the 3D model path
    (void)models;
    blockAtlas = atlas;
    uiTextureAtlas = uiAtlas;
    iconAlpha = 1.0f;
    vertices.clear();
    blockVertices.clear();
    const bool uiOpen = inventoryOpen || craftingOpen;

    if (!uiOpen) {
        // In-game hotbar.
        const int size = gameHotbarSlotSize(width, height);
        const float gap = static_cast<float>(size) * (2.0f / 18.0f);
        const float left = (width - (9.0f * size + 8.0f * gap)) * 0.5f;
        const float hotY = hotbarY(height, size, false);
        if (assets != nullptr && assets->hotbar != 0) {
            // Vanilla hotbar texture (182x22) and the white selection frame (24x24).
            const float unit = static_cast<float>(size) / 18.0f;
            const float textureX = left - 2.0f * unit;
            const float textureY = hotY - 2.0f * unit;
            std::vector<float> backdrop;
            appendQuad(backdrop, textureX, textureY, 182.0f * unit, 22.0f * unit, 1.0f, 1.0f, 1.0f,
                       1.0f, true, 0.0f, 0.0f, 1.0f, 1.0f);
            flush(backdrop, assets->hotbar, width, height);
            if (assets->hotbarSelection != 0) {
                std::vector<float> frame;
                appendQuad(frame,
                           textureX +
                               20.0f * unit * static_cast<float>(inventory.selectedHotbar()) - unit,
                           textureY - unit, 24.0f * unit, 24.0f * unit, 1.0f, 1.0f, 1.0f, 1.0f,
                           true, 0.0f, 0.0f, 1.0f, 1.0f);
                flush(frame, assets->hotbarSelection, width, height);
            }
        } else {
            for (int slotIndex = 0; slotIndex < static_cast<int>(Inventory::HotbarSlotCount);
                 ++slotIndex) {
                addSlot(left + static_cast<float>(slotIndex) * (size + gap), hotY,
                        static_cast<float>(size),
                        static_cast<std::size_t>(slotIndex) == inventory.selectedHotbar());
            }
        }
        for (int index = 0; index < static_cast<int>(Inventory::HotbarSlotCount); ++index) {

            const ItemStack& stack = inventory.slot(Inventory::MainSlotCount + index);

            const float x = left + index * (size + gap);

            if (stack.empty()) {
                continue;
            }

            if (stack.isArmor()) {
                addArmorIcon(x, hotY, static_cast<float>(size), stack.armor, stack.durability,
                             stackHasEnchantments(stack));
            } else if (stack.isCraftItem()) {
                addCraftItemIcon(x, hotY, static_cast<float>(size), stack.craftItem,
                                 stack.durability);
            } else if (stack.isTool()) {
                addToolIcon(x, hotY, static_cast<float>(size), stack);
            } else {
                addBlockIcon(x, hotY, static_cast<float>(size), stack.type);
            }
        }
        drawVertices(width, height, uiAtlas);
        vertices.clear();
        for (int index = 0; index < static_cast<int>(Inventory::HotbarSlotCount); ++index) {
            const ItemStack& stack = inventory.slot(Inventory::MainSlotCount + index);
            if (!stack.empty() && shouldDisplayStackCount(stack.count)) {
                const float countScale =
                    std::max(1.0f, std::floor(static_cast<float>(size) / 18.0f));
                addStackCount(left + index * (size + gap) + size - 18.0f * countScale,
                              hotY + size - 18.0f * countScale, countScale, stack.count);
            }
        }
        const std::string labelText =
            inventory.selectedStack().empty()
                ? std::string()
                : tooltipItemName(inventory.selectedStack()); // ENCHANT_TOOLTIP_V2
        const char* label = labelText.empty() ? nullptr : labelText.c_str();
        if (label != nullptr && *label != '\0') {
            const float widthAtOne = textWidth(label, 1.0f);
            const float labelScale =
                std::min(2.0f, std::max(1.0f, (static_cast<float>(width) - 20.0f) / widthAtOne));
            const float labelWidth = widthAtOne * labelScale;
            const float labelHeight = 8.0f * labelScale;
            const float labelX = (static_cast<float>(width) - labelWidth) * 0.5f;
            const float hudUnit = std::max(1.0f, std::floor(static_cast<float>(size) / 18.0f));
            const float hudIconSize = 9.0f * hudUnit;
            const float healthRowY = hotY - 19.0f * hudUnit;
            const float armorRowOffset = armorPoints > 0 ? hudIconSize + hudUnit : 0.0f;
            const float labelY = healthRowY - armorRowOffset - labelHeight - 6.0f;
            addQuad(labelX - 4.0f, labelY - 4.0f, labelWidth + 8.0f, labelHeight + 8.0f, 0.12f,
                    0.12f, 0.12f, 1.0f, false);
            addQuad(labelX - 3.0f, labelY - 3.0f, labelWidth + 6.0f, labelHeight + 6.0f, 0.025f,
                    0.025f, 0.025f, 0.96f, false);
            addText(labelX, labelY, label, labelScale);
        }
        drawVertices(width, height, uiAtlas);
        drawSurvivalHud(width, height, survival, armorPoints, uiAtlas);
        drawStatusEffects(width, height, false, effects, uiAtlas);
        return;
    }

    // ---- Minecraft-style inventory / crafting table screen ----
    const bool bookOpen = recipeBook.open;
    const Layout layout = makeLayout(width, height, bookOpen);
    const float s = layout.s;
    const int gridSize = craftingGridSize == 3 ? 3 : 2;
    const bool table = gridSize == 3;
    const float cursorPixelX = static_cast<float>(cursorX);
    const float cursorPixelY = static_cast<float>(cursorY);
    const float slotBox = 18.0f * s;
    const int hoverSlot = slotAt(width, height, cursorX, cursorY, true, bookOpen);
    const int hoverGrid = craftingSlotAt(width, height, cursorX, cursorY, inventoryOpen,
                                         craftingOpen, gridSize, bookOpen);
    const bool hoverOutput = craftingOutputAt(width, height, cursorX, cursorY, gridSize, bookOpen);
    const ItemStack output = craftingGridResult(craftingGrid, gridSize);
    const Rect outRect = outputRect(layout, gridSize);

    const UiBackground* panelBackground = nullptr;
    if (assets != nullptr) {
        const UiBackground& background = table ? assets->craftingTable : assets->inventory;
        if (background.valid())
            panelBackground = &background;
    }
    const auto drawBackground = [&](const UiBackground& background, const Rect& r) {
        drawVertices(width, height, uiAtlas); // flush everything queued before it
        addQuad(r.x, r.y, r.width, r.height, 1.0f, 1.0f, 1.0f, 1.0f, true, background.u0,
                background.v0, background.u1, background.v1);
        drawVertices(width, height, background.texture);
    };
    addQuad(0.0f, 0.0f, static_cast<float>(width), static_cast<float>(height), 0.06f, 0.06f, 0.06f,
            0.72f, false);
    if (panelBackground != nullptr) {
        drawBackground(*panelBackground, layout.panel);
    } else {
        addPanel(layout.panel.x, layout.panel.y, layout.panel.width, layout.panel.height, s);
    }

    const float titleR = 0.25f;
    if (table) {
        addText(layout.panel.x + 28.0f * s, layout.panel.y + 6.0f * s, "Crafting", s, titleR,
                titleR, titleR, false);
        addText(layout.panel.x + 8.0f * s, layout.panel.y + 72.0f * s, "Inventory", s, titleR,
                titleR, titleR, false);
    } else {
        addText(layout.panel.x + 97.0f * s, layout.panel.y + 8.0f * s, "Crafting", s, titleR,
                titleR, titleR, false);
        if (panelBackground == nullptr) {
            for (int armor = 0; armor < 4; ++armor) {
                const Rect r = guiRect(layout, 7.0f, 7.0f + 18.0f * armor, 18.0f, 18.0f);
                addInsetSlot(r.x, r.y, slotBox);
            }
            const Rect offhand = guiRect(layout, 76.0f, 61.0f, 18.0f, 18.0f);
            addInsetSlot(offhand.x, offhand.y, slotBox);
            const Rect view = guiRect(layout, 26.0f, 8.0f, 49.0f, 70.0f);
            addQuad(view.x, view.y, view.width, view.height, 0.216f, 0.216f, 0.216f, 1.0f, false);
            addQuad(view.x + s, view.y + s, view.width - 2.0f * s, view.height - 2.0f * s, 0.13f,
                    0.13f, 0.15f, 1.0f, false);
        }
        if (assets != nullptr && assets->skin != 0) {
            // Front view of the player's own skin, 2x, standing in the preview box.
            drawVertices(width, height, uiAtlas);
            const float skinHeight = static_cast<float>(assets->skinHeight);
            const bool modern = assets->skinHeight == 64;
            const auto skinPart = [&](float sx, float sy, float sw, float sh, float dx, float dy,
                                      bool mirror) {
                const Rect r =
                    guiRect(layout, 35.0f + dx * 2.0f, 12.0f + dy * 2.0f, sw * 2.0f, sh * 2.0f);
                const float u0 = sx / 64.0f;
                const float u1 = (sx + sw) / 64.0f;
                addQuad(r.x, r.y, r.width, r.height, 1.0f, 1.0f, 1.0f, 1.0f, true, mirror ? u1 : u0,
                        sy / skinHeight, mirror ? u0 : u1, (sy + sh) / skinHeight);
            };
            skinPart(8, 8, 8, 8, 4, 0, false);                                   // head
            skinPart(20, 20, 8, 12, 4, 8, false);                                // body
            skinPart(44, 20, 4, 12, 0, 8, false);                                // right arm
            skinPart(modern ? 36 : 44, modern ? 52 : 20, 4, 12, 12, 8, !modern); // left arm
            skinPart(4, 20, 4, 12, 4, 20, false);                                // right leg
            skinPart(modern ? 20 : 4, modern ? 52 : 20, 4, 12, 8, 20, !modern);  // left leg
            if (modern) {
                skinPart(40, 8, 8, 8, 4, 0, false);    // hat
                skinPart(20, 36, 8, 12, 4, 8, false);  // jacket
                skinPart(44, 36, 4, 12, 0, 8, false);  // right sleeve
                skinPart(52, 52, 4, 12, 12, 8, false); // left sleeve
                skinPart(4, 36, 4, 12, 4, 20, false);  // right trouser
                skinPart(4, 52, 4, 12, 8, 20, false);  // left trouser
            }
            drawVertices(width, height, assets->skin);
        } else {
            const auto part = [&](float gx, float gy, float gw, float gh, float red, float green,
                                  float blue) {
                const Rect r = guiRect(layout, gx, gy, gw, gh);
                addQuad(r.x, r.y, r.width, r.height, red, green, blue, 1.0f, false);
            };
            part(42.0f, 12.0f, 16.0f, 16.0f, 0.78f, 0.58f, 0.45f);
            part(42.0f, 12.0f, 16.0f, 4.0f, 0.25f, 0.15f, 0.10f);
            part(42.0f, 28.0f, 16.0f, 24.0f, 0.0f, 0.60f, 0.67f);
            part(34.0f, 28.0f, 8.0f, 24.0f, 0.0f, 0.55f, 0.62f);
            part(58.0f, 28.0f, 8.0f, 24.0f, 0.0f, 0.55f, 0.62f);
            part(34.0f, 46.0f, 8.0f, 6.0f, 0.78f, 0.58f, 0.45f);
            part(58.0f, 46.0f, 8.0f, 6.0f, 0.78f, 0.58f, 0.45f);
            part(42.0f, 52.0f, 8.0f, 24.0f, 0.25f, 0.22f, 0.55f);
            part(50.0f, 52.0f, 8.0f, 24.0f, 0.22f, 0.20f, 0.50f);
        }
        if (assets != nullptr && assets->slotIcons != 0) {
            drawVertices(width, height, uiAtlas);
            const auto icon = [&](int index, float gx, float gy) {
                const Rect r = guiRect(layout, gx, gy, 16.0f, 16.0f);
                addQuad(r.x, r.y, r.width, r.height, 1.0f, 1.0f, 1.0f, 1.0f, true,
                        static_cast<float>(index) / 5.0f, 0.0f,
                        static_cast<float>(index + 1) / 5.0f, 1.0f);
            };
            for (int armor = 0; armor < 4; ++armor) {
                if (!inventory.equippedArmor(static_cast<ArmorSlot>(armor)).empty()) {
                    continue; // a worn piece covers the silhouette
                }
                icon(armor, 8.0f, 8.0f + 18.0f * static_cast<float>(armor));
            }
            icon(4, 77.0f, 62.0f); // empty off-hand slot
            drawVertices(width, height, assets->slotIcons);
        }
    }

    for (int index = 0; index < static_cast<int>(Inventory::MainSlotCount); ++index) {
        const Rect r = mainSlotRect(layout, index);
        if (panelBackground == nullptr)
            addInsetSlot(r.x, r.y, slotBox);
        if (hoverSlot == index)
            addSlotHover(r.x, r.y, slotBox);
    }
    for (int column = 0; column < static_cast<int>(Inventory::HotbarSlotCount); ++column) {
        const Rect r = hotbarSlotRect(layout, column);
        if (panelBackground == nullptr)
            addInsetSlot(r.x, r.y, slotBox);
        if (hoverSlot == static_cast<int>(Inventory::MainSlotCount) + column) {
            addSlotHover(r.x, r.y, slotBox);
        }
    }
    if (!table) {
        const int hoverArmor = armorSlotAt(width, height, cursorX, cursorY, true, bookOpen);
        if (hoverArmor >= 0) {
            const Rect r = armorSlotRect(layout, hoverArmor);
            addSlotHover(r.x, r.y, slotBox);
        }
    }
    for (int row = 0; row < gridSize; ++row) {
        for (int column = 0; column < gridSize; ++column) {
            const Rect r = gridCellRect(layout, gridSize, row, column);
            if (panelBackground == nullptr)
                addInsetSlot(r.x, r.y, slotBox);
            if (hoverGrid == row * gridSize + column)
                addSlotHover(r.x, r.y, slotBox);
        }
    }
    if (panelBackground == nullptr)
        addInsetSlot(outRect.x, outRect.y, slotBox);
    if (hoverOutput)
        addSlotHover(outRect.x, outRect.y, slotBox);

    if (panelBackground == nullptr) {
        const Rect arrow = arrowRect(layout, gridSize);
        const float shade = 0.55f;
        addQuad(arrow.x, arrow.y + 6.0f * s, 10.0f * s, 5.0f * s, shade, shade, shade, 1.0f, false);
        for (int i = 0; i < 6; ++i) {
            const float h = 13.0f - 2.0f * static_cast<float>(i);
            addQuad(arrow.x + (10.0f + static_cast<float>(i)) * s, arrow.y + (8.5f - h * 0.5f) * s,
                    s, h * s, shade, shade, shade, 1.0f, false);
        }
    }

    {
        const Rect button = bookButtonRect(layout, gridSize);
        const bool buttonHovered = button.contains(cursorPixelX, cursorPixelY);
        const int tile = bookOpen || buttonHovered
                             ? static_cast<int>(UiTextureTile::RecipeBookButtonHighlighted)
                             : static_cast<int>(UiTextureTile::RecipeBookButton);
        const bool lit = bookOpen || buttonHovered;
        const GLuint buttonTexture = assets == nullptr ? 0
                                                       : (lit && assets->bookButtonHighlighted != 0
                                                              ? assets->bookButtonHighlighted
                                                              : assets->bookButton);
        if (buttonTexture != 0) {
            drawVertices(width, height, uiAtlas); // flush what is queued below it
            addQuad(button.x, button.y, button.width, button.height, 1.0f, 1.0f, 1.0f, 1.0f, true,
                    0.0f, 0.0f, 1.0f, 1.0f);
            drawVertices(width, height, buttonTexture);
        } else {
            const AtlasUvRect uv = TextureAtlasLayout::uiTileUv(tile);
            addQuad(button.x, button.y, button.width, button.height, 1.0f, 1.0f, 1.0f, 1.0f, true,
                    uv.u0, uv.vTop, uv.u1, uv.vBottom);
        }
    }

    // ---- recipe book ----
    int hoverTab = -1;
    bool hoverFilter = false;
    int hoverRecipe = -1;
    const int pageCount = recipePageCount(recipes.size());
    const int page = std::clamp(recipeBook.page, 0, pageCount - 1);
    if (bookOpen) {
        hoverTab = recipeTabAt(width, height, cursorX, cursorY, true);
        hoverFilter = recipeFilterButtonAt(width, height, cursorX, cursorY, true);
        hoverRecipe = recipeAt(width, height, cursorX, cursorY, true, recipes.size(), page);

        if (assets != nullptr && assets->recipeBook.valid()) {
            drawBackground(assets->recipeBook, layout.book);
        } else {
            addPanel(layout.book.x, layout.book.y, layout.book.width, layout.book.height, s);
        }

        const auto frame = [&](const Rect& r, float red, float green, float blue) {
            addQuad(r.x, r.y, r.width, r.height, 0.0f, 0.0f, 0.0f, 1.0f, false);
            addQuad(r.x + s, r.y + s, r.width - 2.0f * s, r.height - 2.0f * s, red, green, blue,
                    1.0f, false);
        };
        const auto flatIcon = [&](const Rect& box, float size, const ItemStack& stack) {
            const float x = box.x + (box.width - size) * 0.5f;
            const float y = box.y + (box.height - size) * 0.5f;

            if (stack.isArmor()) {
                addArmorIcon(x, y, size, stack.armor, stack.durability,
                             stackHasEnchantments(stack));
            } else if (stack.isCraftItem()) {
                addCraftItemIcon(x, y, size, stack.craftItem, stack.durability);
            } else if (stack.isTool()) {
                addToolIcon(x, y, size, stack);
            } else if (!stack.empty()) {
                addBlockIcon(x, y, size, stack.type);
            }
        };
        const auto toolStack = [](ToolType type) {
            const ToolDefinition* definition = toolDefinition(type);
            return ItemStack{Block::Air, 1, type,
                             definition != nullptr ? definition->maximumDurability : 1};
        };
        const auto itemStack = [](CraftItem item) {
            return ItemStack{Block::Air, 1, ToolType::None, 0, item};
        };
        // one or two icons per tab, like Minecraft
        const ItemStack tabIcons[RecipeBookTabCount][2] = {
            {itemStack(CraftItem::Compass), {}},                                     // all
            {ItemStack{Block::BrickBlock, 1}, {}},                                   // building
            {toolStack(ToolType::IronPickaxe), toolStack(ToolType::IronSword)},      // equipment
            {itemStack(CraftItem::LavaBucket), itemStack(CraftItem::Apple)},         // misc
            {itemStack(CraftItem::RedstoneDust), {}}};                               // redstone
        for (int position = 0; position < RecipeBookTabCount; ++position) {
            const int tab = RecipeBookTabOrder[position];
            Rect r = tabRect(layout, position);
            const bool selected = recipeBook.tab == tab;
            if (selected) { // sticks out and joins the book
                r.x -= 2.0f * s;
                r.width += 5.0f * s;
            }
            const float shade = selected ? 0.776f : (hoverTab == tab ? 0.66f : 0.545f);
            const float right = selected ? 0.0f : s;
            addQuad(r.x, r.y, r.width, r.height, 0.0f, 0.0f, 0.0f, 1.0f, false);
            addQuad(r.x + s, r.y + s, r.width - s - right, r.height - 2.0f * s, shade, shade,
                    shade, 1.0f, false);
            addQuad(r.x + s, r.y + s, r.width - s - right, s, 1.0f, 1.0f, 1.0f, 0.75f, false);
            addQuad(r.x + s, r.y + s, s, r.height - 2.0f * s, 1.0f, 1.0f, 1.0f, 0.75f, false);
            addQuad(r.x + s, r.y + r.height - 2.0f * s, r.width - s - right, s, 0.0f, 0.0f, 0.0f,
                    0.35f, false);
            const Rect face = tabRect(layout, position);
            if (tabIcons[tab][1].empty()) {
                flatIcon(face, 18.0f * s, tabIcons[tab][0]);
            } else {
                Rect half = face;
                half.width = face.width * 0.5f;
                half.x += s;
                flatIcon(half, 14.0f * s, tabIcons[tab][0]);
                half.x += half.width - 2.0f * s;
                flatIcon(half, 14.0f * s, tabIcons[tab][1]);
            }
        }

        { // magnifier left of the search box
            const Rect r = searchRect(layout);
            const float x = r.x - 12.0f * s;
            const float y = r.y + 3.0f * s;
            const auto pixel = [&](float px, float py, float w, float h) {
                addQuad(x + px * s, y + py * s, w * s, h * s, 0.22f, 0.22f, 0.22f, 1.0f, false);
            };
            pixel(1, 0, 4, 1);
            pixel(1, 5, 4, 1);
            pixel(0, 1, 1, 4);
            pixel(5, 1, 1, 4);
            pixel(5, 5, 2, 2);
            pixel(7, 7, 2, 2);
        }

        {
            const Rect r = searchRect(layout);
            addQuad(r.x, r.y, r.width, r.height, 0.63f, 0.63f, 0.63f, 1.0f, false);
            addQuad(r.x + s, r.y + s, r.width - 2.0f * s, r.height - 2.0f * s, 0.0f, 0.0f, 0.0f,
                    1.0f, false);
            const float textY = r.y + (r.height - 7.0f * s) * 0.5f;
            std::string shown = recipeBook.search;
            while (shown.size() > 1 && textWidth(shown, s) > r.width - 10.0f * s) {
                shown.erase(0, 1);
            }
            if (recipeBook.search.empty() && !recipeBook.searchFocused) {
                addText(r.x + 4.0f * s, textY,
                        assets != nullptr && assets->hasFont() ? "Search..." : "Search", s, 0.45f,
                        0.45f, 0.45f, false);
            } else {
                addText(r.x + 4.0f * s, textY, shown.c_str(), s, 1.0f, 1.0f, 1.0f, false);
                if (recipeBook.searchFocused) {
                    addQuad(r.x + 4.0f * s + textWidth(shown, s), textY + 8.0f * s, 5.0f * s, s,
                            1.0f, 1.0f, 1.0f, 1.0f, false);
                }
            }
        }

        {
            const Rect r = filterRect(layout);
            const bool on = recipeBook.craftableOnly;
            const float shade = hoverFilter ? 0.72f : 0.60f;
            frame(r, on ? 0.40f : shade, on ? 0.70f : shade, on ? 0.40f : shade);
            addQuad(r.x + s, r.y + s, r.width - 2.0f * s, s, 1.0f, 1.0f, 1.0f, 0.55f, false);
            flatIcon(r, 14.0f * s, {Block::Air, 1, ToolType::None, 0, CraftItem::CraftingTable});
        }

        for (int slot = 0; slot < RecipesPerPage; ++slot) {
            const int index = page * RecipesPerPage + slot;
            if (index >= static_cast<int>(recipes.size()))
                break;
            const CraftRecipeId id = recipes[static_cast<std::size_t>(index)];
            const CraftRecipe& recipe = craftRecipeDefinition(id);
            const Rect r = recipeSlotRect(layout, slot);
            const bool craftable = recipeIsCraftable(inventory, id, gridSize);
            const bool selected = recipeBook.selected == static_cast<int>(id);
            // Slot background: the vanilla textures (red when something is missing).
            const GLuint slotTexture = assets == nullptr ? 0
                                       : craftable       ? assets->recipeSlotCraftable
                                                         : assets->recipeSlotUncraftable;
            if (slotTexture != 0) {
                drawVertices(width, height, uiAtlas); // flush what is queued below it
                addQuad(r.x, r.y, r.width, r.height, 1.0f, 1.0f, 1.0f, 1.0f, true, 0.0f, 0.0f, 1.0f,
                        1.0f);
                drawVertices(width, height, slotTexture);
            } else {
                const float fillR = craftable ? 0.545f : 0.60f;
                const float fillG = craftable ? 0.545f : 0.30f;
                const float fillB = craftable ? 0.545f : 0.30f;
                addQuad(r.x, r.y, r.width, r.height, fillR, fillG, fillB, 1.0f, false);
                addQuad(r.x, r.y, r.width, s, 0.216f, 0.216f, 0.216f, 1.0f, false);
                addQuad(r.x, r.y, s, r.height, 0.216f, 0.216f, 0.216f, 1.0f, false);
                addQuad(r.x, r.y + r.height - s, r.width, s, 1.0f, 1.0f, 1.0f, 1.0f, false);
                addQuad(r.x + r.width - s, r.y, s, r.height, 1.0f, 1.0f, 1.0f, 1.0f, false);
            }
            const ItemStack icon = recipeOutputStack(recipe);

            flatIcon(r, 18.0f * s, icon);
            if (selected) {
                addQuad(r.x, r.y, r.width, 2.0f * s, 1.0f, 1.0f, 0.55f, 1.0f, false);
                addQuad(r.x, r.y + r.height - 2.0f * s, r.width, 2.0f * s, 1.0f, 1.0f, 0.55f, 1.0f,
                        false);
                addQuad(r.x, r.y, 2.0f * s, r.height, 1.0f, 1.0f, 0.55f, 1.0f, false);
                addQuad(r.x + r.width - 2.0f * s, r.y, 2.0f * s, r.height, 1.0f, 1.0f, 0.55f, 1.0f,
                        false);
            }
            if (hoverRecipe == index) {
                addQuad(r.x + s, r.y + s, r.width - 2.0f * s, r.height - 2.0f * s, 1.0f, 1.0f, 1.0f,
                        0.35f, false);
            }
        }

        if (recipes.empty()) {
            const char* message = "No recipes";
            const float messageWidth = textWidth(message, s);
            addText(layout.book.x + 73.5f * s - messageWidth * 0.5f, layout.book.y + 90.0f * s,
                    message, s, 0.45f, 0.45f, 0.45f, false);
        }

        if (pageCount > 1) {
            const auto arrowShape = [&](const Rect& r, bool forward, bool enabled) {
                const bool hovered = r.contains(cursorPixelX, cursorPixelY);
                const float shade = !enabled ? 0.62f : (hovered ? 0.05f : 0.25f);
                for (int i = 0; i < 6; ++i) {
                    const int step = forward ? 5 - i : i;
                    const float h = 3.0f + 2.0f * static_cast<float>(step);
                    addQuad(r.x + 2.0f * static_cast<float>(i) * s,
                            r.y + (r.height / s - h) * 0.5f * s, 2.0f * s, h * s, shade, shade,
                            shade, 1.0f, false);
                }
            };
            const auto pageButton = [&](const Rect& r, bool forward, bool enabled) {
                if (!enabled)
                    return; // hidden on the first / last page, like vanilla
                const bool hovered = r.contains(cursorPixelX, cursorPixelY);
                GLuint texture = 0;
                if (assets != nullptr) {
                    texture = forward ? (hovered && assets->pageForwardHighlighted != 0
                                             ? assets->pageForwardHighlighted
                                             : assets->pageForward)
                                      : (hovered && assets->pageBackwardHighlighted != 0
                                             ? assets->pageBackwardHighlighted
                                             : assets->pageBackward);
                }
                if (texture != 0) {
                    drawVertices(width, height, uiAtlas); // flush what is queued below it
                    addQuad(r.x, r.y, r.width, r.height, 1.0f, 1.0f, 1.0f, 1.0f, true, 0.0f, 0.0f,
                            1.0f, 1.0f);
                    drawVertices(width, height, texture);
                } else {
                    arrowShape(r, forward, true);
                }
            };
            pageButton(pageBackRect(layout), false, page > 0);
            pageButton(pageForwardRect(layout), true, page < pageCount - 1);
            const std::string label = std::to_string(page + 1) + "/" + std::to_string(pageCount);
            const float labelWidth = textWidth(label, s);
            addText(layout.book.x + 73.5f * s - labelWidth * 0.5f, layout.book.y + 150.5f * s,
                    label.c_str(), s, 1.0f, 1.0f, 1.0f, true);
        }
    }
    drawVertices(width, height, uiAtlas);

    // Items: block icons are isometric cubes built from the block atlas.
    vertices.clear();

    const auto drawItem = [&](const Rect& r, const ItemStack& stack) {
        if (stack.empty()) {
            return;
        }

        if (stack.isArmor()) {
            addArmorIcon(r.x, r.y, r.width, stack.armor, stack.durability,
                         stackHasEnchantments(stack));
        } else if (stack.isCraftItem()) {
            addCraftItemIcon(r.x, r.y, r.width, stack.craftItem, stack.durability);
        } else if (stack.isTool()) {
            addToolIcon(r.x, r.y, r.width, stack);
        } else {
            addBlockIcon(r.x, r.y, r.width, stack.type);
        }
    };
    for (int index = 0; index < static_cast<int>(Inventory::MainSlotCount); ++index) {
        drawItem(mainSlotRect(layout, index), inventory.slot(static_cast<std::size_t>(index)));
    }
    for (int column = 0; column < static_cast<int>(Inventory::HotbarSlotCount); ++column) {
        drawItem(hotbarSlotRect(layout, column),
                 inventory.slot(Inventory::MainSlotCount + static_cast<std::size_t>(column)));
    }
    if (!table) {
        for (int armor = 0; armor < static_cast<int>(ArmorSlotCount); ++armor) {
            drawItem(armorSlotRect(layout, armor),
                     inventory.equippedArmor(static_cast<ArmorSlot>(armor)));
        }
    }
    for (int row = 0; row < gridSize; ++row) {
        for (int column = 0; column < gridSize; ++column) {
            const int cell = row * gridSize + column;
            const Rect r = gridCellRect(layout, gridSize, row, column);
            const ItemStack& stack = craftingGrid[static_cast<std::size_t>(cell)];
            drawItem(r, stack);
            ItemStack ghost{};
            if (stack.empty() && recipeBook.selected >= 0 &&
                ghostIngredient(static_cast<CraftRecipeId>(recipeBook.selected), gridSize, cell,
                                ghost)) {
                iconAlpha = 0.55f;
                drawItem(r, ghost);
                iconAlpha = 1.0f;
                addQuad(r.x + s, r.y + s, r.width - 2.0f * s, r.height - 2.0f * s, 0.545f, 0.545f,
                        0.545f, 0.6f, false);
            }
        }
    }
    drawItem(outRect, output);
    drawVertices(width, height, uiAtlas);

    // Stack counts.
    vertices.clear();
    const auto drawCount = [&](const Rect& r, const ItemStack& stack) {
        if (!stack.empty() && shouldDisplayStackCount(stack.count)) {
            addStackCount(r.x, r.y, s, stack.count);
        }
    };
    for (int index = 0; index < static_cast<int>(Inventory::MainSlotCount); ++index) {
        drawCount(mainSlotRect(layout, index), inventory.slot(static_cast<std::size_t>(index)));
    }
    for (int column = 0; column < static_cast<int>(Inventory::HotbarSlotCount); ++column) {
        drawCount(hotbarSlotRect(layout, column),
                  inventory.slot(Inventory::MainSlotCount + static_cast<std::size_t>(column)));
    }
    for (int row = 0; row < gridSize; ++row) {
        for (int column = 0; column < gridSize; ++column) {
            drawCount(gridCellRect(layout, gridSize, row, column),
                      craftingGrid[static_cast<std::size_t>(row * gridSize + column)]);
        }
    }
    drawCount(outRect, output);
    drawVertices(width, height, uiAtlas);

    // Tooltip (only while the cursor is empty, like Minecraft).
    vertices.clear();
    ItemStack hovered{};
    if (hoverSlot >= 0)
        hovered = inventory.slot(static_cast<std::size_t>(hoverSlot));
    else if (hoverGrid >= 0)
        hovered = craftingGrid[static_cast<std::size_t>(hoverGrid)];
    else if (hoverOutput)
        hovered = output;
    std::string first;
    std::string second;
    bool showTooltip = false;
    if (carried.empty() && !hovered.empty()) {
        showTooltip = true;
        first = tooltipItemName(hovered);
        second = durabilityTooltip(hovered);
    } else if (carried.empty() && hoverRecipe >= 0) {
        const CraftRecipeId id = recipes[static_cast<std::size_t>(hoverRecipe)];
        const CraftRecipe& hoveredRecipe = craftRecipeDefinition(id);
        showTooltip = true;
        // like Minecraft: the name of the item, then what is needed
        first = tooltipItemName(recipeOutputStack(hoveredRecipe));
        if (!recipeIsCraftable(inventory, id, gridSize)) {
            second = craftRecipeFitsGrid(id, gridSize) ? "Missing items" : "Needs 3x3 grid";
        }
    } else if (carried.empty() && hoverTab >= 0) {
        showTooltip = true;
        first = recipeTabName(hoverTab);
    } else if (carried.empty() && hoverFilter) {
        showTooltip = true;
        first = recipeBook.craftableOnly ? "Showing craftable recipes" : "Showing all recipes";
    }
    if (showTooltip) {
        const float lineAdvance = 10.0f * s;
        const float tooltipTextWidth = std::max(textWidth(first, s), textWidth(second, s));
        const float boxWidth = tooltipTextWidth + 8.0f * s;
        const float boxHeight =
            static_cast<float>(1 + tooltipLineCount(second)) * lineAdvance + 4.0f * s;
        const float boxX = std::clamp(cursorPixelX + 6.0f * s, 2.0f,
                                      std::max(2.0f, static_cast<float>(width) - boxWidth - 2.0f));
        const float boxY =
            std::clamp(cursorPixelY - 6.0f * s - boxHeight, 2.0f,
                       std::max(2.0f, static_cast<float>(height) - boxHeight - 2.0f));
        addQuad(boxX - s, boxY - s, boxWidth + 2.0f * s, boxHeight + 2.0f * s, 0.063f, 0.0f, 0.063f,
                0.94f, false);
        addQuad(boxX, boxY, boxWidth, boxHeight, 0.16f, 0.0f, 0.39f, 0.94f, false);
        addQuad(boxX + s, boxY + s, boxWidth - 2.0f * s, boxHeight - 2.0f * s, 0.063f, 0.0f, 0.063f,
                0.94f, false);
        addText(boxX + 4.0f * s, boxY + 3.0f * s, first.c_str(), s);
        if (!second.empty()) {
            addText(boxX + 4.0f * s, boxY + 3.0f * s + lineAdvance, second.c_str(), s, 0.67f, 0.67f,
                    0.67f);
        }
    }
    drawVertices(width, height, uiAtlas);

    // Carried stack follows the cursor.
    if (!carried.empty()) {
        const Rect hand{cursorPixelX - slotBox * 0.5f, cursorPixelY - slotBox * 0.5f, slotBox,
                        slotBox};
        vertices.clear();
        drawItem(hand, carried);
        drawVertices(width, height, uiAtlas);
        vertices.clear();
        drawCount(hand, carried);
        drawVertices(width, height, uiAtlas);
    }
    drawStatusEffects(width, height, true, effects, uiAtlas, layout.panel.x + layout.panel.width,
                      layout.panel.y, layout.s);
}

namespace {

// "3:00" style time, like vanilla's effect duration text.
std::string formatEffectTime(float seconds) {
    const int total = std::max(0, static_cast<int>(std::ceil(seconds)));
    const int secs = total % 60;
    return std::to_string(total / 60) + ":" + (secs < 10 ? "0" : "") + std::to_string(secs);
}

// Vanilla: the HUD icon starts flickering during the last 10 seconds.
float effectBlinkAlpha(float seconds) {
    const float ticks = seconds * 20.0f;
    if (ticks > 200.0f)
        return 1.0f;
    const float k = static_cast<float>(10 - static_cast<int>(ticks / 20.0f));
    float alpha = std::clamp(ticks / 10.0f / 5.0f * 0.5f, 0.0f, 0.5f);
    alpha += std::cos(ticks * 3.14159265f / 5.0f) * std::clamp(k / 10.0f * 0.25f, 0.0f, 0.25f);
    return std::clamp(alpha, 0.0f, 1.0f);
}

// Stretches a small bordered texture (corners stay sharp) over any size.
void appendNineSlice(std::vector<float>& out, float x, float y, float w, float h, float border,
                     float borderUv) {
    const float xs[4] = {x, x + border, x + w - border, x + w};
    const float ys[4] = {y, y + border, y + h - border, y + h};
    const float us[4] = {0.0f, borderUv, 1.0f - borderUv, 1.0f};
    for (int row = 0; row < 3; ++row) {
        for (int col = 0; col < 3; ++col) {
            appendQuad(out, xs[col], ys[row], xs[col + 1] - xs[col], ys[row + 1] - ys[row], 1.0f,
                       1.0f, 1.0f, 1.0f, true, us[col], us[row], us[col + 1], us[row + 1]);
        }
    }
}

GLuint effectIcon(const UiAssets& assets, EffectType type) {
    switch (type) {
    case EffectType::Speed:
        return assets.speedEffectIcon;
    case EffectType::FireResistance:
        return assets.fireResistanceEffectIcon;
    case EffectType::NightVision:
        return assets.nightVisionEffectIcon;
    case EffectType::Regeneration:
        return assets.regenerationEffectIcon;
    case EffectType::WaterBreathing:
        return assets.waterBreathingEffectIcon;
    case EffectType::JumpBoost:
        return assets.jumpBoostEffectIcon;
    case EffectType::Hunger:
        return assets.hungerEffectIcon;
    case EffectType::Poison:
        return assets.poisonEffectIcon;
    case EffectType::Nausea:
        return assets.nauseaEffectIcon;
    case EffectType::Absorption:
        return assets.absorptionEffectIcon;
    case EffectType::Slowness:
        return assets.slownessEffectIcon;
    case EffectType::Weakness:
        return assets.weaknessEffectIcon;
    case EffectType::Invisibility:
        return assets.invisibilityEffectIcon;
    case EffectType::DolphinsGrace:
        return assets.dolphinsGraceEffectIcon;
    case EffectType::SlowFalling:
        return assets.slowFallingEffectIcon; // REDSTONE_SLOW_FALLING
    case EffectType::Strength:
        return assets.strengthEffectIcon; // REDSTONE_STRENGTH_POTION
    default:
        return 0;
    }
}

// Level shown after the name, like vanilla ("Speed II").
std::string effectLevelSuffix(int amplifier) {
    static const char* const numerals[] = {"",    " II",  " III",  " IV", " V",
                                           " VI", " VII", " VIII", " IX", " X"};
    return (amplifier >= 0 && amplifier < 10) ? numerals[amplifier]
                                              : " " + std::to_string(amplifier + 1);
}

// false = vanilla (HUD shows only the icon; the time is in the inventory screen).
// true  = also draw the remaining time under each HUD icon.
constexpr bool ShowTimeUnderHudIcons = false;
// Border of the background texture in source pixels (24x24 texture).
constexpr float EffectBackgroundBorder = 3.0f;
constexpr float EffectBackgroundSize = 24.0f;

} // namespace

void InventoryUI::drawStatusEffects(int width, int height, bool inventoryOpen,
                                    const StatusEffects& statusEffects, GLuint uiAtlas,
                                    float panelRight, float panelTop, float panelScale) {
    if (assets == nullptr || width <= 0 || height <= 0)
        return;
    struct EffectEntry {
        std::string name;
        GLuint icon;
        float seconds;
        bool beneficial;
    };
    std::array<EffectEntry, StatusEffects::TypeCount> effects{};
    int count = 0;
    for (std::size_t i = 0; i < StatusEffects::TypeCount; ++i) {
        const EffectType type = static_cast<EffectType>(i);
        if (!statusEffects.active(type))
            continue;
        effects[static_cast<std::size_t>(count++)] = {
            std::string(effectInfo(type).name) + effectLevelSuffix(statusEffects.amplifier(type)),
            effectIcon(*assets, type), statusEffects.secondsLeft(type),
            effectInfo(type).beneficial};
    }
    if (count == 0)
        return;
    const GLuint background =
        assets->effectBackground != 0 ? assets->effectBackground : assets->effectBackgroundAmbient;

    const auto drawIcon = [&](GLuint icon, float x, float y, float size, float alpha) {
        if (icon == 0)
            return;
        std::vector<float> quad;
        appendQuad(quad, x, y, size, size, 1.0f, 1.0f, 1.0f, alpha, true, 0.0f, 0.0f, 1.0f, 1.0f);
        flush(quad, icon, width, height);
    };

    if (!inventoryOpen) {
        // ---- In-game HUD: 24x24 boxes, top-right, one row growing to the left ----
        const float unit = static_cast<float>(gameHotbarSlotSize(width, height)) / 18.0f;
        const float box = 24.0f * unit;
        const float step = 25.0f * unit;
        int rowCount[2] = {0, 0}; // helpful effects on the top row, harmful ones below
        for (int index = 0; index < count; ++index) {
            const EffectEntry& effect = effects[static_cast<std::size_t>(index)];
            const int row = effect.beneficial ? 0 : 1;
            const float x = static_cast<float>(width) - step * static_cast<float>(++rowCount[row]);
            const float y = unit * (1.0f + 26.0f * static_cast<float>(row));
            const float alpha = effectBlinkAlpha(effect.seconds);
            if (background != 0) {
                std::vector<float> quad;
                appendQuad(quad, x, y, box, box, 1.0f, 1.0f, 1.0f, alpha, true, 0.0f, 0.0f, 1.0f,
                           1.0f);
                flush(quad, background, width, height);
            } else {
                vertices.clear();
                addQuad(x, y, box, box, 0.12f, 0.12f, 0.12f, 0.88f * alpha, false);
                drawVertices(width, height, uiAtlas);
            }
            drawIcon(effect.icon, x + 3.0f * unit, y + 3.0f * unit, 18.0f * unit, alpha);
            if (ShowTimeUnderHudIcons) {
                const std::string time = formatEffectTime(effect.seconds);
                vertices.clear();
                addText(x + (box - textWidth(time, unit)) * 0.5f, y + box + unit, time.c_str(),
                        unit, 1.0f, 1.0f, 1.0f, true);
                drawVertices(width, height, uiAtlas);
            }
        }
        return;
    }

    // ---- Inventory screen: list to the right of the panel (like vanilla) ----
    // 120x32 rows with name + time when there is room, else 32x32 icon-only boxes.
    const float s = std::max(1.0f, panelScale);
    const float x = panelRight + 2.0f * s;
    const float space = static_cast<float>(width) - x;
    if (space < 32.0f * s)
        return;
    const bool wide = space >= 120.0f * s;
    const float rowWidth = (wide ? 120.0f : 32.0f) * s;
    const float rowHeight = 32.0f * s;
    float step = 33.0f * s;
    if (count > 5)
        step = 132.0f * s / static_cast<float>(count - 1);
    for (int index = 0; index < count; ++index) {
        const EffectEntry& effect = effects[static_cast<std::size_t>(index)];
        const float y = panelTop + static_cast<float>(index) * step;
        if (background != 0) {
            std::vector<float> row;
            appendNineSlice(row, x, y, rowWidth, rowHeight, EffectBackgroundBorder * s,
                            EffectBackgroundBorder / EffectBackgroundSize);
            flush(row, background, width, height);
        } else {
            vertices.clear();
            addQuad(x, y, rowWidth, rowHeight, 0.12f, 0.12f, 0.12f, 0.88f, false);
            drawVertices(width, height, uiAtlas);
        }
        drawIcon(effect.icon, x + (wide ? 6.0f : 7.0f) * s, y + 7.0f * s, 18.0f * s, 1.0f);
        if (!wide)
            continue;
        std::string name = effect.name;
        const float maxTextWidth = rowWidth - 32.0f * s;
        while (name.size() > 1 && textWidth(name, s) > maxTextWidth)
            name.pop_back();
        const std::string time = formatEffectTime(effect.seconds);
        vertices.clear();
        addText(x + 28.0f * s, y + 6.0f * s, name.c_str(), s, 1.0f, 1.0f, 1.0f, true);
        addText(x + 28.0f * s, y + 16.0f * s, time.c_str(), s, 0.498f, 0.498f, 0.498f, true);
        drawVertices(width, height, uiAtlas);
    }
}

int InventoryUI::furnaceSlotAt(int width, int height, double cursorX, double cursorY) const {
    if (width <= 0 || height <= 0)
        return -1;
    const Layout layout = makeLayout(width, height, false);
    const float x = static_cast<float>(cursorX);
    const float y = static_cast<float>(cursorY);
    for (int index = 0; index < 3; ++index) {
        if (nautilusMode) {
            // The nautilus screen: 0 = saddle slot, 1 = armor slot, nothing else.
            if (index < 2 &&
                guiRect(layout, 7.0f, index == 0 ? 17.0f : 35.0f, 18.0f, 18.0f).contains(x, y)) {
                return index;
            }
            continue;
        }
        if (furnaceSlotRect(layout, index).contains(x, y))
            return index;
    }
    return -1;
}

void InventoryUI::drawSurvivalHud(int width, int height, const SurvivalStats& survival,
                                  int armorPoints, GLuint uiAtlas) {
    if (width <= 0 || height <= 0)
        return;
    const int size = gameHotbarSlotSize(width, height);
    const float unit = std::max(1.0f, std::floor(static_cast<float>(size) / 18.0f));
    // Vanilla: everything lines up with the 182-unit-wide hotbar texture.
    const float hotbarWidth = 182.0f * unit;
    const float left = std::floor((static_cast<float>(width) - hotbarWidth) * 0.5f);
    const float hotY = hotbarY(height, size, false);
    const float iconSize = 9.0f * unit;
    const float iconGap = -unit; // vanilla icons overlap by one unit
    const float rowWidth = 10.0f * iconSize + 9.0f * iconGap;
    const float healthX = left;
    const float foodX = left + hotbarWidth - rowWidth;
    const float rowY = hotY - 19.0f * unit;
    const float armorY = rowY - iconSize - unit;
    const float armorRowY =
        armorY - (survival.absorption() > 0.0f ? iconSize + unit : 0.0f); // ABSORPTION
    constexpr float White = 1.0f;

    const auto drawBar = [&](float x, float y, float value, GLuint fullTexture, GLuint halfTexture,
                             GLuint emptyTexture, const std::array<GLuint, 3>& outlineTextures,
                             float fullRed, float fullGreen, float fullBlue,
                             GLuint blinkingFull = 0, GLuint blinkingHalf = 0,
                             bool reversed = false, const std::array<float, 10>* yOffsets = nullptr,
                             bool skipEmpty = false) {
        // HUD_STYLE: dark container under every icon (vanilla), white ring only on a flash.
        constexpr bool HudAlwaysWhiteOutline = false;
        for (std::vector<float>& batch : hudIconVertices)
            batch.clear();
        for (std::vector<float>& batch : hudOutlineVertices)
            batch.clear();
        hudFallbackVertices.clear();
        std::vector<float> containerVertices;
        const float clamped = std::clamp(value, 0.0f, 20.0f);
        const bool blinking = survival.hurtFlash() > 0.0f &&
                              (static_cast<int>(survival.hurtFlash() * 10.0f) % 2 == 0);
        for (int index = 0; index < 10; ++index) {
            const float remaining = clamped - static_cast<float>(index * 2);
            int kind = remaining >= 2.0f ? 0 : (remaining >= 1.0f ? 1 : 2);
            GLuint texture = kind == 0 ? fullTexture : kind == 1 ? halfTexture : emptyTexture;
            if (blinking && kind == 0 && blinkingFull != 0)
                texture = blinkingFull;
            if (blinking && kind == 1 && blinkingHalf != 0)
                texture = blinkingHalf;
            // The vanilla icons are already coloured: no tint.
            const float iconX =
                x + static_cast<float>(reversed ? 9 - index : index) * (iconSize + iconGap);
            const float iconY =
                y + (yOffsets != nullptr ? (*yOffsets)[static_cast<std::size_t>(index)] : 0.0f);
            if ((HudAlwaysWhiteOutline || blinking) &&
                outlineTextures[static_cast<std::size_t>(kind)] != 0) {
                appendQuad(hudOutlineVertices[static_cast<std::size_t>(kind)], iconX - unit,
                           iconY - unit, iconSize + 2.0f * unit, iconSize + 2.0f * unit, 1.0f, 1.0f,
                           1.0f, 1.0f, true, 0.0f, 0.0f, 1.0f, 1.0f);
            }
            if (emptyTexture != 0 && !(skipEmpty && kind == 2)) {
                appendQuad(containerVertices, iconX, iconY, iconSize, iconSize, 1.0f, 1.0f, 1.0f,
                           1.0f, true, 0.0f, 0.0f, 1.0f, 1.0f);
            }
            if (kind == 2 && (emptyTexture != 0 || skipEmpty))
                continue; // the container is the icon
            if (texture != 0) {
                appendQuad(hudIconVertices[static_cast<std::size_t>(kind)], iconX, iconY, iconSize,
                           iconSize, 1.0f, 1.0f, 1.0f, 1.0f, true, 0.0f, 0.0f, 1.0f, 1.0f);
            } else {
                appendQuad(hudFallbackVertices, iconX, iconY, iconSize, iconSize,
                           kind == 2 ? 0.2f : fullRed, kind == 2 ? 0.2f : fullGreen,
                           kind == 2 ? 0.2f : fullBlue, 1.0f, false, 0.0f, 0.0f, 1.0f, 1.0f);
            }
        }
        const std::array<GLuint, 3> baseTextures{{fullTexture, halfTexture, emptyTexture}};
        if (emptyTexture != 0)
            flush(containerVertices, emptyTexture, width, height);
        for (std::size_t kind = 0; kind < hudOutlineVertices.size(); ++kind) {
            if (outlineTextures[kind] != 0) {
                flush(hudOutlineVertices[kind], outlineTextures[kind], width, height);
            }
        }
        for (std::size_t kind = 0; kind < hudIconVertices.size(); ++kind) {
            GLuint texture = baseTextures[kind];
            if (blinking && kind == 0 && blinkingFull != 0)
                texture = blinkingFull;
            if (blinking && kind == 1 && blinkingHalf != 0)
                texture = blinkingHalf;
            if (texture != 0)
                flush(hudIconVertices[kind], texture, width, height);
        }
        if (!hudFallbackVertices.empty()) {
            flush(hudFallbackVertices, uiAtlas, width, height);
        }
    };

    // ---- experience bar, level number and crosshair ----
    if (assets != nullptr) {
        const float barX = left;
        const float barY = hotY - 9.0f * unit;
        if (assets->experienceBackground != 0) {
            std::vector<float> back;
            appendQuad(back, barX, barY, 182.0f * unit, 5.0f * unit, 1.0f, 1.0f, 1.0f, 1.0f, true,
                       0.0f, 0.0f, 1.0f, 1.0f);
            flush(back, assets->experienceBackground, width, height);
        }
        const int filled = static_cast<int>(survival.experienceProgress() * 182.0f);
        if (assets->experienceProgress != 0 && filled > 0) {
            std::vector<float> bar;
            appendQuad(bar, barX, barY, static_cast<float>(filled) * unit, 5.0f * unit, 1.0f, 1.0f,
                       1.0f, 1.0f, true, 0.0f, 0.0f, static_cast<float>(filled) / 182.0f, 1.0f);
            flush(bar, assets->experienceProgress, width, height);
        }
        if (survival.experienceLevel() > 0 && assets->hasFont()) {
            const std::string levelText = std::to_string(survival.experienceLevel());
            const float textX =
                std::floor((static_cast<float>(width) - textWidth(levelText, unit)) * 0.5f);
            const float textY = hotY - 15.0f * unit;
            const float offsets[4][2] = {{1.0f, 0.0f}, {-1.0f, 0.0f}, {0.0f, 1.0f}, {0.0f, -1.0f}};
            for (const auto& offset : offsets) {
                addText(textX + offset[0] * unit, textY + offset[1] * unit, levelText.c_str(), unit,
                        0.0f, 0.0f, 0.0f, false);
            }
            addText(textX, textY, levelText.c_str(), unit, 0.5f, 1.0f, 0.125f, false);
            drawVertices(width, height, uiAtlas);
        }
        if (assets->crosshair != 0) {
            const float crossSize = 15.0f * unit;
            std::vector<float> cross;
            appendQuad(cross, std::floor((static_cast<float>(width) - crossSize) * 0.5f),
                       std::floor((static_cast<float>(height) - crossSize) * 0.5f), crossSize,
                       crossSize, 1.0f, 1.0f, 1.0f, 1.0f, true, 0.0f, 0.0f, 1.0f, 1.0f);
            flush(cross, assets->crosshair, width, height);
        }
    }

    // HUD_STYLE: vanilla animations on a 20 ticks per second clock.
    const long long hudTick = static_cast<long long>(
        std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count() *
        20.0);
    const auto hudRandom = [](long long tick, int index) { // 0, 1 or 2
        std::uint32_t h = static_cast<std::uint32_t>(tick) * 2654435761U +
                          static_cast<std::uint32_t>(index) * 40503U + 12345U;
        h ^= h >> 15U;
        h *= 0x2c1b3c6dU;
        h ^= h >> 12U;
        return static_cast<int>(h % 3U);
    };
    std::array<float, 10> heartOffsets{};
    std::array<float, 10> foodOffsets{};
    const bool lowHealth = survival.health() <= 4.0f;
    const bool regenerating =
        survival.hunger() >= 18.0f && survival.health() < SurvivalStats::MaximumHealth;
    const int regenerationIcon = static_cast<int>(hudTick % 25);
    const bool hungerShake = survival.saturation() <= 0.0f &&
                             hudTick % (static_cast<long long>(survival.hunger()) * 3 + 1) == 0;
    for (int i = 0; i < 10; ++i) {
        const std::size_t at = static_cast<std::size_t>(i);
        if (lowHealth)
            heartOffsets[at] += static_cast<float>(hudRandom(hudTick, i) % 2) * unit;
        if (regenerating && i == regenerationIcon)
            heartOffsets[at] -= 2.0f * unit;
        if (hungerShake)
            foodOffsets[at] = static_cast<float>(hudRandom(hudTick, i + 17) - 1) * unit;
    }
    drawBar(healthX, rowY, survival.health(), assets == nullptr ? 0 : assets->heartFull,
            assets == nullptr ? 0 : assets->heartHalf, assets == nullptr ? 0 : assets->heartEmpty,
            assets == nullptr ? std::array<GLuint, 3>{} : assets->heartOutlines, 0.78f, 0.55f,
            0.60f, assets == nullptr ? 0 : assets->heartFullBlinking,
            assets == nullptr ? 0 : assets->heartHalfBlinking, false, &heartOffsets);
    if (survival.absorption() > 0.0f) { // ABSORPTION: golden hearts above the health row
        drawBar(healthX, armorY, survival.absorption(),
                assets == nullptr ? 0 : assets->absorptionHeartFull,
                assets == nullptr ? 0 : assets->absorptionHeartHalf,
                assets == nullptr ? 0 : assets->heartEmpty, std::array<GLuint, 3>{}, 0.95f, 0.78f,
                0.10f, 0, 0, false, nullptr, true);
    }
    drawBar(foodX, rowY, survival.hunger(), assets == nullptr ? 0 : assets->hungerFull,
            assets == nullptr ? 0 : assets->hungerHalf, assets == nullptr ? 0 : assets->hungerEmpty,
            assets == nullptr ? std::array<GLuint, 3>{} : assets->hungerOutlines, 0.76f, 0.69f,
            0.54f, 0, 0, true, &foodOffsets);
    // AIR_BUBBLES: breath meter right above the hunger bar, drawn right to left (vanilla).
    if (assets != nullptr && assets->airFull != 0 &&
        (survival.headSubmerged() || survival.airSupply() < SurvivalStats::MaximumAir)) {
        const float maxAir = SurvivalStats::MaximumAir;
        const float air = survival.airSupply();
        const int full =
            std::clamp(static_cast<int>(std::ceil((air - 2.0f) * 10.0f / maxAir)), 0, 10);
        const int total = std::clamp(static_cast<int>(std::ceil(air * 10.0f / maxAir)), 0, 10);
        std::vector<float> fullBubbles;
        std::vector<float> burstingBubbles;
        std::vector<float> emptyBubbles;
        for (int i = 0; i < 10; ++i) {
            const float iconX = foodX + static_cast<float>(9 - i) * (iconSize + iconGap);
            std::vector<float>& target =
                i < full ? fullBubbles : (i < total ? burstingBubbles : emptyBubbles);
            appendQuad(target, iconX, armorY, iconSize, iconSize, 1.0f, 1.0f, 1.0f, 1.0f, true,
                       0.0f, 0.0f, 1.0f, 1.0f);
        }
        if (assets->airEmpty != 0 && !emptyBubbles.empty()) {
            flush(emptyBubbles, assets->airEmpty, width, height);
        }
        if (assets->airBursting != 0 && !burstingBubbles.empty()) {
            flush(burstingBubbles, assets->airBursting, width, height);
        }
        if (!fullBubbles.empty())
            flush(fullBubbles, assets->airFull, width, height);
    }
    if (armorPoints > 0) {
        drawBar(healthX, armorRowY, static_cast<float>(std::clamp(armorPoints, 0, 20)),
                assets == nullptr ? 0 : assets->armorFull,
                assets == nullptr ? 0 : assets->armorHalf,
                assets == nullptr ? 0 : assets->armorEmpty, std::array<GLuint, 3>{}, White, White,
                White);
    }
}

void InventoryUI::drawFurnace(int width, int height, const Inventory& inventory,
                              const ItemStack& carried, double cursorX, double cursorY,
                              const FurnaceState& furnace, Block furnaceBlock, GLuint atlas,
                              GLuint uiAtlas) {
    if (width <= 0 || height <= 0 || program == 0)
        return;
    blockAtlas = atlas;
    uiTextureAtlas = uiAtlas;
    iconAlpha = 1.0f;
    vertices.clear();
    blockVertices.clear();

    const Layout layout = makeLayout(width, height, false);
    const float s = layout.s;
    const float slotBox = 18.0f * s;
    const Block baseFurnace = unlitFurnaceBlock(furnaceBlock);
    const float cursorPixelX = static_cast<float>(cursorX);
    const float cursorPixelY = static_cast<float>(cursorY);
    const int hoverSlot = slotAt(width, height, cursorX, cursorY, true, false);
    const int hoverFurnace = furnaceSlotAt(width, height, cursorX, cursorY);
    const UiBackground* furnacePanel = assets == nullptr                    ? nullptr
                                       : baseFurnace == Block::BlastFurnace ? &assets->blastFurnace
                                       : baseFurnace == Block::Smoker       ? &assets->smoker
                                                                            : &assets->furnace;
    const bool hasPanel = furnacePanel != nullptr && furnacePanel->valid();

    addQuad(0.0f, 0.0f, static_cast<float>(width), static_cast<float>(height), 0.06f, 0.06f, 0.06f,
            0.72f, false);
    if (hasPanel) {
        const UiBackground& background = *furnacePanel;
        drawVertices(width, height, uiAtlas);
        addQuad(layout.panel.x, layout.panel.y, layout.panel.width, layout.panel.height, 1.0f, 1.0f,
                1.0f, 1.0f, true, background.u0, background.v0, background.u1, background.v1);
        drawVertices(width, height, background.texture);
    } else {
        addPanel(layout.panel.x, layout.panel.y, layout.panel.width, layout.panel.height, s);
        for (int index = 0; index < static_cast<int>(Inventory::MainSlotCount); ++index) {
            const Rect r = mainSlotRect(layout, index);
            addInsetSlot(r.x, r.y, slotBox);
        }
        for (int column = 0; column < static_cast<int>(Inventory::HotbarSlotCount); ++column) {
            const Rect r = hotbarSlotRect(layout, column);
            addInsetSlot(r.x, r.y, slotBox);
        }
        for (int index = 0; index < 3; ++index) {
            const Rect r = furnaceSlotRect(layout, index);
            addInsetSlot(r.x, r.y, slotBox);
        }
    }

    const float titleR = 0.25f;
    const std::string title = baseFurnace == Block::BlastFurnace ? "Blast Furnace"
                              : baseFurnace == Block::Smoker     ? "Smoker"
                                                                 : "Furnace";
    addText(layout.panel.x + (layout.panel.width - textWidth(title, s)) * 0.5f,
            layout.panel.y + 6.0f * s, title.c_str(), s, titleR, titleR, titleR, false);
    addText(layout.panel.x + 8.0f * s, layout.panel.y + 72.0f * s, "Inventory", s, titleR, titleR,
            titleR, false);

    if (hoverSlot >= 0) {
        const Rect r =
            hoverSlot < static_cast<int>(Inventory::MainSlotCount)
                ? mainSlotRect(layout, hoverSlot)
                : hotbarSlotRect(layout, hoverSlot - static_cast<int>(Inventory::MainSlotCount));
        addSlotHover(r.x, r.y, slotBox);
    }
    if (hoverFurnace >= 0) {
        const Rect r = furnaceSlotRect(layout, hoverFurnace);
        addSlotHover(r.x, r.y, slotBox);
    }
    drawVertices(width, height, uiAtlas);

    // Flame (fuel left) and arrow (cook progress): the textures are revealed gradually,
    // the flame from the bottom up, the arrow from left to right, like vanilla.
    const Rect flame = furnaceFlameRect(layout);
    const Rect arrow = furnaceArrowRect(layout);
    const float burnFraction =
        (furnace.burnTotal > 0.0f && furnace.burnRemaining > 0.0f)
            ? std::clamp(furnace.burnRemaining / furnace.burnTotal, 0.0f, 1.0f)
            : 0.0f;
    const float cookFraction =
        std::clamp(furnace.cookProgress / furnaceSmeltingSeconds(baseFurnace), 0.0f, 1.0f);
    if (burnFraction > 0.0f) {
        const int rows = std::clamp(static_cast<int>(std::ceil(burnFraction * 13.0f)) + 1, 1, 14);
        const float top = static_cast<float>(14 - rows);
        if (assets != nullptr && assets->litProgress != 0) {
            addQuad(flame.x, flame.y + top * s, flame.width, static_cast<float>(rows) * s, 1.0f,
                    1.0f, 1.0f, 1.0f, true, 0.0f, top / 14.0f, 1.0f, 1.0f);
            drawVertices(width, height, assets->litProgress);
        } else {
            addQuad(flame.x, flame.y + top * s, flame.width, static_cast<float>(rows) * s, 1.0f,
                    0.55f, 0.1f, 1.0f, false);
            drawVertices(width, height, uiAtlas);
        }
    }
    if (cookFraction > 0.0f) {
        const int columns = std::clamp(static_cast<int>(std::ceil(cookFraction * 24.0f)), 1, 24);
        if (assets != nullptr && assets->burnProgress != 0) {
            addQuad(arrow.x, arrow.y, static_cast<float>(columns) * s, arrow.height, 1.0f, 1.0f,
                    1.0f, 1.0f, true, 0.0f, 0.0f, static_cast<float>(columns) / 24.0f, 1.0f);
            drawVertices(width, height, assets->burnProgress);
        } else {
            addQuad(arrow.x, arrow.y, static_cast<float>(columns) * s, arrow.height, 1.0f, 1.0f,
                    1.0f, 1.0f, false);
            drawVertices(width, height, uiAtlas);
        }
    }

    // Items.
    vertices.clear();
    const auto drawItem = [&](const Rect& r, const ItemStack& stack) {
        if (stack.empty())
            return;
        const float pad = 1.0f * s;
        const float size = r.width - 2.0f * pad;
        if (stack.isTool())
            addToolIcon(r.x + pad, r.y + pad, size, stack);
        else if (stack.isArmor())
            addArmorIcon(r.x + pad, r.y + pad, size, stack.armor, stack.durability,
                         stackHasEnchantments(stack));
        else if (stack.isCraftItem())
            addCraftItemIcon(r.x + pad, r.y + pad, size, stack.craftItem, stack.durability);
        else
            addBlockIcon(r.x + pad, r.y + pad, size, stack.type);
    };
    for (int index = 0; index < static_cast<int>(Inventory::MainSlotCount); ++index) {
        drawItem(mainSlotRect(layout, index), inventory.slot(static_cast<std::size_t>(index)));
    }
    for (int column = 0; column < static_cast<int>(Inventory::HotbarSlotCount); ++column) {
        drawItem(hotbarSlotRect(layout, column),
                 inventory.slot(Inventory::MainSlotCount + static_cast<std::size_t>(column)));
    }
    drawItem(furnaceSlotRect(layout, 0), furnace.input);
    drawItem(furnaceSlotRect(layout, 1), furnace.fuel);
    drawItem(furnaceSlotRect(layout, 2), furnace.output);
    drawVertices(width, height, uiAtlas);

    // Stack counts.
    vertices.clear();
    const auto drawCount = [&](const Rect& r, const ItemStack& stack) {
        if (!stack.empty() && shouldDisplayStackCount(stack.count)) {
            addStackCount(r.x, r.y, s, stack.count);
        }
    };
    for (int index = 0; index < static_cast<int>(Inventory::MainSlotCount); ++index) {
        drawCount(mainSlotRect(layout, index), inventory.slot(static_cast<std::size_t>(index)));
    }
    for (int column = 0; column < static_cast<int>(Inventory::HotbarSlotCount); ++column) {
        drawCount(hotbarSlotRect(layout, column),
                  inventory.slot(Inventory::MainSlotCount + static_cast<std::size_t>(column)));
    }
    drawCount(furnaceSlotRect(layout, 0), furnace.input);
    drawCount(furnaceSlotRect(layout, 1), furnace.fuel);
    drawCount(furnaceSlotRect(layout, 2), furnace.output);
    drawVertices(width, height, uiAtlas);

    // Tooltip (only while the cursor is empty).
    vertices.clear();
    ItemStack hovered{};
    if (hoverSlot >= 0)
        hovered = inventory.slot(static_cast<std::size_t>(hoverSlot));
    else if (hoverFurnace == 0)
        hovered = furnace.input;
    else if (hoverFurnace == 1)
        hovered = furnace.fuel;
    else if (hoverFurnace == 2)
        hovered = furnace.output;
    if (carried.empty() && !hovered.empty()) {
        std::string first = tooltipItemName(hovered);
        std::string second;
        second = durabilityTooltip(hovered);
        const float lineAdvance = 10.0f * s;
        const float tooltipTextWidth = std::max(textWidth(first, s), textWidth(second, s));
        const float boxWidth = tooltipTextWidth + 8.0f * s;
        const float boxHeight =
            static_cast<float>(1 + tooltipLineCount(second)) * lineAdvance + 4.0f * s;
        const float boxX = std::clamp(cursorPixelX + 6.0f * s, 2.0f,
                                      std::max(2.0f, static_cast<float>(width) - boxWidth - 2.0f));
        const float boxY =
            std::clamp(cursorPixelY - 6.0f * s - boxHeight, 2.0f,
                       std::max(2.0f, static_cast<float>(height) - boxHeight - 2.0f));
        addQuad(boxX - s, boxY - s, boxWidth + 2.0f * s, boxHeight + 2.0f * s, 0.063f, 0.0f, 0.063f,
                0.94f, false);
        addQuad(boxX, boxY, boxWidth, boxHeight, 0.16f, 0.0f, 0.39f, 0.94f, false);
        addQuad(boxX + s, boxY + s, boxWidth - 2.0f * s, boxHeight - 2.0f * s, 0.063f, 0.0f, 0.063f,
                0.94f, false);
        addText(boxX + 4.0f * s, boxY + 3.0f * s, first.c_str(), s);
        if (!second.empty()) {
            addText(boxX + 4.0f * s, boxY + 3.0f * s + lineAdvance, second.c_str(), s, 0.67f, 0.67f,
                    0.67f);
        }
    }
    drawVertices(width, height, uiAtlas);

    // Carried stack follows the cursor.
    if (!carried.empty()) {
        const Rect hand{cursorPixelX - slotBox * 0.5f, cursorPixelY - slotBox * 0.5f, slotBox,
                        slotBox};
        vertices.clear();
        drawItem(hand, carried);
        drawVertices(width, height, uiAtlas);
        vertices.clear();
        drawCount(hand, carried);
        drawVertices(width, height, uiAtlas);
    }
}

int InventoryUI::chestSlotAt(int width, int height, double cursorX, double cursorY) const {
    if (width <= 0 || height <= 0)
        return -1;
    if (hopperMode)
        return hopperSlotAt(width, height, cursorX, cursorY); // HOPPER_UI
    const Layout layout = makeLayout(width, height, false);
    const float x = static_cast<float>(cursorX);
    const float y = static_cast<float>(cursorY);
    for (int index = 0; index < static_cast<int>(ChestSlotCount); ++index) {
        if (chestSlotRect(layout, index).contains(x, y))
            return index;
    }
    return -1;
}

int InventoryUI::brewingStandSlotAt(int width, int height, double cursorX, double cursorY) const {
    if (width <= 0 || height <= 0)
        return -1;
    const Layout layout = makeLayout(width, height, false);
    const float x = static_cast<float>(cursorX);
    const float y = static_cast<float>(cursorY);
    for (int index = 0; index < 5; ++index) {
        if (brewingStandSlotRect(layout, index).contains(x, y))
            return index;
    }
    return -1;
}

void InventoryUI::drawBrewingStand(int width, int height, const Inventory& inventory,
                                   const ItemStack& carried, double cursorX, double cursorY,
                                   const ChestState& state, float brewProgress, GLuint atlas,
                                   GLuint uiAtlas) {
    if (width <= 0 || height <= 0 || program == 0)
        return;
    blockAtlas = atlas;
    uiTextureAtlas = uiAtlas;
    iconAlpha = 1.0f;
    vertices.clear();
    blockVertices.clear();

    const Layout layout = makeLayout(width, height, false);
    const float s = layout.s;
    const float slotBox = 18.0f * s;
    const float cursorPixelX = static_cast<float>(cursorX);
    const float cursorPixelY = static_cast<float>(cursorY);
    const int hoverSlot = slotAt(width, height, cursorX, cursorY, true, false);
    const int hoverStand = brewingStandSlotAt(width, height, cursorX, cursorY);
    const bool hasPanel = assets != nullptr && assets->brewingStand.valid();

    addQuad(0.0f, 0.0f, static_cast<float>(width), static_cast<float>(height), 0.06f, 0.06f, 0.06f,
            0.72f, false);
    if (hasPanel) {
        const UiBackground& background = assets->brewingStand;
        drawVertices(width, height, uiAtlas);
        addQuad(layout.panel.x, layout.panel.y, layout.panel.width, layout.panel.height, 1.0f, 1.0f,
                1.0f, 1.0f, true, background.u0, background.v0, background.u1, background.v1);
        drawVertices(width, height, background.texture);
    } else {
        addPanel(layout.panel.x, layout.panel.y, layout.panel.width, layout.panel.height, s);
        for (int index = 0; index < 5; ++index) {
            const Rect r = brewingStandSlotRect(layout, index);
            addInsetSlot(r.x, r.y, slotBox);
        }
        for (int index = 0; index < static_cast<int>(Inventory::MainSlotCount); ++index) {
            const Rect r = mainSlotRect(layout, index);
            addInsetSlot(r.x, r.y, slotBox);
        }
        for (int column = 0; column < static_cast<int>(Inventory::HotbarSlotCount); ++column) {
            const Rect r = hotbarSlotRect(layout, column);
            addInsetSlot(r.x, r.y, slotBox);
        }
    }

    addText(layout.panel.x + 8.0f * s, layout.panel.y + 6.0f * s, "Brewing Stand", s, 0.25f, 0.25f,
            0.25f, false);
    addText(layout.panel.x + 8.0f * s, layout.panel.y + 72.0f * s, "Inventory", s, 0.25f, 0.25f,
            0.25f, false);
    if (hoverSlot >= 0) {
        const Rect r =
            hoverSlot < static_cast<int>(Inventory::MainSlotCount)
                ? mainSlotRect(layout, hoverSlot)
                : hotbarSlotRect(layout, hoverSlot - static_cast<int>(Inventory::MainSlotCount));
        addSlotHover(r.x, r.y, slotBox);
    }
    if (hoverStand >= 0) {
        const Rect r = brewingStandSlotRect(layout, hoverStand);
        addSlotHover(r.x, r.y, slotBox);
    }
    drawVertices(width, height, uiAtlas);

    // The background carries the empty arrow outline; reveal the vanilla brew arrow
    // from top to bottom while the ingredient is being processed.
    if (brewProgress > 0.0f && assets != nullptr && assets->brewProgress != 0) {
        const float fraction = std::clamp(brewProgress, 0.0f, 1.0f);
        const Rect arrow = guiRect(layout, 97.0f, 16.0f, 9.0f, 28.0f);
        const float shownHeight = arrow.height * fraction;
        addQuad(arrow.x, arrow.y, arrow.width, shownHeight, 1.0f, 1.0f, 1.0f, 1.0f, true, 0.0f,
                0.0f, 1.0f, fraction);
        drawVertices(width, height, assets->brewProgress);
    }

    vertices.clear();
    const auto drawItem = [&](const Rect& r, const ItemStack& stack) {
        if (stack.empty())
            return;
        const float pad = s;
        const float size = r.width - 2.0f * pad;
        if (stack.isCraftItem())
            addCraftItemIcon(r.x + pad, r.y + pad, size, stack.craftItem, stack.durability);
        else
            addBlockIcon(r.x + pad, r.y + pad, size, stack.type);
    };
    if (assets != nullptr && assets->brewingFuel != 0 && state.slots[3].empty()) {
        const Rect fuel = brewingStandSlotRect(layout, 3);
        addQuad(fuel.x + 2.0f * s, fuel.y + 2.0f * s, 14.0f * s, 14.0f * s, 1.0f, 1.0f, 1.0f, 0.72f,
                true, 0.0f, 0.0f, 1.0f, 1.0f);
        drawVertices(width, height, assets->brewingFuel);
        vertices.clear();
    }
    if (assets != nullptr && assets->brewingPotionSlot != 0) {
        for (int index = 0; index < 3; ++index) {
            if (!state.slots[static_cast<std::size_t>(index)].empty())
                continue;
            const Rect bottleSlot = brewingStandSlotRect(layout, index);
            // potion.png is a 16x16 sprite; center it in the 18x18 GUI slot.
            addQuad(bottleSlot.x + s, bottleSlot.y + s, 16.0f * s, 16.0f * s, 1.0f, 1.0f, 1.0f,
                    0.72f, true, 0.0f, 0.0f, 1.0f, 1.0f);
            drawVertices(width, height, assets->brewingPotionSlot);
            vertices.clear();
        }
    }
    for (int index = 0; index < 5; ++index) {
        const Rect slot = brewingStandSlotRect(layout, index);
        const ItemStack& item = state.slots[static_cast<std::size_t>(index)];
        if (index < 3 && item.isCraftItem() && isBrewingBottle(item.craftItem)) {
            // Keep the 16px bottle sprite inside the 18px well; this preserves
            // its glass silhouette instead of enlarging the colored liquid.
            addCraftItemIcon(slot.x + s, slot.y + s, 16.0f * s, item.craftItem, item.durability);
        } else {
            drawItem(slot, item);
        }
    }
    for (int index = 0; index < static_cast<int>(Inventory::MainSlotCount); ++index) {
        drawItem(mainSlotRect(layout, index), inventory.slot(static_cast<std::size_t>(index)));
    }
    for (int column = 0; column < static_cast<int>(Inventory::HotbarSlotCount); ++column) {
        drawItem(hotbarSlotRect(layout, column),
                 inventory.slot(Inventory::MainSlotCount + static_cast<std::size_t>(column)));
    }
    drawVertices(width, height, uiAtlas);

    vertices.clear();
    const auto drawCount = [&](const Rect& r, const ItemStack& stack) {
        if (!stack.empty() && shouldDisplayStackCount(stack.count)) {
            addStackCount(r.x, r.y, s, stack.count);
        }
    };
    for (int index = 0; index < 5; ++index) {
        drawCount(brewingStandSlotRect(layout, index),
                  state.slots[static_cast<std::size_t>(index)]);
    }
    for (int index = 0; index < static_cast<int>(Inventory::MainSlotCount); ++index) {
        drawCount(mainSlotRect(layout, index), inventory.slot(static_cast<std::size_t>(index)));
    }
    for (int column = 0; column < static_cast<int>(Inventory::HotbarSlotCount); ++column) {
        drawCount(hotbarSlotRect(layout, column),
                  inventory.slot(Inventory::MainSlotCount + static_cast<std::size_t>(column)));
    }
    drawVertices(width, height, uiAtlas);

    if (!carried.empty()) {
        const Rect hand{cursorPixelX - slotBox * 0.5f, cursorPixelY - slotBox * 0.5f, slotBox,
                        slotBox};
        vertices.clear();
        drawItem(hand, carried);
        drawVertices(width, height, uiAtlas);
        vertices.clear();
        drawCount(hand, carried);
        drawVertices(width, height, uiAtlas);
    }

    // Brewing slots need the same item-name hover feedback as the other
    // inventory screens, including the bottle and ingredient slots.
    ItemStack hovered{};
    if (hoverStand >= 0) {
        hovered = state.slots[static_cast<std::size_t>(hoverStand)];
    } else if (hoverSlot >= 0) {
        hovered = inventory.slot(static_cast<std::size_t>(hoverSlot));
    }
    if (carried.empty() && !hovered.empty()) {
        const std::string name = tooltipItemName(hovered);
        const float boxWidth = textWidth(name, s) + 8.0f * s;
        const float boxHeight = 14.0f * s;
        const float boxX = std::clamp(cursorPixelX + 6.0f * s, 2.0f,
                                      std::max(2.0f, static_cast<float>(width) - boxWidth - 2.0f));
        const float boxY =
            std::clamp(cursorPixelY - 6.0f * s - boxHeight, 2.0f,
                       std::max(2.0f, static_cast<float>(height) - boxHeight - 2.0f));
        addQuad(boxX - s, boxY - s, boxWidth + 2.0f * s, boxHeight + 2.0f * s, 0.063f, 0.0f, 0.063f,
                0.94f, false);
        addQuad(boxX, boxY, boxWidth, boxHeight, 0.16f, 0.0f, 0.39f, 0.94f, false);
        addQuad(boxX + s, boxY + s, boxWidth - 2.0f * s, boxHeight - 2.0f * s, 0.063f, 0.0f, 0.063f,
                0.94f, false);
        addText(boxX + 4.0f * s, boxY + 3.0f * s, name.c_str(), s);
        drawVertices(width, height, uiAtlas);
    }
}

int InventoryUI::stonecutterSlotAt(int width, int height, double cursorX, double cursorY,
                                   bool hasStoneInput) const {
    if (width <= 0 || height <= 0)
        return -1;
    const Layout layout = makeLayout(width, height, false);
    const float x = static_cast<float>(cursorX);
    const float y = static_cast<float>(cursorY);
    if (stonecutterSlotRect(layout, 0).contains(x, y))
        return 0;
    if (!hasStoneInput)
        return -1;
    if (stonecutterSlotRect(layout, 1).contains(x, y))
        return 1;
    for (int index = 2; index < 2 + StonecutterVisibleRecipes; ++index) { // STONECUTTER_GRID
        if (stonecutterSlotRect(layout, index).contains(x, y))
            return index + stonecutterScrollRow * 4; // STONECUTTER_SCROLL
    }
    return -1;
}

// STONECUTTER_SCROLL: how many rows the grid can scroll (12 recipes = 3 rows are visible).
static int stonecutterMaxScrollRow(int recipeCount) {
    return std::max(0, (recipeCount + 3) / 4 - 3);
}

void InventoryUI::scrollStonecutter(int rows) {
    stonecutterScrollRow =
        std::clamp(stonecutterScrollRow + rows, 0, stonecutterMaxScrollRow(stonecutterRecipeTotal));
}

bool InventoryUI::stonecutterScrollerAt(int width, int height, double cursorX,
                                        double cursorY) const {
    if (width <= 0 || height <= 0 || stonecutterRecipeTotal <= StonecutterVisibleRecipes)
        return false;
    const Layout layout = makeLayout(width, height, false);
    return guiRect(layout, 119.0f, 14.0f, 12.0f, 56.0f)
        .contains(static_cast<float>(cursorX), static_cast<float>(cursorY));
}

void InventoryUI::dragStonecutterScroll(int width, int height, double cursorY) {
    const int maxRow = stonecutterMaxScrollRow(stonecutterRecipeTotal);
    if (width <= 0 || height <= 0 || maxRow <= 0)
        return;
    const Layout layout = makeLayout(width, height, false);
    // The handle (15 high) follows the mouse over the 54 high track: 39 pixels of travel.
    const float top = guiRect(layout, 119.0f, 14.0f, 12.0f, 54.0f).y;
    const float offset = std::clamp(
        (static_cast<float>(cursorY) - top - 7.5f * layout.s) / (39.0f * layout.s), 0.0f, 1.0f);
    stonecutterScrollRow =
        std::clamp(static_cast<int>(offset * static_cast<float>(maxRow) + 0.5f), 0, maxRow);
}

void InventoryUI::drawStonecutter(int width, int height, const Inventory& inventory,
                                  const ItemStack& carried, double cursorX, double cursorY,
                                  const ChestState& state, int selectedRecipe, GLuint atlas,
                                  GLuint uiAtlas) {
    if (width <= 0 || height <= 0 || program == 0)
        return;
    blockAtlas = atlas;
    uiTextureAtlas = uiAtlas;
    iconAlpha = 1.0f;
    vertices.clear();
    blockVertices.clear();

    const Layout layout = makeLayout(width, height, false);
    const float s = layout.s;
    const float slotBox = 18.0f * s;
    const float panelX = (static_cast<float>(width) - 176.0f * s) * 0.5f;
    const float panelY = (static_cast<float>(height) - 166.0f * s) * 0.5f;
    const bool hasPanel = assets != nullptr && assets->stonecutter.valid();
    addQuad(0.0f, 0.0f, static_cast<float>(width), static_cast<float>(height), 0.0f, 0.0f, 0.0f,
            0.50f, false);
    if (hasPanel) {
        const UiBackground& background = assets->stonecutter;
        drawVertices(width, height, uiAtlas);
        addQuad(panelX, panelY, 176.0f * s, 166.0f * s, 1.0f, 1.0f, 1.0f, 1.0f, true, background.u0,
                background.v0, background.u1, background.v1);
        drawVertices(width, height, background.texture);
    } else {
        addPanel(panelX, panelY, 176.0f * s, 166.0f * s, s);
        for (int row = 0; row < 3; ++row) {
            for (int column = 0; column < 9; ++column) {
                const float x = panelX + (7.0f + column * 18.0f) * s;
                const float y = panelY + (84.0f + row * 18.0f) * s;
                addInsetSlot(x, y, slotBox);
            }
        }
        for (int column = 0; column < 9; ++column) {
            addInsetSlot(panelX + (7.0f + column * 18.0f) * s, panelY + 142.0f * s, slotBox);
        }
        addInsetSlot(panelX + 19.0f * s, panelY + 31.0f * s, slotBox);
        addInsetSlot(panelX + 138.0f * s, panelY + 31.0f * s, slotBox);
        for (int row = 0; row < 3; ++row) {
            addInsetSlot(panelX + 58.0f * s, panelY + (15.0f + row * 20.0f) * s, slotBox);
        }
    }
    addText(panelX + 8.0f * s, panelY + 6.0f * s, "Stonecutter", s, 0.25f, 0.25f, 0.25f, false);
    addText(panelX + 8.0f * s, panelY + 73.0f * s, "Inventory", s, // STONECUTTER_GRID
            0.25f, 0.25f, 0.25f, false);
    const int hoverSlot = slotAt(width, height, cursorX, cursorY, true, false);
    if (hoverSlot >= 0) {
        const Rect rect =
            hoverSlot < static_cast<int>(Inventory::MainSlotCount)
                ? mainSlotRect(layout, hoverSlot)
                : hotbarSlotRect(layout, hoverSlot - static_cast<int>(Inventory::MainSlotCount));
        addSlotHover(rect.x, rect.y, slotBox);
    }
    drawVertices(width, height, uiAtlas);

    vertices.clear();
    const auto drawItem = [&](const Rect& rect, const ItemStack& stack) {
        if (stack.empty())
            return;
        const float pad = 1.0f * s;
        const float size = rect.width - 2.0f * pad;
        if (stack.isTool())
            addToolIcon(rect.x + pad, rect.y + pad, size, stack);
        else if (stack.isArmor())
            addArmorIcon(rect.x + pad, rect.y + pad, size, stack.armor, stack.durability,
                         stackHasEnchantments(stack));
        else if (stack.isCraftItem())
            addCraftItemIcon(rect.x + pad, rect.y + pad, size, stack.craftItem, stack.durability);
        else
            addBlockIcon(rect.x + pad, rect.y + pad, size, stack.type);
    };
    for (int index = 0; index < static_cast<int>(Inventory::MainSlotCount); ++index) {
        drawItem(mainSlotRect(layout, index), inventory.slot(static_cast<std::size_t>(index)));
    }
    for (int column = 0; column < static_cast<int>(Inventory::HotbarSlotCount); ++column) {
        drawItem(hotbarSlotRect(layout, column),
                 inventory.slot(Inventory::MainSlotCount + static_cast<std::size_t>(column)));
    }
    drawVertices(width, height, uiAtlas);

    vertices.clear();
    for (int index = 0; index < static_cast<int>(Inventory::MainSlotCount); ++index) {
        const ItemStack& stack = inventory.slot(static_cast<std::size_t>(index));
        const Rect rect = mainSlotRect(layout, index);
        if (!stack.empty() && shouldDisplayStackCount(stack.count)) {
            addStackCount(rect.x, rect.y, s, stack.count);
        }
    }
    for (int column = 0; column < static_cast<int>(Inventory::HotbarSlotCount); ++column) {
        const ItemStack& stack =
            inventory.slot(Inventory::MainSlotCount + static_cast<std::size_t>(column));
        const Rect rect = hotbarSlotRect(layout, column);
        if (!stack.empty() && shouldDisplayStackCount(stack.count)) {
            addStackCount(rect.x, rect.y, s, stack.count);
        }
    }
    drawVertices(width, height, uiAtlas);

    const ItemStack& input = state.slots[0];
    const bool hasStoneInput = !input.empty() && !input.isTool() && !input.isArmor() &&
                               !input.isCraftItem() && stonecutterRecipeCount(input.type) > 0;
    const int recipeCount = hasStoneInput ? stonecutterRecipeCount(input.type) : 0;
    const int selected = selectedRecipe >= 0 && selectedRecipe < recipeCount ? selectedRecipe : 0;
    stonecutterRecipeTotal = recipeCount; // STONECUTTER_SCROLL
    stonecutterScrollRow = std::min(stonecutterScrollRow, stonecutterMaxScrollRow(recipeCount));
    const int firstRecipe = stonecutterScrollRow * 4;
    const int hovered = stonecutterSlotAt(width, height, cursorX, cursorY, hasStoneInput);

    // STONECUTTER_GRID: the recipe cells (normal / mouse over / selected) and the scroll bar
    const bool hasRecipeSprites = assets != nullptr && assets->stonecutterRecipe != 0 &&
                                  assets->stonecutterRecipeHighlighted != 0 &&
                                  assets->stonecutterRecipeSelected != 0;
    const int shownRecipes =
        std::max(0, std::min(recipeCount - firstRecipe, StonecutterVisibleRecipes));
    const auto drawSprite = [&](GLuint texture, const Rect& rect) {
        vertices.clear();
        addQuad(rect.x, rect.y, rect.width, rect.height, 1.0f, 1.0f, 1.0f, 1.0f, true, 0.0f, 0.0f,
                1.0f, 1.0f);
        drawVertices(width, height, texture);
    };
    if (hasRecipeSprites) {
        for (int cell = 0; cell < shownRecipes; ++cell) {
            const int recipe = firstRecipe + cell;
            drawSprite(recipe == selected      ? assets->stonecutterRecipeSelected
                       : hovered == recipe + 2 ? assets->stonecutterRecipeHighlighted
                                               : assets->stonecutterRecipe,
                       stonecutterSlotRect(layout, cell + 2));
        }
    }
    if (assets != nullptr) {
        const GLuint scrollerTexture = recipeCount > StonecutterVisibleRecipes
                                           ? assets->stonecutterScroller
                                           : assets->stonecutterScrollerDisabled;
        if (scrollerTexture != 0) {
            const int maxRow = stonecutterMaxScrollRow(recipeCount);
            const float scrollOffset =
                maxRow > 0 ? static_cast<float>(stonecutterScrollRow) / static_cast<float>(maxRow)
                           : 0.0f;
            drawSprite(scrollerTexture,
                       guiRect(layout, 119.0f, 15.0f + 39.0f * scrollOffset, 12.0f, 15.0f));
        }
    }
    // The item of a recipe cell sits on the 16 x 16 square at the top of the 16 x 18 cell.
    const auto recipeItemRect = [&](int recipe) {
        const Rect cell = stonecutterSlotRect(layout, recipe + 2);
        return Rect{cell.x - s, cell.y, 18.0f * s, 18.0f * s};
    };
    vertices.clear();
    if (!hasRecipeSprites && hasStoneInput && selected >= firstRecipe &&
        selected < firstRecipe + shownRecipes) {
        const Rect selectedRect = stonecutterSlotRect(layout, selected - firstRecipe + 2);
        addSlotHover(selectedRect.x, selectedRect.y, slotBox);
    }
    if (hovered >= 0 && (hovered == 0 || hasStoneInput) && (!hasRecipeSprites || hovered < 2)) {
        const Rect hoveredRect =
            stonecutterSlotRect(layout, hovered < 2 ? hovered : hovered - firstRecipe);
        addSlotHover(hoveredRect.x, hoveredRect.y, slotBox);
    }
    drawVertices(width, height, uiAtlas);

    vertices.clear();
    drawItem(stonecutterSlotRect(layout, 0), input);
    if (hasStoneInput) {
        for (int cell = 0; cell < shownRecipes; ++cell) {
            const int recipe = firstRecipe + cell;
            const Block result = stonecutterRecipeResult(input.type, recipe);
            drawItem(recipeItemRect(cell),
                     ItemStack{result, stonecutterRecipeOutputCount(input.type, recipe)});
        }
        drawItem(stonecutterSlotRect(layout, 1),
                 ItemStack{stonecutterRecipeResult(input.type, selected),
                           stonecutterRecipeOutputCount(input.type, selected)});
    }
    drawVertices(width, height, uiAtlas);

    vertices.clear();
    if (!input.empty() && shouldDisplayStackCount(input.count)) {
        const Rect rect = stonecutterSlotRect(layout, 0);
        addStackCount(rect.x, rect.y, s, input.count);
    }
    if (hasStoneInput) {
        const int outputCount = stonecutterRecipeOutputCount(input.type, selected);
        if (shouldDisplayStackCount(outputCount)) {
            const Rect rect = stonecutterSlotRect(layout, 1);
            addStackCount(rect.x, rect.y, s, outputCount);
        }
    }
    drawVertices(width, height, uiAtlas);

    if (carried.empty())
        return;
    vertices.clear();
    const float cursorPixelX = static_cast<float>(cursorX);
    const float cursorPixelY = static_cast<float>(cursorY);
    if (carried.isTool())
        addToolIcon(cursorPixelX - slotBox * 0.5f, cursorPixelY - slotBox * 0.5f, slotBox, carried);
    else if (carried.isArmor())
        addArmorIcon(cursorPixelX - slotBox * 0.5f, cursorPixelY - slotBox * 0.5f, slotBox,
                     carried.armor, carried.durability, stackHasEnchantments(carried));
    else if (carried.isCraftItem())
        addCraftItemIcon(cursorPixelX - slotBox * 0.5f, cursorPixelY - slotBox * 0.5f, slotBox,
                         carried.craftItem, carried.durability);
    else
        addBlockIcon(cursorPixelX - slotBox * 0.5f, cursorPixelY - slotBox * 0.5f, slotBox,
                     carried.type);
    drawVertices(width, height, uiAtlas);
}

// CARTOGRAPHY: the cartography table screen (gui/cartography_table.png). Slots: 0 = map,
// 1 = paper / empty map / glass, 2 = result.
static Rect cartographySlotRect(const Layout& layout, int index) {
    static const float positions[3][2] = {{14.0f, 14.0f}, {14.0f, 51.0f}, {144.0f, 38.0f}};
    return guiRect(layout, positions[index][0], positions[index][1], 18.0f, 18.0f);
}

int InventoryUI::cartographySlotAt(int width, int height, double cursorX, double cursorY) const {
    if (width <= 0 || height <= 0)
        return -1;
    const Layout layout = makeLayout(width, height, false);
    for (int index = 0; index < 3; ++index) {
        if (cartographySlotRect(layout, index)
                .contains(static_cast<float>(cursorX), static_cast<float>(cursorY))) {
            return index;
        }
    }
    return -1;
}

int InventoryUI::enchantingTableSlotAt(int width, int height, double cursorX,
                                       double cursorY) const {
    if (width <= 0 || height <= 0)
        return -1;
    const Layout layout = makeLayout(width, height, false);
    const float x = static_cast<float>(cursorX);
    const float y = static_cast<float>(cursorY);
    // ENCHANT_UI_FIX: outer slot borders of enchanting_table.png
    if (guiRect(layout, 14.0f, 46.0f, 18.0f, 18.0f).contains(x, y))
        return 0;
    if (guiRect(layout, 34.0f, 46.0f, 18.0f, 18.0f).contains(x, y))
        return 1;
    for (int offer = 0; offer < 3; ++offer) {
        if (guiRect(layout, 60.0f, 14.0f + 19.0f * offer, 108.0f, 19.0f).contains(x, y))
            return offer + 2;
    }
    return -1;
}

// ENCHANT_UI_V2: the animated 3D book (EnchantBook.cpp), rasterised on the CPU at the
// current GUI scale and drawn as one textured quad. False when the texture is missing.
bool InventoryUI::drawEnchantBook(int width, int height, float left, float top, float scale) {
    if (assets == nullptr || assets->enchantBookPixels.empty() || assets->enchantBookWidth <= 0 ||
        assets->enchantBookHeight <= 0)
        return false;
    const int targetWidth = std::max(1, static_cast<int>(std::ceil(EnchantBook::BoxWidth * scale)));
    const int targetHeight =
        std::max(1, static_cast<int>(std::ceil(EnchantBook::BoxHeight * scale)));
    std::vector<BookTriangle> triangles;
    enchantBook.build(scale, triangles);
    std::vector<std::uint8_t> pixels;
    EnchantBook::rasterize(triangles, assets->enchantBookPixels.data(), assets->enchantBookWidth,
                           assets->enchantBookHeight, targetWidth, targetHeight, pixels);

    GLint previousTexture = 0;
    GLint previousAlignment = 4;
    glGetIntegerv(GL_TEXTURE_BINDING_2D, &previousTexture);
    glGetIntegerv(GL_UNPACK_ALIGNMENT, &previousAlignment);
    if (enchantBookTarget == 0)
        glGenTextures(1, &enchantBookTarget);
    glBindTexture(GL_TEXTURE_2D, enchantBookTarget);
    glPixelStorei(GL_UNPACK_ALIGNMENT, 1);
    if (enchantBookTargetSize[0] != targetWidth || enchantBookTargetSize[1] != targetHeight) {
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_NEAREST);
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_NEAREST);
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE);
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
        glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA8, targetWidth, targetHeight, 0, GL_RGBA,
                     GL_UNSIGNED_BYTE, pixels.data());
        enchantBookTargetSize[0] = targetWidth;
        enchantBookTargetSize[1] = targetHeight;
    } else {
        glTexSubImage2D(GL_TEXTURE_2D, 0, 0, 0, targetWidth, targetHeight, GL_RGBA,
                        GL_UNSIGNED_BYTE, pixels.data());
    }
    glPixelStorei(GL_UNPACK_ALIGNMENT, previousAlignment);
    glBindTexture(GL_TEXTURE_2D, static_cast<GLuint>(previousTexture));

    drawVertices(width, height, uiTextureAtlas); // keep what was queued before the book
    addQuad(std::round(left + EnchantBook::BoxLeft * scale),
            std::round(top + EnchantBook::BoxTop * scale), static_cast<float>(targetWidth),
            static_cast<float>(targetHeight), 1.0f, 1.0f, 1.0f, 1.0f, true, 0.0f, 0.0f, 1.0f, 1.0f);
    drawVertices(width, height, enchantBookTarget);
    return true;
}

// `experienceLevel` and `enchantmentSeed` follow EnchantmentScreen: the buttons are
// enabled by lapis + level, and the galactic words are a function of the seed.
void InventoryUI::drawEnchantingTable(int width, int height, const Inventory& inventory,
                                      const ItemStack& carried, double cursorX, double cursorY,
                                      const ChestState& state,
                                      const std::array<EnchantmentOffer, 3>& offers, GLuint atlas,
                                      GLuint uiAtlas, int experienceLevel,
                                      std::uint32_t enchantmentSeed) {
    if (width <= 0 || height <= 0 || program == 0)
        return;
    blockAtlas = atlas;
    uiTextureAtlas = uiAtlas;
    iconAlpha = 1.0f;
    vertices.clear();
    blockVertices.clear();
    const Layout layout = makeLayout(width, height, false);
    const float s = layout.s;
    const float panelX = (static_cast<float>(width) - 176.0f * s) * 0.5f;
    const float panelY = (static_cast<float>(height) - 166.0f * s) * 0.5f;
    const bool hasPanel = assets != nullptr && assets->enchantingTable.valid();
    addQuad(0.0f, 0.0f, static_cast<float>(width), static_cast<float>(height), 0.0f, 0.0f, 0.0f,
            0.50f, false);
    if (hasPanel) {
        const UiBackground& background = assets->enchantingTable;
        drawVertices(width, height, uiAtlas);
        addQuad(panelX, panelY, 176.0f * s, 166.0f * s, 1.0f, 1.0f, 1.0f, 1.0f, true, background.u0,
                background.v0, background.u1, background.v1);
        drawVertices(width, height, background.texture);
    } else {
        addPanel(panelX, panelY, 176.0f, 166.0f, s);
        for (int row = 0; row < 3; ++row) {
            for (int column = 0; column < 9; ++column) {
                addInsetSlot(panelX + (7.0f + column * 18.0f) * s,
                             panelY + (84.0f + row * 18.0f) * s, 18.0f * s);
            }
        }
        for (int column = 0; column < 9; ++column) {
            addInsetSlot(panelX + (7.0f + column * 18.0f) * s, panelY + 142.0f * s, 18.0f * s);
        }
        addInsetSlot(panelX + 14.0f * s, panelY + 46.0f * s, 18.0f * s);
        addInsetSlot(panelX + 34.0f * s, panelY + 46.0f * s, 18.0f * s);
    }
    addText(panelX + 8.0f * s, panelY + 6.0f * s, "Enchant", s, 0.25f, 0.25f, 0.25f, false);
    addText(panelX + 8.0f * s, panelY + 73.0f * s, "Inventory", s, 0.25f, 0.25f, 0.25f, false);

    // The book: EnchantmentScreen.tickBook runs at 20 ticks per second; it opens while
    // an offer exists and turns a page whenever the item in the first slot changes.
    const auto stackKey = [](const ItemStack& stack) -> std::uint64_t {
        if (stack.empty())
            return 0;
        std::uint64_t hash = 1469598103934665603ULL;
        const auto mix = [&hash](std::uint64_t value) { hash = (hash ^ value) * 1099511628211ULL; };
        mix(static_cast<std::uint64_t>(stack.type));
        mix(static_cast<std::uint64_t>(stack.tool));
        mix(static_cast<std::uint64_t>(stack.armor));
        mix(static_cast<std::uint64_t>(stack.craftItem));
        mix(static_cast<std::uint64_t>(stack.count));
        mix(static_cast<std::uint64_t>(stack.durability));
        mix(static_cast<std::uint64_t>(stack.efficiencyLevel));
        mix(static_cast<std::uint64_t>(stack.unbreakingLevel));
        for (const auto level : stack.extraEnchantments)
            mix(static_cast<std::uint64_t>(level));
        return hash == 0 ? 1 : hash;
    };
    bool anyOffer = false;
    for (const EnchantmentOffer& offer : offers)
        anyOffer = anyOffer || offer.valid;
    enchantBook.update(
        std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count(),
        stackKey(state.slots[0]), anyOffer);
    if (!drawEnchantBook(width, height, panelX, panelY, s)) {
        addCraftItemIcon(panelX + 18.0f * s, panelY + 16.0f * s, 28.0f * s, CraftItem::Book);
    }

    const auto itemRect = [&](int slot) {
        return guiRect(layout, slot == 0 ? 14.0f : 34.0f, 46.0f, 18.0f, 18.0f);
    };
    const int hovered = enchantingTableSlotAt(width, height, cursorX, cursorY);
    if (hovered >= 0 && hovered < 2) {
        const Rect rect = itemRect(hovered);
        addSlotHover(rect.x, rect.y, rect.width);
    }
    const int hoveredInventorySlot = slotAt(width, height, cursorX, cursorY, true, false);
    if (hoveredInventorySlot >= 0) {
        const Rect rect =
            hoveredInventorySlot < static_cast<int>(Inventory::MainSlotCount)
                ? mainSlotRect(layout, hoveredInventorySlot)
                : hotbarSlotRect(layout,
                                 hoveredInventorySlot - static_cast<int>(Inventory::MainSlotCount));
        addSlotHover(rect.x, rect.y, rect.width);
    }
    // Draw what was queued before drawSprite() starts clearing `vertices`.
    drawVertices(width, height, uiAtlas);
    const auto drawSprite = [&](GLuint texture, Rect rect) {
        if (texture == 0)
            return;
        vertices.clear();
        addQuad(rect.x, rect.y, rect.width, rect.height, 1.0f, 1.0f, 1.0f, 1.0f, true, 0.0f, 0.0f,
                1.0f, 1.0f);
        drawVertices(width, height, texture);
    };

    // The ghost lapis icon of an empty lapis slot.
    if (state.slots[1].empty() && assets != nullptr) {
        drawSprite(assets->lapisSlotIcon, guiRect(layout, 35.0f, 47.0f, 16.0f, 16.0f));
    }

    // A button works with enough lapis (1, 2, 3) and levels; otherwise it is greyed out.
    const int lapisCount = !state.slots[1].empty() && state.slots[1].isCraftItem() &&
                                   state.slots[1].craftItem == CraftItem::LapisLazuli
                               ? state.slots[1].count
                               : 0;
    std::array<bool, 3> enabled{};
    for (int index = 0; index < 3; ++index) {
        const EnchantmentOffer& offer = offers[static_cast<std::size_t>(index)];
        enabled[static_cast<std::size_t>(index)] =
            offer.valid && lapisCount >= index + 1 && experienceLevel >= offer.levelCost;
    }
    for (int index = 0; index < 3; ++index) {
        const Rect rect = guiRect(layout, 60.0f, 14.0f + 19.0f * index, 108.0f, 19.0f);
        const auto i = static_cast<std::size_t>(index);
        const bool valid = offers[i].valid;
        const bool highlighted = enabled[i] && hovered == index + 2;
        const GLuint texture = assets == nullptr ? 0
                               : highlighted && assets->enchantmentSlotHighlighted != 0
                                   ? assets->enchantmentSlotHighlighted
                               : enabled[i] ? assets->enchantmentSlot
                                            : assets->enchantmentSlotDisabled;
        drawSprite(texture, rect);
        if (valid && assets != nullptr) {
            drawSprite(enabled[i] ? assets->enchantLevelIcons[i]
                                  : assets->enchantLevelIconsDisabled[i],
                       guiRect(layout, 61.0f, 15.0f + 19.0f * index, 16.0f, 16.0f));
        }
        if (!enabled[i] && texture == 0) {
            vertices.clear();
            addQuad(rect.x, rect.y, rect.width, rect.height, 0.18f, 0.18f, 0.18f, 0.8f, false);
            drawVertices(width, height, uiAtlas);
        }
    }
    drawVertices(width, height, uiAtlas);

    const auto drawItem = [&](const Rect& rect, const ItemStack& stack) {
        if (stack.empty())
            return;
        const float pad = 1.0f * s;
        const float size = rect.width - 2.0f * pad;
        if (stack.isTool())
            addToolIcon(rect.x + pad, rect.y + pad, size, stack);
        else if (stack.isArmor())
            addArmorIcon(rect.x + pad, rect.y + pad, size, stack.armor, stack.durability,
                         stackHasEnchantments(stack));
        else if (stack.isCraftItem())
            addCraftItemIcon(rect.x + pad, rect.y + pad, size, stack.craftItem, stack.durability);
        else
            addBlockIcon(rect.x + pad, rect.y + pad, size, stack.type);
    };
    for (int index = 0; index < static_cast<int>(Inventory::MainSlotCount); ++index) {
        drawItem(mainSlotRect(layout, index), inventory.slot(static_cast<std::size_t>(index)));
    }
    for (int column = 0; column < static_cast<int>(Inventory::HotbarSlotCount); ++column) {
        drawItem(hotbarSlotRect(layout, column),
                 inventory.slot(Inventory::MainSlotCount + static_cast<std::size_t>(column)));
    }
    drawItem(itemRect(0), state.slots[0]);
    drawItem(itemRect(1), state.slots[1]);
    drawVertices(width, height, uiAtlas);

    // Button texts: EnchantmentNames.getRandomName in the galactic alphabet, and the
    // level cost bottom right, coloured like EnchantmentScreen.extractBackground.
    vertices.clear();
    const auto offerName = [](EnchantingChoice choice) {
        switch (choice) {
        case EnchantingChoice::Efficiency:
            return "Efficiency";
        case EnchantingChoice::Unbreaking:
            return "Unbreaking";
        case EnchantingChoice::Fortune:
            return "Fortune";
        case EnchantingChoice::Sharpness:
            return "Sharpness";
        case EnchantingChoice::Knockback:
            return "Knockback";
        case EnchantingChoice::Power:
            return "Power";
        case EnchantingChoice::Protection:
            return "Protection";
        case EnchantingChoice::FireAspect:
            return "Fire Aspect";
        case EnchantingChoice::SilkTouch:
            return "Silk Touch";
        case EnchantingChoice::FeatherFalling:   // REDSTONE_TRIDENT_ENCHANTS
            return "Feather Falling";
        case EnchantingChoice::Flame:
            return "Flame";
        case EnchantingChoice::Infinity:
            return "Infinity";
        case EnchantingChoice::Punch:
            return "Punch";
        case EnchantingChoice::Loyalty:
            return "Loyalty";
        case EnchantingChoice::Impaling:
            return "Impaling";
        case EnchantingChoice::Riptide:   // REDSTONE_TRIDENT_RIPTIDE
            return "Riptide";
        case EnchantingChoice::Respiration:
            return "Respiration";
        case EnchantingChoice::Thorns:
            return "Thorns";
        case EnchantingChoice::Looting:
            return "Looting";
        }
        return "Enchantment";
    };
    const auto roman = [](int level) {
        switch (level) {
        case 1:
            return "I";
        case 2:
            return "II";
        case 3:
            return "III";
        case 4:
            return "IV";
        case 5:
            return "V";
        default:
            return "";
        }
    };
    static const char* const Words[] = {
        "the",       "elder",   "scrolls",  "klaatu",   "berata",    "niktu",   "xyzzy",
        "bless",     "curse",   "light",    "darkness", "fire",      "air",     "earth",
        "water",     "hot",     "dry",      "cold",     "wet",       "ignite",  "snuff",
        "embiggen",  "twist",   "shorten",  "stretch",  "fiddle",    "destroy", "imbue",
        "galvanize", "enchant", "free",     "limited",  "range",     "of",      "towards",
        "inside",    "sphere",  "cube",     "self",     "other",     "ball",    "mental",
        "physical",  "grow",    "shrink",   "demon",    "elemental", "spirit",  "animal",
        "creature",  "beast",   "humanoid", "undead",   "fresh",     "stale",   "phnglui",
        "mglwnafh",  "cthulhu", "rlyeh",    "wgahnagl", "fhtagn",    "baguette"};
    constexpr int WordCount = static_cast<int>(sizeof(Words) / sizeof(Words[0]));
    LegacyRandom namesRandom;
    namesRandom.setSeed(static_cast<std::int32_t>(enchantmentSeed));
    const bool galactic = assets != nullptr && assets->altFont != 0;
    std::vector<float> galacticVertices;
    for (int index = 0; index < 3; ++index) {
        const auto i = static_cast<std::size_t>(index);
        const EnchantmentOffer& offer = offers[i];
        if (!offer.valid)
            continue; // a button without a cost does not use the random
        const std::string costText = std::to_string(offer.levelCost);
        const float maxWidth = 86.0f - textWidth(costText, 1.0f);
        std::string message;
        const int wordCount = namesRandom.nextInt(2) + 3;
        for (int word = 0; word < wordCount; ++word) {
            if (word != 0)
                message += ' ';
            message += Words[namesRandom.nextInt(WordCount)];
        }
        float red = 0.40784f, green = 0.36863f, blue = 0.29020f;         // 0x685E4A
        float costRed = 0.50196f, costGreen = 1.0f, costBlue = 0.12549f; // 0x80FF20
        if (!enabled[i]) {
            red = 0.20392f;
            green = 0.18431f;
            blue = 0.14510f; // (0x685E4A & 0xFEFEFE) >> 1
            costRed = 0.25098f;
            costGreen = 0.49804f;
            costBlue = 0.06275f; // 0x407F10
        } else if (hovered == index + 2) {
            red = 1.0f;
            green = 1.0f;
            blue = 0.50196f; // 0xFFFF80
        }
        const float textX = panelX + 80.0f * s;
        const float textY = panelY + (16.0f + 19.0f * index) * s;
        if (galactic) {
            float used = 0.0f;
            float cursor = textX;
            for (const unsigned char code : message) {
                const float advance = assets->altAdvance[code];
                if (code != ' ' && advance <= 0.0f)
                    continue;
                if (used + advance > maxWidth)
                    break; // headByWidth
                used += advance;
                if (code != ' ' && advance > 1.0f) {
                    const float glyph = advance - 1.0f;
                    const float column = static_cast<float>(code % 16);
                    const float row = static_cast<float>(code / 16);
                    appendQuad(galacticVertices, cursor, textY, glyph * s, 8.0f * s, red, green,
                               blue, 1.0f, true, column / 16.0f, row / 16.0f,
                               (column + glyph / 8.0f) / 16.0f, (row + 1.0f) / 16.0f);
                }
                cursor += advance * s;
            }
        } else { // font/ascii_sga.png is missing: show the words in the normal font
            while (!message.empty() && textWidth(message, 1.0f) > maxWidth)
                message.pop_back();
            addText(textX, textY, message.c_str(), s, red, green, blue, false);
        }
        addText(panelX + (166.0f * s) - textWidth(costText, s),
                panelY + (23.0f + 19.0f * index) * s, costText.c_str(), s, costRed, costGreen,
                costBlue, true);
    }
    if (galactic && !galacticVertices.empty())
        flush(galacticVertices, assets->altFont, width, height);
    drawVertices(width, height, uiAtlas);

    vertices.clear();
    for (int index = 0; index < static_cast<int>(Inventory::MainSlotCount); ++index) {
        const ItemStack& stack = inventory.slot(static_cast<std::size_t>(index));
        const Rect rect = mainSlotRect(layout, index);
        if (!stack.empty() && shouldDisplayStackCount(stack.count)) {
            addStackCount(rect.x, rect.y, s, stack.count);
        }
    }
    for (int column = 0; column < static_cast<int>(Inventory::HotbarSlotCount); ++column) {
        const ItemStack& stack =
            inventory.slot(Inventory::MainSlotCount + static_cast<std::size_t>(column));
        const Rect rect = hotbarSlotRect(layout, column);
        if (!stack.empty() && shouldDisplayStackCount(stack.count)) {
            addStackCount(rect.x, rect.y, s, stack.count);
        }
    }
    for (int index = 0; index < 2; ++index) {
        const ItemStack& stack = state.slots[static_cast<std::size_t>(index)];
        if (!stack.empty() && shouldDisplayStackCount(stack.count)) {
            const Rect rect = itemRect(index);
            addStackCount(rect.x, rect.y, s, stack.count);
        }
    }
    drawVertices(width, height, uiAtlas);

    // Tooltip of an offer button (EnchantmentScreen.extractRenderState): the clue, then what
    // it costs. Only the top 17 pixels of a button react, like the game.
    int tooltipOffer = -1;
    if (hovered >= 2 && offers[static_cast<std::size_t>(hovered - 2)].valid &&
        guiRect(layout, 60.0f, 14.0f + 19.0f * (hovered - 2), 108.0f, 17.0f)
            .contains(static_cast<float>(cursorX), static_cast<float>(cursorY))) {
        tooltipOffer = hovered - 2;
    }
    struct TooltipLine {
        std::string text;
        float red, green, blue;
    };
    std::vector<TooltipLine> tooltipLines;
    if (carried.empty() && tooltipOffer >= 0) {
        const EnchantmentOffer& offer = offers[static_cast<std::size_t>(tooltipOffer)];
        const int needed = tooltipOffer + 1;
        tooltipLines.push_back({std::string(offerName(offer.choice)) + " " +
                                    roman(offer.enchantmentLevel) + " . . . ?",
                                1.0f, 1.0f, 1.0f});
        tooltipLines.push_back({"", 1.0f, 1.0f, 1.0f});
        if (experienceLevel < offer.levelCost) {
            tooltipLines.push_back(
                {"Level Requirement: " + std::to_string(offer.levelCost), 1.0f, 0.333f, 0.333f});
        } else {
            tooltipLines.push_back({needed == 1 ? std::string("1 Lapis Lazuli")
                                                : std::to_string(needed) + " Lapis Lazuli",
                                    lapisCount >= needed ? 0.667f : 1.0f,
                                    lapisCount >= needed ? 0.667f : 0.333f,
                                    lapisCount >= needed ? 0.667f : 0.333f});
            tooltipLines.push_back({needed == 1 ? std::string("1 Enchantment Level")
                                                : std::to_string(needed) + " Enchantment Levels",
                                    0.667f, 0.667f, 0.667f});
        }
    } else if (carried.empty()) {
        ItemStack tooltipItem{};
        if (hovered == 0 || hovered == 1)
            tooltipItem = state.slots[hovered];
        else if (hoveredInventorySlot >= 0) {
            tooltipItem = inventory.slot(static_cast<std::size_t>(hoveredInventorySlot));
        }
        if (!tooltipItem.empty()) {
            tooltipLines.push_back({tooltipItemName(tooltipItem), 1.0f, 1.0f, 1.0f});
            const std::string rest = durabilityTooltip(tooltipItem);
            for (std::size_t from = 0; !rest.empty() && from <= rest.size();) {
                const std::size_t lineEnd = rest.find('\n', from);
                tooltipLines.push_back(
                    {rest.substr(from,
                                 lineEnd == std::string::npos ? std::string::npos : lineEnd - from),
                     0.667f, 0.667f, 0.667f});
                if (lineEnd == std::string::npos)
                    break;
                from = lineEnd + 1;
            }
        }
    }
    if (!tooltipLines.empty()) {
        const float lineAdvance = 10.0f * s;
        float tooltipWidth = 0.0f;
        for (const TooltipLine& line : tooltipLines) {
            tooltipWidth = std::max(tooltipWidth, textWidth(line.text, s));
        }
        tooltipWidth += 8.0f * s;
        const float tooltipHeight =
            static_cast<float>(tooltipLines.size()) * lineAdvance + 4.0f * s;
        const float tooltipX =
            std::clamp(static_cast<float>(cursorX) + 6.0f * s, 2.0f,
                       std::max(2.0f, static_cast<float>(width) - tooltipWidth - 2.0f));
        const float tooltipY =
            std::clamp(static_cast<float>(cursorY) - 6.0f * s - tooltipHeight, 2.0f,
                       std::max(2.0f, static_cast<float>(height) - tooltipHeight - 2.0f));
        addQuad(tooltipX - s, tooltipY - s, tooltipWidth + 2.0f * s, tooltipHeight + 2.0f * s,
                0.063f, 0.0f, 0.063f, 0.94f, false);
        addQuad(tooltipX, tooltipY, tooltipWidth, tooltipHeight, 0.16f, 0.0f, 0.39f, 0.94f, false);
        addQuad(tooltipX + s, tooltipY + s, tooltipWidth - 2.0f * s, tooltipHeight - 2.0f * s,
                0.063f, 0.0f, 0.063f, 0.94f, false);
        for (std::size_t line = 0; line < tooltipLines.size(); ++line) {
            addText(tooltipX + 4.0f * s,
                    tooltipY + 3.0f * s + static_cast<float>(line) * lineAdvance,
                    tooltipLines[line].text.c_str(), s, tooltipLines[line].red,
                    tooltipLines[line].green, tooltipLines[line].blue);
        }
        drawVertices(width, height, uiAtlas);
    }

    if (carried.empty())
        return;
    vertices.clear();
    const float cursorPixelX = static_cast<float>(cursorX);
    const float cursorPixelY = static_cast<float>(cursorY);
    drawItem({cursorPixelX - 9.0f * s, cursorPixelY - 9.0f * s, 18.0f * s, 18.0f * s}, carried);
    drawVertices(width, height, uiAtlas);
}

void InventoryUI::drawCartography(int width, int height, const Inventory& inventory,
                                  const ItemStack& carried, double cursorX, double cursorY,
                                  const ChestState& state, GLuint atlas, GLuint uiAtlas) {
    if (width <= 0 || height <= 0 || program == 0)
        return;
    blockAtlas = atlas;
    uiTextureAtlas = uiAtlas;
    iconAlpha = 1.0f;
    vertices.clear();
    blockVertices.clear();
    stonecutterRecipeTotal = 0; // the scroll bar of the stonecutter is not used here

    if (!cartographyTried) {
        cartographyTried = true;
        static const char* const files[CartographyTextureCount] = {
            "assets/textures/gui/cartography_table.png",
            "assets/textures/gui/cartography_table/map.png",
            "assets/textures/gui/cartography_table/scaled_map.png",
            "assets/textures/gui/cartography_table/duplicated_map.png",
            "assets/textures/gui/cartography_table/locked.png",
            "assets/textures/gui/cartography_table/error.png"};
        for (int index = 0; index < CartographyTextureCount; ++index) {
            LoadedImage image;
            if (loadPngRgba(files[index], image)) {
                // CARTOGRAPHY_GL_FIX: an old pending error must not fail this upload
                while (glGetError() != GL_NO_ERROR) {
                }
                cartographyTextures[index] = createTexture(image);
                if (cartographyTextures[index] == 0) {
                    while (glGetError() != GL_NO_ERROR) {
                    }
                    cartographyTextures[index] = createTexture(image);
                }
                cartographySizes[index][0] = image.width;
                cartographySizes[index][1] = image.height;
            }
        }
    }
    enum {
        PanelTexture,
        MapTexture,
        ScaledTexture,
        DuplicatedTexture,
        LockedTexture,
        ErrorTexture
    };

    const Layout layout = makeLayout(width, height, false);
    const float s = layout.s;
    const float slotBox = 18.0f * s;
    const float cursorPixelX = static_cast<float>(cursorX);
    const float cursorPixelY = static_cast<float>(cursorY);
    const int hoverSlot = slotAt(width, height, cursorX, cursorY, true, false);
    const int hoverTable = cartographySlotAt(width, height, cursorX, cursorY);
    const ItemStack& mapStack = state.slots[0];
    const ItemStack& materialStack = state.slots[1];
    const CartographyAction action = cartographyAction(mapStack, materialStack);
    const bool hasMap = cartographyIsMap(mapStack);
    int mapScale = 0;
    bool mapLocked = false;
    const bool mapKnown = hasMap && MapSystem::mapInfo(mapStack.durability, mapScale, mapLocked);

    addQuad(0.0f, 0.0f, static_cast<float>(width), static_cast<float>(height), 0.06f, 0.06f, 0.06f,
            0.72f, false);
    if (cartographyTextures[PanelTexture] != 0) {
        drawVertices(width, height, uiAtlas);
        addQuad(layout.panel.x, layout.panel.y, layout.panel.width, layout.panel.height, 1.0f, 1.0f,
                1.0f, 1.0f, true, 0.0f, 0.0f,
                176.0f / static_cast<float>(std::max(1, cartographySizes[PanelTexture][0])),
                166.0f / static_cast<float>(std::max(1, cartographySizes[PanelTexture][1])));
        drawVertices(width, height, cartographyTextures[PanelTexture]);
    } else {
        addPanel(layout.panel.x, layout.panel.y, layout.panel.width, layout.panel.height, s);
        for (int index = 0; index < static_cast<int>(Inventory::MainSlotCount); ++index) {
            const Rect r = mainSlotRect(layout, index);
            addInsetSlot(r.x, r.y, slotBox);
        }
        for (int column = 0; column < static_cast<int>(Inventory::HotbarSlotCount); ++column) {
            const Rect r = hotbarSlotRect(layout, column);
            addInsetSlot(r.x, r.y, slotBox);
        }
        for (int index = 0; index < 3; ++index) {
            const Rect r = cartographySlotRect(layout, index);
            addInsetSlot(r.x, r.y, slotBox);
        }
    }
    const auto drawSprite = [&](int texture, float guiX, float guiY) {
        if (cartographyTextures[texture] == 0)
            return;
        vertices.clear();
        addQuad(layout.panel.x + guiX * s, layout.panel.y + guiY * s,
                static_cast<float>(cartographySizes[texture][0]) * s,
                static_cast<float>(cartographySizes[texture][1]) * s, 1.0f, 1.0f, 1.0f, 1.0f, true,
                0.0f, 0.0f, 1.0f, 1.0f);
        drawVertices(width, height, cartographyTextures[texture]);
    };
    // the picture of the map in its frame; a smaller picture when it is zoomed out
    drawSprite(MapTexture, 67.0f, 13.0f);
    if (mapKnown) {
        const bool zooming = action == CartographyAction::Zoom;
        if (zooming)
            drawSprite(ScaledTexture, 67.0f, 13.0f);
        else if (action == CartographyAction::Copy)
            drawSprite(DuplicatedTexture, 67.0f, 13.0f);
        const float previewSize = (zooming ? 0.226f : 0.34f) * 128.0f * s;
        const float previewX = layout.panel.x + (zooming ? 85.0f : 86.0f) * s;
        const float previewY = layout.panel.y + (zooming ? 31.0f : 16.0f) * s;
        MapSystem::drawPreview(width, height, mapStack.durability, previewX, previewY, previewSize);
        if (mapLocked)
            drawSprite(LockedTexture, 35.0f, 31.0f);
    }
    if (hasMap && !materialStack.empty() && action == CartographyAction::None) {
        drawSprite(ErrorTexture, 35.0f, 31.0f); // the map can not be zoomed / locked any more
    }
    vertices.clear();

    const float titleR = 0.25f;
    addText(layout.panel.x + 8.0f * s, layout.panel.y + 6.0f * s, "Cartography Table", s, titleR,
            titleR, titleR, false);
    addText(layout.panel.x + 8.0f * s, layout.panel.y + 73.0f * s, "Inventory", s, titleR, titleR,
            titleR, false);
    if (hoverSlot >= 0) {
        const Rect r =
            hoverSlot < static_cast<int>(Inventory::MainSlotCount)
                ? mainSlotRect(layout, hoverSlot)
                : hotbarSlotRect(layout, hoverSlot - static_cast<int>(Inventory::MainSlotCount));
        addSlotHover(r.x, r.y, slotBox);
    }
    if (hoverTable == 0 || hoverTable == 1 ||
        (hoverTable == 2 && action != CartographyAction::None)) {
        const Rect r = cartographySlotRect(layout, hoverTable);
        addSlotHover(r.x, r.y, slotBox);
    }
    drawVertices(width, height, uiAtlas);

    // The result is only shown as an icon: its map is created when it is taken.
    const ItemStack resultIcon =
        action == CartographyAction::None
            ? ItemStack{}
            : ItemStack{Block::Air, 1, ToolType::None, 0, CraftItem::FilledMap};
    vertices.clear();
    const auto drawItem = [&](const Rect& r, const ItemStack& stack) {
        if (stack.empty())
            return;
        const float pad = 1.0f * s;
        const float size = r.width - 2.0f * pad;
        if (stack.isTool())
            addToolIcon(r.x + pad, r.y + pad, size, stack);
        else if (stack.isArmor())
            addArmorIcon(r.x + pad, r.y + pad, size, stack.armor, stack.durability,
                         stackHasEnchantments(stack));
        else if (stack.isCraftItem())
            addCraftItemIcon(r.x + pad, r.y + pad, size, stack.craftItem, stack.durability);
        else
            addBlockIcon(r.x + pad, r.y + pad, size, stack.type);
    };
    for (int index = 0; index < static_cast<int>(Inventory::MainSlotCount); ++index) {
        drawItem(mainSlotRect(layout, index), inventory.slot(static_cast<std::size_t>(index)));
    }
    for (int column = 0; column < static_cast<int>(Inventory::HotbarSlotCount); ++column) {
        drawItem(hotbarSlotRect(layout, column),
                 inventory.slot(Inventory::MainSlotCount + static_cast<std::size_t>(column)));
    }
    drawItem(cartographySlotRect(layout, 0), mapStack);
    drawItem(cartographySlotRect(layout, 1), materialStack);
    drawItem(cartographySlotRect(layout, 2), resultIcon);
    drawVertices(width, height, uiAtlas);

    vertices.clear();
    const auto drawCount = [&](const Rect& r, const ItemStack& stack) {
        if (!stack.empty() && shouldDisplayStackCount(stack.count)) {
            addStackCount(r.x, r.y, s, stack.count);
        }
    };
    for (int index = 0; index < static_cast<int>(Inventory::MainSlotCount); ++index) {
        drawCount(mainSlotRect(layout, index), inventory.slot(static_cast<std::size_t>(index)));
    }
    for (int column = 0; column < static_cast<int>(Inventory::HotbarSlotCount); ++column) {
        drawCount(hotbarSlotRect(layout, column),
                  inventory.slot(Inventory::MainSlotCount + static_cast<std::size_t>(column)));
    }
    drawCount(cartographySlotRect(layout, 1), materialStack);
    drawVertices(width, height, uiAtlas);

    // Tooltip (only while the cursor is empty).
    vertices.clear();
    ItemStack hovered{};
    if (hoverSlot >= 0)
        hovered = inventory.slot(static_cast<std::size_t>(hoverSlot));
    else if (hoverTable == 0)
        hovered = mapStack;
    else if (hoverTable == 1)
        hovered = materialStack;
    else if (hoverTable == 2)
        hovered = resultIcon;
    if (carried.empty() && !hovered.empty()) {
        std::string first = tooltipItemName(hovered);
        if (hoverTable == 2 ||
            (hovered.isCraftItem() && hovered.craftItem == CraftItem::FilledMap)) {
            const char* what = hoverTable == 2
                                   ? (action == CartographyAction::Zoom   ? "Zoomed out map"
                                      : action == CartographyAction::Copy ? "Map copy"
                                                                          : "Locked map")
                                   : nullptr;
            if (what != nullptr)
                first = what;
        }
        const float lineAdvance = 10.0f * s;
        const float boxWidth = textWidth(first, s) + 8.0f * s;
        const float boxHeight = lineAdvance + 4.0f * s;
        const float boxX = std::clamp(cursorPixelX + 6.0f * s, 2.0f,
                                      std::max(2.0f, static_cast<float>(width) - boxWidth - 2.0f));
        const float boxY =
            std::clamp(cursorPixelY - 6.0f * s - boxHeight, 2.0f,
                       std::max(2.0f, static_cast<float>(height) - boxHeight - 2.0f));
        addQuad(boxX - s, boxY - s, boxWidth + 2.0f * s, boxHeight + 2.0f * s, 0.063f, 0.0f, 0.063f,
                0.94f, false);
        addQuad(boxX, boxY, boxWidth, boxHeight, 0.16f, 0.0f, 0.39f, 0.94f, false);
        addQuad(boxX + s, boxY + s, boxWidth - 2.0f * s, boxHeight - 2.0f * s, 0.063f, 0.0f, 0.063f,
                0.94f, false);
        addText(boxX + 4.0f * s, boxY + 3.0f * s, first.c_str(), s);
    }
    drawVertices(width, height, uiAtlas);

    // Carried stack follows the cursor.
    if (!carried.empty()) {
        const Rect hand{cursorPixelX - slotBox * 0.5f, cursorPixelY - slotBox * 0.5f, slotBox,
                        slotBox};
        vertices.clear();
        drawItem(hand, carried);
        drawVertices(width, height, uiAtlas);
        vertices.clear();
        drawCount(hand, carried);
        drawVertices(width, height, uiAtlas);
    }
}

// LOOM: a panel drawn here (no gui texture needed). Slots: banner, dye, result, patterns.
static Rect loomSlotRect(const Layout& layout, int index) {
    // the places of gui/loom.png (a slot's rect starts one pixel before its item)
    if (index == 0)
        return guiRect(layout, 12.0f, 25.0f, 18.0f, 18.0f);
    if (index == 1)
        return guiRect(layout, 32.0f, 25.0f, 18.0f, 18.0f);
    if (index == 2)
        return guiRect(layout, 142.0f, 56.0f, 18.0f, 18.0f);
    if (index == 19) // the pattern item
        return guiRect(layout, 22.0f, 44.0f, 18.0f, 18.0f);
    const int button = index - 3; // a 4x4 window on the list of patterns
    return guiRect(layout, 60.0f + 14.0f * static_cast<float>(button % 4),
                   13.0f + 14.0f * static_cast<float>(button / 4), 14.0f, 14.0f);
}

void InventoryUI::addBannerFlat(float x, float y, float size, int color,
                                const std::vector<BannerLayer>& layers, float clothHeight) {
    const auto tile = [](int wool) {
        return TextureAtlasLayout::blockTileUv(
            static_cast<int>(TextureTile::WhiteWoolTexture) + wool);
    };
    const AtlasUvRect wood =
        TextureAtlasLayout::blockTileUv(static_cast<int>(TextureTile::BirchPlanks));
    const auto part = [&](const AtlasUvRect& uv, float px, float py, float pw, float ph) {
        appendQuad(blockVertices, x + size * px, y + size * py, size * pw, size * ph, 1.0f, 1.0f,
                   1.0f, iconAlpha, true, uv.u0, uv.vTop, uv.u1, uv.vBottom);
    };
    // with a cloth height: only the cloth, filling size x clothHeight (the loom screen)
    const bool whole = clothHeight <= 0.0f;
    const float left = whole ? 0.22f : 0.0f, top = whole ? 0.10f : 0.0f;
    const float wide = whole ? 0.56f : 1.0f;
    const float tall = whole ? 0.70f : clothHeight / size;
    if (whole)
        part(wood, 0.45f, 0.05f, 0.10f, 0.90f);
    part(tile(color), left, top, wide, tall);
    if (whole)
        part(wood, 0.18f, 0.06f, 0.64f, 0.08f);
    for (const BannerLayer& layer : layers)
        for (const BannerRect& r : bannerPatternRects(layer.pattern)) // y is from the bottom
            part(tile(layer.color), left + wide * r.x0, top + tall * (1.0f - r.y1),
                 wide * (r.x1 - r.x0), tall * (r.y1 - r.y0));
}

int InventoryUI::loomSlotAt(int width, int height, double cursorX, double cursorY) const {
    if (width <= 0 || height <= 0)
        return -1;
    const Layout layout = makeLayout(width, height, false);
    for (int index = 0; index < 3 + 17; ++index) {
        if (loomSlotRect(layout, index)
                .contains(static_cast<float>(cursorX), static_cast<float>(cursorY)))
            return index;
    }
    return -1;
}

void InventoryUI::drawLoom(int width, int height, const Inventory& inventory,
                           const ItemStack& carried, double cursorX, double cursorY,
                           const ChestState& state, int pattern, int scrollRow, GLuint atlas,
                           GLuint uiAtlas) {
    if (width <= 0 || height <= 0 || program == 0)
        return;
    blockAtlas = atlas;
    uiTextureAtlas = uiAtlas;
    iconAlpha = 1.0f;
    vertices.clear();
    blockVertices.clear();
    stonecutterRecipeTotal = 0;

    const Layout layout = makeLayout(width, height, false);
    const float s = layout.s;
    const float slotBox = 18.0f * s;
    const float cursorPixelX = static_cast<float>(cursorX);
    const float cursorPixelY = static_cast<float>(cursorY);
    const int hoverSlot = slotAt(width, height, cursorX, cursorY, true, false);
    const int hoverTable = loomSlotAt(width, height, cursorX, cursorY);
    const ItemStack& banner = state.slots[0];
    const ItemStack& dye = state.slots[1];
    const LoomOffer offer = makeLoomOffer(banner, dye, pattern, state.slots[2]);

    addQuad(0.0f, 0.0f, static_cast<float>(width), static_cast<float>(height), 0.06f, 0.06f, 0.06f,
            0.72f, false);
    if (!loomTried) {
        loomTried = true;
        // each sprite under its current name and its older one; missing ones are just skipped
        static const char* const files[9][2] = {
            {"loom.png", "loom.png"},
            {"pattern.png", "pattern.png"},
            {"pattern_selected.png", "pattern_selected.png"},
            {"pattern_highlighted.png", "pattern_highlighted.png"},
            {"scroller_disabled.png", "scroller_disabled.png"},
            {"banner.png", "banner_slot.png"},
            {"dye.png", "dye_slot.png"},
            {"banner_pattern.png", "pattern_slot.png"},
            {"scroller.png", "scroller.png"}};
        static const char* const folders[5] = {
            "assets/textures/gui/", "assets/textures/gui/loom/",
            "assets/textures/gui/sprites/container/loom/",
            "assets/textures/gui/sprites/container/slot/", "assets/textures/gui/slot/"};
        for (int index = 0; index < 9; ++index) {
            for (const char* name : files[index]) {
                for (const char* folder : folders) {
                    const std::string path = std::string(folder) + name;
                    LoadedImage image;
                    if (loomTextures[index] != 0 || !std::filesystem::exists(path) ||
                        !loadPngRgba(path, image))
                        continue;
                    while (glGetError() != GL_NO_ERROR) {
                    }
                    loomTextures[index] = createTexture(image);
                    loomSizes[index][0] = image.width;
                    loomSizes[index][1] = image.height;
                }
            }
        }
    }
    if (loomTextures[0] != 0) {
        drawVertices(width, height, uiAtlas);
        vertices.clear();
        addQuad(layout.panel.x, layout.panel.y, layout.panel.width, layout.panel.height, 1.0f, 1.0f,
                1.0f, 1.0f, true, 0.0f, 0.0f,
                176.0f / static_cast<float>(std::max(1, loomSizes[0][0])),
                166.0f / static_cast<float>(std::max(1, loomSizes[0][1])));
        drawVertices(width, height, loomTextures[0]);
        vertices.clear();
    } else {
        addPanel(layout.panel.x, layout.panel.y, layout.panel.width, layout.panel.height, s);
        for (int index = 0; index < static_cast<int>(Inventory::MainSlotCount); ++index) {
            const Rect r = mainSlotRect(layout, index);
            addInsetSlot(r.x, r.y, slotBox);
        }
        for (int column = 0; column < static_cast<int>(Inventory::HotbarSlotCount); ++column) {
            const Rect r = hotbarSlotRect(layout, column);
            addInsetSlot(r.x, r.y, slotBox);
        }
        for (int index : {0, 1, 2, 19}) {
            const Rect r = loomSlotRect(layout, index);
            addInsetSlot(r.x, r.y, slotBox);
        }
    }
    // one sprite at its own size, at a place of the 176x166 panel
    const auto loomSprite = [&](int index, float guiX, float guiY) {
        if (loomTextures[index] == 0)
            return;
        drawVertices(width, height, uiAtlas);
        vertices.clear();
        addQuad(layout.panel.x + guiX * s, layout.panel.y + guiY * s,
                static_cast<float>(loomSizes[index][0]) * s,
                static_cast<float>(loomSizes[index][1]) * s, 1.0f, 1.0f, 1.0f, 1.0f, true, 0.0f,
                0.0f, 1.0f, 1.0f);
        drawVertices(width, height, loomTextures[index]);
        vertices.clear();
    };
    if (banner.empty())
        loomSprite(5, 13.0f, 26.0f);
    if (dye.empty())
        loomSprite(6, 33.0f, 26.0f);
    const ItemStack& patternItem = state.slots[2];
    if (patternItem.empty())
        loomSprite(7, 23.0f, 45.0f);
    // as in Minecraft, the patterns appear once there is a banner and a dye
    const bool showPatterns = loomIsBanner(banner) && loomIsDye(dye) &&
                              bannerItemLayers(banner.type).size() < BannerMaxLayers;
    const std::vector<int> available = loomPatterns(patternItem);
    const int count = static_cast<int>(available.size());
    const int lastRow = std::max(0, (count + 3) / 4 - 4);
    const int first = 4 * std::clamp(scrollRow, 0, lastRow);
    const int shown = showPatterns ? std::min(16, count - first) : 0;
    if (showPatterns && lastRow > 0) // the scroll bar runs beside the grid
        loomSprite(8, 119.0f,
                   13.0f + 41.0f * static_cast<float>(first / 4) / static_cast<float>(lastRow));
    else
        loomSprite(4, 119.0f, 13.0f);
    for (int index = 0; index < shown; ++index) {
        const Rect r = loomSlotRect(layout, 3 + index);
        const int state = available[static_cast<std::size_t>(first + index)] == pattern ||
                                  loomIsPatternItem(patternItem) ? 2 : hoverTable == 3 + index ? 3 : 1;
        if (loomTextures[state] != 0) {
            drawVertices(width, height, uiAtlas);
            vertices.clear();
            addQuad(r.x, r.y, r.width, r.height, 1.0f, 1.0f, 1.0f, 1.0f, true, 0.0f, 0.0f, 1.0f,
                    1.0f);
            drawVertices(width, height, loomTextures[state]);
            vertices.clear();
        } else { // no sprite: a plain button, blue when chosen
            const float tone = state == 2 ? 0.35f : state == 3 ? 0.75f : 0.55f;
            addQuad(r.x, r.y, r.width, r.height, tone, tone, state == 2 ? 0.95f : tone, 1.0f,
                    false);
        }
    }
    const float ink = 0.25f;
    addText(layout.panel.x + 8.0f * s, layout.panel.y + 6.0f * s, "Loom", s, ink, ink, ink, false);
    addText(layout.panel.x + 8.0f * s, layout.panel.y + 73.0f * s, "Inventory", s, ink, ink, ink,
            false);
    if (hoverSlot >= 0) {
        const Rect r =
            hoverSlot < static_cast<int>(Inventory::MainSlotCount)
                ? mainSlotRect(layout, hoverSlot)
                : hotbarSlotRect(layout, hoverSlot - static_cast<int>(Inventory::MainSlotCount));
        addSlotHover(r.x, r.y, slotBox);
    }
    if ((hoverTable >= 0 && hoverTable < 3) || hoverTable == 19) {
        const Rect r = loomSlotRect(layout, hoverTable);
        addSlotHover(r.x, r.y, slotBox);
    }
    drawVertices(width, height, uiAtlas);

    vertices.clear();
    const auto drawItem = [&](const Rect& r, const ItemStack& stack) {
        if (stack.empty())
            return;
        const float pad = 1.0f * s;
        const float size = r.width - 2.0f * pad;
        if (stack.isTool())
            addToolIcon(r.x + pad, r.y + pad, size, stack);
        else if (stack.isArmor())
            addArmorIcon(r.x + pad, r.y + pad, size, stack.armor, stack.durability,
                         stackHasEnchantments(stack));
        else if (stack.isCraftItem())
            addCraftItemIcon(r.x + pad, r.y + pad, size, stack.craftItem, stack.durability);
        else
            addBlockIcon(r.x + pad, r.y + pad, size, stack.type);
    };
    for (int index = 0; index < static_cast<int>(Inventory::MainSlotCount); ++index)
        drawItem(mainSlotRect(layout, index), inventory.slot(static_cast<std::size_t>(index)));
    for (int column = 0; column < static_cast<int>(Inventory::HotbarSlotCount); ++column)
        drawItem(hotbarSlotRect(layout, column),
                 inventory.slot(Inventory::MainSlotCount + static_cast<std::size_t>(column)));
    drawItem(loomSlotRect(layout, 0), banner);
    drawItem(loomSlotRect(layout, 1), dye);
    drawItem(loomSlotRect(layout, 19), patternItem);
    // each button: the pattern on the banner's colour, in the dye's colour
    const int cloth = showPatterns ? bannerColor(banner.type) : 0;
    const int paint = showPatterns ? static_cast<int>(dyeColorOf(dye.craftItem)) : 15;
    for (int index = 0; index < shown; ++index) {
        const Rect r = loomSlotRect(layout, 3 + index);
        addBannerFlat(r.x + 3.0f * s, r.y + s, 8.0f * s, cloth,
                      {{available[static_cast<std::size_t>(first + index)], paint}}, 12.0f * s);
    }
    if (offer.valid) { // the result, and a large preview above it
        const Rect r = loomSlotRect(layout, 2);
        addBannerFlat(r.x + s, r.y + s, 16.0f * s, offer.color, offer.layers);
        addBannerFlat(layout.panel.x + 141.0f * s, layout.panel.y + 7.0f * s, 20.0f * s,
                      offer.color, offer.layers, 40.0f * s);
    }
    drawVertices(width, height, uiAtlas);

    vertices.clear();
    const auto drawCount = [&](const Rect& r, const ItemStack& stack) {
        if (!stack.empty() && shouldDisplayStackCount(stack.count))
            addStackCount(r.x, r.y, s, stack.count);
    };
    for (int index = 0; index < static_cast<int>(Inventory::MainSlotCount); ++index)
        drawCount(mainSlotRect(layout, index), inventory.slot(static_cast<std::size_t>(index)));
    for (int column = 0; column < static_cast<int>(Inventory::HotbarSlotCount); ++column)
        drawCount(hotbarSlotRect(layout, column),
                  inventory.slot(Inventory::MainSlotCount + static_cast<std::size_t>(column)));
    drawCount(loomSlotRect(layout, 0), banner);
    drawCount(loomSlotRect(layout, 1), dye);
    if (hoverTable >= 3 && hoverTable - 3 < shown) // name of the pattern under the cursor
        addText(layout.panel.x + 40.0f * s, layout.panel.y + 4.0f * s,
                BannerPatternNames[available[static_cast<std::size_t>(first + hoverTable - 3)]],
                s, ink, ink, ink, false);
    drawVertices(width, height, uiAtlas);

    if (!carried.empty()) {
        const Rect hand{cursorPixelX - slotBox * 0.5f, cursorPixelY - slotBox * 0.5f, slotBox,
                        slotBox};
        vertices.clear();
        drawItem(hand, carried);
        drawVertices(width, height, uiAtlas);
        vertices.clear();
        drawCount(hand, carried);
        drawVertices(width, height, uiAtlas);
    }
}

// ANVIL: gui/anvil.png. Slots: 0 = item, 1 = sacrifice / material, 2 = result.
static Rect anvilSlotRect(const Layout& layout, int index, bool smithing) {
    static const float anvil[3] = {26.0f, 75.0f, 133.0f};
    static const float table[3] = {25.0f, 43.0f, 97.0f}; // SMITHING
    return guiRect(layout, (smithing ? table : anvil)[index], smithing ? 47.0f : 46.0f, 18.0f,
                   18.0f);
}

int InventoryUI::anvilSlotAt(int width, int height, double cursorX, double cursorY) const {
    if (width <= 0 || height <= 0)
        return -1;
    const Layout layout = makeLayout(width, height, false);
    for (int index = 0; index < 3; ++index) {
        if (anvilSlotRect(layout, index, smithingMode)
                .contains(static_cast<float>(cursorX), static_cast<float>(cursorY)))
            return index;
    }
    return -1;
}

void InventoryUI::drawAnvil(int width, int height, const Inventory& inventory,
                            const ItemStack& carried, double cursorX, double cursorY,
                            const ChestState& state, int experienceLevel, GLuint atlas,
                            GLuint uiAtlas) {
    if (width <= 0 || height <= 0 || program == 0)
        return;
    blockAtlas = atlas;
    uiTextureAtlas = uiAtlas;
    iconAlpha = 1.0f;
    vertices.clear();
    blockVertices.clear();
    stonecutterRecipeTotal = 0;

    if (!anvilTried) {
        anvilTried = true;
        static const char* const files[4] = {"assets/textures/gui/anvil.png",
                                             "assets/textures/gui/anvil/error.png",
                                             "assets/textures/gui/anvil/text_field_disabled.png",
                                             "assets/textures/gui/smithing.png"};
        for (int index = 0; index < 4; ++index) {
            LoadedImage image;
            if (loadPngRgba(files[index], image)) {
                while (glGetError() != GL_NO_ERROR) {
                }
                anvilTextures[index] = createTexture(image);
                anvilSizes[index][0] = image.width;
                anvilSizes[index][1] = image.height;
            }
        }
    }

    const Layout layout = makeLayout(width, height, false);
    const float s = layout.s;
    const float slotBox = 18.0f * s;
    const float cursorPixelX = static_cast<float>(cursorX);
    const float cursorPixelY = static_cast<float>(cursorY);
    const int hoverSlot = slotAt(width, height, cursorX, cursorY, true, false);
    const int hoverTable = anvilSlotAt(width, height, cursorX, cursorY);
    const ItemStack& left = state.slots[0];
    const ItemStack& right = state.slots[1];
    AnvilOffer offer;
    if (smithingMode) { // no level cost
        offer.result = smithingResult(left, right);
        offer.valid = !offer.result.empty();
    } else {
        offer = makeAnvilOffer(left, right);
    }
    const int panel = smithingMode ? 3 : 0;
    const ItemStack resultIcon = offer.valid && !offer.tooExpensive ? offer.result : ItemStack{};

    addQuad(0.0f, 0.0f, static_cast<float>(width), static_cast<float>(height), 0.06f, 0.06f, 0.06f,
            0.72f, false);
    if (anvilTextures[panel] != 0) {
        drawVertices(width, height, uiAtlas);
        addQuad(layout.panel.x, layout.panel.y, layout.panel.width, layout.panel.height, 1.0f, 1.0f,
                1.0f, 1.0f, true, 0.0f, 0.0f,
                176.0f / static_cast<float>(std::max(1, anvilSizes[panel][0])),
                166.0f / static_cast<float>(std::max(1, anvilSizes[panel][1])));
        drawVertices(width, height, anvilTextures[panel]);
    } else {
        addPanel(layout.panel.x, layout.panel.y, layout.panel.width, layout.panel.height, s);
        for (int index = 0; index < static_cast<int>(Inventory::MainSlotCount); ++index) {
            const Rect r = mainSlotRect(layout, index);
            addInsetSlot(r.x, r.y, slotBox);
        }
        for (int column = 0; column < static_cast<int>(Inventory::HotbarSlotCount); ++column) {
            const Rect r = hotbarSlotRect(layout, column);
            addInsetSlot(r.x, r.y, slotBox);
        }
        for (int index = 0; index < 3; ++index) {
            const Rect r = anvilSlotRect(layout, index, smithingMode);
            addInsetSlot(r.x, r.y, slotBox);
        }
    }
    const auto drawSprite = [&](int texture, float guiX, float guiY) {
        if (anvilTextures[texture] == 0)
            return;
        vertices.clear();
        addQuad(layout.panel.x + guiX * s, layout.panel.y + guiY * s,
                static_cast<float>(anvilSizes[texture][0]) * s,
                static_cast<float>(anvilSizes[texture][1]) * s, 1.0f, 1.0f, 1.0f, 1.0f, true, 0.0f,
                0.0f, 1.0f, 1.0f);
        drawVertices(width, height, anvilTextures[texture]);
    };
    if (!smithingMode)
        drawSprite(2, 59.0f, 20.0f); // renaming is not available yet
    if (!left.empty() && !right.empty() && !offer.valid)
        drawSprite(1, smithingMode ? 65.0f : 99.0f, smithingMode ? 46.0f : 45.0f);
    vertices.clear();

    const float titleR = 0.25f;
    addText(layout.panel.x + 60.0f * s, layout.panel.y + 6.0f * s, smithingMode ? "Upgrade Gear" : "Repair & Name", s, titleR,
            titleR, titleR, false);
    addText(layout.panel.x + 8.0f * s, layout.panel.y + 73.0f * s, "Inventory", s, titleR, titleR,
            titleR, false);
    if (offer.valid && !smithingMode) {
        const std::string cost = offer.tooExpensive
                                     ? std::string("Too Expensive!")
                                     : "Enchantment Cost: " + std::to_string(offer.levelCost);
        const bool affordable = !offer.tooExpensive && experienceLevel >= offer.levelCost;
        addText(layout.panel.x + 168.0f * s - textWidth(cost, s), layout.panel.y + 67.0f * s,
                cost.c_str(), s, affordable ? 0.5f : 1.0f, affordable ? 1.0f : 0.38f,
                affordable ? 0.13f : 0.38f);
    }
    if (hoverSlot >= 0) {
        const Rect r =
            hoverSlot < static_cast<int>(Inventory::MainSlotCount)
                ? mainSlotRect(layout, hoverSlot)
                : hotbarSlotRect(layout, hoverSlot - static_cast<int>(Inventory::MainSlotCount));
        addSlotHover(r.x, r.y, slotBox);
    }
    if (hoverTable >= 0) {
        const Rect r = anvilSlotRect(layout, hoverTable, smithingMode);
        addSlotHover(r.x, r.y, slotBox);
    }
    drawVertices(width, height, uiAtlas);

    vertices.clear();
    const auto drawItem = [&](const Rect& r, const ItemStack& stack) {
        if (stack.empty())
            return;
        const float pad = 1.0f * s;
        const float size = r.width - 2.0f * pad;
        if (stack.isTool())
            addToolIcon(r.x + pad, r.y + pad, size, stack);
        else if (stack.isArmor())
            addArmorIcon(r.x + pad, r.y + pad, size, stack.armor, stack.durability,
                         stackHasEnchantments(stack));
        else if (stack.isCraftItem())
            addCraftItemIcon(r.x + pad, r.y + pad, size, stack.craftItem, stack.durability);
        else
            addBlockIcon(r.x + pad, r.y + pad, size, stack.type);
    };
    for (int index = 0; index < static_cast<int>(Inventory::MainSlotCount); ++index) {
        drawItem(mainSlotRect(layout, index), inventory.slot(static_cast<std::size_t>(index)));
    }
    for (int column = 0; column < static_cast<int>(Inventory::HotbarSlotCount); ++column) {
        drawItem(hotbarSlotRect(layout, column),
                 inventory.slot(Inventory::MainSlotCount + static_cast<std::size_t>(column)));
    }
    drawItem(anvilSlotRect(layout, 0, smithingMode), left);
    drawItem(anvilSlotRect(layout, 1, smithingMode), right);
    drawItem(anvilSlotRect(layout, 2, smithingMode), resultIcon);
    drawVertices(width, height, uiAtlas);

    vertices.clear();
    const auto drawCount = [&](const Rect& r, const ItemStack& stack) {
        if (!stack.empty() && shouldDisplayStackCount(stack.count)) {
            addStackCount(r.x, r.y, s, stack.count);
        }
    };
    for (int index = 0; index < static_cast<int>(Inventory::MainSlotCount); ++index) {
        drawCount(mainSlotRect(layout, index), inventory.slot(static_cast<std::size_t>(index)));
    }
    for (int column = 0; column < static_cast<int>(Inventory::HotbarSlotCount); ++column) {
        drawCount(hotbarSlotRect(layout, column),
                  inventory.slot(Inventory::MainSlotCount + static_cast<std::size_t>(column)));
    }
    drawCount(anvilSlotRect(layout, 0, smithingMode), left);
    drawCount(anvilSlotRect(layout, 1, smithingMode), right);
    drawVertices(width, height, uiAtlas);

    // Tooltip (only while the cursor is empty).
    vertices.clear();
    ItemStack hovered{};
    if (hoverSlot >= 0)
        hovered = inventory.slot(static_cast<std::size_t>(hoverSlot));
    else if (hoverTable == 0)
        hovered = left;
    else if (hoverTable == 1)
        hovered = right;
    else if (hoverTable == 2)
        hovered = resultIcon;
    if (carried.empty() && !hovered.empty()) {
        const std::string first = tooltipItemName(hovered);
        const float lineAdvance = 10.0f * s;
        const float boxWidth = textWidth(first, s) + 8.0f * s;
        const float boxHeight = lineAdvance + 4.0f * s;
        const float boxX = std::clamp(cursorPixelX + 6.0f * s, 2.0f,
                                      std::max(2.0f, static_cast<float>(width) - boxWidth - 2.0f));
        const float boxY =
            std::clamp(cursorPixelY - 6.0f * s - boxHeight, 2.0f,
                       std::max(2.0f, static_cast<float>(height) - boxHeight - 2.0f));
        addQuad(boxX - s, boxY - s, boxWidth + 2.0f * s, boxHeight + 2.0f * s, 0.063f, 0.0f, 0.063f,
                0.94f, false);
        addQuad(boxX, boxY, boxWidth, boxHeight, 0.16f, 0.0f, 0.39f, 0.94f, false);
        addQuad(boxX + s, boxY + s, boxWidth - 2.0f * s, boxHeight - 2.0f * s, 0.063f, 0.0f, 0.063f,
                0.94f, false);
        addText(boxX + 4.0f * s, boxY + 3.0f * s, first.c_str(), s);
    }
    drawVertices(width, height, uiAtlas);

    // Carried stack follows the cursor.
    if (!carried.empty()) {
        const Rect hand{cursorPixelX - slotBox * 0.5f, cursorPixelY - slotBox * 0.5f, slotBox,
                        slotBox};
        vertices.clear();
        drawItem(hand, carried);
        drawVertices(width, height, uiAtlas);
        vertices.clear();
        drawCount(hand, carried);
        drawVertices(width, height, uiAtlas);
    }
}

// REDSTONE_GRINDSTONE: gui/grindstone.png (or gui/container/grindstone.png). 0 / 1 = inputs, 2 = result.
static Rect grindstoneSlotRect(const Layout& layout, int index) {
    static const float xs[3] = {48.0f, 48.0f, 128.0f};
    static const float ys[3] = {18.0f, 39.0f, 33.0f};
    return guiRect(layout, xs[index], ys[index], 18.0f, 18.0f);
}

int InventoryUI::grindstoneSlotAt(int width, int height, double cursorX, double cursorY) const {
    if (width <= 0 || height <= 0)
        return -1;
    const Layout layout = makeLayout(width, height, false);
    for (int index = 0; index < 3; ++index) {
        if (grindstoneSlotRect(layout, index)
                .contains(static_cast<float>(cursorX), static_cast<float>(cursorY)))
            return index;
    }
    return -1;
}

void InventoryUI::drawGrindstone(int width, int height, const Inventory& inventory,
                                 const ItemStack& carried, double cursorX, double cursorY,
                                 const ChestState& state, GLuint atlas, GLuint uiAtlas) {
    if (width <= 0 || height <= 0 || program == 0)
        return;
    blockAtlas = atlas;
    uiTextureAtlas = uiAtlas;
    iconAlpha = 1.0f;
    vertices.clear();
    blockVertices.clear();
    stonecutterRecipeTotal = 0;

    if (!grindstoneTried) {
        grindstoneTried = true;
        static const char* const files[2] = {"assets/textures/gui/grindstone.png",
                                             "assets/textures/gui/container/grindstone.png"};
        for (const char* file : files) {
            LoadedImage image;
            if (loadPngRgba(file, image)) {
                while (glGetError() != GL_NO_ERROR) {
                }
                grindstoneTexture = createTexture(image);
                grindstoneSize[0] = image.width;
                grindstoneSize[1] = image.height;
                break;
            }
        }
    }

    const Layout layout = makeLayout(width, height, false);
    const float s = layout.s;
    const float slotBox = 18.0f * s;
    const float cursorPixelX = static_cast<float>(cursorX);
    const float cursorPixelY = static_cast<float>(cursorY);
    const int hoverSlot = slotAt(width, height, cursorX, cursorY, true, false);
    const int hoverTable = grindstoneSlotAt(width, height, cursorX, cursorY);
    const ItemStack& left = state.slots[0];
    const ItemStack& right = state.slots[1];
    const GrindstoneOffer offer = makeGrindstoneOffer(left, right);
    const ItemStack resultIcon = offer.valid ? offer.result : ItemStack{};

    addQuad(0.0f, 0.0f, static_cast<float>(width), static_cast<float>(height), 0.06f, 0.06f, 0.06f,
            0.72f, false);
    if (grindstoneTexture != 0) {
        drawVertices(width, height, uiAtlas);
        addQuad(layout.panel.x, layout.panel.y, layout.panel.width, layout.panel.height, 1.0f, 1.0f,
                1.0f, 1.0f, true, 0.0f, 0.0f,
                176.0f / static_cast<float>(std::max(1, grindstoneSize[0])),
                166.0f / static_cast<float>(std::max(1, grindstoneSize[1])));
        drawVertices(width, height, grindstoneTexture);
    } else {
        addPanel(layout.panel.x, layout.panel.y, layout.panel.width, layout.panel.height, s);
        for (int index = 0; index < static_cast<int>(Inventory::MainSlotCount); ++index) {
            const Rect r = mainSlotRect(layout, index);
            addInsetSlot(r.x, r.y, slotBox);
        }
        for (int column = 0; column < static_cast<int>(Inventory::HotbarSlotCount); ++column) {
            const Rect r = hotbarSlotRect(layout, column);
            addInsetSlot(r.x, r.y, slotBox);
        }
        for (int index = 0; index < 3; ++index) {
            const Rect r = grindstoneSlotRect(layout, index);
            addInsetSlot(r.x, r.y, slotBox);
        }
    }
    vertices.clear();
    const float titleR = 0.25f;
    addText(layout.panel.x + 60.0f * s, layout.panel.y + 6.0f * s, "Repair & Disenchant", s, titleR,
            titleR, titleR, false);
    addText(layout.panel.x + 8.0f * s, layout.panel.y + 73.0f * s, "Inventory", s, titleR, titleR,
            titleR, false);
    if (offer.valid) {
        const std::string xp = "XP +" + std::to_string(offer.experience);
        addText(layout.panel.x + 168.0f * s - textWidth(xp, s), layout.panel.y + 58.0f * s,
                xp.c_str(), s, 0.5f, 1.0f, 0.13f);
    }
    if (hoverSlot >= 0) {
        const Rect r =
            hoverSlot < static_cast<int>(Inventory::MainSlotCount)
                ? mainSlotRect(layout, hoverSlot)
                : hotbarSlotRect(layout, hoverSlot - static_cast<int>(Inventory::MainSlotCount));
        addSlotHover(r.x, r.y, slotBox);
    }
    if (hoverTable >= 0) {
        const Rect r = grindstoneSlotRect(layout, hoverTable);
        addSlotHover(r.x, r.y, slotBox);
    }
    drawVertices(width, height, uiAtlas);

    vertices.clear();
    const auto drawItem = [&](const Rect& r, const ItemStack& stack) {
        if (stack.empty())
            return;
        const float pad = 1.0f * s;
        const float size = r.width - 2.0f * pad;
        if (stack.isTool())
            addToolIcon(r.x + pad, r.y + pad, size, stack);
        else if (stack.isArmor())
            addArmorIcon(r.x + pad, r.y + pad, size, stack.armor, stack.durability,
                         stackHasEnchantments(stack));
        else if (stack.isCraftItem())
            addCraftItemIcon(r.x + pad, r.y + pad, size, stack.craftItem, stack.durability);
        else
            addBlockIcon(r.x + pad, r.y + pad, size, stack.type);
    };
    for (int index = 0; index < static_cast<int>(Inventory::MainSlotCount); ++index)
        drawItem(mainSlotRect(layout, index), inventory.slot(static_cast<std::size_t>(index)));
    for (int column = 0; column < static_cast<int>(Inventory::HotbarSlotCount); ++column)
        drawItem(hotbarSlotRect(layout, column),
                 inventory.slot(Inventory::MainSlotCount + static_cast<std::size_t>(column)));
    drawItem(grindstoneSlotRect(layout, 0), left);
    drawItem(grindstoneSlotRect(layout, 1), right);
    drawItem(grindstoneSlotRect(layout, 2), resultIcon);
    drawVertices(width, height, uiAtlas);

    vertices.clear();
    const auto drawCount = [&](const Rect& r, const ItemStack& stack) {
        if (!stack.empty() && shouldDisplayStackCount(stack.count))
            addStackCount(r.x, r.y, s, stack.count);
    };
    for (int index = 0; index < static_cast<int>(Inventory::MainSlotCount); ++index)
        drawCount(mainSlotRect(layout, index), inventory.slot(static_cast<std::size_t>(index)));
    for (int column = 0; column < static_cast<int>(Inventory::HotbarSlotCount); ++column)
        drawCount(hotbarSlotRect(layout, column),
                  inventory.slot(Inventory::MainSlotCount + static_cast<std::size_t>(column)));
    drawCount(grindstoneSlotRect(layout, 0), left);
    drawCount(grindstoneSlotRect(layout, 1), right);
    drawVertices(width, height, uiAtlas);

    vertices.clear();
    ItemStack hovered{};
    if (hoverSlot >= 0)
        hovered = inventory.slot(static_cast<std::size_t>(hoverSlot));
    else if (hoverTable == 0)
        hovered = left;
    else if (hoverTable == 1)
        hovered = right;
    else if (hoverTable == 2)
        hovered = resultIcon;
    if (carried.empty() && !hovered.empty()) {
        const std::string first = tooltipItemName(hovered);
        const float lineAdvance = 10.0f * s;
        const float boxWidth = textWidth(first, s) + 8.0f * s;
        const float boxHeight = lineAdvance + 4.0f * s;
        const float boxX = std::clamp(cursorPixelX + 6.0f * s, 2.0f,
                                      std::max(2.0f, static_cast<float>(width) - boxWidth - 2.0f));
        const float boxY =
            std::clamp(cursorPixelY - 6.0f * s - boxHeight, 2.0f,
                       std::max(2.0f, static_cast<float>(height) - boxHeight - 2.0f));
        addQuad(boxX - s, boxY - s, boxWidth + 2.0f * s, boxHeight + 2.0f * s, 0.063f, 0.0f, 0.063f,
                0.94f, false);
        addQuad(boxX, boxY, boxWidth, boxHeight, 0.16f, 0.0f, 0.39f, 0.94f, false);
        addQuad(boxX + s, boxY + s, boxWidth - 2.0f * s, boxHeight - 2.0f * s, 0.063f, 0.0f, 0.063f,
                0.94f, false);
        addText(boxX + 4.0f * s, boxY + 3.0f * s, first.c_str(), s);
    }
    drawVertices(width, height, uiAtlas);

    if (!carried.empty()) {
        const Rect hand{cursorPixelX - slotBox * 0.5f, cursorPixelY - slotBox * 0.5f, slotBox,
                        slotBox};
        vertices.clear();
        drawItem(hand, carried);
        drawVertices(width, height, uiAtlas);
        vertices.clear();
        drawCount(hand, carried);
        drawVertices(width, height, uiAtlas);
    }
}

// HOPPER_UI: the hopper screen. Its 5 slots are the first 5 of a ChestState. The panel is
// vanilla's 176 x 133 hopper panel: its 96 px inventory part sits where every other screen has it,
// so the hopper panel fills the bottom 133 px of the usual 166 px panel.
// REDSTONE_DISPENSER_UI: grid = true gives the 3x3 slots of a dispenser / dropper (panel is the
// whole 166 high one).
static Rect hopperSlotRect(const Layout& layout, int index, bool grid = false) {
    const float s = layout.s;
    if (grid) {
        return Rect{layout.panel.x + (61.0f + 18.0f * static_cast<float>(index % 3)) * s,
                    layout.panel.y + (16.0f + 18.0f * static_cast<float>(index / 3)) * s, 18.0f * s,
                    18.0f * s};
    }
    return Rect{layout.panel.x + (43.0f + 18.0f * static_cast<float>(index)) * s,
                layout.panel.y + 52.0f * s, 18.0f * s, 18.0f * s};
}

int InventoryUI::hopperSlotAt(int width, int height, double cursorX, double cursorY) const {
    if (width <= 0 || height <= 0)
        return -1;
    const Layout layout = makeLayout(width, height, false);
    const float x = static_cast<float>(cursorX);
    const float y = static_cast<float>(cursorY);
    for (int index = 0; index < (dispenserMode ? static_cast<int>(DispenserSlotCount)
                                               : static_cast<int>(HopperSlotCount));
         ++index) {
        if (hopperSlotRect(layout, index, dispenserMode).contains(x, y))
            return index;
    }
    return -1;
}

void InventoryUI::drawHopper(int width, int height, const Inventory& inventory,
                             const ItemStack& carried, double cursorX, double cursorY,
                             const ChestState& hopper, GLuint atlas, GLuint uiAtlas,
                             bool crafterPowered) {
    if (width <= 0 || height <= 0 || program == 0)
        return;
    blockAtlas = atlas;
    uiTextureAtlas = uiAtlas;
    iconAlpha = 1.0f;
    vertices.clear();
    blockVertices.clear();

    const Layout layout = makeLayout(width, height, false);
    const float s = layout.s;
    const float slotBox = 18.0f * s;
    const float cursorPixelX = static_cast<float>(cursorX);
    const float cursorPixelY = static_cast<float>(cursorY);
    const int hoverSlot = slotAt(width, height, cursorX, cursorY, true, false);
    const int hoverHopper = hopperSlotAt(width, height, cursorX, cursorY);
    const int hopperSlots =
        (dispenserMode ? static_cast<int>(DispenserSlotCount) : static_cast<int>(HopperSlotCount));

    addQuad(0.0f, 0.0f, static_cast<float>(width), static_cast<float>(height), 0.06f, 0.06f, 0.06f,
            0.72f, false);
    // HOPPER_POLISH: gui/hopper.png (176 x 133, top-left of the file) replaces the plain panel and
    // its slot frames; the dispenser / dropper screen keeps the plain one.
    if (!dispenserMode && !hopperPanelTried) {
        hopperPanelTried = true;
        LoadedImage image;
        if (loadPngRgba("assets/textures/gui/hopper.png", image)) {
            hopperPanel = createTexture(image);
            hopperPanelSize[0] = image.width;
            hopperPanelSize[1] = image.height;
        }
    }
    const bool hopperTextured = !dispenserMode && hopperPanel != 0;
    if (hopperTextured) {
        drawVertices(width, height, uiAtlas); // the dark overlay first
        const float imageWidth = static_cast<float>(std::max(1, hopperPanelSize[0]));
        const float imageHeight = static_cast<float>(std::max(1, hopperPanelSize[1]));
        addQuad(layout.panel.x, layout.panel.y + 33.0f * s, layout.panel.width, 133.0f * s, 1.0f,
                1.0f, 1.0f, 1.0f, true, 0.0f, 0.0f, 176.0f / imageWidth, 133.0f / imageHeight);
        drawVertices(width, height, hopperPanel);
    } else {
        if (dispenserMode)
            addPanel(layout.panel.x, layout.panel.y, layout.panel.width, 166.0f * s,
                     s); // REDSTONE_DISPENSER_UI
        else
            addPanel(layout.panel.x, layout.panel.y + 33.0f * s, layout.panel.width, 133.0f * s, s);
        for (int index = 0; index < hopperSlots; ++index) {
            const Rect r = hopperSlotRect(layout, index, dispenserMode);
            addInsetSlot(r.x, r.y, slotBox);
        }
        for (int index = 0; index < static_cast<int>(Inventory::MainSlotCount); ++index) {
            const Rect r = mainSlotRect(layout, index);
            addInsetSlot(r.x, r.y, slotBox);
        }
        for (int column = 0; column < static_cast<int>(Inventory::HotbarSlotCount); ++column) {
            const Rect r = hotbarSlotRect(layout, column);
            addInsetSlot(r.x, r.y, slotBox);
        }
    }

    const float titleR = 0.25f;
    addText(layout.panel.x + 8.0f * s, layout.panel.y + (dispenserMode ? 6.0f : 39.0f) * s,
            dispenserMode ? (crafterMode ? "Crafter" : (dropperMode ? "Dropper" : "Dispenser"))
                          : "Hopper",
            s, titleR, titleR, titleR, false);
    addText(layout.panel.x + 8.0f * s, layout.panel.y + 72.0f * s, "Inventory", s, titleR, titleR,
            titleR, false);

    if (crafterMode && assets != nullptr) {
        const GLuint indicator =
            crafterPowered ? assets->crafterPoweredRedstone : assets->crafterUnpoweredRedstone;
        if (indicator != 0) {
            drawVertices(width, height, uiAtlas);
            addQuad(layout.panel.x + 152.0f * s, layout.panel.y + 5.0f * s, 16.0f * s, 16.0f * s,
                    1.0f, 1.0f, 1.0f, 1.0f, true, 0.0f, 0.0f, 1.0f, 1.0f);
            drawVertices(width, height, indicator);
        }
    }

    if (hoverSlot >= 0) {
        const Rect r =
            hoverSlot < static_cast<int>(Inventory::MainSlotCount)
                ? mainSlotRect(layout, hoverSlot)
                : hotbarSlotRect(layout, hoverSlot - static_cast<int>(Inventory::MainSlotCount));
        addSlotHover(r.x, r.y, slotBox);
    }
    if (hoverHopper >= 0) {
        const Rect r = hopperSlotRect(layout, hoverHopper, dispenserMode);
        addSlotHover(r.x, r.y, slotBox);
    }
    drawVertices(width, height, uiAtlas);

    // Items.
    vertices.clear();
    const auto drawItem = [&](const Rect& r, const ItemStack& stack) {
        if (stack.empty())
            return;
        const float pad = 1.0f * s;
        const float size = r.width - 2.0f * pad;
        if (stack.isTool())
            addToolIcon(r.x + pad, r.y + pad, size, stack);
        else if (stack.isArmor())
            addArmorIcon(r.x + pad, r.y + pad, size, stack.armor, stack.durability,
                         stackHasEnchantments(stack));
        else if (stack.isCraftItem())
            addCraftItemIcon(r.x + pad, r.y + pad, size, stack.craftItem, stack.durability);
        else
            addBlockIcon(r.x + pad, r.y + pad, size, stack.type);
    };
    for (int index = 0; index < hopperSlots; ++index) {
        drawItem(hopperSlotRect(layout, index, dispenserMode),
                 hopper.slots[static_cast<std::size_t>(index)]);
    }
    for (int index = 0; index < static_cast<int>(Inventory::MainSlotCount); ++index) {
        drawItem(mainSlotRect(layout, index), inventory.slot(static_cast<std::size_t>(index)));
    }
    for (int column = 0; column < static_cast<int>(Inventory::HotbarSlotCount); ++column) {
        drawItem(hotbarSlotRect(layout, column),
                 inventory.slot(Inventory::MainSlotCount + static_cast<std::size_t>(column)));
    }
    drawVertices(width, height, uiAtlas);

    // Stack counts.
    vertices.clear();
    const auto drawCount = [&](const Rect& r, const ItemStack& stack) {
        if (!stack.empty() && shouldDisplayStackCount(stack.count)) {
            addStackCount(r.x, r.y, s, stack.count);
        }
    };
    for (int index = 0; index < hopperSlots; ++index) {
        drawCount(hopperSlotRect(layout, index, dispenserMode),
                  hopper.slots[static_cast<std::size_t>(index)]);
    }
    for (int index = 0; index < static_cast<int>(Inventory::MainSlotCount); ++index) {
        drawCount(mainSlotRect(layout, index), inventory.slot(static_cast<std::size_t>(index)));
    }
    for (int column = 0; column < static_cast<int>(Inventory::HotbarSlotCount); ++column) {
        drawCount(hotbarSlotRect(layout, column),
                  inventory.slot(Inventory::MainSlotCount + static_cast<std::size_t>(column)));
    }
    drawVertices(width, height, uiAtlas);

    if (crafterMode && assets != nullptr && assets->crafterDisabledSlot != 0) {
        vertices.clear();
        for (int index = 0; index < static_cast<int>(DispenserSlotCount); ++index) {
            if ((hopper.crafterDisabledSlots & (std::uint16_t{1} << index)) == 0)
                continue;
            const Rect r = hopperSlotRect(layout, index, true);
            addQuad(r.x, r.y, r.width, r.height, 1.0f, 1.0f, 1.0f, 1.0f, true, 0.0f, 0.0f, 1.0f,
                    1.0f);
        }
        drawVertices(width, height, assets->crafterDisabledSlot);
    }

    // Tooltip (only while the cursor is empty).
    vertices.clear();
    ItemStack hovered{};
    if (hoverSlot >= 0)
        hovered = inventory.slot(static_cast<std::size_t>(hoverSlot));
    else if (hoverHopper >= 0)
        hovered = hopper.slots[static_cast<std::size_t>(hoverHopper)];
    if (carried.empty() && !hovered.empty()) {
        std::string first = tooltipItemName(hovered);
        std::string second;
        second = durabilityTooltip(hovered);
        const float lineAdvance = 10.0f * s;
        const float tooltipTextWidth = std::max(textWidth(first, s), textWidth(second, s));
        const float boxWidth = tooltipTextWidth + 8.0f * s;
        const float boxHeight =
            static_cast<float>(1 + tooltipLineCount(second)) * lineAdvance + 4.0f * s;
        const float boxX = std::clamp(cursorPixelX + 6.0f * s, 2.0f,
                                      std::max(2.0f, static_cast<float>(width) - boxWidth - 2.0f));
        const float boxY =
            std::clamp(cursorPixelY - 6.0f * s - boxHeight, 2.0f,
                       std::max(2.0f, static_cast<float>(height) - boxHeight - 2.0f));
        addQuad(boxX - s, boxY - s, boxWidth + 2.0f * s, boxHeight + 2.0f * s, 0.063f, 0.0f, 0.063f,
                0.94f, false);
        addQuad(boxX, boxY, boxWidth, boxHeight, 0.16f, 0.0f, 0.39f, 0.94f, false);
        addQuad(boxX + s, boxY + s, boxWidth - 2.0f * s, boxHeight - 2.0f * s, 0.063f, 0.0f, 0.063f,
                0.94f, false);
        addText(boxX + 4.0f * s, boxY + 3.0f * s, first.c_str(), s);
        if (!second.empty()) {
            addText(boxX + 4.0f * s, boxY + 3.0f * s + lineAdvance, second.c_str(), s, 0.67f, 0.67f,
                    0.67f);
        }
    }
    drawVertices(width, height, uiAtlas);

    // Carried stack follows the cursor.
    if (!carried.empty()) {
        const Rect hand{cursorPixelX - slotBox * 0.5f, cursorPixelY - slotBox * 0.5f, slotBox,
                        slotBox};
        vertices.clear();
        drawItem(hand, carried);
        drawVertices(width, height, uiAtlas);
        vertices.clear();
        drawCount(hand, carried);
        drawVertices(width, height, uiAtlas);
    }
}

void InventoryUI::drawChest(int width, int height, const Inventory& inventory,
                            const ItemStack& carried, double cursorX, double cursorY,
                            const ChestState& chest, GLuint atlas, GLuint uiAtlas,
                            const char* containerName) {
    if (width <= 0 || height <= 0 || program == 0)
        return;
    blockAtlas = atlas;
    uiTextureAtlas = uiAtlas;
    iconAlpha = 1.0f;
    vertices.clear();
    blockVertices.clear();

    const Layout layout = makeLayout(width, height, false);
    const float s = layout.s;
    const float slotBox = 18.0f * s;
    const float cursorPixelX = static_cast<float>(cursorX);
    const float cursorPixelY = static_cast<float>(cursorY);
    const int hoverSlot = slotAt(width, height, cursorX, cursorY, true, false);
    const int hoverChest = chestSlotAt(width, height, cursorX, cursorY);
    const bool hasPanel = assets != nullptr && assets->chestPanel.valid();

    addQuad(0.0f, 0.0f, static_cast<float>(width), static_cast<float>(height), 0.06f, 0.06f, 0.06f,
            0.72f, false);
    if (hasPanel) {
        // gui/generic_54.png: the chest rows on top (70 px) + the 96 px inventory part,
        // which gives the same 166 px tall panel as the other screens.
        const UiBackground& background = assets->chestPanel;
        const float vSpan = background.v1 - background.v0;
        drawVertices(width, height, uiAtlas);
        addQuad(layout.panel.x, layout.panel.y, layout.panel.width, 70.0f * s, 1.0f, 1.0f, 1.0f,
                1.0f, true, background.u0, background.v0, background.u1,
                background.v0 + vSpan * (70.0f / 222.0f));
        addQuad(layout.panel.x, layout.panel.y + 70.0f * s, layout.panel.width, 96.0f * s, 1.0f,
                1.0f, 1.0f, 1.0f, true, background.u0, background.v0 + vSpan * (126.0f / 222.0f),
                background.u1, background.v1);
        drawVertices(width, height, background.texture);
    } else {
        addPanel(layout.panel.x, layout.panel.y, layout.panel.width, layout.panel.height, s);
        for (int index = 0; index < static_cast<int>(ChestSlotCount); ++index) {
            const Rect r = chestSlotRect(layout, index);
            addInsetSlot(r.x, r.y, slotBox);
        }
        for (int index = 0; index < static_cast<int>(Inventory::MainSlotCount); ++index) {
            const Rect r = mainSlotRect(layout, index);
            addInsetSlot(r.x, r.y, slotBox);
        }
        for (int column = 0; column < static_cast<int>(Inventory::HotbarSlotCount); ++column) {
            const Rect r = hotbarSlotRect(layout, column);
            addInsetSlot(r.x, r.y, slotBox);
        }
    }

    const float titleR = 0.25f;
    addText(layout.panel.x + 8.0f * s, layout.panel.y + 6.0f * s, containerName, s, titleR, titleR,
            titleR, false);
    addText(layout.panel.x + 8.0f * s, layout.panel.y + 72.0f * s, "Inventory", s, titleR, titleR,
            titleR, false);

    if (hoverSlot >= 0) {
        const Rect r =
            hoverSlot < static_cast<int>(Inventory::MainSlotCount)
                ? mainSlotRect(layout, hoverSlot)
                : hotbarSlotRect(layout, hoverSlot - static_cast<int>(Inventory::MainSlotCount));
        addSlotHover(r.x, r.y, slotBox);
    }
    if (hoverChest >= 0) {
        const Rect r = chestSlotRect(layout, hoverChest);
        addSlotHover(r.x, r.y, slotBox);
    }
    drawVertices(width, height, uiAtlas);

    // Items.
    vertices.clear();
    const auto drawItem = [&](const Rect& r, const ItemStack& stack) {
        if (stack.empty())
            return;
        const float pad = 1.0f * s;
        const float size = r.width - 2.0f * pad;
        if (stack.isTool())
            addToolIcon(r.x + pad, r.y + pad, size, stack);
        else if (stack.isArmor())
            addArmorIcon(r.x + pad, r.y + pad, size, stack.armor, stack.durability,
                         stackHasEnchantments(stack));
        else if (stack.isCraftItem())
            addCraftItemIcon(r.x + pad, r.y + pad, size, stack.craftItem, stack.durability);
        else
            addBlockIcon(r.x + pad, r.y + pad, size, stack.type);
    };
    for (int index = 0; index < static_cast<int>(ChestSlotCount); ++index) {
        drawItem(chestSlotRect(layout, index), chest.slots[static_cast<std::size_t>(index)]);
    }
    for (int index = 0; index < static_cast<int>(Inventory::MainSlotCount); ++index) {
        drawItem(mainSlotRect(layout, index), inventory.slot(static_cast<std::size_t>(index)));
    }
    for (int column = 0; column < static_cast<int>(Inventory::HotbarSlotCount); ++column) {
        drawItem(hotbarSlotRect(layout, column),
                 inventory.slot(Inventory::MainSlotCount + static_cast<std::size_t>(column)));
    }
    drawVertices(width, height, uiAtlas);

    // Stack counts.
    vertices.clear();
    const auto drawCount = [&](const Rect& r, const ItemStack& stack) {
        if (!stack.empty() && shouldDisplayStackCount(stack.count)) {
            addStackCount(r.x, r.y, s, stack.count);
        }
    };
    for (int index = 0; index < static_cast<int>(ChestSlotCount); ++index) {
        drawCount(chestSlotRect(layout, index), chest.slots[static_cast<std::size_t>(index)]);
    }
    for (int index = 0; index < static_cast<int>(Inventory::MainSlotCount); ++index) {
        drawCount(mainSlotRect(layout, index), inventory.slot(static_cast<std::size_t>(index)));
    }
    for (int column = 0; column < static_cast<int>(Inventory::HotbarSlotCount); ++column) {
        drawCount(hotbarSlotRect(layout, column),
                  inventory.slot(Inventory::MainSlotCount + static_cast<std::size_t>(column)));
    }
    drawVertices(width, height, uiAtlas);

    // Tooltip (only while the cursor is empty).
    vertices.clear();
    ItemStack hovered{};
    if (hoverSlot >= 0)
        hovered = inventory.slot(static_cast<std::size_t>(hoverSlot));
    else if (hoverChest >= 0)
        hovered = chest.slots[static_cast<std::size_t>(hoverChest)];
    if (carried.empty() && !hovered.empty()) {
        std::string first = tooltipItemName(hovered);
        std::string second;
        second = durabilityTooltip(hovered);
        const float lineAdvance = 10.0f * s;
        const float tooltipTextWidth = std::max(textWidth(first, s), textWidth(second, s));
        const float boxWidth = tooltipTextWidth + 8.0f * s;
        const float boxHeight =
            static_cast<float>(1 + tooltipLineCount(second)) * lineAdvance + 4.0f * s;
        const float boxX = std::clamp(cursorPixelX + 6.0f * s, 2.0f,
                                      std::max(2.0f, static_cast<float>(width) - boxWidth - 2.0f));
        const float boxY =
            std::clamp(cursorPixelY - 6.0f * s - boxHeight, 2.0f,
                       std::max(2.0f, static_cast<float>(height) - boxHeight - 2.0f));
        addQuad(boxX - s, boxY - s, boxWidth + 2.0f * s, boxHeight + 2.0f * s, 0.063f, 0.0f, 0.063f,
                0.94f, false);
        addQuad(boxX, boxY, boxWidth, boxHeight, 0.16f, 0.0f, 0.39f, 0.94f, false);
        addQuad(boxX + s, boxY + s, boxWidth - 2.0f * s, boxHeight - 2.0f * s, 0.063f, 0.0f, 0.063f,
                0.94f, false);
        addText(boxX + 4.0f * s, boxY + 3.0f * s, first.c_str(), s);
        if (!second.empty()) {
            addText(boxX + 4.0f * s, boxY + 3.0f * s + lineAdvance, second.c_str(), s, 0.67f, 0.67f,
                    0.67f);
        }
    }
    drawVertices(width, height, uiAtlas);

    // Carried stack follows the cursor.
    if (!carried.empty()) {
        const Rect hand{cursorPixelX - slotBox * 0.5f, cursorPixelY - slotBox * 0.5f, slotBox,
                        slotBox};
        vertices.clear();
        drawItem(hand, carried);
        drawVertices(width, height, uiAtlas);
        vertices.clear();
        drawCount(hand, carried);
        drawVertices(width, height, uiAtlas);
    }
}

void InventoryUI::flush(const std::vector<float>& data, GLuint texture, int width, int height,
                        GLuint glintTexture) {
    if (data.empty())
        return;
    const GLboolean depthEnabled = glIsEnabled(GL_DEPTH_TEST);
    const GLboolean blendEnabled = glIsEnabled(GL_BLEND);
    GLboolean previousDepthMask = GL_TRUE;
    GLint previousBlendSourceRgb = GL_ONE;
    GLint previousBlendDestinationRgb = GL_ZERO;
    GLint previousBlendSourceAlpha = GL_ONE;
    GLint previousBlendDestinationAlpha = GL_ZERO;
    GLint previousProgram = 0;
    GLint previousVao = 0;
    GLint previousBuffer = 0;
    GLint previousActiveTexture = 0;
    GLint previousTexture = 0;
    GLint previousTexture1 = 0;
    glGetBooleanv(GL_DEPTH_WRITEMASK, &previousDepthMask);
    glGetIntegerv(GL_BLEND_SRC_RGB, &previousBlendSourceRgb);
    glGetIntegerv(GL_BLEND_DST_RGB, &previousBlendDestinationRgb);
    glGetIntegerv(GL_BLEND_SRC_ALPHA, &previousBlendSourceAlpha);
    glGetIntegerv(GL_BLEND_DST_ALPHA, &previousBlendDestinationAlpha);
    glGetIntegerv(GL_CURRENT_PROGRAM, &previousProgram);
    glGetIntegerv(GL_VERTEX_ARRAY_BINDING, &previousVao);
    glGetIntegerv(GL_ARRAY_BUFFER_BINDING, &previousBuffer);
    glGetIntegerv(GL_ACTIVE_TEXTURE, &previousActiveTexture);
    glActiveTexture(GL_TEXTURE0);
    glGetIntegerv(GL_TEXTURE_BINDING_2D, &previousTexture);
    glActiveTexture(GL_TEXTURE1);
    glGetIntegerv(GL_TEXTURE_BINDING_2D, &previousTexture1);
    glDisable(GL_DEPTH_TEST);
    glDepthMask(GL_FALSE);
    glEnable(GL_BLEND);
    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
    if (glintTexture != 0)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE); // ENCHANT_GLINT_V2: additive
    glUseProgram(program);
    glUniform2f(glGetUniformLocation(program, "viewport"), static_cast<float>(width),
                static_cast<float>(height));
    glUniform1i(glGetUniformLocation(program, "atlas"), 0);
    glUniform1i(glGetUniformLocation(program, "glint"), 1);
    glUniform1i(glGetUniformLocation(program, "glintPass"), glintTexture != 0 ? 1 : 0);
    const auto now = std::chrono::steady_clock::now().time_since_epoch();
    const float glintTime = std::fmod(std::chrono::duration<float>(now).count(), 4096.0f);
    glUniform1f(glGetUniformLocation(program, "glintTime"), glintTime);
    glActiveTexture(GL_TEXTURE0);
    glBindTexture(GL_TEXTURE_2D, texture);
    if (glintTexture != 0) {
        glActiveTexture(GL_TEXTURE1);
        glBindTexture(GL_TEXTURE_2D, glintTexture);
        glActiveTexture(GL_TEXTURE0);
    }
    glBindVertexArray(vao);
    glBindBuffer(GL_ARRAY_BUFFER, vbo);
    glBufferData(GL_ARRAY_BUFFER, static_cast<GLsizeiptr>(data.size() * sizeof(float)), data.data(),
                 GL_DYNAMIC_DRAW);
    glDrawArrays(GL_TRIANGLES, 0, static_cast<GLsizei>(data.size() / VertexStride));
    glBindVertexArray(static_cast<GLuint>(previousVao));
    glBindBuffer(GL_ARRAY_BUFFER, static_cast<GLuint>(previousBuffer));
    glBindTexture(GL_TEXTURE_2D, static_cast<GLuint>(previousTexture));
    glActiveTexture(GL_TEXTURE1);
    glBindTexture(GL_TEXTURE_2D, static_cast<GLuint>(previousTexture1));
    glActiveTexture(static_cast<GLenum>(previousActiveTexture));
    glUseProgram(static_cast<GLuint>(previousProgram));
    glBlendFuncSeparate(static_cast<GLenum>(previousBlendSourceRgb),
                        static_cast<GLenum>(previousBlendDestinationRgb),
                        static_cast<GLenum>(previousBlendSourceAlpha),
                        static_cast<GLenum>(previousBlendDestinationAlpha));
    glDepthMask(previousDepthMask);
    if (depthEnabled == GL_TRUE)
        glEnable(GL_DEPTH_TEST);
    else
        glDisable(GL_DEPTH_TEST);
    if (blendEnabled == GL_TRUE)
        glEnable(GL_BLEND);
    else
        glDisable(GL_BLEND);
}

void InventoryUI::drawVertices(int width, int height, GLuint atlas) {
    flush(vertices, atlas, width, height);
    flush(blockVertices, blockAtlas, width, height);

    for (const auto& batch : armorBatches) {
        flush(batch.second, batch.first, width, height);
    }

    for (const auto& batch : glintBatches) {
        flush(std::get<2>(batch), std::get<0>(batch), width, height, std::get<1>(batch));
    }

    if (assets != nullptr) {
        flush(chestVertices, assets->chest, width, height);
        flush(textVertices, assets->font, width, height);
    }

    vertices.clear();
    blockVertices.clear();
    armorBatches.clear();
    glintBatches.clear();
    chestVertices.clear();
    textVertices.clear();
}

// BED: full-screen black fade while sleeping, and a one-line message.
void InventoryUI::drawSleepOverlay(int width, int height, float fade, const char* message) {
    if (width <= 0 || height <= 0 || program == 0)
        return;
    vertices.clear();
    if (fade > 0.0f) {
        addQuad(0.0f, 0.0f, static_cast<float>(width), static_cast<float>(height), 0.0f, 0.0f, 0.0f,
                std::clamp(fade, 0.0f, 1.0f), false);
    }
    if (message != nullptr && *message != '\0') {
        const float scale = std::max(1.0f, std::floor(static_cast<float>(height) / 270.0f));
        const float messageWidth = textWidth(message, scale);
        addText((static_cast<float>(width) - messageWidth) * 0.5f,
                static_cast<float>(height) * 0.35f, message, scale);
    }
    drawVertices(width, height, 0);
}

// ADVANCEMENTS: a dark panel with two lines of text, top right.
void InventoryUI::drawToast(int width, int height, const char* title, const char* text) {
    if (width <= 0 || height <= 0 || program == 0)
        return;
    vertices.clear();
    const float scale = std::max(1.0f, std::floor(static_cast<float>(height) / 270.0f));
    const float boxWidth = std::max(textWidth(title, scale), textWidth(text, scale)) + 16.0f * scale;
    const float left = static_cast<float>(width) - boxWidth - 4.0f * scale;
    addQuad(left, 4.0f * scale, boxWidth, 32.0f * scale, 0.08f, 0.08f, 0.1f, 0.9f, false);
    addText(left + 8.0f * scale, 10.0f * scale, title, scale);
    addText(left + 8.0f * scale, 22.0f * scale, text, scale);
    drawVertices(width, height, 0);
}

// NAUTILUS_SCREEN: the nautilus screen (background assets/textures/gui/nautilus.png). The
// saddle and armor slots are not part of the background (as in the game): they are drawn here.
void InventoryUI::drawNautilus(int width, int height, const Inventory& inventory,
                               const ItemStack& carried, double cursorX, double cursorY,
                               const FurnaceState& slots, GLuint atlas, GLuint uiAtlas) {
    if (width <= 0 || height <= 0 || program == 0)
        return;
    blockAtlas = atlas;
    uiTextureAtlas = uiAtlas;
    iconAlpha = 1.0f;
    vertices.clear();
    blockVertices.clear();

    if (!nautilusPanelTried) {
        nautilusPanelTried = true;
        LoadedImage image;
        if (loadPngRgba("assets/textures/gui/nautilus.png", image)) {
            nautilusPanel = createTexture(image);
        }
    }

    const Layout layout = makeLayout(width, height, false);
    const float s = layout.s;
    const float slotBox = 18.0f * s;
    const float cursorPixelX = static_cast<float>(cursorX);
    const float cursorPixelY = static_cast<float>(cursorY);
    const int hoverSlot = slotAt(width, height, cursorX, cursorY, true, false);
    const int hoverNautilus = furnaceSlotAt(width, height, cursorX, cursorY);
    const Rect saddleRect = guiRect(layout, 7.0f, 17.0f, 18.0f, 18.0f);
    const Rect armorRect = guiRect(layout, 7.0f, 35.0f, 18.0f, 18.0f);

    addQuad(0.0f, 0.0f, static_cast<float>(width), static_cast<float>(height), 0.06f, 0.06f, 0.06f,
            0.72f, false);
    if (nautilusPanel != 0) {
        drawVertices(width, height, uiAtlas);
        addQuad(layout.panel.x, layout.panel.y, layout.panel.width, layout.panel.height, 1.0f, 1.0f,
                1.0f, 1.0f, true, 0.0f, 0.0f, 176.0f / 256.0f, 166.0f / 256.0f);
        drawVertices(width, height, nautilusPanel);
    } else {
        addPanel(layout.panel.x, layout.panel.y, layout.panel.width, layout.panel.height, s);
        for (int index = 0; index < static_cast<int>(Inventory::MainSlotCount); ++index) {
            const Rect r = mainSlotRect(layout, index);
            addInsetSlot(r.x, r.y, slotBox);
        }
        for (int column = 0; column < static_cast<int>(Inventory::HotbarSlotCount); ++column) {
            const Rect r = hotbarSlotRect(layout, column);
            addInsetSlot(r.x, r.y, slotBox);
        }
    }
    // The two nautilus slots. The armor slot is dimmed: it accepts nothing yet.
    addInsetSlot(saddleRect.x, saddleRect.y, slotBox);
    addInsetSlot(armorRect.x, armorRect.y, slotBox);
    addQuad(armorRect.x + s, armorRect.y + s, slotBox - 2.0f * s, slotBox - 2.0f * s, 0.0f, 0.0f,
            0.0f, 0.45f, false);

    const float titleR = 0.25f;
    addText(layout.panel.x + 8.0f * s, layout.panel.y + 6.0f * s, "Nautilus", s, titleR, titleR,
            titleR, false);
    addText(layout.panel.x + 8.0f * s, layout.panel.y + 72.0f * s, "Inventory", s, titleR, titleR,
            titleR, false);

    if (hoverSlot >= 0) {
        const Rect r =
            hoverSlot < static_cast<int>(Inventory::MainSlotCount)
                ? mainSlotRect(layout, hoverSlot)
                : hotbarSlotRect(layout, hoverSlot - static_cast<int>(Inventory::MainSlotCount));
        addSlotHover(r.x, r.y, slotBox);
    }
    if (hoverNautilus == 0)
        addSlotHover(saddleRect.x, saddleRect.y, slotBox);
    drawVertices(width, height, uiAtlas);

    // Items.
    vertices.clear();
    const auto drawItem = [&](const Rect& r, const ItemStack& stack) {
        if (stack.empty())
            return;
        const float pad = 1.0f * s;
        const float size = r.width - 2.0f * pad;
        if (stack.isTool())
            addToolIcon(r.x + pad, r.y + pad, size, stack);
        else if (stack.isArmor())
            addArmorIcon(r.x + pad, r.y + pad, size, stack.armor, stack.durability,
                         stackHasEnchantments(stack));
        else if (stack.isCraftItem())
            addCraftItemIcon(r.x + pad, r.y + pad, size, stack.craftItem, stack.durability);
        else
            addBlockIcon(r.x + pad, r.y + pad, size, stack.type);
    };
    for (int index = 0; index < static_cast<int>(Inventory::MainSlotCount); ++index) {
        drawItem(mainSlotRect(layout, index), inventory.slot(static_cast<std::size_t>(index)));
    }
    for (int column = 0; column < static_cast<int>(Inventory::HotbarSlotCount); ++column) {
        drawItem(hotbarSlotRect(layout, column),
                 inventory.slot(Inventory::MainSlotCount + static_cast<std::size_t>(column)));
    }
    drawItem(saddleRect, slots.input);
    if (slots.input.empty() && carried.empty()) {
        // An empty saddle slot shows a faint saddle, like the game's slot hint.
        iconAlpha = 0.3f;
        addCraftItemIcon(saddleRect.x + s, saddleRect.y + s, slotBox - 2.0f * s, CraftItem::Saddle);
        iconAlpha = 1.0f;
    }
    drawVertices(width, height, uiAtlas);

    // Stack counts.
    vertices.clear();
    const auto drawCount = [&](const Rect& r, const ItemStack& stack) {
        if (!stack.empty() && shouldDisplayStackCount(stack.count)) {
            addStackCount(r.x, r.y, s, stack.count);
        }
    };
    for (int index = 0; index < static_cast<int>(Inventory::MainSlotCount); ++index) {
        drawCount(mainSlotRect(layout, index), inventory.slot(static_cast<std::size_t>(index)));
    }
    for (int column = 0; column < static_cast<int>(Inventory::HotbarSlotCount); ++column) {
        drawCount(hotbarSlotRect(layout, column),
                  inventory.slot(Inventory::MainSlotCount + static_cast<std::size_t>(column)));
    }
    drawVertices(width, height, uiAtlas);

    // Tooltip (only while the cursor is empty).
    vertices.clear();
    ItemStack hovered{};
    if (hoverSlot >= 0)
        hovered = inventory.slot(static_cast<std::size_t>(hoverSlot));
    else if (hoverNautilus == 0)
        hovered = slots.input;
    if (carried.empty() && !hovered.empty()) {
        std::string first = tooltipItemName(hovered);
        std::string second;
        second = durabilityTooltip(hovered);
        const float lineAdvance = 10.0f * s;
        const float tooltipTextWidth = std::max(textWidth(first, s), textWidth(second, s));
        const float boxWidth = tooltipTextWidth + 8.0f * s;
        const float boxHeight =
            static_cast<float>(1 + tooltipLineCount(second)) * lineAdvance + 4.0f * s;
        const float boxX = std::clamp(cursorPixelX + 6.0f * s, 2.0f,
                                      std::max(2.0f, static_cast<float>(width) - boxWidth - 2.0f));
        const float boxY =
            std::clamp(cursorPixelY - 6.0f * s - boxHeight, 2.0f,
                       std::max(2.0f, static_cast<float>(height) - boxHeight - 2.0f));
        addQuad(boxX - s, boxY - s, boxWidth + 2.0f * s, boxHeight + 2.0f * s, 0.063f, 0.0f, 0.063f,
                0.94f, false);
        addQuad(boxX, boxY, boxWidth, boxHeight, 0.16f, 0.0f, 0.39f, 0.94f, false);
        addQuad(boxX + s, boxY + s, boxWidth - 2.0f * s, boxHeight - 2.0f * s, 0.063f, 0.0f, 0.063f,
                0.94f, false);
        addText(boxX + 4.0f * s, boxY + 3.0f * s, first.c_str(), s);
        if (!second.empty()) {
            addText(boxX + 4.0f * s, boxY + 3.0f * s + lineAdvance, second.c_str(), s, 0.67f, 0.67f,
                    0.67f);
        }
    }
    drawVertices(width, height, uiAtlas);

    // Carried stack follows the cursor.
    if (!carried.empty()) {
        const Rect hand{cursorPixelX - slotBox * 0.5f, cursorPixelY - slotBox * 0.5f, slotBox,
                        slotBox};
        vertices.clear();
        drawItem(hand, carried);
        drawVertices(width, height, uiAtlas);
        vertices.clear();
        drawCount(hand, carried);
        drawVertices(width, height, uiAtlas);
    }
}

// ============================================================================================
// VILLAGER_TRADES: the trading screen (vanilla MerchantScreen; panel gui/villager.png and the
// sprites in gui/villager/). Panel 276 x 166: offers on the left, payment slots and result
// slot on the right, the player inventory 100 px to the right of the usual place.
// ============================================================================================
namespace merchant_ui {
enum Texture { Panel, OutOfStock, Arrow, ArrowOutOfStock, Scroller, ScrollerDisabled,
               XpBackground, XpCurrent, XpResult, Count };
constexpr int VisibleRows = 7;
constexpr float PanelWidth = 276.0f;
constexpr float PanelHeight = 166.0f;
}

static Layout merchantLayout(int width, int height) {
    Layout layout;
    const float scale = std::clamp(
        std::floor(std::min((static_cast<float>(width) - 8.0f) / 280.0f,
                            static_cast<float>(height) / 190.0f)), 1.0f, 6.0f);
    layout.s = scale;
    const float panelWidth = merchant_ui::PanelWidth * scale;
    const float panelHeight = merchant_ui::PanelHeight * scale;
layout.panel = {std::floor((static_cast<float>(width) - panelWidth) * 0.5f),
                std::floor((static_cast<float>(height) - panelHeight) * 0.5f),
                panelWidth, panelHeight};
    return layout;
}

// Frame of an inventory slot: 0..26 = main inventory, 27..35 = hotbar.
static Rect merchantInventoryRect(const Layout& layout, int slot) {
    const int mainSlots = static_cast<int>(Inventory::MainSlotCount);
    if (slot < mainSlots) {
        return guiRect(layout, 107.0f + 18.0f * static_cast<float>(slot % 9),
                       83.0f + 18.0f * static_cast<float>(slot / 9), 18.0f, 18.0f);
    }
    return guiRect(layout, 107.0f + 18.0f * static_cast<float>(slot - mainSlots), 141.0f,
                   18.0f, 18.0f);
}

// 0, 1 = payment slots, 2 = result slot.
static Rect merchantTradeRect(const Layout& layout, int index) {
    static const float x[3] = {135.0f, 161.0f, 219.0f};
    return guiRect(layout, x[index], 36.0f, 18.0f, 18.0f);
}

static Rect merchantRowRect(const Layout& layout, int row) {
    return guiRect(layout, 5.0f, 18.0f + 20.0f * static_cast<float>(row), 88.0f, 20.0f);
}

int InventoryUI::merchantInventorySlotAt(int width, int height, double cursorX,
                                         double cursorY) const {
    if (width <= 0 || height <= 0) return -1;
    const Layout layout = merchantLayout(width, height);
    for (int slot = 0; slot < static_cast<int>(Inventory::SlotCount); ++slot) {
        if (merchantInventoryRect(layout, slot).contains(static_cast<float>(cursorX),
                                                         static_cast<float>(cursorY))) {
            return slot;
        }
    }
    return -1;
}

int InventoryUI::merchantTradeSlotAt(int width, int height, double cursorX,
                                     double cursorY) const {
    if (width <= 0 || height <= 0) return -1;
    const Layout layout = merchantLayout(width, height);
    for (int index = 0; index < 3; ++index) {
        if (merchantTradeRect(layout, index).contains(static_cast<float>(cursorX),
                                                      static_cast<float>(cursorY))) {
            return index;
        }
    }
    return -1;
}

int InventoryUI::merchantOfferAt(int width, int height, double cursorX, double cursorY,
                                 int offerCount, int scroll) const {
    if (width <= 0 || height <= 0) return -1;
    const Layout layout = merchantLayout(width, height);
    for (int row = 0; row < merchant_ui::VisibleRows; ++row) {
        if (scroll + row >= offerCount) break;
        if (merchantRowRect(layout, row).contains(static_cast<float>(cursorX),
                                                  static_cast<float>(cursorY))) {
            return scroll + row;
        }
    }
    return -1;
}

bool InventoryUI::merchantScrollerAt(int width, int height, double cursorX, double cursorY,
                                     int offerCount) const {
    if (width <= 0 || height <= 0 || offerCount <= merchant_ui::VisibleRows) return false;
    const Layout layout = merchantLayout(width, height);
    return guiRect(layout, 94.0f, 18.0f, 6.0f, 140.0f)
        .contains(static_cast<float>(cursorX), static_cast<float>(cursorY));
}

int InventoryUI::merchantScrollFromCursor(int width, int height, double cursorY,
                                          int offerCount) const {
    const int maxScroll = std::max(0, offerCount - merchant_ui::VisibleRows);
    if (width <= 0 || height <= 0 || maxScroll == 0) return 0;
    const Layout layout = merchantLayout(width, height);
    const float top = layout.panel.y + 18.0f * layout.s;
    float scrolling = (static_cast<float>(cursorY) - top - 13.5f * layout.s)
        / (112.0f * layout.s);   // bar height 139 - scroller height 27
    scrolling = scrolling * static_cast<float>(maxScroll) + 0.5f;
    return std::clamp(static_cast<int>(scrolling), 0, maxScroll);
}

bool InventoryUI::merchantPanelContains(int width, int height, double cursorX,
                                        double cursorY) const {
    if (width <= 0 || height <= 0) return false;
    return merchantLayout(width, height).panel.contains(static_cast<float>(cursorX),
                                                        static_cast<float>(cursorY));
}

void InventoryUI::loadMerchantTextures() {
    if (merchantTried) return;
    merchantTried = true;
    static const char* const files[merchant_ui::Count] = {
        "assets/textures/gui/villager.png",
        "assets/textures/gui/villager/out_of_stock.png",
        "assets/textures/gui/villager/trade_arrow.png",
        "assets/textures/gui/villager/trade_arrow_out_of_stock.png",
        "assets/textures/gui/villager/scroller.png",
        "assets/textures/gui/villager/scroller_disabled.png",
        "assets/textures/gui/villager/experience_bar_background.png",
        "assets/textures/gui/villager/experience_bar_current.png",
        "assets/textures/gui/villager/experience_bar_result.png"
    };
    for (int index = 0; index < merchant_ui::Count; ++index) {
        LoadedImage image;
        bool loaded = loadPngRgba(files[index], image);
        if (!loaded && index == merchant_ui::Panel) {
            loaded = loadPngRgba("assets/textures/gui/container/villager.png", image);
        }
        if (!loaded) continue;
        while (glGetError() != GL_NO_ERROR) {}
        merchantTextures[index] = createTexture(image);
        if (merchantTextures[index] == 0) {
            while (glGetError() != GL_NO_ERROR) {}
            merchantTextures[index] = createTexture(image);
        }
        merchantSizes[index][0] = image.width;
        merchantSizes[index][1] = image.height;
    }
}

// Emerald and beetroot are not in the UI atlas: their icons are standalone textures.
GLuint InventoryUI::extraItemTexture(CraftItem item) {
    const int slot = item == CraftItem::Emerald ? 0 : 1;
    if (extraItemTextures[slot] == 0 && !extraItemTried[slot]) {
        extraItemTried[slot] = true;
        LoadedImage image;
        if (loadPngRgba(slot == 0 ? "assets/textures/items/emerald.png"
                                  : "assets/textures/items/beetroot.png", image)) {
            while (glGetError() != GL_NO_ERROR) {}
            extraItemTextures[slot] = createTexture(image);
        }
    }
    return extraItemTextures[slot];
}

void InventoryUI::drawMerchant(int width, int height, const Inventory& inventory,
                               const ItemStack& carried, double cursorX, double cursorY,
                               const MerchantView& view, GLuint atlas, GLuint uiAtlas) {
    if (width <= 0 || height <= 0 || program == 0) return;
    blockAtlas = atlas;
    uiTextureAtlas = uiAtlas;
    iconAlpha = 1.0f;
    vertices.clear();
    blockVertices.clear();
    stonecutterRecipeTotal = 0;
    loadMerchantTextures();

    const Layout layout = merchantLayout(width, height);
    const float s = layout.s;
    const float slotBox = 18.0f * s;
    const float cursorPixelX = static_cast<float>(cursorX);
    const float cursorPixelY = static_cast<float>(cursorY);
    const int offerCount = static_cast<int>(view.offers.size());
    const int scroll = std::clamp(view.scroll, 0, std::max(0, offerCount - merchant_ui::VisibleRows));
    const int selected = std::clamp(view.selected, 0, std::max(0, offerCount - 1));
    const int hoverInventory = merchantInventorySlotAt(width, height, cursorX, cursorY);
    const int hoverTrade = merchantTradeSlotAt(width, height, cursorX, cursorY);
    const int hoverOffer = merchantOfferAt(width, height, cursorX, cursorY, offerCount, scroll);
    const bool hasPanel = merchantTextures[merchant_ui::Panel] != 0;

    addQuad(0.0f, 0.0f, static_cast<float>(width), static_cast<float>(height),
            0.06f, 0.06f, 0.06f, 0.72f, false);
    if (hasPanel) {
        drawVertices(width, height, uiAtlas);
        addQuad(layout.panel.x, layout.panel.y, layout.panel.width, layout.panel.height,
                1.0f, 1.0f, 1.0f, 1.0f, true, 0.0f, 0.0f,
                merchant_ui::PanelWidth
                    / static_cast<float>(std::max(1, merchantSizes[merchant_ui::Panel][0])),
                merchant_ui::PanelHeight
                    / static_cast<float>(std::max(1, merchantSizes[merchant_ui::Panel][1])));
        drawVertices(width, height, merchantTextures[merchant_ui::Panel]);
    } else {
        addPanel(layout.panel.x, layout.panel.y, layout.panel.width, layout.panel.height, s);
        const Rect list = guiRect(layout, 4.0f, 17.0f, 91.0f, 142.0f);
        addQuad(list.x, list.y, list.width, list.height, 0.36f, 0.36f, 0.36f, 1.0f, false);
        for (int slot = 0; slot < static_cast<int>(Inventory::SlotCount); ++slot) {
            const Rect r = merchantInventoryRect(layout, slot);
            addInsetSlot(r.x, r.y, slotBox);
        }
        for (int index = 0; index < 3; ++index) {
            const Rect r = merchantTradeRect(layout, index);
            addInsetSlot(r.x, r.y, slotBox);
        }
    }

    // the offer rows (a bevelled button each; the selected one has a white frame)
    for (int row = 0; row < merchant_ui::VisibleRows; ++row) {
        const int index = scroll + row;
        if (index >= offerCount) break;
        const Rect r = merchantRowRect(layout, row);
        const bool isSelected = index == selected;
        const float frame = isSelected ? 1.0f : 0.1f;
        const float fill = isSelected ? 0.70f : 0.52f;
        addQuad(r.x, r.y, r.width, r.height, frame, frame, frame, 1.0f, false);
        addQuad(r.x + s, r.y + s, r.width - 2.0f * s, r.height - 2.0f * s,
                fill, fill, fill, 1.0f, false);
        addQuad(r.x + s, r.y + s, r.width - 2.0f * s, s,
                fill + 0.15f, fill + 0.15f, fill + 0.15f, 1.0f, false);
        addQuad(r.x + s, r.y + r.height - 2.0f * s, r.width - 2.0f * s, s,
                fill - 0.17f, fill - 0.17f, fill - 0.17f, 1.0f, false);
        if (index == hoverOffer) {
            addQuad(r.x + s, r.y + s, r.width - 2.0f * s, r.height - 2.0f * s,
                    1.0f, 1.0f, 1.0f, 0.18f, false);
        }
    }
    drawVertices(width, height, uiAtlas);

    const auto drawSprite = [&](int texture, float guiX, float guiY, float guiWidth,
                                float guiHeight, float u0 = 0.0f, float u1 = 1.0f) {
        if (merchantTextures[texture] == 0) return false;
        vertices.clear();
        addQuad(layout.panel.x + guiX * s, layout.panel.y + guiY * s, guiWidth * s,
                guiHeight * s, 1.0f, 1.0f, 1.0f, 1.0f, true, u0, 0.0f, u1, 1.0f);
        drawVertices(width, height, merchantTextures[texture]);
        return true;
    };
    const auto drawFlat = [&](float guiX, float guiY, float guiWidth, float guiHeight,
                              float red, float green, float blue) {
        vertices.clear();
        addQuad(layout.panel.x + guiX * s, layout.panel.y + guiY * s, guiWidth * s,
                guiHeight * s, red, green, blue, 1.0f, false);
        drawVertices(width, height, uiAtlas);
    };

    // the arrow of each visible row
    for (int row = 0; row < merchant_ui::VisibleRows; ++row) {
        const int index = scroll + row;
        if (index >= offerCount) break;
        const bool stock = !view.offers[static_cast<std::size_t>(index)].outOfStock;
        const float arrowY = 22.0f + 20.0f * static_cast<float>(row);
        if (!drawSprite(stock ? merchant_ui::Arrow : merchant_ui::ArrowOutOfStock,
                        60.0f, arrowY, 10.0f, 9.0f)) {
            drawFlat(60.0f, arrowY + 3.0f, 10.0f, 3.0f,
                     stock ? 0.25f : 0.7f, stock ? 0.25f : 0.1f, stock ? 0.25f : 0.1f);
        }
    }

    // the scroll bar of the offer list
    if (offerCount > merchant_ui::VisibleRows) {
        const int steps = offerCount + 1 - merchant_ui::VisibleRows;
        const int leftOver = 139 - (27 + (steps - 1) * 139 / steps);
        const int stepHeight = 1 + leftOver / steps + 139 / steps;
        int scrollerY = std::min(113, scroll * stepHeight);
        if (scroll == steps - 1) scrollerY = 113;
        if (!drawSprite(merchant_ui::Scroller, 94.0f, 18.0f + static_cast<float>(scrollerY),
                        6.0f, 27.0f)) {
            drawFlat(94.0f, 18.0f + static_cast<float>(scrollerY), 6.0f, 27.0f, 0.45f, 0.45f, 0.45f);
        }
    } else if (!drawSprite(merchant_ui::ScrollerDisabled, 94.0f, 18.0f, 6.0f, 27.0f)) {
        drawFlat(94.0f, 18.0f, 6.0f, 27.0f, 0.7f, 0.7f, 0.7f);
    }

    // the experience bar of the villager (nothing at the top level)
    if (view.xpMax > 0 && view.level < 5) {
        if (!drawSprite(merchant_ui::XpBackground, 136.0f, 16.0f, 102.0f, 5.0f)) {
            drawFlat(136.0f, 16.0f, 102.0f, 5.0f, 0.1f, 0.1f, 0.1f);
        }
        const int range = view.xpMax - view.xpMin;
        if (view.xp >= view.xpMin && range > 0) {
            const float multiplier = 102.0f / static_cast<float>(range);
            const int filled = std::min(
                static_cast<int>(std::floor(multiplier * static_cast<float>(view.xp - view.xpMin))),
                102);
            if (filled > 0
                && !drawSprite(merchant_ui::XpCurrent, 136.0f, 16.0f, static_cast<float>(filled),
                               5.0f, 0.0f, static_cast<float>(filled) / 102.0f)) {
                drawFlat(136.0f, 16.0f, static_cast<float>(filled), 5.0f, 0.35f, 0.85f, 0.35f);
            }
            const int future = std::min(
                static_cast<int>(std::floor(static_cast<float>(view.futureXp) * multiplier)),
                102 - filled);
            if (view.futureXp > 0 && future > 0
                && !drawSprite(merchant_ui::XpResult, 136.0f + static_cast<float>(filled), 16.0f,
                               static_cast<float>(future), 5.0f,
                               static_cast<float>(filled) / 102.0f,
                               static_cast<float>(filled + future) / 102.0f)) {
                drawFlat(136.0f + static_cast<float>(filled), 16.0f, static_cast<float>(future),
                         5.0f, 0.9f, 0.9f, 0.35f);
            }
        }
    }

    // "sold out" mark next to the result slot when the selected offer is out of stock
    if (offerCount > 0 && view.offers[static_cast<std::size_t>(selected)].outOfStock) {
        if (!drawSprite(merchant_ui::OutOfStock, 182.0f, 35.0f, 28.0f, 21.0f)) {
            drawFlat(190.0f, 44.0f, 12.0f, 3.0f, 0.8f, 0.1f, 0.1f);
        }
    }

    vertices.clear();
    const float titleR = 0.25f;
    std::string title = view.title;
    if (!view.levelName.empty() && view.level >= 1 && view.level <= 5) {
        title += " - " + view.levelName;
    }
    addText(layout.panel.x + 187.0f * s - textWidth(title, s) * 0.5f, layout.panel.y + 6.0f * s,
            title.c_str(), s, titleR, titleR, titleR, false);
    addText(layout.panel.x + 53.0f * s - textWidth("Trades", s) * 0.5f, layout.panel.y + 6.0f * s,
            "Trades", s, titleR, titleR, titleR, false);
    addText(layout.panel.x + 107.0f * s, layout.panel.y + 73.0f * s, "Inventory", s,
            titleR, titleR, titleR, false);
    if (hoverInventory >= 0) {
        const Rect r = merchantInventoryRect(layout, hoverInventory);
        addSlotHover(r.x, r.y, slotBox);
    }
    if (hoverTrade == 0 || hoverTrade == 1 || (hoverTrade == 2 && !view.slots[2].empty())) {
        const Rect r = merchantTradeRect(layout, hoverTrade);
        addSlotHover(r.x, r.y, slotBox);
    }
    drawVertices(width, height, uiAtlas);

    vertices.clear();
    const auto drawItem = [&](const Rect& r, const ItemStack& stack) {
        if (stack.empty()) return;
        const float pad = 1.0f * s;
        const float size = r.width - 2.0f * pad;
        if (stack.isTool()) addToolIcon(r.x + pad, r.y + pad, size, stack);
        else if (stack.isArmor()) addArmorIcon(r.x + pad, r.y + pad, size,
                                               stack.armor, stack.durability, stackHasEnchantments(stack));
        else if (stack.isCraftItem()) addCraftItemIcon(r.x + pad, r.y + pad, size,
                                                       stack.craftItem, stack.durability);
        else addBlockIcon(r.x + pad, r.y + pad, size, stack.type);
    };
    // item frames of a row: price A, price B, result
    const auto rowFrame = [&](int row, int part) {
        static const float x[3] = {9.0f, 39.0f, 72.0f};
        return guiRect(layout, x[part], 18.0f + 20.0f * static_cast<float>(row), 18.0f, 18.0f);
    };
    for (int row = 0; row < merchant_ui::VisibleRows; ++row) {
        const int index = scroll + row;
        if (index >= offerCount) break;
        const MerchantOfferView& offer = view.offers[static_cast<std::size_t>(index)];
        drawItem(rowFrame(row, 0), offer.costA);
        drawItem(rowFrame(row, 1), offer.costB);
        drawItem(rowFrame(row, 2), offer.result);
    }
    for (int slot = 0; slot < static_cast<int>(Inventory::SlotCount); ++slot) {
        drawItem(merchantInventoryRect(layout, slot), inventory.slot(static_cast<std::size_t>(slot)));
    }
    for (int index = 0; index < 3; ++index) {
        drawItem(merchantTradeRect(layout, index), view.slots[static_cast<std::size_t>(index)]);
    }
    drawVertices(width, height, uiAtlas);

    vertices.clear();
    const auto drawCount = [&](const Rect& r, const ItemStack& stack) {
        if (!stack.empty() && shouldDisplayStackCount(stack.count)) {
            addStackCount(r.x, r.y, s, stack.count);
        }
    };
    for (int row = 0; row < merchant_ui::VisibleRows; ++row) {
        const int index = scroll + row;
        if (index >= offerCount) break;
        const MerchantOfferView& offer = view.offers[static_cast<std::size_t>(index)];
        drawCount(rowFrame(row, 0), offer.costA);
        drawCount(rowFrame(row, 1), offer.costB);
        drawCount(rowFrame(row, 2), offer.result);
    }
    for (int slot = 0; slot < static_cast<int>(Inventory::SlotCount); ++slot) {
        drawCount(merchantInventoryRect(layout, slot), inventory.slot(static_cast<std::size_t>(slot)));
    }
    for (int index = 0; index < 3; ++index) {
        drawCount(merchantTradeRect(layout, index), view.slots[static_cast<std::size_t>(index)]);
    }
    drawVertices(width, height, uiAtlas);

    // Tooltip (only while the cursor is empty): over a row the part under the cursor.
    vertices.clear();
    ItemStack hovered{};
    if (hoverInventory >= 0) {
        hovered = inventory.slot(static_cast<std::size_t>(hoverInventory));
    } else if (hoverTrade >= 0) {
        hovered = view.slots[static_cast<std::size_t>(hoverTrade)];
    } else if (hoverOffer >= 0) {
        const MerchantOfferView& offer = view.offers[static_cast<std::size_t>(hoverOffer)];
        const Rect row = merchantRowRect(layout, hoverOffer - scroll);
        if (cursorPixelX < row.x + 20.0f * s) hovered = offer.costA;
        else if (cursorPixelX < row.x + 50.0f * s && cursorPixelX > row.x + 30.0f * s) hovered = offer.costB;
        else if (cursorPixelX > row.x + 65.0f * s) hovered = offer.result;
    }
    if (carried.empty() && !hovered.empty()) {
        const std::string first = tooltipItemName(hovered);
        const float lineAdvance = 10.0f * s;
        const float boxWidth = textWidth(first, s) + 8.0f * s;
        const float boxHeight = lineAdvance + 4.0f * s;
        const float boxX = std::clamp(cursorPixelX + 6.0f * s, 2.0f,
            std::max(2.0f, static_cast<float>(width) - boxWidth - 2.0f));
        const float boxY = std::clamp(cursorPixelY - 6.0f * s - boxHeight, 2.0f,
            std::max(2.0f, static_cast<float>(height) - boxHeight - 2.0f));
        addQuad(boxX - s, boxY - s, boxWidth + 2.0f * s, boxHeight + 2.0f * s,
                0.063f, 0.0f, 0.063f, 0.94f, false);
        addQuad(boxX, boxY, boxWidth, boxHeight, 0.16f, 0.0f, 0.39f, 0.94f, false);
        addQuad(boxX + s, boxY + s, boxWidth - 2.0f * s, boxHeight - 2.0f * s,
                0.063f, 0.0f, 0.063f, 0.94f, false);
        addText(boxX + 4.0f * s, boxY + 3.0f * s, first.c_str(), s);
    }
    drawVertices(width, height, uiAtlas);

    // Carried stack follows the cursor.
    if (!carried.empty()) {
        const Rect hand{cursorPixelX - slotBox * 0.5f, cursorPixelY - slotBox * 0.5f,
                        slotBox, slotBox};
        vertices.clear();
        drawItem(hand, carried);
        drawVertices(width, height, uiAtlas);
        vertices.clear();
        drawCount(hand, carried);
        drawVertices(width, height, uiAtlas);
    }
}
