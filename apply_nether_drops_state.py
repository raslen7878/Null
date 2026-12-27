#!/usr/bin/env python3
"""REDSTONE_NETHER_DROP_STATE: before the Nether draws dropped items, reset every uniform and GL
state of the overworld shader they use (they were stale / left by the Nether renderer).
Edits src/main.cpp only. Run from the project root. --dry-run supported."""
import sys, shutil
from pathlib import Path
MARK = "REDSTONE_NETHER_DROP_STATE"
p = Path("src/main.cpp")
if not p.exists():
    print(f"{MARK}: nothing changed. src/main.cpp not found (run from the project root)."); sys.exit(1)
t = p.read_text(encoding="utf-8")
if MARK in t:
    print(f"{MARK}: already applied."); sys.exit(0)
anchor = "                    droppedItems.draw(program, projection, view, textureAtlas, uiAtlas, true,"
if t.count(anchor) != 1:
    print(f"{MARK}: nothing changed. anchor found {t.count(anchor)} times (expected 1)."); sys.exit(1)
block = f'''                    // {MARK}: the Nether renderer ran its own shader and GL state; reset the
                    // overworld item shader completely so the drops are drawn like in the overworld.
                    {{
                        glUseProgram(program);
                        glBindVertexArray(0);
                        glActiveTexture(GL_TEXTURE0);
                        glEnable(GL_DEPTH_TEST);
                        glDepthFunc(GL_LESS);
                        glDepthMask(GL_TRUE);
                        glColorMask(GL_TRUE, GL_TRUE, GL_TRUE, GL_TRUE);
                        glDisable(GL_SCISSOR_TEST);
                        glDisable(GL_BLEND);
                        glDisable(GL_CULL_FACE);
                        const Mat4 identityModel = Mat4::identity();
                        glUniformMatrix4fv(glGetUniformLocation(program, "model"), 1, GL_FALSE,
                                           identityModel.value.data());
                        glUniformMatrix4fv(glGetUniformLocation(program, "lightSpaceMatrix"), 1,
                                           GL_FALSE, identityModel.value.data());
                        glUniform1f(glGetUniformLocation(program, "terrainPass"), 0.0f);
                        glUniform1f(glGetUniformLocation(program, "emissive"), 0.0f);
                        glUniform1f(glGetUniformLocation(program, "windTime"), 0.0f);
                        glUniform1i(glGetUniformLocation(program, "glintPass"), 0);
                        glUniform4f(glGetUniformLocation(program, "hurtTint"), 0.0f, 0.0f, 0.0f,
                                    0.0f);
                        glUniform3f(glGetUniformLocation(program, "fogColor"), 0.0f, 0.0f, 0.0f);
                        glUniform3f(glGetUniformLocation(program, "foliageTint"), 1.0f, 1.0f, 1.0f);
                    }}
'''
t = t.replace(anchor, block + anchor, 1)
if DRY := "--dry-run" in sys.argv:
    print(f"{MARK}: dry run OK."); sys.exit(0)
shutil.copy2(p, str(p) + ".before_nether_drops")
p.write_text(t, encoding="utf-8")
print(f"{MARK}: done. Rebuild, enter the Nether, drop/break something. Run the game from a terminal: "
      "if they are still invisible, send me the [NETHER_DROP_DEBUG] lines.")
