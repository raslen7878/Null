#!/usr/bin/env python3
"""SLIME_FEEL: the slime block breaks instantly and uses the slime sounds; froglights break easily.

 * Hardness (Tools.cpp): Slime Block 0 (breaks at once, like Minecraft), froglights 0.3 (like glass).
 * Sounds: a new block sound category "Slime" that plays the slime mob sounds from
   audio/entities/slime (big1-4 for breaking and placing, small1-5 for walking on it). The slime
   block uses it. No new files are needed.
Run AFTER apply_slime_loot.py. Patches src/SoundManager.hpp, src/SoundManager.cpp, src/Tools.cpp.
Marker SLIME_FEEL, backups <file>.before_slime_feel. Run from the project root; --dry-run only checks.
"""
import sys
from pathlib import Path

MARK = "SLIME_FEEL"
BACKUP = ".before_slime_feel"
FILES = {"SoundManager.hpp": "src/SoundManager.hpp", "SoundManager.cpp": "src/SoundManager.cpp",
         "Tools.cpp": "src/Tools.cpp"}


def rep(text, old, new, label):
    if text.count(old) != 1:
        raise ValueError(f"anchor '{label}' found {text.count(old)} times (expected 1)")
    return text.replace(old, new, 1)


def t_hpp(t):
    start = t.find("enum class SoundCategory")
    end = t.find("\n    Count\n};", start)
    if start < 0 or end < 0:
        raise ValueError("enum SoundCategory with a final 'Count' not found")
    return t[:end] + f"\n    Slime,   // {MARK}" + t[end:]


def t_cpp(t):
    t = rep(t, '    case SoundCategory::Crop: return "crop";\n',
            f'    case SoundCategory::Crop: return "crop";\n    case SoundCategory::Slime: return "slime";   // {MARK}\n',
            "category names")
    t = rep(t, '    case SoundCategory::Wool:\n        return "cloth";\n',
            '    case SoundCategory::Wool:\n        return "cloth";\n'
            f'    case SoundCategory::Slime:   // {MARK}: the slime mob sounds\n'
            '        return event == SoundEvent::Step ? "small" : "big";\n', "file prefixes")
    t = rep(t, '    return audioDirectory / "blocks" / categoryName(category)\n        / eventName(event);\n',
            f'    if (category == SoundCategory::Slime) return audioDirectory / "entities" / "slime";   // {MARK}\n'
            '    return audioDirectory / "blocks" / categoryName(category)\n        / eventName(event);\n',
            "sample directory")
    old = "    case Block::SlimeBlock:   // SLIME_LOOT\n        category = SoundCategory::Mud;\n"
    return rep(t, old, "    case Block::SlimeBlock:   // SLIME_LOOT\n"
               f"        category = SoundCategory::Slime;   // {MARK}\n", "slime block sound")


def t_tools(t):
    return rep(t, "    case Block::Glass: return 0.3f;\n",
               f"    case Block::SlimeBlock: return 0.0f;   // {MARK}: breaks at once\n"
               "    case Block::OchreFroglight:\n    case Block::PearlescentFroglight:\n"
               "    case Block::VerdantFroglight:\n    case Block::Glass: return 0.3f;\n", "hardness")


TRANSFORMS = {"SoundManager.hpp": t_hpp, "SoundManager.cpp": t_cpp, "Tools.cpp": t_tools}


def main():
    dry = "--dry-run" in sys.argv
    plan = []
    for name, rel in FILES.items():
        path = Path(rel)
        if not path.exists():
            sys.exit(f"{MARK}: nothing changed. {rel} not found - run from the project root")
        old = path.read_text(encoding="utf-8")
        if MARK in old:
            print(f"  {rel}: already patched")
            continue
        if name == "SoundManager.cpp" and "case Block::SlimeBlock:   // SLIME_LOOT" not in old:
            sys.exit(f"{MARK}: nothing changed. Run apply_slime_loot.py first.")
        try:
            plan.append((path, old, TRANSFORMS[name](old)))
        except ValueError as error:
            sys.exit(f"{MARK}: nothing changed. {rel}: {error}\nThe file was edited? Send it to me.")
    if dry:
        print(f"{MARK}: dry run OK - {len(plan)} file(s) would be patched.")
        return
    for path, old, new in plan:
        backup = path.with_name(path.name + BACKUP)
        if not backup.exists():
            backup.write_text(old, encoding="utf-8")
        path.write_text(new, encoding="utf-8")
        print(f"  {path}: patched")
    print(f"{MARK}: done. Rebuild: cmake --build build")


main()
