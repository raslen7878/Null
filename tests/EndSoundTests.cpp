#include "EndSound.hpp"

#include <iostream>
#include <set>

namespace {

int failures = 0;

void check(bool condition, const char* message) {
    if (!condition) {
        std::cerr << "FAILED: " << message << '\n';
        ++failures;
    }
}

}

int main(int argc, char** argv) {
    // Variant choice: always in range, never the same twice in a row.
    std::mt19937 random(7);
    int previous = -1;
    std::set<int> seen;
    bool repeated = false;
    bool outOfRange = false;
    for (int i = 0; i < 400; ++i) {
        const int variant = end_dim::chooseSoundVariant(random, 4, previous);
        if (variant < 0 || variant > 3) outOfRange = true;
        if (variant == previous) repeated = true;
        seen.insert(variant);
        previous = variant;
    }
    check(!outOfRange, "variant stays in range");
    check(!repeated, "the same variant is never played twice in a row");
    check(seen.size() == 4, "every variant gets picked");
    check(end_dim::chooseSoundVariant(random, 1, 0) == 0, "a single variant is always used");
    check(end_dim::chooseSoundVariant(random, 0, -1) == -1, "no variants gives -1");

    // Optional: pass the audio folder to check that the real files load.
    if (argc > 1) {
        end_dim::SoundPlayer player;
        check(player.initialize(argv[1], 0.0f), "End sounds load");
        check(player.variantCount(end_dim::Sound::CrystalExplosion) == 4,
              "four crystal explosion sounds");
        check(player.variantCount(end_dim::Sound::DragonWings) == 6, "six wing sounds");
        check(player.variantCount(end_dim::Sound::DragonGrowl) == 4, "four growl sounds");
        check(player.variantCount(end_dim::Sound::DragonHit) == 4, "four hit sounds");
        check(player.variantCount(end_dim::Sound::DragonDeath) == 1, "one death sound");
        check(player.variantCount(end_dim::Sound::EndermanIdle) == 5, "five enderman idle sounds");
        check(player.variantCount(end_dim::Sound::EndermanScream) == 4, "four enderman screams");
        check(player.variantCount(end_dim::Sound::EndermanHit) == 4, "four enderman hit sounds");
        check(player.variantCount(end_dim::Sound::EndermanDeath) == 1, "one enderman death sound");
        check(player.variantCount(end_dim::Sound::EndermanStare) == 1, "one enderman stare sound");
        check(player.variantCount(end_dim::Sound::EndermanPortal) == 2, "two teleport sounds");
    }

    if (failures == 0) std::cout << "End sound tests passed\n";
    return failures == 0 ? 0 : 1;
}
