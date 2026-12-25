#!/usr/bin/env python3
"""ASYNC_TUNING: lighter main-thread work per frame + a breakdown of slow World::update calls.

1. World::update does at most 2 mesh jobs and 2 uploads per frame, and stops after the first one
   when it already used 1 ms (jobs) / 2 ms (uploads). A slow machine then does 1 per frame.
2. With MINI_VOXEL_PROFILE=1, a slow update prints where the time went, e.g.
   [profile] World::update took 14.2 ms ( evict 0.1 integrate 0.9 queue 0.2 upload 5.3 | jobs+rest 7.7)
   MINI_VOXEL_PROFILE_MS=<n> changes the threshold (default 8 ms).

Usage: python3 tools/apply_async_tuning.py   (project root; after apply_mesh_async.py and
apply_world_profile.py)
Idempotent; makes src/World.cpp.before_async_tuning first.
"""
import shutil
import sys
from pathlib import Path

CPP = Path("src/World.cpp")
BACKUP = Path("src/World.cpp.before_async_tuning")
MARK = "ASYNC_TUNING"

SPIKE_START = "// Prints a line when World::update (main thread) takes long enough to be felt.\nclass UpdateSpike {\n"
SPIKE_END = "    Clock::time_point start{};\n};\n"
SPIKE_NEW = """// Prints a line when World::update (main thread) takes long enough to be felt, with the time
// of each part that was marked.   // ASYNC_TUNING
class UpdateSpike {
public:
    UpdateSpike() : active(state().enabled) {
        if (!active) return;
        start = Clock::now();
        last = start;
        if (const char* configured = std::getenv("MINI_VOXEL_PROFILE_MS")) {
            threshold = std::atof(configured);
        }
    }
    // Remembers how long the part since the previous mark took.
    void mark(const char* name) {
        if (!active || count >= MaxMarks) return;
        const Clock::time_point now = Clock::now();
        names[count] = name;
        micros[count] = std::chrono::duration_cast<std::chrono::microseconds>(now - last).count();
        ++count;
        last = now;
    }
    ~UpdateSpike() {
        if (!active) return;
        const double total = static_cast<double>(microsSince(start)) / 1000.0;
        if (total <= threshold) return;
        std::fprintf(stderr, "[profile] World::update took %.1f ms (", total);
        double marked = 0.0;
        for (int i = 0; i < count; ++i) {
            const double part = static_cast<double>(micros[i]) / 1000.0;
            marked += part;
            std::fprintf(stderr, " %s %.1f", names[i], part);
        }
        std::fprintf(stderr, " | jobs+rest %.1f)\n", total - marked);
    }
private:
    static constexpr int MaxMarks = 8;
    bool active;
    double threshold{8.0};
    int count{0};
    const char* names[MaxMarks]{};
    long long micros[MaxMarks]{};
    Clock::time_point start{};
    Clock::time_point last{};
};
"""

EDITS = [
    ("    constexpr int neighborOffsets[4][2] = {{-1, 0}, {1, 0}, {0, -1}, {0, 1}};\n    constexpr int MaxIntegratedPerFrame = 3;\n",
     "    updateSpike.mark(\"evict\");   // ASYNC_TUNING\n"
     "    constexpr int neighborOffsets[4][2] = {{-1, 0}, {1, 0}, {0, -1}, {0, 1}};\n    constexpr int MaxIntegratedPerFrame = 3;\n"),
    ("    if (centerMoved) {\n        std::vector<ChunkPos> desired;\n",
     "    updateSpike.mark(\"integrate\");   // ASYNC_TUNING\n"
     "    if (centerMoved) {\n        std::vector<ChunkPos> desired;\n"),
    ("    // MESH_ASYNC: finished meshes are uploaded here (OpenGL); new meshes are built by the\n",
     "    updateSpike.mark(\"queue\");   // ASYNC_TUNING\n"
     "    // MESH_ASYNC: finished meshes are uploaded here (OpenGL); new meshes are built by the\n"),
    ("    {\n        constexpr std::size_t MaxQueuedMeshTasks = 6;\n",
     "    updateSpike.mark(\"upload\");   // ASYNC_TUNING\n"
     "    {\n        constexpr std::size_t MaxQueuedMeshTasks = 6;\n"),
    # lighter limits
    ("        constexpr int MaxUploadsPerFrame = 3;\n", "        constexpr int MaxUploadsPerFrame = 2;\n"),
    ("            if (std::chrono::steady_clock::now() - uploadStart\n                    > std::chrono::milliseconds(4)) {\n",
     "            if (std::chrono::steady_clock::now() - uploadStart\n                    > std::chrono::milliseconds(2)) {\n"),
    ("        constexpr int MaxJobsPerFrame = 3;\n", "        constexpr int MaxJobsPerFrame = 2;\n"),
    ("            if (created > 0 && std::chrono::steady_clock::now() - jobStart\n                    > std::chrono::milliseconds(3)) {\n",
     "            if (created > 0 && std::chrono::steady_clock::now() - jobStart\n                    > std::chrono::milliseconds(1)) {\n"),
]


def main():
    if not CPP.exists():
        print("ERROR: run from the project root")
        return 1
    text = CPP.read_text()
    if MARK in text:
        print("Already applied, nothing to do.")
        return 0
    if "MESH_ASYNC" not in text or "profile::UpdateSpike" not in text:
        print("ERROR: apply apply_mesh_async.py and apply_world_profile.py first")
        return 1
    if text.count(SPIKE_START) != 1:
        print("ERROR: the UpdateSpike class was not found")
        return 1
    begin = text.index(SPIKE_START)
    end = text.index(SPIKE_END, begin) + len(SPIKE_END)
    for old, _ in EDITS:
        if text.count(old) != 1:
            print("ERROR: anchor not found exactly once:", old.strip()[:70])
            return 1
    if not BACKUP.exists():
        shutil.copy2(CPP, BACKUP)
        print("Backup:", BACKUP)
    text = text[:begin] + SPIKE_NEW + text[end:]
    for old, new in EDITS:
        text = text.replace(old, new, 1)
    CPP.write_text(text)
    if MARK not in CPP.read_text():
        shutil.copy2(BACKUP, CPP)
        print("ERROR: verification failed, backup restored")
        return 1
    print("Lighter per-frame limits and the update breakdown applied.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
