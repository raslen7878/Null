#!/usr/bin/env python3
# Animated paddles for boats and chest boats. Run from the project root.
import pathlib, sys

files = {}
def replace(name, old, new):
    text = files.get(name) or pathlib.Path(name).read_text()
    if text.count(old) != 1:
        sys.exit(f"{name}: expected 1 match, found {text.count(old)}:\n{old}\nNothing was changed.")
    files[name] = text.replace(old, new)

C, H = "src/entities/vehicles/Boat.cpp", "src/entities/vehicles/Boat.hpp"
if "leftStroke" in pathlib.Path(H).read_text():
    sys.exit("Already applied.")

replace(H, "    float wobble{0.0f};\n",
        "    float wobble{0.0f};\n    float leftStroke{0.0f};  // paddle phase, 0 = at rest\n    float rightStroke{0.0f};\n")

# The paddle boxes of Minecraft's boat: shaft and blade along +Z, once per side.
replace(C, "    bool complete = true;\n",
        """    // PADDLES: the last four boxes of both models (+X side, then -X side).
    for (std::vector<ModelPart>* model : {&parts, &chestParts}) {
        for (const float side : {1.0f, -1.0f}) {
            const Vec3 pivot{10.0f * side, 10.0f, 0.0f};
            const int v = side > 0.0f ? 0 : 20;
            model->push_back(ModelPart{pivot, {-1, 0, -5}, {1, 2, 13}, 62, v});
            model->push_back(ModelPart{pivot, {-0.5f, -3, 8}, {0.5f, 3, 15}, 62, v});
        }
    }
    bool complete = true;
""")

replace(C, "    yaw -= turn * 90.0f * dt;\n",
        """    // PADDLES: turning right rows the left paddle only, and the other way round.
    // The left of a boat heading +Z is its +X side.
    const float direction = throttle < 0.0f ? -1.0f : 1.0f;
    const auto row = [&](float& stroke, bool rowing) {
        stroke = rowing ? stroke + direction * 7.0f * dt : 0.0f;
    };
    row(leftStroke, throttle != 0.0f || turn > 0.0f);
    row(rightStroke, throttle != 0.0f || turn < 0.0f);

    yaw -= turn * 90.0f * dt;
""")

source = files[C]
start = source.find("    constexpr std::array<float, 7> angles{")
end = source.find("    const float roll = 20.0f * wobble", start)
call = "    skin->draw(shaderProgram, position, yaw, angles.data(), hasChest ? 7 : 5, 0.0f, roll,\n"
if start < 0 or end < 0 or source.count(call) != 1:
    sys.exit(f"{C}: draw code not found. Nothing was changed.")
source = source[:start] + """    std::array<float, 11> angles{90.0f};
    std::array<float, 11> turns{90.0f, 180.0f, 0.0f, -90.0f, 90.0f};
    const std::size_t count = hasChest ? 11 : 9;
    for (int side = 0; side < 2; ++side) { // PADDLES
        const float stroke = side == 0 ? leftStroke : rightStroke;
        const float outward = side == 0 ? 90.0f : -90.0f;
        const float sweep = stroke == 0.0f ? 0.0f : 35.0f * std::cos(stroke);
        const float dip = stroke == 0.0f ? 12.0f : 25.0f + 20.0f * std::sin(stroke);
        for (std::size_t box = 0; box < 2; ++box) {
            const std::size_t i = count - 4 + static_cast<std::size_t>(side) * 2 + box;
            angles[i] = dip;
            turns[i] = outward + (side == 0 ? -sweep : sweep);
        }
    }
""" + source[end:]
files[C] = source.replace(call, "    skin->draw(shaderProgram, position, yaw, angles.data(), count, 0.0f, roll,\n")

# Inputs are used once, so a boat does not keep rowing after the rider leaves.
replace(C, "        position.x = nextX;\n        position.z = nextZ;\n    }\n",
        "        position.x = nextX;\n        position.z = nextZ;\n    }\n    throttle = 0.0f;\n    turn = 0.0f;\n")

for name, text in files.items():
    path = pathlib.Path(name)
    path.with_name(path.name + ".before_paddles").write_text(path.read_text())
    path.write_text(text)
    print("patched", name)
