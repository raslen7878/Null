#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
refactor_main_damage.py  -  clean up the mob-damage code in main.cpp

Before: the same 6-line block ("shield blocks? else damage + hurt sound + exhaustion")
        is copied ~8 times (zombie, spider, bee, slime, polar bear, goat, nautilus,
        creeper explosion).
After : one lambda  hurtPlayerFrom(source, amount [, knockback])  defined right after
        the shieldBlocks lambda, and every copy becomes one line:
            hurtPlayerFrom(entity->position, 3.0f);
        + like Minecraft, a mob hit pushes the player away from the attacker
          (default 4.0f in the lambda signature, MobHitLift above it).
        Goat / nautilus (they already push the player) and the creeper blast (it has its own
        impulse) are called with knockback 0 so their behaviour does not change.

Usage
  python3 refactor_main_damage.py [--main path/to/main.cpp] [--dry-run] [--revert]
A backup is written next to main.cpp:  main.cpp.dmg.bak
"""
import argparse
import re
import shutil
import sys
from pathlib import Path

BACKUP_SUFFIX = ".dmg.bak"

LAMBDA_TEXT = """\
        // A mob hit on the player (refactor_main_damage.py): a raised shield blocks it;
        // otherwise damage + hurt sound + exhaustion + a push away from the attacker.
        // knockback = 0 -> no push (explosions / mobs that already push the player).
        // Default knockback = 4.0 (horizontal speed); MobHitLift is the small hop, like vanilla.
        constexpr float MobHitLift = 3.0f;
        const auto hurtPlayerFrom = [&](Vec3 source, float amount, float knockback = 4.0f) {
            if (shieldBlocks(source)) {
                soundManager.playGlobalSound(MobSound::ShieldBlock);
            } else if (survival.damage(amount, inventory)) {
                soundManager.playGlobalSound(MobSound::PlayerHurt);
                survival.addExhaustion(0.1f);
                if (knockback > 0.0f) {
                    const Vec3 feet = player.position();
                    const Vec3 away = normalize(Vec3{feet.x - source.x, 0.0f, feet.z - source.z});
                    player.addImpulse(Vec3{away.x * knockback, MobHitLift, away.z * knockback});
                }
            }
        };
"""

# the shieldBlocks lambda:  const auto shieldBlocks = [&](Vec3 source) { ... };
SHIELD_RE = re.compile(
    r"^([ \t]*)const auto shieldBlocks = \[&\]\(Vec3 source\) \{.*?^\1\};[ \t]*\n",
    re.S | re.M)

# the duplicated block
BLOCK_RE = re.compile(
    r"if \(shieldBlocks\((?P<src>[^;{}]+?)\)\) \{\s*"
    r"soundManager\.playGlobalSound\(MobSound::ShieldBlock\);\s*"
    r"\} else if \(survival\.damage\((?P<amount>[^;{}]+?),\s*inventory\)\) \{\s*"
    r"soundManager\.playGlobalSound\(MobSound::PlayerHurt\);\s*"
    r"survival\.addExhaustion\(0\.1f\);\s*"
    r"\}", re.S)


def read_text(path: Path):
    text = path.read_text(encoding="utf-8")
    crlf = "\r\n" in text
    return (text.replace("\r\n", "\n") if crlf else text), crlf


def write_text(path: Path, text: str, crlf: bool):
    path.write_text(text.replace("\n", "\r\n") if crlf else text, encoding="utf-8", newline="")


def find_main(explicit):
    if explicit:
        p = Path(explicit)
        return p if p.exists() else None
    cwd = Path.cwd()
    bases = [cwd, *cwd.parents[:2]]
    for base in list(bases):
        try:
            bases += [c for c in base.iterdir() if c.is_dir() and not c.name.startswith(".")]
        except OSError:
            pass
    for base in bases:
        p = base / "main.cpp"
        if p.exists() and "shieldBlocks" in p.read_text(encoding="utf-8", errors="ignore"):
            return p
    return None


def refactor(text: str):
    if "hurtPlayerFrom" in text:
        return text, 0, "already refactored"
    shield = SHIELD_RE.search(text)
    if not shield:
        raise RuntimeError("could not find the 'const auto shieldBlocks = [&](Vec3 source) {...};' lambda")
    head, tail = text[:shield.end()], text[shield.end():]

    count = 0

    def replace(match):
        nonlocal count
        count += 1
        source = re.sub(r"\s+", " ", match.group("src").strip())
        amount = re.sub(r"\s+", " ", match.group("amount").strip())
        # Blocks that already push the player (goat, nautilus) or are a blast: no extra push.
        before = tail[max(0, match.start() - 400):match.start()]
        last_block = before.split("for (const auto& entity")[-1]
        no_push = "player.addImpulse(" in last_block or "blast" in source.lower()
        extra = ", 0.0f" if no_push else ""
        return f"hurtPlayerFrom({source}, {amount}{extra});"

    new_tail = BLOCK_RE.sub(replace, tail)
    if count == 0:
        raise RuntimeError("found the shield lambda but none of the duplicated damage blocks")
    return head + LAMBDA_TEXT + new_tail, count, "ok"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--main", help="path of main.cpp (auto-detected)")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--revert", action="store_true")
    args = ap.parse_args()

    path = find_main(args.main)
    if path is None:
        print("ERROR: main.cpp not found. Run from your project or pass --main <path>.")
        return 2
    backup = path.with_name(path.name + BACKUP_SUFFIX)
    print(f"main.cpp: {path}")

    if args.revert:
        if backup.exists():
            if not args.dry_run:
                shutil.copy2(backup, path)
                backup.unlink()
            print("Restored main.cpp from the backup.")
            return 0
        print("No backup found.")
        return 1

    text, crlf = read_text(path)
    try:
        new_text, count, status = refactor(text)
    except RuntimeError as error:
        print(f"ERROR: {error}\nNothing was changed.")
        return 2
    if count == 0:
        print(f"Nothing to do ({status}).")
        return 0

    print(f"{count} duplicated damage block(s) replaced by hurtPlayerFrom(...)")
    old_lines = text.count("\n")
    new_lines = new_text.count("\n")
    print(f"lines: {old_lines} -> {new_lines}")
    if args.dry_run:
        print("(dry run: nothing written)")
        return 0
    if not backup.exists():
        shutil.copy2(path, backup)
    write_text(path, new_text, crlf)
    print(f"Done. Backup: {backup.name}   (undo: python3 refactor_main_damage.py --revert)")
    print("Tune the push: the default `knockback = 4.0f` in the lambda signature and MobHitLift.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
