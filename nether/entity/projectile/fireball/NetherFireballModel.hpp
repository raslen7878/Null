#pragma once

#include "../../../entities/NetherMobRenderer.hpp"
#include "../../../NetherPlayer.hpp"

#include <vector>

namespace nether {

struct FireballPose {
    Vec3 center{};              // middle of the ball
    float spin{0.0f};           // radians (the sprite turns slowly in its plane)
    float explosion{0.0f};      // 0 flying .. 1 end of the blast flash
    bool exploding{false};
    float scale{1.0f};          // 1 = the Ghast's fireball, less = a smaller sprite
};

class NetherFireballModel {
public:
    // Where the camera is. The game calls this every frame before it draws the
    // mobs; the fireball is a flat sprite that always faces that point.
    static void setViewer(Vec3 eye);

    // The fireball sprite (one quad, the whole 16x16 texture) facing the viewer;
    // while it explodes it swells and cools down.
    static std::vector<MobVertex> buildVertices(const FireballPose& pose);
};

} // namespace nether
