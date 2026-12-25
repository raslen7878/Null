#include "VeilCreatureSounds.hpp"

#include <iostream>

using namespace veil_dim;
using Phase = StalkerBrain::Phase;

namespace {
int failures = 0;
void check(bool ok, const char* what) {
    if (!ok) {
        std::cerr << "FAIL: " << what << '\n';
        ++failures;
    }
}
int count(const SoundFrame& frame, SoundId id) {
    int n = 0;
    for (int i = 0; i < frame.count; ++i) {
        if (frame.events[static_cast<std::size_t>(i)] == id) ++n;
    }
    return n;
}
}  // namespace

int main() {
    {
        CreatureSoundTracker tracker;
        tracker.seed(5);
        float walk = 0.0f;
        int steps = 0;
        int rushSteps = 0;
        for (int i = 0; i < 500; ++i) {  // 10 s stalking, 10 rad/s
            walk += 0.2f;
            const SoundFrame f = tracker.update(Phase::Stalk, walk, true, 0.02f, 20.0f);
            steps += count(f, SoundId::Step);
            rushSteps += count(f, SoundId::StepRush);
        }
        check(steps >= 14 && steps <= 16, "about one step per leg cycle");
        check(rushSteps == 0, "no rush steps while stalking");

        SoundFrame f = tracker.update(Phase::Rush, walk, true, 0.02f, 20.0f);
        check(count(f, SoundId::Growl) == 1, "growl when the rush starts");
        int rush = 0;
        int normal = 0;
        for (int i = 0; i < 100; ++i) {
            walk += 0.74f;
            f = tracker.update(Phase::Rush, walk, true, 0.02f, 10.0f);
            rush += count(f, SoundId::StepRush);
            normal += count(f, SoundId::Step);
        }
        check(rush > 0 && normal == 0, "rush uses the rush step");

        f = tracker.update(Phase::Stare, walk, true, 0.02f, 5.0f);
        check(count(f, SoundId::Thump) == 1, "thump when staring starts");
        check(f.silent && f.whisperGain == 0.0f, "whisper is muted while staring");
        int staring = 0;
        for (int i = 0; i < 200; ++i) {
            walk += 0.2f;
            f = tracker.update(Phase::Stare, walk, true, 0.02f, 5.0f);
            staring += f.count;
        }
        check(staring == 0, "total silence while staring");

        f = tracker.update(Phase::Retreat, walk, true, 0.02f, 5.0f);
        check(count(f, SoundId::Screech) == 1, "screech when retreating");
    }
    {
        CreatureSoundTracker tracker;
        tracker.seed(1);
        const float near = tracker.update(Phase::Stalk, 0.0f, true, 0.02f, 5.0f).whisperGain;
        const float mid = tracker.update(Phase::Stalk, 0.0f, true, 0.02f, 30.0f).whisperGain;
        const float far = tracker.update(Phase::Stalk, 0.0f, true, 0.02f, 100.0f).whisperGain;
        check(near > mid && mid > 0.0f && far == 0.0f, "whisper grows with closeness");
    }
    {
        CreatureSoundTracker tracker;
        tracker.seed(9);
        int roots = 0;
        for (int i = 0; i < 1500; ++i) {  // 30 s
            roots += count(tracker.update(Phase::Stalk, 0.0f, true, 0.02f, 30.0f),
                           SoundId::Roots);
        }
        check(roots >= 3 && roots <= 7, "roots creak every 4-9 seconds");
    }
    if (failures == 0) std::cout << "Creature sound tests passed.\n";
    return failures == 0 ? 0 : 1;
}
