#!/usr/bin/env python3
"""REDSTONE_NETHER_LINK2: connect the overworld and the Nether through portals.
 * entering a portal puts you at x/8, z/8 in the Nether (an existing portal within 16 blocks is reused),
   next to a return portal (4x5 Blackstone frame, glowstone on top; walk into the frame to go back);
 * leaving through it puts you back at the overworld portal you used;
 * Nether block changes (and its portals) are kept while the game is running (no longer rebuilt per visit).
 Escape still leaves the Nether like before.
Edits: nether/NetherGame.hpp, nether/NetherGame.cpp, src/main.cpp. Run from the project root. --dry-run supported."""
import sys, shutil
from pathlib import Path

MARK = "REDSTONE_NETHER_LINK2"
DRY = "--dry-run" in sys.argv
paths = {"hpp": Path("nether/NetherGame.hpp"), "cpp": Path("nether/NetherGame.cpp"), "main": Path("src/main.cpp")}
for p in paths.values():
    if not p.exists():
        print(f"{MARK}: nothing changed. {p} not found (run from the project root)."); sys.exit(1)
T = {k: p.read_text(encoding="utf-8") for k, p in paths.items()}
if all(MARK in t for t in T.values()):
    print(f"{MARK}: already applied."); sys.exit(0)
if any(MARK in t for t in T.values()):
    print(f"{MARK}: nothing changed. partly applied; restore the .before_nether_link2 backups first."); sys.exit(1)

def rep(key, old, new):
    c = T[key].count(old)
    if c != 1:
        print(f"{MARK}: nothing changed. anchor {old[:70]!r} found {c} times in {paths[key]} (expected 1)."); sys.exit(1)
    T[key] = T[key].replace(old, new, 1)

# ---------------- NetherGame.hpp ----------------
rep("hpp", "// Runs the Nether dimension in an already-created OpenGL window/context.",
f"""// {MARK}: how the overworld and the Nether talk to each other.
struct NetherLink {{
    // in: where the player stood in the overworld when entering
    bool hasEntry{{false}};
    float entryX{{0.0f}}, entryY{{0.0f}}, entryZ{{0.0f}};
    // out: the player left through a portal -> overworld position of the portal it belongs to
    bool exitedByPortal{{false}};
    float exitX{{0.0f}}, exitY{{0.0f}}, exitZ{{0.0f}};
}};

// Runs the Nether dimension in an already-created OpenGL window/context.""")
rep("hpp", "const std::function<bool(float, float, float)>&)>& sharedLavaTick = {});   // NETHER_HAND",
    "const std::function<bool(float, float, float)>&)>& sharedLavaTick = {},   // NETHER_HAND\n"
    f"            NetherLink* link = nullptr);   // {MARK}")

# ---------------- NetherGame.cpp ----------------
rep("cpp", "const std::function<bool(float, float, float)>&)>& sharedLavaTick) {   // NETHER_HAND",
    "const std::function<bool(float, float, float)>&)>& sharedLavaTick,\n"
    f"                    NetherLink* link) {{   // NETHER_HAND, {MARK}")

HELP = f'''// {MARK}: the portals of the Nether. (x, y, z) is the lowest interior block; the frame lies in
// the plane z = const, interior x..x+1, y..y+2. (ox, oy, oz) is the overworld portal it leads to.
struct PortalSite {{
    int x, y, z;
    float ox, oy, oz;
    bool built;
}};
std::vector<PortalSite>& portalSites() {{
    static std::vector<PortalSite> sites;
    return sites;
}}
int findPortalSite(int x, int z, int radius) {{
    int best = -1;
    int bestDistance = radius + 1;
    const auto& sites = portalSites();
    for (std::size_t i = 0; i < sites.size(); ++i) {{
        const int distance = std::max(std::abs(sites[i].x - x), std::abs(sites[i].z - z));
        if (distance < bestDistance) {{
            best = static_cast<int>(i);
            bestDistance = distance;
        }}
    }}
    return best;
}}
// A column near (tx, tz) with a floor above the lava sea; the platform is built around it.
bool pickPortalStand(std::uint64_t seed, int tx, int tz, int& outX, int& outY, int& outZ) {{
    for (int ring = 0; ring <= 48; ++ring) {{
        for (int dz = -ring; dz <= ring; ++dz) {{
            for (int dx = -ring; dx <= ring; ++dx) {{
                if (std::max(std::abs(dx), std::abs(dz)) != ring) continue;
                const int floor = nether::World::floorHeightAt(tx + dx, tz + dz, seed);
                if (floor > nether::World::LavaSeaLevel && floor < nether::Chunk::Height - 14) {{
                    outX = tx + dx;
                    outY = floor + 1;
                    outZ = tz + dz;
                    return true;
                }}
            }}
        }}
    }}
    return false;
}}

'''
rep("cpp", "nether::Block blockAt(", HELP + "nether::Block blockAt(")

rep("cpp", "    const nether::SpawnPoint spawn = nether::World::findSpawnPoint(Seed);",
f'''    int linkedSite = -1;   // {MARK}: index in portalSites() when we came through a portal
    const nether::SpawnPoint spawn = [&]() -> nether::SpawnPoint {{
        if (link != nullptr && link->hasEntry) {{
            link->exitedByPortal = false;
            const int targetX = static_cast<int>(std::floor(link->entryX / 8.0f));
            const int targetZ = static_cast<int>(std::floor(link->entryZ / 8.0f));
            linkedSite = findPortalSite(targetX, targetZ, 16);
            if (linkedSite < 0) {{
                int sx = 0, sy = 0, sz = 0;
                if (!pickPortalStand(Seed, targetX, targetZ, sx, sy, sz)) {{
                    const nether::SpawnPoint fallback = nether::World::findSpawnPoint(Seed);
                    sx = fallback.x;
                    sy = fallback.y;
                    sz = fallback.z;
                }}
                portalSites().push_back({{sx, sy, sz, link->entryX, link->entryY, link->entryZ, false}});
                linkedSite = static_cast<int>(portalSites().size()) - 1;
            }}
            const PortalSite& site = portalSites()[static_cast<std::size_t>(linkedSite)];
            return {{site.x, site.y, site.z + 2}};
        }}
        return nether::World::findSpawnPoint(Seed);
    }}();''')

rep("cpp", "    std::unordered_map<ChunkPosition, std::unique_ptr<nether::Chunk>, ChunkPositionHash>\n        editedChunks;",
f'''    // {MARK}: kept between visits, so the Nether is no longer rebuilt every time you enter it.
    static std::unordered_map<ChunkPosition, std::unique_ptr<nether::Chunk>, ChunkPositionHash>
        persistentEditedChunks;
    auto& editedChunks = persistentEditedChunks;''')

rep("cpp", "    bool previousInventoryRight = false;\n    while (!leaveDimension",
f'''    bool previousInventoryRight = false;
    if (link != nullptr && linkedSite >= 0)
        application.yaw = -90.0f; // face the portal (it lies towards -z)
    // {MARK}: builds the portal platform once the chunks around it exist.
    const auto buildPortal = [&](PortalSite& site) {{
        const auto put = [&](int x, int y, int z, nether::Block block) {{
            if (y < 0 || y >= nether::Chunk::Height) return;
            const int cx = floorDivide(x, nether::Chunk::Size);
            const int cz = floorDivide(z, nether::Chunk::Size);
            const auto it = chunks.find({{cx, cz}});
            if (it == chunks.end()) return;
            const int lx = x - cx * nether::Chunk::Size;
            const int lz = z - cz * nether::Chunk::Size;
            if (!it->second.data->set(lx, y, lz, block)) return;
            it->second.edited = true;
            queueMesh({{cx, cz}});
            if (lx == 0) queueMesh({{cx - 1, cz}});
            if (lx == nether::Chunk::Size - 1) queueMesh({{cx + 1, cz}});
            if (lz == 0) queueMesh({{cx, cz - 1}});
            if (lz == nether::Chunk::Size - 1) queueMesh({{cx, cz + 1}});
        }};
        for (int z = site.z - 1; z <= site.z + 3; ++z) {{
            for (int x = site.x - 2; x <= site.x + 3; ++x) {{
                for (int y = site.y; y <= site.y + 4; ++y) put(x, y, z, nether::Block::Air);
                if (!nether::isSolidBlock(blockAt(chunks, x, site.y - 1, z)))
                    put(x, site.y - 1, z, nether::Block::Blackstone);
            }}
        }}
        for (int x = site.x - 1; x <= site.x + 2; ++x) {{
            for (int y = site.y - 1; y <= site.y + 3; ++y) {{
                const bool edge = x == site.x - 1 || x == site.x + 2 || y == site.y - 1 || y == site.y + 3;
                if (!edge) continue;
                const bool lamp = y == site.y + 3 && (x == site.x || x == site.x + 1);
                put(x, y, site.z, lamp ? nether::Block::Glowstone : nether::Block::Blackstone);
            }}
        }}
        site.built = true;
        std::cout << "[Nether] return portal built at " << site.x << ", " << site.y << ", "
                  << site.z << "\\n";
    }};
    float portalGrace = 1.5f;
    while (!leaveDimension''')

rep("cpp", "            initialLoad = false;",
f'''            initialLoad = false;
            if (link != nullptr && linkedSite >= 0 &&
                !portalSites()[static_cast<std::size_t>(linkedSite)].built)
                buildPortal(portalSites()[static_cast<std::size_t>(linkedSite)]);   // {MARK}''')

rep("cpp", "        player.update(input, deltaTime, application.yaw, solidAt, inLiquid);",
f'''        player.update(input, deltaTime, application.yaw, solidAt, inLiquid);
        if (link != nullptr && !initialLoad) {{   // {MARK}: walking into a portal frame
            portalGrace = std::max(0.0f, portalGrace - deltaTime);
            const nether::Vec3 feet = player.position();
            for (const PortalSite& site : portalSites()) {{
                if (!site.built || portalGrace > 0.0f) continue;
                if (feet.x >= static_cast<float>(site.x) && feet.x < static_cast<float>(site.x + 2) &&
                    feet.z >= static_cast<float>(site.z) && feet.z < static_cast<float>(site.z + 1) &&
                    feet.y >= static_cast<float>(site.y) - 0.3f && feet.y < static_cast<float>(site.y + 3)) {{
                    link->exitedByPortal = true;
                    link->exitX = site.ox;
                    link->exitY = site.oy;
                    link->exitZ = site.oz;
                    leaveDimension = true;
                    break;
                }}
            }}
        }}''')

rep("cpp", "    for (auto& entry : chunks) {\n        if (entry.second.vbo != 0) glDeleteBuffers",
f'''    for (auto& entry : chunks) {{   // {MARK}: keep the player's changes for the next visit
        if (entry.second.edited && entry.second.data) editedChunks[entry.first] = std::move(entry.second.data);
    }}
    for (auto& entry : chunks) {{
        if (entry.second.vbo != 0) glDeleteBuffers''')

# ---------------- main.cpp ----------------
rep("main", "                const int netherResult = nether::runGame(",
f'''                nether::NetherLink netherLink; // {MARK}
                netherLink.hasEntry = true;
                netherLink.entryX = player.position().x;
                netherLink.entryY = player.position().y;
                netherLink.entryZ = player.position().z;
                const int netherResult = nether::runGame(''')
rep("main", "                    sharedLavaTick);\n                if (netherResult != 0) {",
    "                    sharedLavaTick, &netherLink);\n                if (netherResult != 0) {")
rep("main", "                player.syncCamera(camera);\n                firstMouse = true;\n                lastTime = glfwGetTime();",
f'''                if (netherLink.exitedByPortal) // {MARK}: back at the overworld portal it belongs to
                    player.teleport({{netherLink.exitX, netherLink.exitY, netherLink.exitZ}});
                player.syncCamera(camera);
                firstMouse = true;
                lastTime = glfwGetTime();''')

if DRY:
    print(f"{MARK}: dry run OK."); sys.exit(0)
for k, p in paths.items():
    shutil.copy2(p, str(p) + ".before_nether_link2")
    p.write_text(T[k], encoding="utf-8")
print(f"{MARK}: done. Rebuild mini_voxel (cbuild).")
