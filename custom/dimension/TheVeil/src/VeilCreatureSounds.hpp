#pragma once

// When the Alien_Roots creature makes which sound. No SDL; header-only.
// Rules: a heavy step every full leg cycle (faster variant while rushing),
// growl when a rush starts, a low thump when it starts staring (followed by
// total silence), a screech when it retreats, creaking roots every 4-9 s while
// stalking, and a whisper that grows as the player gets closer.

#include "VeilCreatureStalker.hpp"

#include <algorithm>
#include <array>
#include <cstddef>
#include <cstdint>

namespace veil_dim {

enum class SoundId : unsigned char {
    Step, StepRush, Growl, Screech, Roots, Thump,
    EmergenceScream, EmergenceBreak, Count
};

struct SoundFrame {
    std::array<SoundId, 4> events{};
    int count{0};
    float whisperGain{0.0f};
    bool silent{false};

    void add(SoundId id) {
        if (count < static_cast<int>(events.size())) {
            events[static_cast<std::size_t>(count++)] = id;
        }
    }
};

class CreatureSoundTracker {
public:
    static constexpr float StepLength = 6.2831853f;  // walkPhase per step
    static constexpr float MinStepGap = 0.16f;       // seconds
    static constexpr float WhisperRange = 40.0f;

    void seed(std::uint64_t value) {
        rng = value != 0 ? value : 0x2545F4914F6CDD1DULL;
    }

    SoundFrame update(StalkerBrain::Phase phase, float walkPhase, bool grounded,
                      float dt, float distance) {
        using Phase = StalkerBrain::Phase;
        SoundFrame frame;
        dt = std::min(dt, 0.05f);
        if (!started) {
            started = true;
            lastPhase = phase;
            lastWalk = walkPhase;
            rootsTimer = 4.0f + 5.0f * random01();
        }
        const bool stare = phase == Phase::Stare;
        frame.silent = stare;

        if (phase != lastPhase) {
            if (phase == Phase::Rush) frame.add(SoundId::Growl);
            if (phase == Phase::Stare) frame.add(SoundId::Thump);
            if (phase == Phase::Retreat) frame.add(SoundId::Screech);
            lastPhase = phase;
        }

        sinceStep += dt;
        stepAccum += std::max(0.0f, walkPhase - lastWalk);
        lastWalk = walkPhase;
        if (stepAccum >= StepLength) {
            stepAccum = std::fmod(stepAccum, StepLength);
            if (grounded && !stare && sinceStep >= MinStepGap) {
                frame.add(phase == Phase::Rush ? SoundId::StepRush : SoundId::Step);
                sinceStep = 0.0f;
            }
        }

        if (phase == Phase::Stalk || phase == Phase::Feint) {
            rootsTimer -= dt;
            if (rootsTimer <= 0.0f) {
                frame.add(SoundId::Roots);
                rootsTimer = 4.0f + 5.0f * random01();
            }
        }

        if (!stare) {
            const float closeness = std::clamp(1.0f - distance / WhisperRange, 0.0f, 1.0f);
            frame.whisperGain = closeness * closeness * 0.8f;
        }
        return frame;
    }

private:
    bool started{false};
    StalkerBrain::Phase lastPhase{StalkerBrain::Phase::Wander};
    float lastWalk{0.0f};
    float stepAccum{0.0f};
    float sinceStep{1.0f};
    float rootsTimer{6.0f};
    std::uint64_t rng{0x2545F4914F6CDD1DULL};

    float random01() {
        rng ^= rng >> 12;
        rng ^= rng << 25;
        rng ^= rng >> 27;
        return static_cast<float>((rng * 0x2545F4914F6CDD1DULL) >> 40) / 16777216.0f;
    }
};

}  // namespace veil_dim
