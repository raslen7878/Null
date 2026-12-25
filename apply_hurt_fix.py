#!/usr/bin/env python3
# HURT_OVERLAY: Minecraft-style hurt flash for every mob and for the player's avatar.
#   - SkinModel.cpp : red hurt overlay is a constant 30% red (was 60% and fading);
#                     other tint colours (creeper white flash) are left alone.
#   - main.cpp      : shader applies the tint BEFORE the light (red gets dark at night),
#                     and the player avatar flashes red when survival.health() drops.
#   - PlayerAvatar  : flashHurt() + 0.5 s red overlay.
# Run from the project root (after apply_player_anim.py):  python3 apply_hurt_fix.py
# Backups: <file>.bak_hurt_fix
import os
import shutil
import sys

SKIP_DIRS = {".git", "build", "assets", "decompiled", "node_modules", "__pycache__"}


def read(path):
    with open(path, "r", encoding="utf-8") as handle:
        return handle.read()


def write(path, text):
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


def backup(path):
    target = path + ".bak_hurt_fix"
    if not os.path.exists(target):
        shutil.copy2(path, target)


def walk_sources(root):
    for folder, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for name in files:
            if name.endswith((".cpp", ".hpp", ".h", ".glsl", ".fsh", ".frag", ".vert")):
                yield os.path.join(folder, name)


def pick(name, must_contain):
    hits = []
    for path in walk_sources("."):
        if os.path.basename(path) == name and must_contain in read(path):
            hits.append(path)
    if len(hits) != 1:
        print("ERROR: expected exactly one %s containing %r, found %s" % (name, must_contain, hits))
        sys.exit(1)
    return hits[0]


def replace_once(text, old, new, label):
    if text.count(old) != 1:
        print("ERROR: anchor for '%s' not found exactly once. Nothing was changed in this file." % label)
        sys.exit(1)
    return text.replace(old, new)


def patch(path, edits, done_marker):
    text = read(path)
    if done_marker in text:
        print("already patched:", path)
        return
    for label, old, new in edits:
        text = replace_once(text, old, new, label)
    backup(path)
    write(path, text)
    print("patched", path)


SKIN_EDITS = [(
    "SkinModel tint",
    "    glUniform4f(tintLocation, tintColor.x, tintColor.y, tintColor.z, 0.6f * hurtAmount);\n",
    "    // HURT_OVERLAY: Minecraft's red hurt overlay is a constant 30% red while hurt (and while\n"
    "    // dying). Other tint colours (the creeper's white flash) keep their own strength.\n"
    "    const bool redHurtOverlay = tintColor.y < 0.5f && tintColor.z < 0.5f;\n"
    "    const float tintStrength =\n"
    "        redHurtOverlay ? (hurtAmount > 0.0f ? 0.3f : 0.0f) : 0.6f * hurtAmount;\n"
    "    const Vec3 tintRgb = redHurtOverlay ? Vec3{1.0f, 0.0f, 0.0f} : tintColor;\n"
    "    glUniform4f(tintLocation, tintRgb.x, tintRgb.y, tintRgb.z, tintStrength);\n",
)]

SHADER_OLD = (
    "    texel.rgb *= lightColor;\n"
    "    vec3 surfaceColor = mix(texel.rgb, hurtTint.rgb,\n"
    "                            clamp(hurtTint.a, 0.0, 1.0));\n"
)
SHADER_NEW = (
    "    // HURT_OVERLAY: tint first, then light, like Minecraft (red gets dark at night).\n"
    "    texel.rgb = mix(texel.rgb, hurtTint.rgb, clamp(hurtTint.a, 0.0, 1.0));\n"
    "    texel.rgb *= lightColor;\n"
    "    vec3 surfaceColor = texel.rgb;\n"
)
UPDATE_CALL = (
    "                playerAvatar.update(deltaTime, camera.yaw, camera.pitch, avatarSpeed, avatarSwims,\n"
    "                                    player.isSeated());\n"
)
HEALTH_NEW = (
    "                // HURT_OVERLAY: red flash when the player loses health.\n"
    "                static float avatarLastHealth = -1.0f;\n"
    "                const float avatarHealth = survival.health();\n"
    "                if (avatarLastHealth >= 0.0f && avatarHealth < avatarLastHealth - 0.001f)\n"
    "                    playerAvatar.flashHurt();\n"
    "                avatarLastHealth = avatarHealth;\n"
) + UPDATE_CALL

HPP_EDITS = [
    ("hpp method",
     "    void setSwing(bool held, bool started);\n",
     "    void setSwing(bool held, bool started);\n"
     "    // Red hurt overlay for 0.5 s (Minecraft: 10 ticks). Call when the player loses health.\n"
     "    void flashHurt();\n"),
    ("hpp member",
     "    bool swingQueued{false};\n",
     "    bool swingQueued{false};\n    float hurtTime{0.0f};\n"),
]

CPP_EDITS = [
    ("cpp const",
     "constexpr float SwingSeconds = 0.3f; // 6 ticks, like Minecraft\n",
     "constexpr float SwingSeconds = 0.3f; // 6 ticks, like Minecraft\n"
     "constexpr float HurtSeconds = 0.5f;  // 10 ticks, like Minecraft\n"),
    ("cpp clear",
     "    swingHeld = false;\n    swingQueued = false;\n}\n",
     "    swingHeld = false;\n    swingQueued = false;\n    hurtTime = 0.0f;\n}\n"),
    ("cpp flashHurt",
     "void PlayerAvatar::setSwing(bool held, bool started) {",
     "void PlayerAvatar::flashHurt() {\n    hurtTime = HurtSeconds;\n}\n\n"
     "void PlayerAvatar::setSwing(bool held, bool started) {"),
    ("cpp update",
     "    swingQueued = false;\n\n    const float pitch = std::clamp(",
     "    swingQueued = false;\n    hurtTime = std::max(0.0f, hurtTime - dt);\n\n"
     "    const float pitch = std::clamp("),
    ("cpp draw",
     "angles.size(), 0.0f, 0.0f,\n                yawAngles.data()",
     "angles.size(), hurtTime > 0.0f ? 1.0f : 0.0f,\n                0.0f, yawAngles.data()"),
]


def main():
    skin = pick("SkinModel.cpp", "SkinModel::draw")
    main_cpp = pick("main.cpp", "hurtTint")
    avatar_hpp = pick("PlayerAvatar.hpp", "setSwing")
    avatar_cpp = pick("PlayerAvatar.cpp", "setSwing")

    patch(skin, SKIN_EDITS, "HURT_OVERLAY")
    patch(main_cpp,
          [("shader", SHADER_OLD, SHADER_NEW), ("avatar health", UPDATE_CALL, HEALTH_NEW)],
          "HURT_OVERLAY")
    patch(avatar_hpp, HPP_EDITS, "flashHurt")
    patch(avatar_cpp, CPP_EDITS, "flashHurt")

    # Report any other place that sets the hurt tint on its own (not covered above).
    handled = {os.path.abspath(p) for p in (skin, main_cpp)}
    others = []
    for path in walk_sources("."):
        if os.path.abspath(path) in handled or ".bak" in path:
            continue
        if "hurtTint" in read(path):
            others.append(path)
    if others:
        print("\nThese files also touch hurtTint, send them to me if some mob still looks too red:")
        for path in others:
            print("  ", path)
    print("\nDone. Rebuild and hit a mob; the red should now be a light 30% overlay.")


if __name__ == "__main__":
    main()
