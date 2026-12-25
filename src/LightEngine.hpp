#pragma once
// LIGHT_ENGINE: Minecraft-style light, 15 levels, for sky light and block light.
//  - Block light: an emitter gives its level, every block away loses max(1, opacity of the cell).
//  - Sky light: 15 straight down through clear cells (opacity 0), then it spreads like block light.
// Light is stored per chunk, crosses chunk borders, and is updated in place when a block changes.
// Works on CELL coordinates (y = 0 .. height-1). Main thread only (like World::setBlockAtWorld).
#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <functional>
#include <unordered_map>
#include <unordered_set>
#include <vector>

class LightEngine {
  public:
    static constexpr int Size = 16;
    struct Rules {
        std::function<int(int, int, int)> opacity;   // 0 = clear ... 15 = solid
        std::function<int(int, int, int)> emission;  // 0 ... 15
    };
    struct ChunkKey {
        int x;
        int z;
        bool operator==(const ChunkKey& o) const { return x == o.x && z == o.z; }
    };
    struct ChunkKeyHash {
        std::size_t operator()(const ChunkKey& k) const {
            return static_cast<std::size_t>(k.x) * 73856093u ^ static_cast<std::size_t>(k.z) * 19349663u;
        }
    };

    LightEngine(int height, Rules rules) : height(height), rules(std::move(rules)) {}

    // The chunk's blocks must already be readable through `rules`.
    void chunkLoaded(int cx, int cz) {
        Layers& layers = chunks[{cx, cz}];
        const std::size_t cells = static_cast<std::size_t>(Size) * Size * height;
        layers.light[0].assign(cells, 0);
        layers.light[1].assign(cells, 0);
        const int baseX = cx * Size;
        const int baseZ = cz * Size;
        std::vector<Node> seeds[2];
        for (int lz = 0; lz < Size; ++lz) {
            for (int lx = 0; lx < Size; ++lx) {
                const int x = baseX + lx;
                const int z = baseZ + lz;
                for (int y = height - 1; y >= 0 && rules.opacity(x, y, z) == 0; --y) {
                    layers.light[Sky][index(lx, y, lz)] = 15;
                }
                for (int y = 0; y < height; ++y) {
                    const int e = rules.emission(x, y, z);
                    if (e > 0) layers.light[Block][index(lx, y, lz)] = static_cast<std::uint8_t>(e);
                }
            }
        }
        for (int ch = 0; ch < 2; ++ch) {
            const std::vector<std::uint8_t>& own = layers.light[ch];
            for (int lz = 0; lz < Size; ++lz)
                for (int lx = 0; lx < Size; ++lx)
                    for (int y = 0; y < height; ++y) {
                        const std::size_t at = index(lx, y, lz);
                        const int level = own[at];
                        if (level < 2) continue;
                        // quick test inside the chunk: nothing darker next to it, nothing to spread
                        if (lx > 0 && lx < Size - 1 && lz > 0 && lz < Size - 1 && y > 0 &&
                            y < height - 1 && own[at - 1] >= level && own[at + 1] >= level &&
                            own[at - Size] >= level && own[at + Size] >= level &&
                            own[at - Size * Size] >= level && own[at + Size * Size] >= level)
                            continue;
                        seedIfUseful(ch, baseX + lx, y, baseZ + lz, seeds[ch]);
                    }
            // light waiting in the loaded neighbours' edge cells
            for (int side = 0; side < 4; ++side) {
                static constexpr int Dx[4] = {-1, 1, 0, 0};
                static constexpr int Dz[4] = {0, 0, -1, 1};
                const auto other = chunks.find({cx + Dx[side], cz + Dz[side]});
                if (other == chunks.end()) continue;
                for (int i = 0; i < Size; ++i) {
                    const int lx = Dx[side] != 0 ? (Dx[side] < 0 ? Size - 1 : 0) : i;
                    const int lz = Dz[side] != 0 ? (Dz[side] < 0 ? Size - 1 : 0) : i;
                    for (int y = 0; y < height; ++y)
                        if (other->second.light[ch][index(lx, y, lz)] >= 2)
                            seedIfUseful(ch, (cx + Dx[side]) * Size + lx, y,
                                         (cz + Dz[side]) * Size + lz, seeds[ch]);
                }
            }
            increase(ch, seeds[ch]);
        }
        dirty.insert({cx, cz});
    }

    void chunkUnloaded(int cx, int cz) {
        chunks.erase({cx, cz});
        dirty.erase({cx, cz});
    }

    // Call after the block at (x, y, z) changed (rules must already give the new block).
    void blockChanged(int x, int y, int z) {
        if (cellPtr(0, x, y, z) == nullptr) return;
        for (int ch = 0; ch < 2; ++ch) {
            const int old = get(ch, x, y, z);
            set(ch, x, y, z, 0);
            std::vector<Rem> removed;
            std::vector<Node> sources;
            removed.push_back({x, y, z, static_cast<std::uint8_t>(old)});
            if (old > 0) decrease(ch, removed, sources);
            // cells that were emptied start again from what they are on their own
            std::stable_sort(removed.begin(), removed.end(),
                             [](const Rem& a, const Rem& b) { return a.y > b.y; });
            for (const Rem& cell : removed) {
                const int base = ch == Block ? rules.emission(cell.x, cell.y, cell.z)
                                 : (rules.opacity(cell.x, cell.y, cell.z) == 0 &&
                                    get(Sky, cell.x, cell.y + 1, cell.z) == 15) ? 15 : 0;
                if (base > get(ch, cell.x, cell.y, cell.z)) {
                    set(ch, cell.x, cell.y, cell.z, base);
                    sources.push_back({cell.x, cell.y, cell.z});
                }
            }
            for (const auto& d : Directions) sources.push_back({x + d[0], y + d[1], z + d[2]});
            increase(ch, sources);
        }
    }

    // Copies the light of one column (cells 0 .. height-1). A column that is not loaded gets
    // `unloadedSky` and no block light.
    void column(int x, int z, unsigned char* sky, unsigned char* block, int unloadedSky) const {
        const int cx = floorDiv(x);
        const int cz = floorDiv(z);
        const auto it = chunks.find({cx, cz});
        if (it == chunks.end()) {
            std::fill(sky, sky + height, static_cast<unsigned char>(unloadedSky));
            std::fill(block, block + height, static_cast<unsigned char>(0));
            return;
        }
        const std::size_t start = index(x - cx * Size, 0, z - cz * Size);
        const std::size_t step = static_cast<std::size_t>(Size) * Size;
        for (int y = 0; y < height; ++y) {
            sky[y] = it->second.light[Sky][start + y * step];
            block[y] = it->second.light[Block][start + y * step];
        }
    }
    void clear() {
        chunks.clear();
        dirty.clear();
    }

    int skyLight(int x, int y, int z) const { return get(Sky, x, y, z); }
    int blockLight(int x, int y, int z) const { return get(Block, x, y, z); }
    bool hasChunk(int cx, int cz) const { return chunks.count({cx, cz}) != 0; }

    // Chunks whose light (or whose neighbour's edge light) changed since the last call.
    std::vector<ChunkKey> takeDirtyChunks() {
        std::vector<ChunkKey> out(dirty.begin(), dirty.end());
        dirty.clear();
        return out;
    }

  private:
    enum Channel { Sky = 0, Block = 1 };
    struct Node { int x, y, z; };
    struct Rem { int x, y, z; std::uint8_t level; };
    struct Layers { std::vector<std::uint8_t> light[2]; };
    static constexpr int Directions[6][3] = {{-1, 0, 0}, {1, 0, 0}, {0, 0, -1},
                                             {0, 0, 1},  {0, 1, 0}, {0, -1, 0}};
    static constexpr int Down = 5;

    int height;
    Rules rules;
    std::unordered_map<ChunkKey, Layers, ChunkKeyHash> chunks;
    std::unordered_set<ChunkKey, ChunkKeyHash> dirty;

    static int floorDiv(int a) { return a >= 0 ? a / Size : -((-a + Size - 1) / Size); }
    std::size_t index(int lx, int y, int lz) const {
        return (static_cast<std::size_t>(y) * Size + lz) * Size + lx;
    }
    std::uint8_t* cellPtr(int ch, int x, int y, int z) {
        if (y < 0 || y >= height) return nullptr;
        const auto it = chunks.find({floorDiv(x), floorDiv(z)});
        if (it == chunks.end()) return nullptr;
        return &it->second.light[ch][index(x - floorDiv(x) * Size, y, z - floorDiv(z) * Size)];
    }
    int get(int ch, int x, int y, int z) const {
        if (y >= height) return ch == Sky ? 15 : 0;
        const std::uint8_t* p = const_cast<LightEngine*>(this)->cellPtr(ch, x, y, z);
        return p ? *p : 0;
    }
    void set(int ch, int x, int y, int z, int value) {
        if (std::uint8_t* p = cellPtr(ch, x, y, z)) {
            *p = static_cast<std::uint8_t>(value);
            const int cx = floorDiv(x);
            const int cz = floorDiv(z);
            dirty.insert({cx, cz});
            const int lx = x - cx * Size;
            const int lz = z - cz * Size;   // neighbours' meshes read this light too
            if (lx == 0) dirty.insert({cx - 1, cz});
            if (lx == Size - 1) dirty.insert({cx + 1, cz});
            if (lz == 0) dirty.insert({cx, cz - 1});
            if (lz == Size - 1) dirty.insert({cx, cz + 1});
        }
    }
    bool loaded(int x, int y, int z) { return cellPtr(0, x, y, z) != nullptr; }

    int spreadTo(int ch, int dir, int level, int nx, int ny, int nz) {
        const int op = rules.opacity(nx, ny, nz);
        if (op >= 15) return 0;
        if (ch == Sky && dir == Down && level == 15 && op == 0) return 15;
        return level - std::max(1, op);
    }
    void seedIfUseful(int ch, int x, int y, int z, std::vector<Node>& seeds) {
        const int level = get(ch, x, y, z);
        for (int d = 0; d < 6; ++d) {
            const int nx = x + Directions[d][0], ny = y + Directions[d][1], nz = z + Directions[d][2];
            if (!loaded(nx, ny, nz) || get(ch, nx, ny, nz) >= level) continue;
            if (spreadTo(ch, d, level, nx, ny, nz) > get(ch, nx, ny, nz)) {
                seeds.push_back({x, y, z});
                return;
            }
        }
    }
    void increase(int ch, std::vector<Node>& queue) {
        for (std::size_t i = 0; i < queue.size(); ++i) {
            const Node n = queue[i];
            const int level = get(ch, n.x, n.y, n.z);
            if (level <= 1) continue;
            for (int d = 0; d < 6; ++d) {
                const int nx = n.x + Directions[d][0], ny = n.y + Directions[d][1],
                          nz = n.z + Directions[d][2];
                if (!loaded(nx, ny, nz)) continue;
                const int next = spreadTo(ch, d, level, nx, ny, nz);
                if (next > get(ch, nx, ny, nz)) {
                    set(ch, nx, ny, nz, next);
                    queue.push_back({nx, ny, nz});
                }
            }
        }
        queue.clear();
    }
    // `removed[0]` is the cell that was just emptied. Neighbours that were lit by it are emptied
    // too; neighbours that were lit by something else become sources.
    void decrease(int ch, std::vector<Rem>& removed, std::vector<Node>& sources) {
        for (std::size_t i = 0; i < removed.size(); ++i) {
            const Rem cur = removed[i];
            for (int d = 0; d < 6; ++d) {
                const int nx = cur.x + Directions[d][0], ny = cur.y + Directions[d][1],
                          nz = cur.z + Directions[d][2];
                const int v = get(ch, nx, ny, nz);
                if (v == 0 || !loaded(nx, ny, nz)) continue;
                const bool lit = v < cur.level ||
                    (ch == Sky && d == Down && cur.level == 15 && v == 15 &&
                     rules.opacity(nx, ny, nz) == 0);
                if (lit) {
                    set(ch, nx, ny, nz, 0);
                    removed.push_back({nx, ny, nz, static_cast<std::uint8_t>(v)});
                } else {
                    sources.push_back({nx, ny, nz});
                }
            }
        }
    }
};
