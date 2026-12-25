#!/usr/bin/env python3
"""REDSTONE_TRIDENT_MODEL: the thrown trident is drawn with assets/textures/entity/trident/trident.png
(vanilla model: shaft + base + 3 prongs, 1 px = 1/16 block) instead of the arrow model.
Needs apply_drowned_trident.py first. The model loads lazily on the first draw (GL context is current there);
if the png is missing the trident falls back to the arrow look.
Files: Arrow.hpp, Arrow.cpp, main.cpp (one line at shutdown).
Run from the project root:  python3 apply_trident_model.py [--dry-run]
Backups: *.before_tridentmodel. Writes nothing unless every anchor is found."""
import re
import sys
from pathlib import Path

MARK = "REDSTONE_TRIDENT_MODEL"
DRY = "--dry-run" in sys.argv


def die(msg):
    print(f"{MARK}: nothing changed. {msg}")
    sys.exit(1)


def find(name):
    hits = [p for p in (Path.cwd() / "src").rglob(name) if ".before" not in p.name]
    if len(hits) != 1:
        die(f"{name} found {len(hits)} times under src/ (expected 1). Run from the project root.")
    return hits[0]


ah, ac, mn = find("Arrow.hpp"), find("Arrow.cpp"), find("main.cpp")
texts = {p: p.read_text(encoding="utf-8") for p in (ah, ac, mn)}
if any(MARK in t for t in texts.values()):
    print(f"{MARK}: already applied.")
    sys.exit(0)
if "REDSTONE_DROWNED_TRIDENT" not in texts[ah]:
    die("run apply_drowned_trident.py first.")
new = dict(texts)


def sub1(p, pattern, repl, label):
    found = list(re.finditer(pattern, new[p], re.M))
    if len(found) != 1:
        die(f"anchor '{label}' found {len(found)} times in {p.name} (expected 1).")
    mt = found[0]
    new[p] = new[p][:mt.start()] + repl(mt) + new[p][mt.end():]


sub1(ah, r"^    // REDSTONE_DROWNED_TRIDENT: a trident thrown by a drowned hits harder\n",
     lambda m: m.group(0) + f"    static void releaseTridentModel(); // {MARK}\n", "trident comment")

sub1(ac, r'^#include "entities/mobs/hostile/skeleton/SkeletonModel\.hpp"\n',
     lambda m: m.group(0) + f'#include "entities/render/SkinModel.hpp" // {MARK}\n#include <iostream>\n#include <memory>\n#include <vector>\n',
     "SkeletonModel include")

MODEL = f'''// {MARK}: vanilla trident model (texture 32 x 32). The long axis is +Y with the prongs on top.
namespace {{
std::unique_ptr<SkinModel> tridentModel;
bool tridentModelTried = false;

const SkinModel* getTridentModel() {{
    if (!tridentModelTried) {{
        tridentModelTried = true;
        std::vector<ModelPart> parts(5);
        // {{pivot}}, {{min}}, {{max}}, u, v, inflate, flipTopBottomV
        parts[0] = {{{{0.0f, 0.0f, 0.0f}}, {{-0.5f, -27.0f, -0.5f}}, {{0.5f, -2.0f, 0.5f}}, 0, 6, 0.0f, true}};   // shaft
        parts[1] = {{{{0.0f, 0.0f, 0.0f}}, {{-1.5f, -2.0f, -0.5f}}, {{1.5f, 0.0f, 0.5f}}, 4, 0, 0.0f, true}};     // base
        parts[2] = {{{{0.0f, 0.0f, 0.0f}}, {{-2.5f, -1.0f, -0.5f}}, {{-1.5f, 3.0f, 0.5f}}, 4, 3, 0.0f, true}};    // left prong
        parts[3] = {{{{0.0f, 0.0f, 0.0f}}, {{-0.5f, 0.0f, -0.5f}}, {{0.5f, 4.0f, 0.5f}}, 0, 0, 0.0f, true}};      // middle prong
        parts[4] = {{{{0.0f, 0.0f, 0.0f}}, {{1.5f, -1.0f, -0.5f}}, {{2.5f, 3.0f, 0.5f}}, 4, 3, 0.0f, true}};      // right prong
        const char* path = "assets/textures/entity/trident/trident.png";
        auto model = std::make_unique<SkinModel>(path, parts, 1.0f / 16.0f);
        if (model->isValid())
            tridentModel = std::move(model);
        else
            std::cerr << "Could not load trident skin '" << path << "'\\n";
    }}
    return tridentModel.get();
}}
}} // namespace

void Arrow::releaseTridentModel() {{
    tridentModel.reset();
}}

'''
sub1(ac, r"^void Arrow::draw\(GLuint shaderProgram\) const \{\n",
     lambda m: MODEL + m.group(0) +
     f"    if (trident && !hit) {{ // {MARK}\n"
     "        if (const SkinModel* tridentSkin = getTridentModel()) {\n"
     "            const float flatSpeed = std::sqrt(velocity.x * velocity.x + velocity.z * velocity.z);\n"
     "            const float flightYaw = std::atan2(velocity.x, velocity.z) * RadToDeg;\n"
     "            const float flightPitch = std::atan2(velocity.y, flatSpeed) * RadToDeg;\n"
     "            std::array<float, 5> tridentAngles{};\n"
     "            // The model points up (+Y); 90 - pitch turns the prongs along the flight direction.\n"
     "            tridentSkin->draw(shaderProgram, position, flightYaw, tridentAngles.data(),\n"
     "                              tridentAngles.size(), 0.0f, 0.0f, nullptr, nullptr,\n"
     "                              90.0f - flightPitch);\n"
     "            return;\n"
     "        }\n"
     "    }\n", "Arrow::draw")

sub1(mn, r"^([ \t]*)WitchModel::shutdown\(\);[^\n]*\n",
     lambda m: m.group(0) + f"{m.group(1)}Arrow::releaseTridentModel(); // {MARK}\n", "WitchModel::shutdown")

if DRY:
    print(f"{MARK}: dry-run OK.")
    sys.exit(0)
for p in (ah, ac, mn):
    (p.parent / (p.name + ".before_tridentmodel")).write_text(texts[p], encoding="utf-8")
    p.write_text(new[p], encoding="utf-8")
print(f"{MARK}: done. Next: cbuild   (assets/textures/entity/trident/trident.png must exist)")
