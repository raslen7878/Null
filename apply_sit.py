#!/usr/bin/env python3
"""apply_sit.py - a seated pose for the player: sit on the ground, and when riding.

Run from the project root after apply_nautilus_ride.py:  python3 apply_sit.py

  * key T sits you on the ground (press T again, or any move key / jump, to stand up).
    It does NOT use C: C already opens the crafting screen in your game. To use another
    key, change GLFW_KEY_T in main.cpp (the block marked "SIT").
  * the third-person body (PlayerAvatar) sits: the legs go straight out in front, the arms
    rest a little forward, and the body is lowered so the hips are on the ground;
  * the camera (first person too) drops 0.62 blocks while you are seated;
  * riding the nautilus uses the same pose and camera height (the hips rest on the shell).
  * you cannot sit while swimming, in the air or while riding; entering the water, falling
    or mounting stands you up.

Patched (backups *.before_sit): PlayerAvatar.hpp/.cpp, Player.hpp/.cpp, main.cpp
Nothing is written unless every edit can be applied.
"""
import shutil
import sys
from pathlib import Path

SKIP_DIRS = {"savanna_pack", "tests", "tools", ".git", "__pycache__", "node_modules"}


def find_one(name, marker):
    hits = []
    for p in Path(".").rglob(name):
        if set(p.parts[:-1]) & SKIP_DIRS:
            continue
        if any(part.startswith("build") for part in p.parts[:-1]):
            continue
        try:
            if marker in p.read_text(encoding="utf-8", errors="ignore"):
                hits.append(p)
        except OSError:
            pass
    if len(hits) != 1:
        sys.exit("Expected exactly one %s containing '%s', found %d: %s"
                 % (name, marker, len(hits), [str(h) for h in hits]))
    return hits[0]


def replace_once(text, old, new, label):
    if text.count(old) != 1:
        sys.exit('%s: anchor found %d times (expected 1):\n%s' % (label, text.count(old), old))
    return text.replace(old, new)


# ------------------------------------------------------------------ PlayerAvatar

AVATAR_HPP_OLD = '''                float horizontalSpeed, bool swimming);
'''
AVATAR_HPP_NEW = '''                float horizontalSpeed, bool swimming, bool sitting = false);
'''
AVATAR_HPP_MEMBER_OLD = '    float swimBlend{0.0f};\n'
AVATAR_HPP_MEMBER_NEW = '    float swimBlend{0.0f};\n    float sitBlend{0.0f};   // SIT\n'

AVATAR_CPP_SIG_OLD = '                          float horizontalSpeed, bool swimming) {\n'
AVATAR_CPP_SIG_NEW = '                          float horizontalSpeed, bool swimming, bool sitting) {\n'
AVATAR_CPP_POSE_OLD = ('    yawAngles[0] = std::clamp(-difference, -55.0f, 55.0f)'
                       ' * (1.0f - swimBlend);\n')
AVATAR_CPP_POSE_NEW = AVATAR_CPP_POSE_OLD + '''
    // SIT: legs straight out in front (-88 degrees), arms resting a little forward.
    sitBlend += ((sitting && !swimming ? 1.0f : 0.0f) - sitBlend) * std::min(1.0f, dt * 8.0f);
    const float sit = sitBlend;
    angles[2] += (-20.0f - angles[2]) * sit;
    angles[3] += (-20.0f - angles[3]) * sit;
    angles[4] += (-88.0f - angles[4]) * sit;
    angles[5] += (-88.0f - angles[5]) * sit;
'''
AVATAR_CPP_DRAW_OLD = ('                Vec3{0.0f, 0.75f, 0.0f}, '
                       'Vec3{0.0f, 0.30f * swimBlend, 0.0f});\n')
AVATAR_CPP_DRAW_NEW = ('                Vec3{0.0f, 0.75f, 0.0f},\n'
                       '                Vec3{0.0f, 0.30f * swimBlend - 0.62f * sitBlend, 0.0f});\n')

# ------------------------------------------------------------------ Player

PLAYER_HPP_API_OLD = '    bool isRiding() const { return riding; }\n'
PLAYER_HPP_API_NEW = PLAYER_HPP_API_OLD + '''    // SIT: seated on the ground (T) or riding.
    void setSitting(bool value) { sitting = value; }
    bool isSitting() const { return sitting; }
    bool isSeated() const { return sitting || riding; }
'''
PLAYER_HPP_MEMBER_OLD = '    bool riding{false};\n'
PLAYER_HPP_MEMBER_NEW = ('    bool riding{false};\n'
                         '    bool sitting{false};                  // SIT\n'
                         '    mutable float sitDropCurrent{0.0f};   // how far the eyes dropped\n')
PLAYER_CPP_OLD = ('    camera.position = {feetPosition.x, feetPosition.y + EyeHeight, '
                  'feetPosition.z};\n')
PLAYER_CPP_NEW = '''    // SIT: seated (on the ground or riding) the eyes are 0.62 blocks lower.
    const float sitTarget = (sitting || riding) ? 0.62f : 0.0f;
    sitDropCurrent += (sitTarget - sitDropCurrent) * 0.25f;
    camera.position = {feetPosition.x, feetPosition.y + EyeHeight - sitDropCurrent,
                       feetPosition.z};
'''

# ------------------------------------------------------------------ main.cpp

MAIN_AVATAR_OLD = ('                playerAvatar.update(deltaTime, camera.yaw, camera.pitch, avatarSpeed,\n'
                   '                                    avatarSwims);\n')
MAIN_AVATAR_NEW = ('                playerAvatar.update(deltaTime, camera.yaw, camera.pitch, avatarSpeed,\n'
                   '                                    avatarSwims, player.isSeated());\n')

MAIN_KEY_OLD = '        spawnDrownedKeyWasDown = spawnDrownedKeyDown;\n'
MAIN_KEY_NEW = MAIN_KEY_OLD + r'''        // SIT: T sits on the ground; a move key, jumping, falling or water stands you up.
        {
            static bool sitKeyWasDown = false;
            const bool sitKeyDown = glfwGetKey(window, GLFW_KEY_T) == GLFW_PRESS;
            const bool moveKeyDown = glfwGetKey(window, GLFW_KEY_W) == GLFW_PRESS
                || glfwGetKey(window, GLFW_KEY_A) == GLFW_PRESS
                || glfwGetKey(window, GLFW_KEY_S) == GLFW_PRESS
                || glfwGetKey(window, GLFW_KEY_D) == GLFW_PRESS
                || glfwGetKey(window, GLFW_KEY_SPACE) == GLFW_PRESS;
            if (sitKeyDown && !sitKeyWasDown && !inventoryOpen && !craftingOpen
                && riddenNautilus == nullptr && player.isGrounded() && !player.inWater()) {
                player.setSitting(!player.isSitting());
            }
            if (player.isSitting()
                && (moveKeyDown || !player.isGrounded() || player.inWater()
                    || riddenNautilus != nullptr)) {
                player.setSitting(false);
            }
            sitKeyWasDown = sitKeyDown;
        }
'''


def main():
    paths = {
        'avatar_h': find_one('PlayerAvatar.hpp', 'class PlayerAvatar'),
        'avatar_cpp': find_one('PlayerAvatar.cpp', 'PlayerAvatar::update'),
        'player_h': find_one('Player.hpp', 'isRiding'),
        'player_cpp': find_one('Player.cpp', 'Player::syncCamera'),
        'main': find_one('main.cpp', 'playerAvatar'),
    }
    texts = {key: path.read_text(encoding='utf-8') for key, path in paths.items()}
    if 'sitBlend' in texts['avatar_h']:
        sys.exit('The seated pose already exists; nothing changed.')

    texts['avatar_h'] = replace_once(texts['avatar_h'], AVATAR_HPP_OLD, AVATAR_HPP_NEW,
                                     'PlayerAvatar.hpp') \
        if texts['avatar_h'].count(AVATAR_HPP_OLD) == 1 else texts['avatar_h']
    if 'bool sitting = false' not in texts['avatar_h']:
        # The declaration may be spread over lines differently: look for the swimming flag.
        old = 'float horizontalSpeed, bool swimming);'
        texts['avatar_h'] = replace_once(
            texts['avatar_h'], old, 'float horizontalSpeed, bool swimming, bool sitting = false);',
            'PlayerAvatar.hpp')
    texts['avatar_h'] = replace_once(texts['avatar_h'], AVATAR_HPP_MEMBER_OLD,
                                     AVATAR_HPP_MEMBER_NEW, 'PlayerAvatar.hpp')
    texts['avatar_cpp'] = replace_once(texts['avatar_cpp'], AVATAR_CPP_SIG_OLD,
                                       AVATAR_CPP_SIG_NEW, 'PlayerAvatar.cpp')
    texts['avatar_cpp'] = replace_once(texts['avatar_cpp'], AVATAR_CPP_POSE_OLD,
                                       AVATAR_CPP_POSE_NEW, 'PlayerAvatar.cpp')
    texts['avatar_cpp'] = replace_once(texts['avatar_cpp'], AVATAR_CPP_DRAW_OLD,
                                       AVATAR_CPP_DRAW_NEW, 'PlayerAvatar.cpp')
    texts['player_h'] = replace_once(texts['player_h'], PLAYER_HPP_API_OLD, PLAYER_HPP_API_NEW,
                                     'Player.hpp')
    texts['player_h'] = replace_once(texts['player_h'], PLAYER_HPP_MEMBER_OLD,
                                     PLAYER_HPP_MEMBER_NEW, 'Player.hpp')
    texts['player_cpp'] = replace_once(texts['player_cpp'], PLAYER_CPP_OLD, PLAYER_CPP_NEW,
                                       'Player.cpp')
    texts['main'] = replace_once(texts['main'], MAIN_AVATAR_OLD, MAIN_AVATAR_NEW, 'main.cpp')
    texts['main'] = replace_once(texts['main'], MAIN_KEY_OLD, MAIN_KEY_NEW, 'main.cpp')

    for path in paths.values():
        shutil.copy2(path, str(path) + '.before_sit')
    for key, path in paths.items():
        path.write_text(texts[key], encoding='utf-8')
    print('Patched:', *paths.values())
    print('Rebuild:  cmake --build build -j')
    print('T sits (press F5 to see your body); any move key or jump stands you up.')


if __name__ == '__main__':
    main()
