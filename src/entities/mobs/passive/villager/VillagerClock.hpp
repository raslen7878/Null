// VILLAGER-CLOCK: the time of day, published by DayNightCycle for the villagers
#pragma once

namespace villager_clock {
inline float phase{0.5f};  // 0 = midnight, 0.5 = noon
inline unsigned long day{0};
inline bool workHours() {
    return phase >= 0.28f && phase <= 0.72f;
}
} // namespace villager_clock
