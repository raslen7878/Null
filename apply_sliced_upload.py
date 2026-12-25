#!/usr/bin/env python3
"""apply_sliced_upload.py - chunk meshes go to the GPU a slice at a time (smoother when moving).

Before: when a chunk mesh was ready, the whole buffer (often several MB) was copied to the GPU
in one go. On a weak GPU / the nouveau driver that single call takes 15-30 ms, which is a
visible hitch every time you cross into new terrain.

Now: the mesh is copied into a NEW buffer 128 KB at a time, with a time budget per frame
(3 ms normally, 12 ms while the world around you is still filling in). The old mesh of the
chunk stays visible until the last slice is in, then the buffers are swapped, so there is no
flicker and no hole. Chunks that leave the view or get a newer mesh simply drop what was
pending.

Files: src/Chunk.hpp, src/Chunk.cpp, src/World.hpp, src/World.cpp
Works with or without apply_cave_cull.py. Run from the project root:
    python3 apply_sliced_upload.py
    python3 apply_sliced_upload.py --undo
Backups: *.before_sliced_upload (undo in reverse order of application)
"""
import argparse
import shutil
import sys
from pathlib import Path

MARKER = "SLICED_UPLOAD"

# ------------------------------------------------------------------ Chunk.hpp
CHUNK_HPP_ANCHOR = "    GLsizei waterCount{0};\n\nprivate:\n"
CHUNK_HPP_NEW = """    GLsizei waterCount{0};

    // SLICED_UPLOAD: a mesh is copied into new GPU buffers a slice per call; the old mesh
    // stays visible until the last slice is in.
    void beginUpload(MeshData&& data, bool simplified);
    bool continueUpload(std::size_t maxFloats);   // true when the mesh is complete
    void cancelPendingUpload();
    bool hasPendingUpload() const { return pendingVbo != 0; }
    GLuint pendingVao{0};
    GLuint pendingVbo{0};
    std::vector<float> pendingSolid;
    std::vector<float> pendingWater;
    std::size_t pendingUploaded{0};
    std::size_t pendingOpenFloats{static_cast<std::size_t>(-1)};
    bool pendingSimplified{false};

private:
"""

# ------------------------------------------------------------------ Chunk.cpp
DESTRUCTOR_ANCHOR = "Chunk::~Chunk() {\n#if !defined(MINI_VOXEL_HEADLESS_TESTS)\n"
DESTRUCTOR_NEW = DESTRUCTOR_ANCHOR + "    cancelPendingUpload();   // SLICED_UPLOAD\n"
UPLOAD_ANCHOR = "    waterFirst = static_cast<GLsizei>(solid.size() / 10);\n"
UPLOAD_NEW = "    cancelPendingUpload();   // SLICED_UPLOAD\n" + UPLOAD_ANCHOR


def chunk_cpp_functions(cave):
    open_begin = ("    pendingOpenFloats = data.openFloats;\n" if cave else "")
    open_end = ("""    openVertexCount = vertexCount;
    if (pendingOpenFloats / 10 < static_cast<std::size_t>(vertexCount)) {
        openVertexCount = static_cast<GLsizei>(pendingOpenFloats / 10);
    }
""" if cave else "")
    return """
// SLICED_UPLOAD-BEGIN
void Chunk::cancelPendingUpload() {
#if !defined(MINI_VOXEL_HEADLESS_TESTS)
    if (pendingVbo != 0) glDeleteBuffers(1, &pendingVbo);
    if (pendingVao != 0) glDeleteVertexArrays(1, &pendingVao);
#endif
    pendingVbo = 0;
    pendingVao = 0;
    std::vector<float>().swap(pendingSolid);
    std::vector<float>().swap(pendingWater);
    pendingUploaded = 0;
}

void Chunk::beginUpload(MeshData&& data, bool simplified) {
#if defined(MINI_VOXEL_HEADLESS_TESTS)
    (void)data;
    (void)simplified;
#else
    cancelPendingUpload();
    pendingSolid = std::move(data.solid);
    pendingWater = std::move(data.water);
    pendingUploaded = 0;
    pendingSimplified = simplified;
""" + open_begin + """    glGenVertexArrays(1, &pendingVao);
    glGenBuffers(1, &pendingVbo);
    glBindVertexArray(pendingVao);
    glBindBuffer(GL_ARRAY_BUFFER, pendingVbo);
    glBufferData(GL_ARRAY_BUFFER,
                 static_cast<GLsizeiptr>((pendingSolid.size() + pendingWater.size()) * sizeof(float)),
                 nullptr, GL_STATIC_DRAW);
    constexpr GLsizei stride = 10 * sizeof(float);
    glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, stride, nullptr);
    glEnableVertexAttribArray(0);
    glVertexAttribPointer(1, 2, GL_FLOAT, GL_FALSE, stride,
                          reinterpret_cast<void*>(3 * sizeof(float)));
    glEnableVertexAttribArray(1);
    glVertexAttribPointer(4, 1, GL_FLOAT, GL_FALSE, stride,
                          reinterpret_cast<void*>(5 * sizeof(float)));
    glEnableVertexAttribArray(4);
    glVertexAttribPointer(5, 4, GL_FLOAT, GL_FALSE, stride,
                          reinterpret_cast<void*>(6 * sizeof(float)));
    glEnableVertexAttribArray(5);
#endif
}

bool Chunk::continueUpload(std::size_t maxFloats) {
#if defined(MINI_VOXEL_HEADLESS_TESTS)
    (void)maxFloats;
    return true;
#else
    if (pendingVbo == 0) return true;
    const std::size_t solidSize = pendingSolid.size();
    const std::size_t total = solidSize + pendingWater.size();
    glBindBuffer(GL_ARRAY_BUFFER, pendingVbo);
    std::size_t budget = maxFloats;
    while (budget > 0 && pendingUploaded < total) {
        const float* source = nullptr;
        std::size_t available = 0;
        if (pendingUploaded < solidSize) {
            source = pendingSolid.data() + pendingUploaded;
            available = solidSize - pendingUploaded;
        } else {
            const std::size_t offset = pendingUploaded - solidSize;
            source = pendingWater.data() + offset;
            available = pendingWater.size() - offset;
        }
        const std::size_t count = available < budget ? available : budget;
        glBufferSubData(GL_ARRAY_BUFFER,
                        static_cast<GLintptr>(pendingUploaded * sizeof(float)),
                        static_cast<GLsizeiptr>(count * sizeof(float)), source);
        pendingUploaded += count;
        budget -= count;
    }
    if (pendingUploaded < total) return false;

    // Complete: swap the new buffers in and drop the old ones.
    waterFirst = static_cast<GLsizei>(solidSize / 10);
    waterCount = static_cast<GLsizei>(pendingWater.size() / 10);
    vertexCount = waterFirst;
""" + open_end + """    if (vao != 0) glDeleteVertexArrays(1, &vao);
    if (vbo != 0) glDeleteBuffers(1, &vbo);
    vao = pendingVao;
    vbo = pendingVbo;
    pendingVao = 0;
    pendingVbo = 0;
    simplifiedMesh = pendingSimplified;
    std::vector<float>().swap(pendingSolid);
    std::vector<float>().swap(pendingWater);
    pendingUploaded = 0;
    return true;
#endif
}
// SLICED_UPLOAD-END
"""

# ------------------------------------------------------------------ World.hpp / World.cpp
WORLD_HPP_ANCHOR = "    std::deque<ChunkPos> meshQueue;\n"
WORLD_HPP_NEW = (WORLD_HPP_ANCHOR
    + "    // SLICED_UPLOAD: the chunk whose mesh is being copied to the GPU (at most one at a time).\n"
    + "    struct UploadEntry {\n        ChunkPos position;\n        std::uint64_t sequence;\n    };\n"
    + "    std::deque<UploadEntry> uploadQueue;\n")

OLD_UPLOAD = """    {
        constexpr int MaxUploadsPerFrame = 2;
        const auto uploadStart = std::chrono::steady_clock::now();
        for (int uploaded = 0; uploaded < MaxUploadsPerFrame;) {
            MeshResult result;
            {
                std::lock_guard<std::mutex> lock(generationMutex);
                if (meshResults.empty()) break;
                result = std::move(meshResults.front());
                meshResults.pop_front();
            }
            Chunk* chunk = findChunk(result.position.x, result.position.z);
            const auto newest = meshSequence.find(result.position);
            // A result is stale when its chunk is gone or a newer job was queued for it.
            if (chunk == nullptr || newest == meshSequence.end()
                || newest->second != result.sequence) {
                continue;
            }
            chunk->applyMesh(std::move(result.data), result.simplified);
            ++uploaded;
            if (std::chrono::steady_clock::now() - uploadStart
                    > std::chrono::milliseconds(2)) {
                break;
            }
        }
    }
    updateSpike.mark("upload");   // ASYNC_TUNING
"""

NEW_UPLOAD = """    {
        // SLICED_UPLOAD: a mesh is copied to the GPU a slice at a time, so one big chunk never
        // freezes a frame. Each frame has a time budget; while the world around the player
        // is still filling in the budget is larger.
        constexpr std::size_t SliceFloats = 32768;   // 128 KB
        const auto uploadStart = std::chrono::steady_clock::now();
        bool filling = false;
        {
            std::size_t meshed = 0;
            for (const auto& entry : chunks) {
                if (entry.second->vao != 0) ++meshed;
            }
            filling = meshed < 25;
        }
        const auto budget = filling ? std::chrono::milliseconds(12) : std::chrono::milliseconds(3);
        while (true) {
            if (uploadQueue.empty()) {
                bool started = false;
                while (!started) {
                    MeshResult result;
                    {
                        std::lock_guard<std::mutex> lock(generationMutex);
                        if (meshResults.empty()) break;
                        result = std::move(meshResults.front());
                        meshResults.pop_front();
                    }
                    Chunk* chunk = findChunk(result.position.x, result.position.z);
                    const auto newest = meshSequence.find(result.position);
                    // A result is stale when its chunk is gone or a newer job was queued for it.
                    if (chunk == nullptr || newest == meshSequence.end()
                        || newest->second != result.sequence) {
                        continue;
                    }
                    chunk->beginUpload(std::move(result.data), result.simplified);
                    uploadQueue.push_back({result.position, result.sequence});
                    started = true;
                }
                if (!started) break;
            }
            const UploadEntry entry = uploadQueue.front();
            Chunk* current = findChunk(entry.position.x, entry.position.z);
            const auto newest = meshSequence.find(entry.position);
            // A newer mesh was asked for while this one was being sent: when the chunk already
            // has a mesh on screen, drop the half-sent one; a chunk with no mesh yet finishes it.
            const bool superseded = newest == meshSequence.end() || newest->second != entry.sequence;
            if (current == nullptr || !current->hasPendingUpload()) {
                uploadQueue.pop_front();
            } else if (superseded && current->vao != 0) {
                current->cancelPendingUpload();
                uploadQueue.pop_front();
            } else if (current->continueUpload(SliceFloats)) {
                uploadQueue.pop_front();
            }
            if (std::chrono::steady_clock::now() - uploadStart > budget) break;
        }
    }
    updateSpike.mark("upload");   // ASYNC_TUNING
"""

WORLD_REPLACEMENTS = [
    ("if (waiting != nullptr && waiting->vao == 0) queueMesh(corner);",
     "if (waiting != nullptr && waiting->vao == 0 && !waiting->hasPendingUpload()) {\n"
     "                    queueMesh(corner);   // SLICED_UPLOAD\n                }"),
    ("if (entry.second->vao == 0) queueMesh(entry.first);",
     "if (entry.second->vao == 0 && !entry.second->hasPendingUpload()) {\n"
     "                queueMesh(entry.first);   // SLICED_UPLOAD\n            }"),
    ("if (chunk->vao == 0 && !neighborsReady(pos)) continue;",
     "if (chunk->vao == 0 && !chunk->hasPendingUpload() && !neighborsReady(pos)) {\n"
     "                continue;   // SLICED_UPLOAD\n            }"),
]


def one(text, anchor):
    return text.count(anchor) == 1


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--undo", action="store_true")
    args = parser.parse_args()
    src = args.root.resolve() / "src"
    names = ["Chunk.hpp", "Chunk.cpp", "World.hpp", "World.cpp"]

    if args.undo:
        restored = False
        for name in names:
            backup = src / (name + ".before_sliced_upload")
            if backup.exists():
                shutil.copy2(backup, src / name)
                print(name, "restored")
                restored = True
        if not restored:
            print("Nothing to undo: no backup found.")
            return 1
        return 0

    paths = {name: src / name for name in names}
    if not all(path.exists() for path in paths.values()):
        print("src/Chunk.hpp, Chunk.cpp, World.hpp or World.cpp not found (run from the project root)")
        return 1
    texts = {name: path.read_text(encoding="utf-8") for name, path in paths.items()}
    present = [MARKER in texts[name] for name in names]
    if all(present):
        print("Already applied (use --undo first).")
        return 0
    if any(present):
        print("Half-applied state: run  python3 apply_sliced_upload.py --undo  and apply again.")
        return 1

    cave = "CAVE_CULL" in texts["Chunk.hpp"]
    checks = [("Chunk.hpp", CHUNK_HPP_ANCHOR), ("Chunk.cpp", DESTRUCTOR_ANCHOR),
              ("Chunk.cpp", UPLOAD_ANCHOR), ("World.hpp", WORLD_HPP_ANCHOR),
              ("World.cpp", OLD_UPLOAD)]
    checks += [("World.cpp", old) for old, _ in WORLD_REPLACEMENTS]
    for name, anchor in checks:
        if not one(texts[name], anchor):
            print(f"NOTHING CHANGED: an anchor was not found exactly once in src/{name}:\\n"
                  f"  {anchor.strip().splitlines()[0][:80]}\\nSend me src/{name}.")
            return 1

    texts["Chunk.hpp"] = texts["Chunk.hpp"].replace(CHUNK_HPP_ANCHOR, CHUNK_HPP_NEW)
    chunk_cpp = texts["Chunk.cpp"].replace(DESTRUCTOR_ANCHOR, DESTRUCTOR_NEW)
    chunk_cpp = chunk_cpp.replace(UPLOAD_ANCHOR, UPLOAD_NEW)
    if not chunk_cpp.endswith("\\n"):
        chunk_cpp += "\\n"
    texts["Chunk.cpp"] = chunk_cpp + chunk_cpp_functions(cave)
    texts["World.hpp"] = texts["World.hpp"].replace(WORLD_HPP_ANCHOR, WORLD_HPP_NEW)
    world_cpp = texts["World.cpp"].replace(OLD_UPLOAD, NEW_UPLOAD)
    for old, new in WORLD_REPLACEMENTS:
        world_cpp = world_cpp.replace(old, new)
    texts["World.cpp"] = world_cpp
    for name in names:
        backup = src / (name + ".before_sliced_upload")
        if not backup.exists():
            shutil.copy2(paths[name], backup)
        paths[name].write_text(texts[name], encoding="utf-8")
    print("Done" + (" (with cave culling support)" if cave else "")
          + ". Rebuild:  cmake --build build")
    return 0


if __name__ == "__main__":
    sys.exit(main())
