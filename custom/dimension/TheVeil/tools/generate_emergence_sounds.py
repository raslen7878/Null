#!/usr/bin/env python3
"""Generate the standalone creature emergence scream and block-break sounds."""

from __future__ import annotations

import argparse
import math
import random
import wave
from pathlib import Path

RATE = 44_100


def write_wave(path: Path, samples: list[float]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as output:
        output.setnchannels(1)
        output.setsampwidth(2)
        output.setframerate(RATE)
        pcm = bytearray()
        for sample in samples:
            value = max(-1.0, min(1.0, sample))
            pcm.extend(int(value * 32767.0).to_bytes(
                2, byteorder="little", signed=True))
        output.writeframes(pcm)


def make_scream() -> list[float]:
    randomizer = random.Random(0xA11E)
    duration = 3.2
    result = []
    noise = 0.0
    for frame in range(int(RATE * duration)):
        time = frame / RATE
        progress = time / duration
        attack = min(1.0, time / 0.10)
        release = min(1.0, (duration - time) / 0.62)
        swell = 0.65 + 0.35 * math.sin(math.pi * min(progress, 1.0))
        envelope = max(0.0, attack * release * swell)
        pitch = 92.0 - 43.0 * progress + 12.0 * math.sin(time * 2.4)
        phase = 2.0 * math.pi * pitch * time
        noise += 0.035 * (randomizer.uniform(-1.0, 1.0) - noise)
        vocal = (
            0.48 * math.sin(phase)
            + 0.25 * math.sin(phase * 2.03 + 0.4)
            + 0.16 * math.sin(phase * 3.97 + 1.1)
            + 0.10 * math.sin(phase * 6.1)
            + noise
        )
        rasp = 0.78 + 0.22 * math.sin(2.0 * math.pi * 8.0 * time)
        result.append(envelope * rasp * vocal * 0.82)
    return result


def make_break() -> list[float]:
    randomizer = random.Random(0xB10C)
    duration = 1.65
    result = []
    noise = 0.0
    for frame in range(int(RATE * duration)):
        time = frame / RATE
        crack = 0.0
        for impact_time, strength in ((0.0, 1.0), (0.18, 0.55), (0.43, 0.30)):
            local = time - impact_time
            if local >= 0.0:
                crack += strength * math.exp(-local * 27.0) * math.sin(
                    2.0 * math.pi * (82.0 - 35.0 * local) * local)

        noise += 0.16 * (randomizer.uniform(-1.0, 1.0) - noise)
        debris_envelope = math.exp(-time * 4.3) * min(1.0, time * 90.0)
        result.append(0.72 * crack + 0.58 * noise * debris_envelope)
    return result


def main() -> None:
    default_output = Path(__file__).resolve().parents[1] / "sounds"
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=default_output)
    args = parser.parse_args()

    write_wave(args.output_dir / "emergence_scream.wav", make_scream())
    write_wave(args.output_dir / "emergence_break.wav", make_break())
    print(f"Generated emergence sounds in {args.output_dir}")


if __name__ == "__main__":
    main()
