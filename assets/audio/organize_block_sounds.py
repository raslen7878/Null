
#!/usr/bin/env python3

from pathlib import Path
import re
import shutil

AUDIO_DIR = Path(__file__).resolve().parent
BLOCKS_DIR = AUDIO_DIR / "blocks"

# Recognized sound types
SOUND_TYPES = ("step", "break", "place")

# Example: step1.ogg, break2.ogg, place3.ogg
SOUND_PATTERN = re.compile(
    r"^(step|break|place)(?:[_-]?\d+)?$",
    re.IGNORECASE
)


def detect_sound_type(file: Path):
    match = SOUND_PATTERN.match(file.stem)
    return match.group(1).lower() if match else None


def find_material(source: Path):
    # Look for an existing material folder in the path
    for parent in source.parents:
        if (BLOCKS_DIR / parent.name).is_dir():
            return parent.name

    # If the input is a material directory
    if source.is_dir():
        return source.name

    # If the file is directly inside a material directory
    if source.parent.name.lower() not in SOUND_TYPES:
        return source.parent.name

    return source.parent.parent.name


def collect_files(source: Path):
    if source.is_file():
        return [source] if source.suffix.lower() == ".ogg" else []

    if source.is_dir():
        return [
            file for file in source.rglob("*")
            if file.is_file() and file.suffix.lower() == ".ogg"
        ]

    return []


def main():
    raw_path = input("Enter file or folder path: ").strip()
    source = Path(raw_path).expanduser().resolve()

    if not source.exists():
        print("[!] Path does not exist.")
        return

    material = find_material(source)
    files = collect_files(source)

    if not files:
        print("[!] No OGG files found.")
        return

    operations = []

    for file in files:
        sound_type = detect_sound_type(file)

        if sound_type is None:
            print(f"[?] Unknown sound: {file.name}")
            continue

        destination_dir = BLOCKS_DIR / material / sound_type
        destination = destination_dir / file.name

        if destination.exists():
            print(f"[!] Already exists: {destination}")
            continue

        operations.append((file, destination))

    if not operations:
        print("\nNothing to move.")
        return

    print(f"\nMaterial: {material}")
    print(f"Files to move: {len(operations)}\n")

    for src, dst in operations:
        print(f"{src.name}  ->  {dst.relative_to(AUDIO_DIR)}")

    confirm = input("\nMove these files? [y/N]: ").strip().lower()

    if confirm != "y":
        print("Cancelled.")
        return

    moved = 0

    for src, dst in operations:
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), str(dst))
        moved += 1

    print(f"\n[+] Successfully moved {moved} files.")


if __name__ == "__main__":
    main()
