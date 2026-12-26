#pragma once

struct DayNightLighting {
    float skyRed;
    float skyGreen;
    float skyBlue;
    float brightness;
};

class DayNightCycle {
  public:
    static constexpr float CycleDurationSeconds = 600.0f;
    static constexpr int MoonPhaseCount = 8;

    void update(float deltaTime);
    // Jumps to the morning (used when the player sleeps).
    void skipToMorning();
    void setNight();
    // TIME-SAVE
    void restore(float phase, unsigned long long days);
    unsigned long long days() const {
        return completedCycles;
    }
    float phase() const {
        return currentPhase;
    }
    bool isNight() const {
        return currentPhase < 0.25f || currentPhase > 0.75f;
    }
    int moonPhaseIndex() const {
        return static_cast<int>(completedCycles % MoonPhaseCount);
    }
    DayNightLighting lighting() const;

  private:
    float currentPhase{0.5f};
    unsigned long long completedCycles{0};
};
