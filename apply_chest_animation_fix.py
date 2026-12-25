#!/usr/bin/env python3
"""Fix for 'OpenGL could not upload texture atlas ... normal_anim.png':
clears old GL errors before the chest model is made and restores the GL bindings after.

Run from the project root:  python3 apply_chest_animation_fix.py
Run it after apply_chest_animation.py (also after a fresh apply).
"""
import sys
from pathlib import Path

found = list(Path("src").rglob("ChestAnimation.hpp"))
if len(found) != 1:
    sys.exit("ChestAnimation.hpp not found. Run apply_chest_animation.py first.")
path = found[0]
text = path.read_text(encoding="utf-8")
if "CHEST_GL_FIX" in text:
    sys.exit("Already applied.")

OLD_A = "        if (!model) {\n            std::vector<ModelPart> parts;\n"
NEW_A = ("        if (!model && !modelFailed) {\n"
         "            // CHEST_GL_FIX: made in the middle of a frame, so old GL errors must not\n"
         "            // count, and the bindings the frame relies on must come back.\n"
         "            GLint previousTexture = 0;\n"
         "            GLint previousVao = 0;\n"
         "            GLint previousBuffer = 0;\n"
         "            glGetIntegerv(GL_TEXTURE_BINDING_2D, &previousTexture);\n"
         "            glGetIntegerv(GL_VERTEX_ARRAY_BINDING, &previousVao);\n"
         "            glGetIntegerv(GL_ARRAY_BUFFER_BINDING, &previousBuffer);\n"
         "            while (glGetError() != GL_NO_ERROR) {\n            }\n"
         "            std::vector<ModelPart> parts;\n")
OLD_B = "            if (!model->isValid()) model.reset();\n        }\n"
NEW_B = ("            if (!model->isValid()) model.reset();\n"
         "            modelFailed = model == nullptr;   // do not retry every frame\n"
         "            glBindTexture(GL_TEXTURE_2D, static_cast<GLuint>(previousTexture));\n"
         "            glBindVertexArray(static_cast<GLuint>(previousVao));\n"
         "            glBindBuffer(GL_ARRAY_BUFFER, static_cast<GLuint>(previousBuffer));\n"
         "        }\n")
OLD_C = "    std::unique_ptr<SkinModel> model;\n"
NEW_C = "    std::unique_ptr<SkinModel> model;\n    bool modelFailed{false};\n"
for old, new in ((OLD_A, NEW_A), (OLD_B, NEW_B), (OLD_C, NEW_C)):
    if text.count(old) != 1:
        sys.exit("Code not found. Nothing was changed.")
    text = text.replace(old, new)
path.write_text(text, encoding="utf-8")
print("patched", path)
