#pragma once

// Timeline of Alien_Roots breaking out of the ground. No OpenGL; header-only.
//
//   Rumble (1.7 s)  the ground trembles, cracks creep outward, pebbles hop,
//                   roots creak faster and faster, the camera shakes harder.
//   Climb  (1.3 s)  the ground bursts open; it shoots up (a little overshoot)
//                   with its limbs thrashing. The scream starts on the way up.
//   Scream (2.4 s)  standing on the surface it arches back and screams while
//                   the dust settles and the shaking dies down.
//
// Everything the viewer needs each frame is in EmergenceFrame.

#include <algorithm>
#include <cmath>

namespace veil_dim {

struct EmergenceFrame {
    float riseOffset{0.0f};      // feet y relative to the standing position
    bool playBreak{false};       // fires once, when the ground bursts
    bool playScream{false};      // fires once, while it climbs out
    bool active{false};
    bool playRoots{false};       // creaking while the ground trembles
    bool burst{false};           // fires once: break the ground now
    bool finishedClimb{false};   // fires once: it stands on the surface
    bool underground{true};      // still below the surface (before the burst)
    float shake{0.0f};           // camera shake, in blocks
    float crackProgress{0.0f};   // 0..1, how far the cracks have crept
    float thrash{0.0f};          // 0..1, limbs flailing while it climbs
    float scream{0.0f};          // 0..1, scream pose
    float fovKick{0.0f};         // degrees added to the field of view
    float dust{0.0f};            // 0..1, dust puffs per second (scaled)
    float pebbles{0.0f};         // hopping pebbles per second
};

class CreatureEmergence {
public:
    static constexpr float RumbleTime = 1.7f;
    static constexpr float ClimbTime = 1.3f;
    static constexpr float ScreamLength = 2.4f;
    static constexpr float Duration = RumbleTime + ClimbTime + ScreamLength;
    static constexpr float Depth = 4.0f;
    static constexpr float ScreamSoundDelay = 0.85f;  // after the burst

    void begin() {
        started = true;
        elapsed = 0.0f;
        rootsTimer = 0.25f;
    }

    bool active() const { return started && elapsed < Duration; }
    float elapsedTime() const { return elapsed; }

    EmergenceFrame advance(float deltaTime) {
        if (!active()) return {};

        const float previous = elapsed;
        const float step = std::clamp(deltaTime, 0.0f, 0.1f);
        elapsed = std::min(Duration, elapsed + step);
        const float t = elapsed;
        const float burstAt = RumbleTime;
        const float topAt = RumbleTime + ClimbTime;

        EmergenceFrame f;
        f.active = active();
        f.burst = previous < burstAt && t >= burstAt;
        f.playBreak = f.burst;
        f.playScream = previous < burstAt + ScreamSoundDelay
            && t >= burstAt + ScreamSoundDelay;
        f.finishedClimb = previous < topAt && t >= topAt;

        if (t < burstAt) {
            const float u = t / RumbleTime;
            f.riseOffset = -Depth;
            f.crackProgress = smooth(std::clamp((t - 0.08f) / (RumbleTime - 0.3f),
                                                0.0f, 1.0f));
            f.shake = 0.010f + 0.085f * u * u;
            f.pebbles = 0.5f + 3.5f * u;
            f.dust = 0.04f + 0.30f * u;
            f.fovKick = -2.2f * u * u;   // the view tightens as tension builds
            rootsTimer -= step;
            if (rootsTimer <= 0.0f) {
                f.playRoots = true;
                rootsTimer = 0.55f - 0.38f * u;
            }
        } else if (t < topAt) {
            const float u = (t - burstAt) / ClimbTime;
            f.underground = false;
            f.crackProgress = 1.0f;
            f.riseOffset = -Depth * (1.0f - easeOutBack(u));
            f.shake = 0.24f - 0.08f * u;
            f.thrash = 1.0f - 0.35f * u;
            f.dust = 0.8f;
            f.pebbles = 2.0f;
            f.fovKick = 9.0f * std::exp(-4.0f * (t - burstAt));
        } else {
            const float u = (t - topAt) / ScreamLength;
            f.underground = false;
            f.crackProgress = 1.0f;
            f.riseOffset = 0.0f;
            f.scream = smooth(std::clamp(u / 0.12f, 0.0f, 1.0f))
                * (1.0f - smooth(std::clamp((u - 0.78f) / 0.22f, 0.0f, 1.0f)));
            f.shake = 0.03f + 0.19f * std::pow(1.0f - u, 1.4f);
            f.thrash = 0.25f * (1.0f - u);
            f.dust = 0.35f * (1.0f - u);
            f.fovKick = 3.0f * f.scream * (0.5f + 0.5f * std::sin(t * 11.0f));
        }
        return f;
    }

private:
    bool started{false};
    float elapsed{0.0f};
    float rootsTimer{0.25f};

    static float smooth(float x) { return x * x * (3.0f - 2.0f * x); }

    // Overshoots a little, then settles at 1.
    static float easeOutBack(float u) {
        constexpr float c1 = 1.35f;
        constexpr float c3 = c1 + 1.0f;
        const float x = u - 1.0f;
        return 1.0f + c3 * x * x * x + c1 * x * x;
    }
};

}  // namespace veil_dim
