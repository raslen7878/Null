
#!/usr/bin/env python3

from pathlib import Path
import re
import shutil

ROOT = Path(__file__).resolve().parent
BLOCKS = ROOT / "blocks"


def normalize(value):
    return re.sub(r"[^a-z0-9]+", "_", value.lower()).strip("_")


def add_block():
    print("\n=== ADD NEW BLOCK ===")

    name = input("Block name: ").strip()
    if not name:
        print("[!] Invalid name.")
        return

    block_name = normalize(name)

    if not block_name:
        print("[!] Invalid block name.")
        return

    target = BLOCKS / block_name

    if target.exists():
        print(f"[!] Block already exists: {block_name}")
        return

    # Create directories
    break_dir = target / "break"
    step_dir = target / "step"

    break_dir.mkdir(parents=True)
    step_dir.mkdir(parents=True)

    print(f"\n[+] Created: blocks/{block_name}/")
    print("[+] Created: break/")
    print("[+] Created: step/")

    # Search for matching audio files
    candidates = []

    for file in ROOT.rglob("*"):
        if not file.is_file():
            continue

        if file.suffix.lower() != ".ogg":
            continue

        if target in file.parents:
            continue

        # Match the block name in a path component or filename
        parts = [normalize(part) for part in file.parts]
        name_tokens = normalize(file.stem).split("_")

        block_matches = (
            block_name in parts
            or block_name in name_tokens
        )

        if not block_matches:
            continue

        # Detect audio category
        searchable = [normalize(p) for p in file.parts]
        searchable.append(normalize(file.stem))

        has_break = "break" in searchable
        has_step = "step" in searchable

        if has_break and not has_step:
            destination = break_dir
        elif has_step and not has_break:
            destination = step_dir
        else:
            continue

        candidates.append((file, destination))

    if not candidates:
        print("\n[i] No matching audio files found.")
        return

    print(f"\n=== FOUND {len(candidates)} FILES ===")

    for source, destination in candidates:
        print(f"\n  {source.relative_to(ROOT)}")
        print(f"  -> {destination.relative_to(ROOT)}/")

    answer = input("\nMove these files? (y/n): ").strip().lower()

    if answer != "y":
        print("[i] Operation cancelled.")
        return

    moved = 0
    skipped = 0

    for source, destination in candidates:
        destination_file = destination / source.name

        if destination_file.exists():
            print(f"[!] Already exists: {destination_file.name}")
            skipped += 1
            continue

        shutil.move(str(source), str(destination_file))
        print(f"[+] Moved: {source.name}")
        moved += 1

    print("\n=== SUMMARY ===")
    print(f"Moved:   {moved}")
    print(f"Skipped: {skipped}")


def main():
    while True:
        print("\n" + "=" * 35)
        print("       NULL AUDIO MANAGER")
        print("=" * 35)
        print("1. Add new block")
        print("0. Exit")

        choice = input("\nSelect: ").strip()

        if choice == "1":
            add_block()
        elif choice == "0":
            print("\nGoodbye.")
            break
        else:
            print("[!] Invalid option.")


if __name__ == "__main__":
    main()
