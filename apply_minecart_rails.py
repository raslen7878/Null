#!/usr/bin/env python3
"""Activator rail ejects the rider; powered rail launches a stopped cart.
Run from the project root, after installing the updated minecart files."""
import pathlib
import shutil
import sys

HPP = "src/entities/vehicles/Minecart.hpp"
CPP = "src/entities/vehicles/Minecart.cpp"
MAIN = "src/main.cpp"
MARK = "MINECART_RAILS_EXTRA"

EDITS = [
    (HPP, "\nprivate:\n    float throttle{0.0f};",
     """    // MINECART_RAILS_EXTRA: true while on a powered activator rail.
    bool ejectsRider() const { return onActiveActivator; }

private:
    bool onActiveActivator{false};
    float throttle{0.0f};"""),
    (CPP, "    Block track = Block::Air;\n",
     "    Block track = Block::Air;\n    onActiveActivator = false;   // MINECART_RAILS_EXTRA\n"),
    (CPP, "    speed += throttle * (throttle > 0.0f ? 3.0f : 8.0f) * dt;\n",
     """    // MINECART_RAILS_EXTRA
    onActiveActivator = railKind(track) == RailKind::Activator && railPowered(track);
    // A stopped cart is pushed away from a solid block at the end of a powered rail.
    if (speed <= 0.05f && railKind(track) == RailKind::Powered && railPowered(track)
        && (shape == 0 || shape == 1)) {
        const int ax = shape == 1 ? 1 : 0;
        const int az = shape == 0 ? 1 : 0;
        const bool back = world.isSolidAtBlock(x - ax, y, z - az);
        const bool front = world.isSolidAtBlock(x + ax, y, z + az);
        if (back != front) {
            const float sign = back ? 1.0f : -1.0f;
            dx = sign * ax;
            dz = sign * az;
            speed = 1.0f;
        }
    }

    speed += throttle * (throttle > 0.0f ? 3.0f : 8.0f) * dt;
"""),
    (MAIN, "if (!cartStillThere || glfwGetKey(window, GLFW_KEY_LEFT_SHIFT) == GLFW_PRESS) {",
     """if (!cartStillThere || riddenMinecart->ejectsRider()   // MINECART_RAILS_EXTRA
                || glfwGetKey(window, GLFW_KEY_LEFT_SHIFT) == GLFW_PRESS) {"""),
]


def main():
    texts, crlf = {}, {}
    for path in (HPP, CPP, MAIN):
        if not pathlib.Path(path).is_file():
            sys.exit(f"Missing {path}: run this from the project root.")
        raw = pathlib.Path(path).read_bytes().decode("utf-8")
        crlf[path] = "\r\n" in raw
        texts[path] = raw.replace("\r\n", "\n")
    if any(MARK in t for t in texts.values()):
        print("Already applied, nothing to do.")
        return
    # Check every edit before writing anything.
    for path, old, new in EDITS:
        if texts[path].count(old) != 1:
            sys.exit(f"Cannot patch {path}: expected exactly one match for:\n{old}")
        texts[path] = texts[path].replace(old, new)
    for path, text in texts.items():
        shutil.copy2(path, path + ".bak")
        if crlf[path]:
            text = text.replace("\n", "\r\n")
        pathlib.Path(path).write_bytes(text.encode("utf-8"))
        print("patched", path)


if __name__ == "__main__":
    main()
