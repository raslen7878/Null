#!/usr/bin/env python3
"""apply_hud_style.py - vanilla-style hearts and hunger bar.

  * Colours: every heart / food / armor icon now sits on its dark "container" frame (the
    *_empty / heart_container texture), like Minecraft, so the icons look solid instead of
    washed out. The pale white ring is drawn only while the bar flashes after a hit
    (use --white-outline always to keep the old always-on ring).
  * Hearts shake (0-1 px, every tick) while health is 2 hearts or less.
  * Hearts "pulse" while you regenerate (hunger >= 18 and health below max): one heart
    after the other jumps up 2 px.
  * Hunger icons shake when saturation is used up, rarer the fuller the bar (vanilla rule).
The armor row gets the dark frame too, but no animation.

Run from the project root:
    python3 apply_hud_style.py --dry-run
    python3 apply_hud_style.py
    python3 apply_hud_style.py --white-outline always   # change the choice later
Backup: src/InventoryUI.cpp.before_hud_style. Nothing is written unless ALL anchors are found.
"""
import argparse
import re
import shutil
import sys
from pathlib import Path

TAG = "before_hud_style"
MARKER = "HUD_STYLE"
RING_CONSTANT = re.compile(r"constexpr bool HudAlwaysWhiteOutline = (true|false);")

NEW_DRAW_BAR = '''const auto drawBar = [&](float x, float y, float value, GLuint fullTexture,
                             GLuint halfTexture, GLuint emptyTexture,
                             const std::array<GLuint, 3>& outlineTextures,
                             float fullRed, float fullGreen, float fullBlue,
                             GLuint blinkingFull = 0, GLuint blinkingHalf = 0,
                             bool reversed = false,
                             const std::array<float, 10>* yOffsets = nullptr) {
        // HUD_STYLE: dark container under every icon (vanilla), white ring only on a flash.
        constexpr bool HudAlwaysWhiteOutline = @RING@;
        for (std::vector<float>& batch : hudIconVertices) batch.clear();
        for (std::vector<float>& batch : hudOutlineVertices) batch.clear();
        hudFallbackVertices.clear();
        std::vector<float> containerVertices;
        const float clamped = std::clamp(value, 0.0f, 20.0f);
        const bool blinking = survival.hurtFlash() > 0.0f
            && (static_cast<int>(survival.hurtFlash() * 10.0f) % 2 == 0);
        for (int index = 0; index < 10; ++index) {
            const float remaining = clamped - static_cast<float>(index * 2);
            int kind = remaining >= 2.0f ? 0 : (remaining >= 1.0f ? 1 : 2);
            GLuint texture = kind == 0 ? fullTexture
                : kind == 1 ? halfTexture : emptyTexture;
            if (blinking && kind == 0 && blinkingFull != 0) texture = blinkingFull;
            if (blinking && kind == 1 && blinkingHalf != 0) texture = blinkingHalf;
            // The vanilla icons are already coloured: no tint.
            const float iconX = x + static_cast<float>(reversed ? 9 - index : index)
                * (iconSize + iconGap);
            const float iconY = y + (yOffsets != nullptr
                ? (*yOffsets)[static_cast<std::size_t>(index)] : 0.0f);
            if ((HudAlwaysWhiteOutline || blinking)
                && outlineTextures[static_cast<std::size_t>(kind)] != 0) {
                appendQuad(hudOutlineVertices[static_cast<std::size_t>(kind)],
                           iconX - unit, iconY - unit, iconSize + 2.0f * unit,
                           iconSize + 2.0f * unit, 1.0f, 1.0f, 1.0f, 1.0f,
                           true, 0.0f, 0.0f, 1.0f, 1.0f);
            }
            if (emptyTexture != 0) {
                appendQuad(containerVertices, iconX, iconY, iconSize, iconSize,
                           1.0f, 1.0f, 1.0f, 1.0f, true, 0.0f, 0.0f, 1.0f, 1.0f);
            }
            if (kind == 2 && emptyTexture != 0) continue;   // the container is the icon
            if (texture != 0) {
                appendQuad(hudIconVertices[static_cast<std::size_t>(kind)], iconX, iconY,
                           iconSize, iconSize, 1.0f, 1.0f, 1.0f, 1.0f,
                           true, 0.0f, 0.0f, 1.0f, 1.0f);
            } else {
                appendQuad(hudFallbackVertices, iconX, iconY, iconSize, iconSize,
                           kind == 2 ? 0.2f : fullRed,
                           kind == 2 ? 0.2f : fullGreen,
                           kind == 2 ? 0.2f : fullBlue, 1.0f, false,
                           0.0f, 0.0f, 1.0f, 1.0f);
            }
        }
        const std::array<GLuint, 3> baseTextures{{fullTexture, halfTexture, emptyTexture}};
        if (emptyTexture != 0) flush(containerVertices, emptyTexture, width, height);
        for (std::size_t kind = 0; kind < hudOutlineVertices.size(); ++kind) {
            if (outlineTextures[kind] != 0) {
                flush(hudOutlineVertices[kind], outlineTextures[kind], width, height);
            }
        }
        for (std::size_t kind = 0; kind < hudIconVertices.size(); ++kind) {
            GLuint texture = baseTextures[kind];
            if (blinking && kind == 0 && blinkingFull != 0) texture = blinkingFull;
            if (blinking && kind == 1 && blinkingHalf != 0) texture = blinkingHalf;
            if (texture != 0) flush(hudIconVertices[kind], texture, width, height);
        }
        if (!hudFallbackVertices.empty()) {
            flush(hudFallbackVertices, uiAtlas, width, height);
        }
    };

    // ---- experience bar'''

OFFSETS = '''    // HUD_STYLE: vanilla animations on a 20 ticks per second clock.
    const long long hudTick = static_cast<long long>(
        std::chrono::duration<double>(
            std::chrono::steady_clock::now().time_since_epoch()).count() * 20.0);
    const auto hudRandom = [](long long tick, int index) {   // 0, 1 or 2
        std::uint32_t h = static_cast<std::uint32_t>(tick) * 2654435761U
            + static_cast<std::uint32_t>(index) * 40503U + 12345U;
        h ^= h >> 15U;
        h *= 0x2c1b3c6dU;
        h ^= h >> 12U;
        return static_cast<int>(h % 3U);
    };
    std::array<float, 10> heartOffsets{};
    std::array<float, 10> foodOffsets{};
    const bool lowHealth = survival.health() <= 4.0f;
    const bool regenerating = survival.hunger() >= 18.0f
        && survival.health() < SurvivalStats::MaximumHealth;
    const int regenerationIcon = static_cast<int>(hudTick % 25);
    const bool hungerShake = survival.saturation() <= 0.0f
        && hudTick % (static_cast<long long>(survival.hunger()) * 3 + 1) == 0;
    for (int i = 0; i < 10; ++i) {
        const std::size_t at = static_cast<std::size_t>(i);
        if (lowHealth) heartOffsets[at] += static_cast<float>(hudRandom(hudTick, i) % 2) * unit;
        if (regenerating && i == regenerationIcon) heartOffsets[at] -= 2.0f * unit;
        if (hungerShake) foodOffsets[at] = static_cast<float>(hudRandom(hudTick, i + 17) - 1) * unit;
    }
    drawBar(healthX, rowY, survival.health(),'''


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--white-outline", choices=("flash", "always"), default="flash")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    path = args.root.resolve() / "src" / "InventoryUI.cpp"
    ring = "true" if args.white_outline == "always" else "false"
    if not path.exists():
        print("src/InventoryUI.cpp not found (run from the project root)")
        return 1
    text = original = path.read_text(encoding="utf-8")

    if MARKER in text:
        # already applied: only the white-outline choice can change
        if RING_CONSTANT.search(text):
            text = RING_CONSTANT.sub(f"constexpr bool HudAlwaysWhiteOutline = {ring};", text)
        if text == original:
            print("Already applied; nothing to change.")
            return 0
        if not args.dry_run:
            path.write_text(text, encoding="utf-8")
        print(f"White outline set to '{args.white_outline}'. Rebuild:  cmake --build build")
        return 0

    problems = []
    steps = [
        ("include chrono", r"#include <cctype>", "#include <cctype>\n#include <chrono>", 0),
        ("drawBar", r"const auto drawBar = \[&\]\(.*?\n    \};\n\n    // ---- experience bar",
         NEW_DRAW_BAR.replace("@RING@", ring).replace("\\", "\\\\"), re.DOTALL),
        ("animation offsets", r"    drawBar\(healthX, rowY, survival\.health\(\),",
         OFFSETS.replace("\\", "\\\\"), 0),
        ("hearts use offsets", r"assets == nullptr \? 0 : assets->heartHalfBlinking\);",
         "assets == nullptr ? 0 : assets->heartHalfBlinking,\n            false, &heartOffsets);", 0),
        ("hunger uses offsets", r"0\.76f, 0\.69f, 0\.54f, 0, 0, true\);",
         "0.76f, 0.69f, 0.54f, 0, 0, true, &foodOffsets);", 0),
    ]
    print("Checking anchors...")
    for label, pattern, replacement, flags in steps:
        if len(re.findall(pattern, text, flags)) != 1:
            print(f"  missing  src/InventoryUI.cpp: {label}")
            problems.append(f"anchor '{label}' not found exactly once")
            continue
        text = re.sub(pattern, lambda m, r=replacement: r.replace("\\\\", "\\"), text, flags=flags)
        print(f"  applied  src/InventoryUI.cpp: {label}")
    if problems:
        print("\nNOTHING WAS CHANGED. Problems:")
        for p in problems:
            print("  - " + p)
        print("\nSend me src/InventoryUI.cpp (current version) and I will fix the anchors.")
        return 1
    if args.dry_run:
        print("\nDry run OK: src/InventoryUI.cpp would be changed.")
        return 0
    backup = path.with_name(path.name + "." + TAG)
    if not backup.exists():
        shutil.copy2(path, backup)
    path.write_text(text, encoding="utf-8")
    print(f"\nDone (white outline: {args.white_outline}). Rebuild:  cmake --build build")
    return 0


if __name__ == "__main__":
    sys.exit(main())
