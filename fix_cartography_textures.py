#!/usr/bin/env python3
"""fix_cartography_textures.py

Run from the project root:
    python3 fix_cartography_textures.py

Fixes "OpenGL could not upload a texture" when the cartography table screen is opened:
createTexture() reports any OpenGL error that was already pending from earlier drawing, so the
screen now clears old errors before it loads each of its textures, and tries once more if a
load still fails. src/InventoryUI.cpp gets a copy named InventoryUI.cpp.before_carto_fix.
"""
import os
import shutil
import sys

OLD = '''            LoadedImage image;
            if (loadPngRgba(files[index], image)) {
                cartographyTextures[index] = createTexture(image);
'''
NEW = '''            LoadedImage image;
            if (loadPngRgba(files[index], image)) {
                // CARTOGRAPHY_GL_FIX: an old pending error must not fail this upload
                while (glGetError() != GL_NO_ERROR) {}
                cartographyTextures[index] = createTexture(image);
                if (cartographyTextures[index] == 0) {
                    while (glGetError() != GL_NO_ERROR) {}
                    cartographyTextures[index] = createTexture(image);
                }
'''


def main():
    path = os.path.join(os.getcwd(), "src", "InventoryUI.cpp")
    if not os.path.exists(path):
        print("Run this script from the project root.")
        return 1
    with open(path, "r", encoding="utf-8", newline="") as handle:
        text = handle.read()
    if "CARTOGRAPHY_GL_FIX" in text:
        print("Already applied.")
        return 0
    if text.count(OLD) != 1:
        print("Nothing changed: anchor found %d times (expected 1). Run apply_cartography_ui.py "
              "first." % text.count(OLD))
        return 1
    shutil.copy2(path, path + ".before_carto_fix")
    with open(path, "w", encoding="utf-8", newline="") as handle:
        handle.write(text.replace(OLD, NEW, 1))
    print("Fixed: src/InventoryUI.cpp")
    return 0


if __name__ == "__main__":
    sys.exit(main())
