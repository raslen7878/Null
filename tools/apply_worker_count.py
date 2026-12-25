#!/usr/bin/env python3
"""WORKER_COUNT: chunk-generation threads follow the machine (leave a core for the game).

Before: always 2 generation threads. On a 2-core CPU they take both cores and the main
thread (rendering + meshing) is starved, which shows up as stutter while chunks load.
After: hardware threads - 1 (at least 1, at most 4): 2 cores -> 1 worker.

Usage: python3 tools/apply_worker_count.py   (project root)
Idempotent; makes src/World.hpp.before_worker_count and src/World.cpp.before_worker_count.
"""
import shutil
import sys
from pathlib import Path

HPP, CPP = Path("src/World.hpp"), Path("src/World.cpp")
MARK = "WORKER_COUNT"

HPP_OLD = "    std::array<std::thread, 2> workers;\n"
HPP_NEW = "    std::vector<std::thread> workers;   // WORKER_COUNT: sized in the constructor\n"
CPP_OLD = ("    for (std::thread& worker : workers) {\n"
           "        worker = std::thread(&World::workerLoop, this);\n"
           "    }\n")
CPP_NEW = ("    // WORKER_COUNT: leave a core for the main thread (rendering and meshing).\n"
           "    {\n"
           "        const unsigned hardware = std::thread::hardware_concurrency();\n"
           "        const std::size_t workerCount = hardware > 2\n"
           "            ? std::min<std::size_t>(hardware - 1, 4) : 1;\n"
           "        workers.resize(workerCount);\n"
           "    }\n" + CPP_OLD)


def main():
    for path in (HPP, CPP):
        if not path.exists():
            print("ERROR: missing", path, "(run from the project root)")
            return 1
    hpp, cpp = HPP.read_text(), CPP.read_text()
    if MARK in hpp or MARK in cpp:
        print("Already applied, nothing to do.")
        return 0
    if hpp.count(HPP_OLD) != 1 or cpp.count(CPP_OLD) != 1:
        print("ERROR: anchors not found exactly once")
        return 1
    for path in (HPP, CPP):
        backup = Path(str(path) + ".before_worker_count")
        if not backup.exists():
            shutil.copy2(path, backup)
            print("Backup:", backup)
    HPP.write_text(hpp.replace(HPP_OLD, HPP_NEW, 1))
    CPP.write_text(cpp.replace(CPP_OLD, CPP_NEW, 1))
    if MARK not in HPP.read_text() or MARK not in CPP.read_text():
        for path in (HPP, CPP):
            shutil.copy2(str(path) + ".before_worker_count", path)
        print("ERROR: verification failed, backups restored")
        return 1
    print("Worker count now follows the number of CPU threads.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
