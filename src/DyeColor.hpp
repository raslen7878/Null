#pragma once
// DYES: the 16 vanilla dye colors, in vanilla order. The CraftItem dyes in
// Inventory.hpp use the same order, so dyeColorOf(item) is a plain subtraction.

#include <array>
#include <cstddef>

enum class DyeColor : unsigned char {
    White,
    Orange,
    Magenta,
    LightBlue,
    Yellow,
    Lime,
    Pink,
    Gray,
    LightGray,
    Cyan,
    Purple,
    Blue,
    Brown,
    Green,
    Red,
    Black,
    Count
};

inline constexpr std::size_t DyeColorCount = static_cast<std::size_t>(DyeColor::Count);

struct DyeRgb {
    float r;
    float g;
    float b;
};

// Multiply this into a grayscale texture (sheep wool, beds, ...) to tint it.
inline DyeRgb dyeColorRgb(DyeColor color) {
    constexpr std::array<DyeRgb, DyeColorCount> table{{
        {249 / 255.0f, 255 / 255.0f, 254 / 255.0f}, // White
        {249 / 255.0f, 128 / 255.0f, 29 / 255.0f},  // Orange
        {199 / 255.0f, 78 / 255.0f, 189 / 255.0f},  // Magenta
        {58 / 255.0f, 179 / 255.0f, 218 / 255.0f},  // LightBlue
        {254 / 255.0f, 216 / 255.0f, 61 / 255.0f},  // Yellow
        {128 / 255.0f, 199 / 255.0f, 31 / 255.0f},  // Lime
        {243 / 255.0f, 139 / 255.0f, 170 / 255.0f}, // Pink
        {71 / 255.0f, 79 / 255.0f, 82 / 255.0f},    // Gray
        {157 / 255.0f, 157 / 255.0f, 151 / 255.0f}, // LightGray
        {22 / 255.0f, 156 / 255.0f, 156 / 255.0f},  // Cyan
        {137 / 255.0f, 50 / 255.0f, 184 / 255.0f},  // Purple
        {60 / 255.0f, 68 / 255.0f, 170 / 255.0f},   // Blue
        {131 / 255.0f, 84 / 255.0f, 50 / 255.0f},   // Brown
        {94 / 255.0f, 124 / 255.0f, 22 / 255.0f},   // Green
        {176 / 255.0f, 46 / 255.0f, 38 / 255.0f},   // Red
        {29 / 255.0f, 29 / 255.0f, 33 / 255.0f},    // Black
    }};
    const std::size_t index = static_cast<std::size_t>(color);
    return index < table.size() ? table[index] : table[0];
}

inline const char* dyeColorName(DyeColor color) {
    switch (color) {
    case DyeColor::White:
        return "White";
    case DyeColor::Orange:
        return "Orange";
    case DyeColor::Magenta:
        return "Magenta";
    case DyeColor::LightBlue:
        return "Light Blue";
    case DyeColor::Yellow:
        return "Yellow";
    case DyeColor::Lime:
        return "Lime";
    case DyeColor::Pink:
        return "Pink";
    case DyeColor::Gray:
        return "Gray";
    case DyeColor::LightGray:
        return "Light Gray";
    case DyeColor::Cyan:
        return "Cyan";
    case DyeColor::Purple:
        return "Purple";
    case DyeColor::Blue:
        return "Blue";
    case DyeColor::Brown:
        return "Brown";
    case DyeColor::Green:
        return "Green";
    case DyeColor::Red:
        return "Red";
    case DyeColor::Black:
        return "Black";
    case DyeColor::Count:
        break;
    }
    return "";
}
