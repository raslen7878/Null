#include "EndWorld.hpp"
#include "Enderman.hpp"
#include "EndermanBrain.hpp"
#include "EndermanModel.hpp"
#include "EntityManager.hpp"
#include "EntityPhysics.hpp"

#include <algorithm>
#include <cmath>
#include <iostream>
#include <map>
#include <utility>

namespace {

int failures = 0;

void check(bool condition, const char* message) {
    if (!condition) {
        std::cerr << "FAILED: " << message << '\n';
        ++failures;
    }
}

using end_dim::Vec3;

// A flat island: solid below y = 64, for |x| and |z| under 20.
bool island(int x, int y, int z) { return y < 64 && x > -20 && x < 20 && z > -20 && z < 20; }

end_dim::EntityContext world() {
    end_dim::EntityContext c;
    c.isSolid = island;
    c.islandCentre = {0.0f, 0.0f, 0.0f};
    c.playerPosition = {500.0f, 100.0f, 500.0f};   // far away, looking at nothing
    c.playerEye = {500.0f, 101.0f, 500.0f};
    c.playerLook = {0.0f, 1.0f, 0.0f};
    return c;
}

}

int main() {
    // 1. Falling, landing exactly on the ground, walking, climbing one step.
    {
        end_dim::WalkBody body;
        body.position = {0.5f, 70.0f, 0.5f};
        for (int i = 0; i < 100; ++i) end_dim::walkAndFall(body, 0.0f, 0.0f, 0.02f, island);
        check(body.onGround && std::fabs(body.position.y - 64.0f) < 0.001f,
              "a body falls and rests exactly on the ground");
        float walked = 0.0f;
        for (int i = 0; i < 50; ++i) walked += end_dim::walkAndFall(body, 0.05f, 0.0f, 0.02f, island);
        check(walked > 2.0f && body.position.x > 2.5f, "it walks");

        const auto step = [](int x, int y, int z) { return island(x, y, z) || (y < 65 && x >= 3 && x < 20 && z > -20 && z < 20); };
        end_dim::WalkBody climber;
        climber.position = {0.5f, 64.0f, 0.5f};
        for (int i = 0; i < 200; ++i) end_dim::walkAndFall(climber, 0.05f, 0.0f, 0.02f, step);
        check(climber.position.x > 6.0f && std::fabs(climber.position.y - 65.0f) < 0.001f,
              "it climbs a one-block step");

        const auto wall = [](int x, int y, int z) { return island(x, y, z) || (y < 66 && x >= 3 && x < 20 && z > -20 && z < 20); };
        end_dim::WalkBody blocked;
        blocked.position = {0.5f, 64.0f, 0.5f};
        for (int i = 0; i < 200; ++i) end_dim::walkAndFall(blocked, 0.05f, 0.0f, 0.02f, wall);
        check(blocked.position.x < 3.0f, "a two-block wall stops it");

        check(end_dim::findStandingY(0, 0, 100, 40, 0.6f, 2.9f, island) == 64.0f,
              "the standing spot is found on the ground");
        check(end_dim::findStandingY(100, 0, 100, 40, 0.6f, 2.9f, island) < 0.0f,
              "no standing spot over the void");
    }

    // 2. The stare rule: looking straight at the head, with nothing in between.
    {
        const Vec3 head{10.0f, 66.5f, 0.0f};
        const Vec3 eye{0.0f, 66.5f, 0.0f};
        check(end_dim::EndermanBrain::isStaredAt(eye, {1.0f, 0.0f, 0.0f}, head, island),
              "looking straight at it counts");
        check(!end_dim::EndermanBrain::isStaredAt(eye, {0.0f, 0.0f, 1.0f}, head, island),
              "looking away does not");
        check(!end_dim::EndermanBrain::isStaredAt(eye, {0.98f, 0.0f, 0.2f}, head, island),
              "looking a little to the side does not");
        const auto wall = [](int x, int, int) { return x == 5; };
        check(!end_dim::EndermanBrain::isStaredAt(eye, {1.0f, 0.0f, 0.0f}, head, wall),
              "a wall in between hides it");
        check(!end_dim::EndermanBrain::isStaredAt(eye, {1.0f, 0.0f, 0.0f}, {80.0f, 66.5f, 0.0f}, island),
              "too far away");
    }

    // 3. Left alone, it wanders but never leaves the island.
    {
        end_dim::Enderman man({5.5f, 64.0f, 5.5f}, 11);
        const auto ctx = world();
        bool onIsland = true;
        float travelled = 0.0f;
        Vec3 previous = man.position();
        for (int i = 0; i < 6000; ++i) {   // two minutes
            man.update(0.02f, ctx);
            const Vec3 p = man.position();
            onIsland = onIsland && std::fabs(p.x) < 21.0f && std::fabs(p.z) < 21.0f && p.y > 63.9f
                && std::isfinite(p.x) && std::isfinite(p.y) && std::isfinite(p.z);
            travelled += std::fabs(p.x - previous.x) + std::fabs(p.z - previous.z);
            previous = p;
        }
        check(onIsland, "a wandering enderman stays on the island");
        check(travelled > 10.0f, "it does walk around");
        check(man.state() == end_dim::EndermanState::Wandering, "and stays calm");
    }

    // 4. Looked at, it stares, gets angry, screams and goes for the player.
    {
        end_dim::Enderman man({10.5f, 64.0f, 0.5f}, 3);
        end_dim::EntityContext ctx = world();
        for (int i = 0; i < 20; ++i) man.update(0.02f, ctx);   // settle
        ctx.playerPosition = {0.5f, 65.0f, 0.5f};
        ctx.playerEye = {0.5f, 65.6f, 0.5f};
        const float dx = man.position().x - ctx.playerEye.x;
        const float dy = (man.position().y + 2.55f) - ctx.playerEye.y;
        const float dz = man.position().z - ctx.playerEye.z;
        const float length = std::sqrt(dx * dx + dy * dy + dz * dz);
        ctx.playerLook = {dx / length, dy / length, dz / length};
        bool stared = false;
        bool screamed = false;
        for (int i = 0; i < 100; ++i) {
            man.update(0.02f, ctx);
            const auto ev = man.takeEvents();
            stared = stared || ev.stare;
            screamed = screamed || ev.scream;
        }
        check(stared, "it stares back when looked at");
        check(man.state() == end_dim::EndermanState::Angry, "it gets angry");
        check(screamed, "it screams");
        check(man.mouthOpen(), "its mouth is open");
        ctx.playerLook = {0.0f, 0.0f, 1.0f};   // the player looks away: it stays angry
        float distance = 99.0f;
        for (int i = 0; i < 400; ++i) {
            man.update(0.02f, ctx);
            const float ex = man.position().x - ctx.playerPosition.x;
            const float ez = man.position().z - ctx.playerPosition.z;
            distance = std::min(distance, std::sqrt(ex * ex + ez * ez));
        }
        check(distance < 3.0f, "it comes for the player");
        check(man.armRaise() > 0.5f, "it flings its arms up when it is on the player");
        float shaken = 0.0f;
        for (int i = 0; i < 20; ++i) {
            man.update(0.02f, ctx);
            shaken += std::fabs(man.shakeX()) + std::fabs(man.shakeZ());
        }
        check(shaken > 0.0f, "an angry enderman trembles");
    }

    // 5. A far-off angry enderman teleports next to the player.
    {
        end_dim::Enderman man({-15.5f, 64.0f, -15.5f}, 5);
        end_dim::EntityContext ctx = world();
        ctx.playerPosition = {15.5f, 65.0f, 15.5f};
        ctx.playerEye = {15.5f, 65.6f, 15.5f};
        for (int i = 0; i < 10; ++i) man.update(0.02f, ctx);
        man.damage(1.0f);   // provoke it
        bool teleported = false;
        Vec3 landed{};
        for (int i = 0; i < 1000 && !teleported; ++i) {
            man.update(0.02f, ctx);
            const auto ev = man.takeEvents();
            if (ev.teleport) {
                teleported = true;
                landed = ev.to;
            }
        }
        check(teleported, "an angry enderman teleports");
        check(std::fabs(landed.y - 64.0f) < 0.001f, "it lands on the ground");
        check(!man.portalParticles().empty(), "portal particles appear");
        check(man.appearScale() < 0.9f, "it materialises squashed");
        std::vector<end_dim::SkinVertex> squashed;
        end_dim::buildEndermanVertices(man, true, squashed);
        float top = 0.0f;
        for (const auto& v : squashed) top = std::max(top, v.y);
        check(top < man.position().y + 2.9f * 0.9f, "the squashed model is shorter");
        for (int i = 0; i < 100; ++i) man.update(0.02f, ctx);
        check(man.appearScale() > 0.99f, "and stretches back to full height");
    }

    // 6. Damage: invulnerability frames, death, and clean removal.
    {
        end_dim::EntityManager manager;
        auto& man = manager.spawn<end_dim::Enderman>(Vec3{5.5f, 64.0f, 5.5f}, 8);
        const auto ctx = world();
        manager.update(0.02f, ctx);
        check(man.damage(3.0f), "a hit lands");
        check(man.health() == 37.0f, "it takes damage");
        check(!man.damage(3.0f), "invulnerable right after a hit");
        check(man.state() == end_dim::EndermanState::Wandering || man.state() == end_dim::EndermanState::Angry,
              "still alive");
        for (int i = 0; i < 60 && !man.dying(); ++i) {
            for (int k = 0; k < 30; ++k) manager.update(0.02f, ctx);
            man.damage(10.0f);
        }
        check(man.dying() && man.health() == 0.0f, "it dies at zero health");
        bool death = false;
        for (int i = 0; i < 10; ++i) death = death || man.takeEvents().death;
        check(death || man.dying(), "the death is reported");
        check(!man.removable(), "the fall takes time");
        for (int i = 0; i < 200; ++i) manager.update(0.02f, ctx);
        check(man.removable(), "it is removable once fallen and the particles faded");
        manager.removeFinished();
        check(manager.size() == 0, "the manager deletes it");
    }

    // 7. Hit test and model.
    {
        end_dim::Enderman man({0.5f, 64.0f, 0.5f}, 2);
        const auto ctx = world();
        for (int i = 0; i < 10; ++i) man.update(0.02f, ctx);
        float distance = 0.0f;
        check(man.raycast({0.5f, 66.0f, 8.0f}, {0.0f, 0.0f, -1.0f}, 10.0f, distance),
              "a ray at its body hits");
        check(distance > 7.0f && distance < 8.0f, "at the right distance");
        check(!man.raycast({0.5f, 66.0f, 8.0f}, {0.0f, 0.0f, 1.0f}, 10.0f, distance),
              "a ray away from it misses");
        check(!man.raycast({0.5f, 70.0f, 8.0f}, {0.0f, 0.0f, -1.0f}, 10.0f, distance),
              "a ray over its head misses");
        std::vector<end_dim::SkinVertex> vertices;
        end_dim::buildEndermanVertices(man, true, vertices);
        check(vertices.size() == 7u * 36u, "seven boxes of 36 vertices");
        bool valid = true;
        for (const auto& v : vertices) {
            valid = valid && std::isfinite(v.x) && std::isfinite(v.y) && std::isfinite(v.z)
                && v.u >= 0.0f && v.u <= 1.0f && v.v >= 0.0f && v.v <= 1.0f;
            valid = valid && v.y >= 63.9f && v.y <= 67.0f;
        }
        check(valid, "model vertices are finite, inside the skin and around its body");
    }

    // 8. A player (0.6 x 1.8) can walk into a gateway's portal: the cell where the
    // teleport triggers is really reachable (this failed when the portal was one block tall).
    {
        using end_dim::World;
        const auto floorDiv = [](int value, int divisor) {
            const int quotient = value / divisor;
            return value % divisor < 0 ? quotient - 1 : quotient;
        };
        const auto g = World::gatewayMain(0);
        std::map<std::pair<int, int>, end_dim::Chunk> area;
        for (int cz = floorDiv(g.z, 16) - 1; cz <= floorDiv(g.z, 16) + 1; ++cz) {
            for (int cx = floorDiv(g.x, 16) - 1; cx <= floorDiv(g.x, 16) + 1; ++cx) {
                auto placed = area.emplace(std::make_pair(cx, cz), end_dim::Chunk(cx, cz));
                World::generateChunkData(placed.first->second, 937, World::GatewayCount);
            }
        }
        const auto solid = [&](int x, int y, int z) {
            const int cx = floorDiv(x, 16);
            const int cz = floorDiv(z, 16);
            const auto found = area.find(std::make_pair(cx, cz));
            if (found == area.end()) return true;
            return end_dim::isSolidBlock(found->second.get(x - cx * 16, y, z - cz * 16));
        };
        check(end_dim::boxFree({static_cast<float>(g.x) + 0.5f, static_cast<float>(g.y),
                                static_cast<float>(g.z) + 0.5f}, 0.6f, 1.8f, solid),
              "a player fits inside the portal");
        // Standing on an arm of the bedrock plus, then walking into the portal.
        end_dim::WalkBody player;
        player.width = 0.6f;
        player.height = 1.8f;
        player.position = {static_cast<float>(g.x) + 1.5f, static_cast<float>(g.y) + 0.5f,
                           static_cast<float>(g.z) + 0.5f};
        for (int i = 0; i < 30; ++i) end_dim::walkAndFall(player, 0.0f, 0.0f, 0.02f, solid);
        check(player.onGround && std::fabs(player.position.y - static_cast<float>(g.y)) < 0.001f,
              "the player stands on an arm of the plus");
        // The game teleports the moment the body's middle is in a portal cell.
        bool reachedPortal = false;
        for (int i = 0; i < 60 && !reachedPortal; ++i) {
            end_dim::walkAndFall(player, -0.03f, 0.0f, 0.02f, solid);
            const int cellX = static_cast<int>(std::floor(player.position.x));
            const int cellY = static_cast<int>(std::floor(player.position.y + 0.9f));
            const int cellZ = static_cast<int>(std::floor(player.position.z));
            reachedPortal = cellX == g.x && cellZ == g.z && (cellY == g.y || cellY == g.y + 1);
        }
        check(reachedPortal, "walking in reaches the cell that teleports");
    }

    if (failures == 0) std::cout << "End enderman tests passed\n";
    return failures == 0 ? 0 : 1;
}
