#!/usr/bin/env python3
"""mcassets.py - search the Minecraft assets folder and copy what you pick into your project.

Examples (run it from the project root, the folder that contains assets/):

    python3 mcassets.py 'fenc*'                 # textures AND sounds whose name starts with fenc
    python3 mcassets.py fence gate -t texture   # names that contain "fence" or "gate"
    python3 mcassets.py '*door*' -t sound       # sounds
    python3 mcassets.py '*plank*' -k block      # textures, only from textures/block
    python3 mcassets.py 'oak_*' -x '*sign*'     # everything oak_*, without the signs
    python3 mcassets.py                          # no arguments: it asks you what to look for

In zsh a * must be quoted ('fenc*'), or use:  alias mc='noglob python3 ~/mcassets.py'

How a pattern works
  * with * ? [ ]  -> shell style match on the whole file name (without .png / .ogg), also on every
                     folder name below the category:  fenc*  finds fence_gate.png and
                     sounds/block/fence_gate/open1.ogg
  * without them  -> the name just has to CONTAIN the text:  fence  finds oak_fence_gate.png
  * a pattern with / matches the path:  block/*door*
  * several patterns = any of them; -x removes results.

It shows what it found (with the folder each file goes to, its size and whether you already have
it), then asks. Nothing is copied before you answer.
"""
import argparse
import fnmatch
import functools
import json
import os
import re
import shutil
import struct
import sys
import time
from pathlib import Path

# ----------------------------------------------------------------------------- settings
DEFAULT_ASSETS = "/home/null/Documents/minecraft-assets-26.3/assets/minecraft"

# textures/<category>/...  ->  assets/textures/<folder>/...   (other categories keep their name)
# Where the Minecraft launcher keeps its files. Sounds live in <MC_HOME>/assets/objects (see load_sound_library).
MC_HOME = "~/.minecraft"

TEXTURE_FOLDERS = {"block": "blocks", "item": "items"}
TEXTURES_DIR = "assets/textures"
AUDIO_DIR = "assets/audio"
MAX_SHOWN = 300

USE_COLOR = sys.stdout.isatty() and os.environ.get("NO_COLOR") is None


def color(text, code):
    return f"\033[{code}m{text}\033[0m" if USE_COLOR else text


GREEN = lambda t: color(t, "32")
YELLOW = lambda t: color(t, "33")
DIM = lambda t: color(t, "2")
BOLD = lambda t: color(t, "1")
RED = lambda t: color(t, "31")


# ----------------------------------------------------------------------------- matching
def has_wildcard(pattern):
    return any(c in pattern for c in "*?[")


def name_matches(pattern, text):
    """text and pattern are lower case. No wildcard = contains."""
    if has_wildcard(pattern):
        return fnmatch.fnmatchcase(text, pattern)
    return pattern in text


def path_matches(pattern, rel_no_ext):
    """rel_no_ext: path under the category folder, without extension, e.g. 'fence_gate/open1'."""
    pattern = pattern.lower().strip("/")
    text = rel_no_ext.lower()
    if "/" in pattern:
        return name_matches(pattern, text)
    return any(name_matches(pattern, part) for part in text.split("/"))


def any_match(patterns, rel_no_ext):
    return any(path_matches(p, rel_no_ext) for p in patterns)


# ----------------------------------------------------------------------------- files
def png_size(path):
    try:
        with open(path, "rb") as f:
            head = f.read(24)
        if head[:8] == b"\x89PNG\r\n\x1a\n" and head[12:16] == b"IHDR":
            return struct.unpack(">II", head[16:24])
    except OSError:
        pass
    return None


def same_file(a, b):
    try:
        if a.stat().st_size != b.stat().st_size:
            return False
        with open(a, "rb") as fa, open(b, "rb") as fb:
            while True:
                ca, cb = fa.read(65536), fb.read(65536)
                if ca != cb:
                    return False
                if not ca:
                    return True
    except OSError:
        return False


class Item:
    """One file to copy (and the .mcmeta that belongs to it)."""

    def __init__(self, kind, source, rel, dest, label, via=None, extras=()):
        self.kind = kind            # 'texture' or 'sound'
        self.source = source        # absolute Path
        self.rel = rel              # shown name, e.g. block/oak_fence.png
        self.dest = dest            # absolute Path
        self.label = label          # category (block, item, ...) or sound group
        self.via = via              # sound event that led to the file
        self.extras = list(extras)  # [(source, dest)] companions
        self.size = png_size(source) if kind == "texture" else None
        if dest.exists():
            self.status = "same" if same_file(source, dest) else "diff"
        else:
            self.status = "new"


# ----------------------------------------------------------------------------- textures
def find_textures(assets, patterns, excludes, categories, project):
    root = assets / "textures"
    found = []
    if not root.is_dir():
        print(RED(f"No textures folder in {assets}"))
        return found
    for path in sorted(root.rglob("*.png")):
        rel = path.relative_to(root).as_posix()
        category, _, below = rel.partition("/")
        if not below:
            category, below = "", rel
        if categories and category not in categories:
            continue
        below_no_ext = below[:-4]
        if not any_match(patterns, below_no_ext):
            continue
        if excludes and any_match(excludes, below_no_ext):
            continue
        folder = TEXTURE_FOLDERS.get(category, category)
        dest = project / TEXTURES_DIR / folder / below
        extras = []
        meta = path.with_name(path.name + ".mcmeta")
        if meta.exists():
            extras.append((meta, dest.with_name(dest.name + ".mcmeta")))
        found.append(Item("texture", path, rel, dest, category or "textures", extras=extras))
    return found


# ----------------------------------------------------------------------------- sounds
def sound_destination(rel):
    """rel = path under assets/.../sounds, e.g. 'block/wooden_door/open1.ogg'.
    Same layout as SoundManager.cpp expects: blocks/<group>/<action>/<action><n>.ogg"""
    parts = rel.split("/")
    name = parts[-1]
    if parts[0] == "block" and len(parts) >= 3:
        action = re.sub(r"\d+$", "", name[:-4]) or name[:-4]
        return f"blocks/{parts[1]}/{action}/{name}"
    if parts[0] in ("mob", "entity") and len(parts) >= 3:
        return "entities/" + "/".join(parts[1:])
    return rel


@functools.lru_cache(maxsize=None)
def find_index(index_arg):
    """The launcher's asset index (.minecraft/assets/indexes/<id>.json). Newest one unless --index/MC_INDEX says."""
    choice = index_arg or os.environ.get("MC_INDEX")
    indexes = Path(MC_HOME).expanduser() / "assets" / "indexes"
    if choice:
        path = Path(choice).expanduser()
        if path.is_file():
            return path
        path = indexes / (choice if choice.endswith(".json") else choice + ".json")
        return path if path.is_file() else None
    files = sorted(indexes.glob("*.json"), key=lambda f: f.stat().st_mtime, reverse=True) if indexes.is_dir() else []
    return files[0] if files else None


@functools.lru_cache(maxsize=None)
def load_index_objects(index_arg):
    """'minecraft/sounds/block/x.ogg' -> the real (hash named) file in the launcher's objects folder."""
    index = find_index(index_arg)
    if not index:
        return {}
    objects = index.parent.parent / "objects"
    try:
        data = json.loads(index.read_text(encoding="utf-8")).get("objects", {})
    except (OSError, ValueError):
        return {}
    found = {}
    for key, info in data.items():
        digest = info.get("hash", "")
        real = objects / digest[:2] / digest
        if digest and real.exists():
            found[key] = real
    return found


def load_sound_library(assets, index_arg):
    """'block/wooden_door/open1.ogg' -> real file.
    The extracted assets/minecraft folder usually has NO .ogg files: the game downloads sounds as hash named
    files into ~/.minecraft/assets/objects. So we take them from the folder if present, and from the index."""
    library = {}
    root = assets / "sounds"
    if root.is_dir():
        for path in root.rglob("*.ogg"):
            library[path.relative_to(root).as_posix()] = path
    prefix = "minecraft/sounds/"
    for key, real in load_index_objects(index_arg).items():
        if key.startswith(prefix) and key.endswith(".ogg"):
            library.setdefault(key[len(prefix):], real)
    return library


def load_sound_events(assets, index_arg):
    path = assets / "sounds.json"
    if not path.exists():
        path = load_index_objects(index_arg).get("minecraft/sounds.json", path)
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        print(YELLOW("sounds.json could not be read; only file names are searched."))
        return {}


def event_files(entry, library):
    """Sound files (keys of library) an event plays (type 'event' entries point to another event: skipped)."""
    files = []
    for sound in entry.get("sounds", []):
        if isinstance(sound, dict):
            if sound.get("type", "sound") != "sound":
                continue
            name = sound.get("name", "")
        else:
            name = str(sound)
        name = name.split(":", 1)[-1]
        if name + ".ogg" in library:
            files.append(name + ".ogg")
    return files


def find_sounds(assets, patterns, excludes, use_events, project, forced_dest, index_arg=None):
    library = load_sound_library(assets, index_arg)
    found = {}
    if not library:
        print(RED("No sound files found."))
        print(f"  Not in {assets / 'sounds'} and not in the launcher assets ({Path(MC_HOME).expanduser() / 'assets'}).")
        print("  Start that Minecraft version once so it downloads its sounds, or pass --index PATH_TO_INDEX.json")
        return []

    def add(rel, via=None):
        if rel in found:
            if via and not found[rel].via:
                found[rel].via = via
            return
        if excludes and any_match(excludes, rel[:-4]):
            return
        if forced_dest:
            dest = project / AUDIO_DIR / forced_dest / Path(rel).name
        else:
            dest = project / AUDIO_DIR / sound_destination(rel)
        group = rel.split("/")[0]
        found[rel] = Item("sound", library[rel], rel, dest, group, via=via)

    for rel in sorted(library):
        below = rel.partition("/")[2] or rel
        if any_match(patterns, below[:-4]):
            add(rel)
    if use_events:
        for event, entry in sorted(load_sound_events(assets, index_arg).items()):
            segments = event.lower().split(".")
            if any(name_matches(p.lower(), event.lower()) or any(name_matches(p.lower(), s) for s in segments)
                   for p in patterns if "/" not in p):
                if excludes and any(name_matches(x.lower(), event.lower()) for x in excludes):
                    continue
                for rel in event_files(entry, library):
                    add(rel, via=event)
    return list(found.values())


# ----------------------------------------------------------------------------- showing
STATUS_TEXT = {"new": GREEN("new"), "same": DIM("already there"), "diff": YELLOW("exists, different")}


def extra_text(item):
    """(plain text, colored text) for the size column."""
    plain = ""
    if item.size:
        w, h = item.size
        plain = f"{w}x{h}" + (" (strip?)" if w != h else "")
        text = YELLOW(plain) if (w != h or w != 16) else plain
    else:
        text = ""
    if item.extras:
        plain += " +mcmeta"
        text += " +mcmeta"
    return plain, text


def show(items, project, first_number=1):
    if not items:
        return
    name_width = min(max(len(i.rel) for i in items), 58)
    extra_width = max(len(extra_text(i)[0]) for i in items)
    for index, item in enumerate(items, first_number):
        plain, text = extra_text(item)
        where = item.dest.relative_to(project).as_posix()
        via = f"   {DIM('via ' + item.via)}" if item.via else ""
        print(f"  {index:>3}  {item.rel:<{name_width}}  {text}{' ' * (extra_width - len(plain))}  "
              f"-> {where}  [{STATUS_TEXT[item.status]}]{via}")


def summary(items):
    counts = {"new": 0, "same": 0, "diff": 0}
    for item in items:
        counts[item.status] += 1
    return (f"{GREEN(str(counts['new']) + ' new')}, {YELLOW(str(counts['diff']) + ' different')}, "
            f"{DIM(str(counts['same']) + ' already there')}")


# ----------------------------------------------------------------------------- asking
def parse_selection(text, count):
    """'1,3-5' -> {1,3,4,5};  '-2,7' (or 'all but 2,7') -> everything except 2 and 7."""
    text = text.strip().lower().replace("all but", "-").replace("except", "-")
    exclude = text.startswith("-")
    text = text.lstrip("-").strip()
    chosen = set()
    for part in re.split(r"[,\s]+", text):
        if not part:
            continue
        m = re.fullmatch(r"(\d+)(?:-(\d+))?", part)
        if not m:
            raise ValueError(part)
        a = int(m.group(1))
        b = int(m.group(2) or a)
        if a < 1 or b > count or a > b:
            raise ValueError(part)
        chosen.update(range(a, b + 1))
    everything = set(range(1, count + 1))
    return everything - chosen if exclude else chosen


def ask_selection(items):
    print()
    print("Copy these? Enter / y = all of them,  n = nothing,")
    print("  1,3-5 = only these numbers,  -2,7 = all except 2 and 7")
    while True:
        try:
            answer = input("> ").strip().lower()
        except EOFError:
            return []
        if answer in ("", "y", "yes", "a", "all"):
            return list(items)
        if answer in ("n", "no", "q", "quit"):
            return []
        try:
            chosen = parse_selection(answer, len(items))
        except ValueError as error:
            print(f"  I did not understand '{error}'. Examples: 1,3-5   -2,7   y   n")
            continue
        return [item for index, item in enumerate(items, 1) if index in chosen]


def ask_conflicts(items, project):
    """Different files that already exist: overwrite, skip or keep both."""
    clashes = [i for i in items if i.status == "diff"]
    if not clashes:
        return "overwrite"
    print(f"\n{YELLOW(str(len(clashes)) + ' file(s) already exist with different content:')}")
    for item in clashes[:12]:
        print("   " + item.dest.relative_to(project).as_posix())
    if len(clashes) > 12:
        print(f"   ... and {len(clashes) - 12} more")
    while True:
        answer = input("[o]verwrite them / [s]kip them / [k]eep both (new one gets _new)  > ").strip().lower()
        if answer in ("o", "s", "k"):
            return {"o": "overwrite", "s": "skip", "k": "keep"}[answer]


# ----------------------------------------------------------------------------- copying
def copy_items(items, policy, project, dry_run):
    done = skipped = 0
    log_lines = []
    for item in items:
        pairs = [(item.source, item.dest)] + item.extras
        if item.status == "same":
            skipped += 1
            continue
        if item.status == "diff":
            if policy == "skip":
                skipped += 1
                continue
            if policy == "keep":
                new_dest = item.dest.with_name(item.dest.stem + "_new" + item.dest.suffix)
                pairs = [(item.source, new_dest)]
        for source, dest in pairs:
            if dry_run:
                print(f"  would copy {dest.relative_to(project).as_posix()}")
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, dest)
            log_lines.append(f"{time.strftime('%Y-%m-%d %H:%M:%S')}\t{source}\t{dest}")
        done += 1
    if log_lines:
        log = project / "assets" / ".mcassets_import.log"
        log.parent.mkdir(parents=True, exist_ok=True)
        with open(log, "a", encoding="utf-8") as f:
            f.write("\n".join(log_lines) + "\n")
    return done, skipped


def check_folders(items, project, assume_yes):
    """Warns when a destination folder does not exist yet (a typo would silently make a new one)."""
    new_folders = sorted({i.dest.parent for i in items if not i.dest.parent.exists()})
    if not new_folders:
        return True
    top = {}
    for folder in new_folders:
        parent = folder
        while not parent.parent.exists() and parent.parent != parent:
            parent = parent.parent
        top[parent] = top.get(parent, 0) + 1
    print(f"\n{YELLOW('These folders do not exist in the project yet and will be created:')}")
    for folder in sorted(top):
        print("   " + folder.relative_to(project).as_posix())
    if assume_yes:
        return True
    return input("OK? [Y/n] > ").strip().lower() in ("", "y", "yes")


# ----------------------------------------------------------------------------- main
def run_search(args, assets, project, patterns):
    excludes = args.exclude or []
    items = []
    if args.type in ("texture", "all"):
        categories = set(c.strip() for k in (args.kind or []) for c in k.split(",") if c.strip())
        items += find_textures(assets, patterns, excludes, categories, project)
    if args.type in ("sound", "all"):
        items += find_sounds(assets, patterns, excludes, not args.no_events, project, args.dest if args.type == "sound" else None, args.index)
    if args.dest and args.type == "texture":
        for item in items:
            item.dest = project / TEXTURES_DIR / args.dest / item.source.name
            item.extras = [(s, item.dest.with_name(item.dest.name + ".mcmeta")) for s, _ in item.extras]
            item.status = ("same" if same_file(item.source, item.dest) else "diff") if item.dest.exists() else "new"

    textures = [i for i in items if i.kind == "texture"]
    sounds = [i for i in items if i.kind == "sound"]
    if not items:
        print(YELLOW("Nothing found for: ") + " ".join(patterns))
        print(DIM("Tip: write only part of the name (fence), or use *  (*fence*). Try -t sound / -t texture."))
        return
    if len(items) > MAX_SHOWN and not args.yes:
        print(YELLOW(f"{len(items)} results - that is a lot. Narrow it with -k block / -t texture / -x '*sign*'."))
        if input(f"Show all {len(items)} anyway? [y/N] > ").strip().lower() not in ("y", "yes"):
            return

    ordered = []
    if textures:
        print(BOLD(f"\nTEXTURES ({len(textures)})"))
        show(textures, project)
        ordered += textures
    if sounds:
        print(BOLD(f"\nSOUNDS ({len(sounds)})"))
        # numbers continue after the textures so one answer can pick from both lists
        show(sounds, project, len(textures) + 1)
        ordered += sounds
    print(f"\n{len(ordered)} files: {summary(ordered)}")

    if args.dry_run:
        copy_items([i for i in ordered if i.status != "same"], "overwrite", project, True)
        return
    if args.yes:
        chosen = ordered
    else:
        chosen = ask_selection(ordered)
    if not chosen:
        print("Nothing copied.")
        return
    policy = "overwrite" if args.overwrite else ("skip" if args.skip_existing else ask_conflicts(chosen, project))
    if not check_folders([i for i in chosen if i.status != "same"], project, args.yes):
        print("Nothing copied.")
        return
    done, skipped = copy_items(chosen, policy, project, False)
    print(f"\n{GREEN('Copied ' + str(done) + ' file(s)')}" + (f", skipped {skipped}" if skipped else "") + ".")
    sizes = [i for i in chosen if i.size and i.size[0] != 16 and i.status != "same"]
    if sizes:
        print(YELLOW("Not 16x16 (the block atlas expects 16x16 tiles; animated ones are tall strips):"))
        for item in sizes[:10]:
            print(f"   {item.rel}  {item.size[0]}x{item.size[1]}")
    print(DIM("Log: assets/.mcassets_import.log"))


def main():
    parser = argparse.ArgumentParser(description="Search the Minecraft assets and copy files into the project.",
                                     formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    parser.add_argument("patterns", nargs="*", help="names to look for (fenc*, *gate*, fence ...)")
    parser.add_argument("-t", "--type", choices=["texture", "sound", "all"], default="all")
    parser.add_argument("-k", "--kind", action="append", help="texture category: block, item, entity, gui, particle ... (comma separated)")
    parser.add_argument("-x", "--exclude", action="append", help="leave out names matching this (repeatable)")
    parser.add_argument("--assets", help="the assets/minecraft folder (default: $MC_ASSETS or the built-in path)")
    parser.add_argument("--project", default=".", help="project root (default: current folder)")
    parser.add_argument("--dest", help="put everything in this folder under assets/textures (or assets/audio with -t sound)")
    parser.add_argument("--index", help="launcher asset index for the sounds (a .json path or an id like 17); default: newest in ~/.minecraft/assets/indexes")
    parser.add_argument("--no-events", action="store_true", help="do not search sounds.json event names")
    parser.add_argument("-y", "--yes", action="store_true", help="copy everything found without asking")
    parser.add_argument("--overwrite", action="store_true", help="replace files that exist with different content")
    parser.add_argument("--skip-existing", action="store_true", help="never touch files that already exist")
    parser.add_argument("-n", "--dry-run", action="store_true", help="only show what would be copied")
    args = parser.parse_args()

    assets = Path(args.assets or os.environ.get("MC_ASSETS") or DEFAULT_ASSETS).expanduser()
    project = Path(args.project).resolve()
    if not (assets / "textures").is_dir() and not (assets / "sounds").is_dir():
        sys.exit(f"{assets} does not look like assets/minecraft (no textures or sounds folder).\n"
                 f"Give the path with --assets or set MC_ASSETS.")
    if not (project / "assets").is_dir():
        sys.exit(f"{project} has no assets/ folder. Run it from the project root or use --project.")
    if args.dest and args.type == "all":
        sys.exit("--dest needs -t texture or -t sound (they have different folders).")

    patterns = args.patterns
    if not patterns:
        if not sys.stdin.isatty():
            parser.error("give at least one name to look for")
        while True:
            text = input(BOLD("Look for (names, * allowed; empty = quit) > ")).strip()
            if not text:
                return
            kind = input("Type: [t]exture / [s]ound / [a]ll (Enter = all) > ").strip().lower()
            args.type = {"t": "texture", "s": "sound"}.get(kind, "all")
            run_search(args, assets, project, text.split())
            print()
    else:
        run_search(args, assets, project, patterns)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nCancelled.")
