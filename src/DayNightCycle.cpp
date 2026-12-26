#include "DayNightCycle.hpp"
#include "entities/mobs/passive/villager/VillagerClock.hpp"

#include <algorithm>
#include <cmath>
#include <iterator>

namespace {

struct Keyframe {
    float phase;
    DayNightLighting lighting;
};

constexpr Keyframe Keyframes[] = {
    {0.00f, {0.025f, 0.035f, 0.090f, 0.50f}}, {0.18f, {0.045f, 0.060f, 0.130f, 0.52f}},
    {0.23f, {0.300f, 0.220f, 0.260f, 0.48f}}, {0.28f, {0.690f, 0.430f, 0.310f, 0.72f}},
    {0.34f, {0.490f, 0.720f, 0.890f, 0.96f}}, {0.66f, {0.490f, 0.720f, 0.890f, 0.96f}},
    {0.72f, {0.800f, 0.470f, 0.290f, 0.74f}}, {0.77f, {0.390f, 0.240f, 0.310f, 0.48f}},
    {0.82f, {0.045f, 0.060f, 0.130f, 0.52f}}, {1.00f, {0.025f, 0.035f, 0.090f, 0.50f}}};

float smoothStep(float value) {
    const float t = std::clamp(value, 0.0f, 1.0f);
    return t * t * (3.0f - 2.0f * t);
}

float mix(float start, float end, float amount) {
    return start + (end - start) * amount;
}

DayNightLighting interpolate(const DayNightLighting& from, const DayNightLighting& to,
                             float amount) {
    return {mix(from.skyRed, to.skyRed, amount), mix(from.skyGreen, to.skyGreen, amount),
            mix(from.skyBlue, to.skyBlue, amount), mix(from.brightness, to.brightness, amount)};
}

} // namespace

void DayNightCycle::update(float deltaTime) {
    if (!std::isfinite(deltaTime) || deltaTime <= 0.0f)
        return;
    const float advancedPhase = currentPhase + deltaTime / CycleDurationSeconds;
    if (advancedPhase >= 1.0f)
        ++completedCycles;
    currentPhase = std::fmod(advancedPhase, 1.0f);
    villager_clock::phase = currentPhase;
    villager_clock::day = static_cast<unsigned long>(completedCycles);
}

void DayNightCycle::restore(float phase, unsigned long long days) { // TIME-SAVE
    currentPhase = phase;
    completedCycles = days;
    villager_clock::phase = phase;
    villager_clock::day = static_cast<unsigned long>(days);
}

void DayNightCycle::skipToMorning() {
    constexpr float Morning = 0.30f;
    if (currentPhase > Morning)
        ++completedCycles; // slept before midnight
    currentPhase = Morning;
}

void DayNightCycle::setNight() {
    constexpr float Night = 0.85f;
    if (currentPhase > 0.25f && currentPhase < Night)
        ++completedCycles;
    currentPhase = Night;
}

DayNightLighting DayNightCycle::lighting() const {
    for (std::size_t i = 1; i < std::size(Keyframes); ++i) {
        if (currentPhase <= Keyframes[i].phase) {
            const Keyframe& from = Keyframes[i - 1];
            const Keyframe& to = Keyframes[i];
            const float distance = to.phase - from.phase;
            const float linear = distance > 0.0f ? (currentPhase - from.phase) / distance : 0.0f;
            return interpolate(from.lighting, to.lighting, smoothStep(linear));
        }
    }
    return Keyframes[0].lighting;
}
