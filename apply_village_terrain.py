#!/usr/bin/env python3
"""Village streets follow the ground and every house takes the height at its street.
Run once from the project root, then tools/make_villages.py. All or nothing."""
import sys
from pathlib import Path

files = {}


def sub(path, old, new):
    text = files.get(path) or Path(path).read_text(encoding="utf-8")
    if old not in text:
        sys.exit(f"{path}: expected text not found ({old.strip()[:60]!r}); nothing changed")
    files[path] = text.replace(old, new, 1)


if "villageGroundAnchor" in Path("src/World.cpp").read_text(encoding="utf-8"):
    sys.exit("already applied")

w = "src/World.cpp"
sub(w, "    bool fillBelow{true}; // land only: carry the lowest blocks down to the ground\n",
    "    bool fillBelow{true}; // land only: carry the lowest blocks down to the ground\n"
    "    std::uint64_t seed{0}; // VILLAGE_TERRAIN\n"
    "    std::uint32_t generatorVersion{0};\n"
    "    int centerHeight{0};\n")
sub(w, "    site.variant = &variant;\n",
    "    site.variant = &variant;\n"
    "    site.seed = seed; // VILLAGE_TERRAIN\n"
    "    site.generatorVersion = generatorVersion;\n"
    "    site.centerHeight = centerHeight;\n")
sub(w, "            int bottomLayer = -1;\n",
    """            // VILLAGE_TERRAIN: how far this column moves up or down with the ground
            int shift = 0;
            int anchorX = 0;
            int anchorZ = 0;
            if (structures::villageGroundAnchor(v, localCellX, localCellZ, anchorX, anchorZ)) {
                int turnedX = 0;
                int turnedZ = 0;
                structures::toTurned(v, site.turn, anchorX, anchorZ, turnedX, turnedZ);
                const int surface = sampleColumn(site.seed, site.minX + turnedX, site.minZ + turnedZ,
                                                 site.generatorVersion).height;
                shift = std::clamp(std::max(surface, SeaY) - site.centerHeight, -10, 10);
            }
            int bottomLayer = -1;
""")
sub(w, "                const int y = site.y0 + layer;\n", "                const int y = site.y0 + shift + layer;\n")
sub(w, "                const int top = site.y0 + bottomLayer - 1;\n",
    "                const int top = site.y0 + shift + bottomLayer - 1;\n")
# villages may now stand on uneven ground
sub(w, '{"village", 6301, 384, 64, 0.7f, 96, 4, 48}', '{"village", 6301, 384, 64, 0.7f, 96, 8, 48}')

sub("src/VillageStructure.hpp", "const Kind* villageDataKind(const char* name);\n",
    "const Kind* villageDataKind(const char* name);\n"
    "// VILLAGE_TERRAIN: the column whose ground height moves the column (lx, lz) of a village variant.\n"
    "bool villageGroundAnchor(const Variant& v, int lx, int lz, int& anchorX, int& anchorZ);\n")
sub("src/VillageDataStub.cpp", "const Kind* villageDataKind(const char*) { return nullptr; }\n",
    "const Kind* villageDataKind(const char*) { return nullptr; }\n"
    "bool villageGroundAnchor(const Variant&, int, int, int&, int&) { return false; }\n")

for path, text in files.items():
    Path(path).write_text(text, encoding="utf-8")
print("done:", ", ".join(files), "- now run tools/make_villages.py")
