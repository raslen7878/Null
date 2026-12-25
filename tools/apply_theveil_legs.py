#!/usr/bin/env python3
"""Adds per-vertex leg animation (alternating swing + lift) to Alien_Roots."""
import shutil
from pathlib import Path

VIEWER = Path("custom/dimension/TheVeil/src/VeilViewer.cpp")
TAG = "before_veil_legs"

# ---- shader: new input + leg motion (replaces the old ripple) ----
SHADER_IN_OLD = "layout (location = 0) in vec3 positionIn;"
SHADER_IN_NEW = SHADER_IN_OLD + "\nlayout (location = 3) in vec2 legData;"

RIPPLE_OLD = ("    p.y += max(sin(walkPhase * 2.0 + pos.x * 2.5 - pos.z * 2.5), 0.0)\n"
              "         * 0.22 * walkBlend * (1.0 - h);\n")
RIPPLE_NEW = '''    // legs: low vertices swing forward/back and lift, each with its own phase
    float lw = legData.x;
    float legCycle = walkPhase * 2.0 + legData.y;
    p.z += sin(legCycle) * 0.30 * lw * walkBlend;
    p.y += max(cos(legCycle), 0.0) * 0.35 * lw * walkBlend;
'''

# ---- loader: pack 2 extra floats per vertex ----
UPLOAD_OLD = '''    glBufferData(GL_ARRAY_BUFFER,
                 static_cast<GLsizeiptr>(mesh.vertices.size() * sizeof(float)),
                 mesh.vertices.data(), GL_STATIC_DRAW);
    const GLsizei stride = VertexStride * static_cast<GLsizei>(sizeof(float));
'''
UPLOAD_NEW = '''    // Per-vertex leg data for the shader. x: how strongly the vertex follows a
    // leg (1 on the ground, 0 above the leg zone or near the body centre).
    // y: leg phase from the angle around the body; the factor 3 is odd, so
    // opposite sides step alternately.
    constexpr std::size_t step = static_cast<std::size_t>(VertexStride);
    const float legTop = heightBlocks * 0.45f;
    std::vector<float> packed;
    packed.reserve(mesh.vertices.size() / step * (step + 2));
    for (std::size_t i = 0; i + step <= mesh.vertices.size(); i += step) {
        for (std::size_t k = 0; k < step; ++k) packed.push_back(mesh.vertices[i + k]);
        const float vx = mesh.vertices[i];
        const float vy = mesh.vertices[i + 1];
        const float vz = mesh.vertices[i + 2];
        const float radius = std::sqrt(vx * vx + vz * vz);
        float weight = std::clamp(1.0f - vy / legTop, 0.0f, 1.0f);
        weight *= std::min(1.0f, radius / 0.6f);
        packed.push_back(weight);
        packed.push_back(std::atan2(vz, vx) * 3.0f);
    }
    glBufferData(GL_ARRAY_BUFFER,
                 static_cast<GLsizeiptr>(packed.size() * sizeof(float)),
                 packed.data(), GL_STATIC_DRAW);
    const GLsizei stride = (VertexStride + 2) * static_cast<GLsizei>(sizeof(float));
'''

ATTR_OLD = ("    glEnableVertexAttribArray(2);\n    glBindVertexArray(0);\n\n"
            "    // No texture file: a single near-black pixel.")
ATTR_NEW = ('''    glEnableVertexAttribArray(2);
    glVertexAttribPointer(3, 2, GL_FLOAT, GL_FALSE, stride,
                          reinterpret_cast<void*>(8 * sizeof(float)));
    glEnableVertexAttribArray(3);
    glBindVertexArray(0);

    // No texture file: a single near-black pixel.''')


def replace_once(text, old, new, label):
    if text.count(old) != 1:
        raise SystemExit(f"Anchor not found exactly once ({label}). "
                         "Run the creature, physics and animation scripts first.")
    return text.replace(old, new)


def main():
    if not VIEWER.exists():
        raise SystemExit(f"Run from the project root. Missing {VIEWER}")
    text = VIEWER.read_text(encoding="utf-8")
    if "legData" in text:
        print("Legs already applied.")
        return
    backup = VIEWER.with_name(VIEWER.name + "." + TAG)
    if not backup.exists():
        shutil.copy2(VIEWER, backup)
    text = replace_once(text, SHADER_IN_OLD, SHADER_IN_NEW, "shader input")
    text = replace_once(text, RIPPLE_OLD, RIPPLE_NEW, "old ripple")
    text = replace_once(text, UPLOAD_OLD, UPLOAD_NEW, "vertex upload")
    text = replace_once(text, ATTR_OLD, ATTR_NEW, "attribute 3")
    VIEWER.write_text(text, encoding="utf-8")
    print("Done. Rebuild and run the viewer.")


if __name__ == "__main__":
    main()
