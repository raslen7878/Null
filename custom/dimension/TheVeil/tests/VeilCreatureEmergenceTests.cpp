#include "VeilCreatureEmergence.hpp"

#include <cmath>
#include <iostream>

using namespace veil_dim;

int main() {
    int failures = 0;
    auto check = [&](bool ok, const char* what) {
        if (!ok) { std::cerr << "FAIL: " << what << '\n'; ++failures; }
    };

    CreatureEmergence emergence;
    emergence.begin();
    int bursts = 0, breaks = 0, screams = 0, finished = 0, roots = 0;
    float previousRise = -1.0e9f;
    float maxRise = -1.0e9f;
    float maxShake = 0.0f;
    float shakeDuringScream = 0.0f;
    float lastCrack = 0.0f;
    bool crackMonotonic = true;
    bool visibleBeforeBurst = false;
    bool burstFrameSeen = false;
    float burstTime = -1.0f;
    float screamPose = 0.0f;
    float endRise = 0.0f;
    for (int i = 0; i < 400 && emergence.active(); ++i) {
        const EmergenceFrame f = emergence.advance(0.02f);
        if (f.burst) { ++bursts; burstFrameSeen = true; burstTime = emergence.elapsedTime(); }
        if (f.playBreak) ++breaks;
        if (f.playScream) ++screams;
        if (f.finishedClimb) ++finished;
        if (f.playRoots) ++roots;
        if (!burstFrameSeen && f.riseOffset > -CreatureEmergence::Depth + 0.01f) {
            visibleBeforeBurst = true;
        }
        if (f.crackProgress < lastCrack - 1.0e-4f) crackMonotonic = false;
        lastCrack = f.crackProgress;
        maxRise = std::max(maxRise, f.riseOffset);
        maxShake = std::max(maxShake, f.shake);
        if (f.scream > 0.5f) shakeDuringScream = std::max(shakeDuringScream, f.shake);
        screamPose = std::max(screamPose, f.scream);
        if (previousRise > -1.0e8f && burstFrameSeen && f.riseOffset < previousRise - 0.1f) {
            check(false, "it only ever climbs");
        }
        previousRise = f.riseOffset;
        endRise = f.riseOffset;
    }
    check(bursts == 1 && breaks == 1, "the ground bursts exactly once");
    check(screams == 1, "the scream sound fires exactly once");
    check(finished == 1, "the climb finishes exactly once");
    check(roots >= 4, "roots creak while the ground trembles");
    check(!visibleBeforeBurst, "it stays buried until the burst");
    check(crackMonotonic, "cracks only ever grow");
    check(lastCrack > 0.99f, "cracks reach full length");
    check(maxRise > 0.05f && maxRise < 0.6f, "a small overshoot above the surface");
    check(std::fabs(endRise) < 1.0e-3f, "it ends standing on the surface");
    check(maxShake > 0.2f, "the camera shakes hard at the burst");
    check(shakeDuringScream > 0.08f, "the camera is still shaking during the scream");
    check(screamPose > 0.95f, "the scream pose reaches full strength");
    check(burstTime > 1.6f && burstTime < 1.8f, "burst about 1.7 s in");
    check(!emergence.active(), "the sequence ends");
    check(emergence.elapsedTime() > 5.3f && emergence.elapsedTime() < 5.5f,
          "it lasts about 5.4 s");
    if (failures == 0) std::cout << "Creature emergence tests passed.\n";
    return failures == 0 ? 0 : 1;
}
