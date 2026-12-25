#!/usr/bin/env python3
"""Adds distance fog, a ground shadow and a rim light to The Veil viewer."""
import shutil
from pathlib import Path

VIEWER = Path("custom/dimension/TheVeil/src/VeilViewer.cpp")
TAG = "before_veil_atmosphere"

# ---------------------------------------------------------------- shaders
V_OUT_OLD = "out vec3 fragmentNormal;"
V_OUT_NEW = ("out vec3 fragmentNormal;\n"
             "out vec3 fragmentWorld;\n"
             "out float fragmentDistance;")

V_POS_OLD = "    gl_Position = projection * view * vec4(rotated + modelOffset, 1.0);"
V_POS_NEW = '''    vec3 worldPos = rotated + modelOffset;
    fragmentWorld = worldPos;
    vec4 viewPos = view * vec4(worldPos, 1.0);
    fragmentDistance = length(viewPos.xyz);
    gl_Position = projection * viewPos;'''

F_IN_OLD = "in vec3 fragmentNormal;\nuniform sampler2D blockTexture;\nuniform int isWater;"
F_IN_NEW = '''in vec3 fragmentNormal;
in vec3 fragmentWorld;
in float fragmentDistance;
uniform sampler2D blockTexture;
uniform int isWater;
uniform vec3 cameraPos;
uniform vec3 fogColor;
uniform float fogStart;
uniform float fogEnd;
uniform float rimAmount;
uniform float shadowAlpha;'''

F_COLOR_OLD = "    fragmentColor = vec4(texel.rgb * tint * light, texel.a);"
F_COLOR_NEW = '''    float fog = smoothstep(fogStart, fogEnd, fragmentDistance);

    // Ground shadow: a soft dark disc, uv is the quad's 0..1 square.
    if (shadowAlpha > 0.0) {
        float d = length(fragmentUv - vec2(0.5)) * 2.0;
        float a = shadowAlpha * (1.0 - smoothstep(0.25, 1.0, d)) * (1.0 - fog);
        fragmentColor = vec4(0.0, 0.0, 0.0, a);
        return;
    }

    // Rim light: faint cold glow on silhouette edges (abs: winding unknown).
    vec3 viewDir = normalize(cameraPos - fragmentWorld);
    float facing = abs(dot(normalize(fragmentNormal), viewDir));
    float rim = pow(1.0 - clamp(facing, 0.0, 1.0), 3.0) * rimAmount;
    vec3 color = texel.rgb * tint * light + vec3(0.20, 0.30, 0.48) * rim;

    fragmentColor = vec4(mix(color, fogColor, fog), texel.a);'''

# ---------------------------------------------------------------- creature
STRUCT_OLD = "    float width{1.0f};\n    float height{3.0f};\n};"
STRUCT_NEW = ("    float width{1.0f};\n    float height{3.0f};\n"
              "    GLuint shadowVao{0};\n    GLuint shadowVbo{0};\n};")

SHADOW_BUILD_OLD = "    creature.height = heightBlocks;"
SHADOW_BUILD_NEW = '''    creature.height = heightBlocks;

    // Shadow disc: a flat quad under the feet, drawn with the shadow uniform.
    {
        const float r = creature.width * 0.9f + 0.4f;
        const float quad[48] = {
            -r, 0, -r, 0, 0, 0, 1, 0,
             r, 0, -r, 1, 0, 0, 1, 0,
             r, 0,  r, 1, 1, 0, 1, 0,
            -r, 0, -r, 0, 0, 0, 1, 0,
             r, 0,  r, 1, 1, 0, 1, 0,
            -r, 0,  r, 0, 1, 0, 1, 0};
        glGenVertexArrays(1, &creature.shadowVao);
        glGenBuffers(1, &creature.shadowVbo);
        glBindVertexArray(creature.shadowVao);
        glBindBuffer(GL_ARRAY_BUFFER, creature.shadowVbo);
        glBufferData(GL_ARRAY_BUFFER, sizeof(quad), quad, GL_STATIC_DRAW);
        const GLsizei shadowStride = VertexStride * static_cast<GLsizei>(sizeof(float));
        glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, shadowStride, nullptr);
        glEnableVertexAttribArray(0);
        glVertexAttribPointer(1, 2, GL_FLOAT, GL_FALSE, shadowStride,
                              reinterpret_cast<void*>(3 * sizeof(float)));
        glEnableVertexAttribArray(1);
        glVertexAttribPointer(2, 3, GL_FLOAT, GL_FALSE, shadowStride,
                              reinterpret_cast<void*>(5 * sizeof(float)));
        glEnableVertexAttribArray(2);
        glBindVertexArray(0);
    }'''

RIM_ON_OLD = '    glUniform1f(glGetUniformLocation(program, "modelHeight"), creature.height);\n'
RIM_ON_NEW = RIM_ON_OLD + '    glUniform1f(glGetUniformLocation(program, "rimAmount"), 1.0f);\n'

RIM_OFF_OLD = '    glUniform1f(glGetUniformLocation(program, "animAmount"), 0.0f);\n'
RIM_OFF_NEW = RIM_OFF_OLD + '    glUniform1f(glGetUniformLocation(program, "rimAmount"), 0.0f);\n'

RELEASE_OLD = "    if (creature.texture != 0) glDeleteTextures(1, &creature.texture);"
RELEASE_NEW = (RELEASE_OLD + "\n"
               "    if (creature.shadowVbo != 0) glDeleteBuffers(1, &creature.shadowVbo);\n"
               "    if (creature.shadowVao != 0) glDeleteVertexArrays(1, &creature.shadowVao);")

SHADOW_FUNC_OLD = "const char* biomeName("
SHADOW_FUNC_NEW = '''// Soft shadow under the creature. groundPosition = centre of the feet, just
// above the block top.
void drawCreatureShadow(GLuint program, const Creature& creature,
                        Vec3 groundPosition) {
    if (creature.shadowVao == 0) return;
    glUniform3f(glGetUniformLocation(program, "modelOffset"),
                groundPosition.x, groundPosition.y, groundPosition.z);
    glUniform1f(glGetUniformLocation(program, "shadowAlpha"), 0.6f);
    glActiveTexture(GL_TEXTURE0);
    glBindTexture(GL_TEXTURE_2D, creature.texture);
    glDisable(GL_CULL_FACE);
    glEnable(GL_BLEND);
    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
    glDepthMask(GL_FALSE);
    glBindVertexArray(creature.shadowVao);
    glDrawArrays(GL_TRIANGLES, 0, 6);
    glBindVertexArray(0);
    glDepthMask(GL_TRUE);
    glDisable(GL_BLEND);
    glEnable(GL_CULL_FACE);
    glUniform1f(glGetUniformLocation(program, "shadowAlpha"), 0.0f);
    glUniform3f(glGetUniformLocation(program, "modelOffset"), 0.0f, 0.0f, 0.0f);
}

const char* biomeName('''

# ---------------------------------------------------------------- main loop
FRAME_OLD = '            glUniform1i(glGetUniformLocation(program, "blockTexture"), 0);\n'
FRAME_NEW = FRAME_OLD + '''
            // Fog: fades into the sky colour, complete at the loaded edge.
            const float fogEnd = static_cast<float>(
                ViewChunkRadius * veil_dim::Chunk::Size) * 0.95f;
            const float fogStart = fogEnd * 0.25f;
            glUniform3f(glGetUniformLocation(program, "fogColor"),
                        fog.r, fog.g, fog.b);
            glUniform1f(glGetUniformLocation(program, "fogStart"), fogStart);
            glUniform1f(glGetUniformLocation(program, "fogEnd"), fogEnd);
            glUniform3f(glGetUniformLocation(program, "cameraPos"),
                        input.camera.position.x, input.camera.position.y,
                        input.camera.position.z);
            glUniform1f(glGetUniformLocation(program, "rimAmount"), 0.0f);
            glUniform1f(glGetUniformLocation(program, "shadowAlpha"), 0.0f);
'''

SHADOW_CALL_OLD = "creatureBrain.walkPhase});\n"
SHADOW_CALL_NEW = SHADOW_CALL_OLD + '''            if (creatureBody.grounded) {
                drawCreatureShadow(program, alienRoots,
                                   {creatureBody.x, creatureBody.y + 0.03f,
                                    creatureBody.z});
            }
'''


def replace_once(text, old, new, label):
    if text.count(old) != 1:
        raise SystemExit(f"Anchor not found exactly once ({label}). "
                         "Run the creature, physics, animation and legs scripts first.")
    return text.replace(old, new)


def main():
    if not VIEWER.exists():
        raise SystemExit(f"Run from the project root. Missing {VIEWER}")
    text = VIEWER.read_text(encoding="utf-8")
    if "fogColor" in text:
        print("Atmosphere already applied.")
        return
    backup = VIEWER.with_name(VIEWER.name + "." + TAG)
    if not backup.exists():
        shutil.copy2(VIEWER, backup)

    text = replace_once(text, V_OUT_OLD, V_OUT_NEW, "vertex outputs")
    text = replace_once(text, V_POS_OLD, V_POS_NEW, "vertex position")
    text = replace_once(text, F_IN_OLD, F_IN_NEW, "fragment inputs")
    text = replace_once(text, F_COLOR_OLD, F_COLOR_NEW, "fragment colour")
    text = replace_once(text, STRUCT_OLD, STRUCT_NEW, "creature struct")
    text = replace_once(text, SHADOW_BUILD_OLD, SHADOW_BUILD_NEW, "shadow quad")
    text = replace_once(text, RIM_ON_OLD, RIM_ON_NEW, "rim on")
    text = replace_once(text, RIM_OFF_OLD, RIM_OFF_NEW, "rim off")
    text = replace_once(text, RELEASE_OLD, RELEASE_NEW, "release")
    text = replace_once(text, SHADOW_FUNC_OLD, SHADOW_FUNC_NEW, "shadow function")
    text = replace_once(text, FRAME_OLD, FRAME_NEW, "frame uniforms")
    text = replace_once(text, SHADOW_CALL_OLD, SHADOW_CALL_NEW, "shadow call")
    VIEWER.write_text(text, encoding="utf-8")
    print("Done. Rebuild and run the viewer.")


if __name__ == "__main__":
    main()
