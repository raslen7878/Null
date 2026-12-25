#include "DayNightCycle.hpp"
#include "CelestialTextureProcessing.hpp"

#include <cmath>
#include <iostream>

namespace {

bool expect(bool condition, const char* message) {
    if (!condition) std::cerr << "FAIL: " << message << '\n';
    return condition;
}

}

int main() {
    bool passed = true;
    passed &= expect(DayNightCycle::CycleDurationSeconds == 600.0f,
                     "one day-night cycle lasts ten minutes");
    LoadedImage keyedImage;
    keyedImage.width = 5;
    keyedImage.height = 5;
    keyedImage.rgba.assign(5 * 5 * 4, 255);
    for (int y = 0; y < 5; ++y) {
        for (int x = 0; x < 5; ++x) {
            if (x >= 1 && x <= 3 && y >= 1 && y <= 3) continue;
            const std::size_t offset = (static_cast<std::size_t>(y) * 5 + x) * 4;
            keyedImage.rgba[offset] = 0;
            keyedImage.rgba[offset + 1] = 0;
            keyedImage.rgba[offset + 2] = 0;
        }
    }
    const std::size_t enclosedDarkPixel = (2 * 5 + 2) * 4;
    keyedImage.rgba[enclosedDarkPixel] = 0;
    keyedImage.rgba[enclosedDarkPixel + 1] = 0;
    keyedImage.rgba[enclosedDarkPixel + 2] = 0;
    passed &= expect(removeDarkBorderBackground(keyedImage)
                     && keyedImage.rgba[3] == 0
                     && keyedImage.rgba[enclosedDarkPixel + 3] == 255,
                     "dark border-connected background becomes transparent while enclosed detail stays opaque");

    DayNightCycle cycle;
    const DayNightLighting noon = cycle.lighting();
    passed &= expect(noon.brightness > 0.90f && noon.brightness < 1.0f
                     && noon.skyBlue > noon.skyRed && !cycle.isNight(),
                     "cycle starts in bright daytime");

    cycle.update(DayNightCycle::CycleDurationSeconds * 0.26f);
    const DayNightLighting evening = cycle.lighting();
    passed &= expect(evening.brightness < noon.brightness
                     && evening.skyRed > evening.skyBlue && cycle.isNight(),
                     "evening transitions to a warm dim sky");

    cycle.update(DayNightCycle::CycleDurationSeconds * 0.24f);
    const DayNightLighting night = cycle.lighting();
    passed &= expect(night.brightness >= 0.45f && night.brightness < noon.brightness
                     && night.skyBlue > night.skyRed && cycle.isNight(),
                     "night remains dimmer than day but visible with a cool sky tint");
    passed &= expect(cycle.moonPhaseIndex() == 1,
                     "moon phase advances once when a full day completes");

    const float phase = cycle.phase();
    cycle.update(-10.0f);
    cycle.update(std::nanf(""));
    passed &= expect(std::abs(cycle.phase() - phase) < 0.0001f,
                     "invalid elapsed time does not change the cycle");
    return passed ? 0 : 1;
}
