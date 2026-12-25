
#!/usr/bin/env python3

from pathlib import Path

AUDIO_DIR = Path(__file__).resolve().parent
BLOCKS_DIR = AUDIO_DIR / "blocks"

MATERIALS = [
    "stone",
    "deepslate",
    "wood",
    "grass",
    "sand",
    "gravel",
    "snow",
    "mud",
    "leaves",
    "plant",
    "clay",
    "glass",
    "cactus",
    "dripstone",
    "amethyst",
    "coral",
    "underwater",
    "wool",
]

SOUND_TYPES = [
    "break",
    "step",
    "place",
]


def main():
    created = 0

    for material in MATERIALS:
        for sound_type in SOUND_TYPES:
            folder = BLOCKS_DIR / material / sound_type

            if not folder.exists():
                folder.mkdir(parents=True, exist_ok=True)
                print(f"[+] Created: {folder.relative_to(AUDIO_DIR)}")
                created += 1

    print(f"\nDone! Created {created} folders.")
    print(f"Audio directory: {BLOCKS_DIR}")


if __name__ == "__main__":
    main()
