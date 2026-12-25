#!/usr/bin/env python3
"""apply_end_shulker_fix.py - the inside of the shulker was drawn black.

    python3 apply_end_shulker_fix.py

shulker.png has see-through texels (the inside of the shell, where the head shows). The shader only
cuts transparent texels out in its alphaPass 1, so they were drawn as black. The shulkers are now
drawn with alphaPass = 1, then it goes back to 0. Patches end/EndGame.cpp
(backup: EndGame.cpp.before_end_shulker_fix).
"""
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ROOT = ROOT if (ROOT / "end").is_dir() else ROOT.parent
path = ROOT / "end" / "EndGame.cpp"

OLD = '            if (shulkerTexture != 0) glBindTexture(GL_TEXTURE_2D, shulkerTexture);\n            glBindVertexArray(shulkerMesh.vao);\n            glDrawArrays(GL_TRIANGLES, 0, shulkerMesh.vertexCount);\n'
NEW = '            if (shulkerTexture != 0) glBindTexture(GL_TEXTURE_2D, shulkerTexture);\n            // The skin has see-through texels (inside the shell): skip them instead of drawing black.\n            glUniform1i(glGetUniformLocation(program, "alphaPass"), 1);\n            glBindVertexArray(shulkerMesh.vao);\n            glDrawArrays(GL_TRIANGLES, 0, shulkerMesh.vertexCount);\n            glUniform1i(glGetUniformLocation(program, "alphaPass"), 0);\n'

text = path.read_text(encoding="utf-8")
if "see-through texels" in text:
    raise SystemExit("already patched")
if text.count(OLD) != 1:
    raise SystemExit("shulker draw code not found (run apply_end_shulker.py first)")
backup = path.with_name(path.name + ".before_end_shulker_fix")
if not backup.exists():
    shutil.copy2(path, backup)
path.write_text(text.replace(OLD, NEW, 1), encoding="utf-8")
print(f"patched {path}")
