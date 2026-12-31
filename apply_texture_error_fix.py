#!/usr/bin/env python3
"""Fixes false 'OpenGL could not upload a texture' reports and shows the real GL error.

Usage (from the project root):  python3 apply_texture_error_fix.py
Backup: src/TextureAtlas.cpp.glbak
"""
import re
import shutil
import sys
from pathlib import Path

MARKER = "TEXTURE_ERROR_FIX"


def main():
    path = Path("src/TextureAtlas.cpp")
    if not path.is_file():
        sys.exit("src/TextureAtlas.cpp not found: run the script from the project root.")
    text = path.read_text(encoding="utf-8")
    if MARKER in text:
        print("Already applied, nothing to do.")
        return

    before = re.compile(
        r"GLuint\s+texture\s*=\s*0\s*;\s*glGenTextures\s*\(\s*1\s*,\s*&texture\s*\)\s*;"
        r"(?=\s*glBindTexture\s*\(\s*GL_TEXTURE_2D\s*,\s*texture\s*\)\s*;\s*GLint\s+previousUnpackAlignment)")
    after = re.compile(
        r"if\s*\(\s*glGetError\s*\(\s*\)\s*!=\s*GL_NO_ERROR\s*\)\s*\{\s*"
        r'std::cerr\s*<<\s*"OpenGL could not upload a texture\\n"\s*;')
    for name, pattern in (("start of createTexture", before), ("error check", after)):
        count = len(pattern.findall(text))
        if count != 1:
            sys.exit(f"{name}: found {count} times (expected 1). Nothing changed.")

    text = before.sub(lambda _: r'''// TEXTURE_ERROR_FIX: an older error (from drawing code) must not be blamed on this upload
    for (GLenum stale = glGetError(), n = 0; stale != GL_NO_ERROR && n < 16;
         stale = glGetError(), ++n) {
        std::cerr << "Earlier OpenGL error 0x" << std::hex << stale << std::dec
                  << " (found before uploading a texture)\n";
    }
    GLuint texture = 0;
    glGenTextures(1, &texture);''', text)
    text = after.sub(lambda _: r'''if (const GLenum error = glGetError(); error != GL_NO_ERROR) {
        std::cerr << "OpenGL could not upload a texture: error 0x" << std::hex << error
                  << std::dec << ", size " << image.width << "x" << image.height << "\n";''', text)

    shutil.copy2(path, path.with_name(path.name + ".glbak"))
    path.write_text(text, encoding="utf-8")
    print("Done: src/TextureAtlas.cpp")


if __name__ == "__main__":
    main()
