#!/usr/bin/env python3
"""Synthesises the Alien_Roots sounds (16-bit mono 44.1 kHz wav, stdlib only)."""
import math
import random
import struct
import wave
from pathlib import Path

SR = 44100
TWO_PI = 2.0 * math.pi
OUT = Path("custom/dimension/TheVeil/sounds")


def noise(n):
    return [random.uniform(-1.0, 1.0) for _ in range(n)]


def lowpass(x, fc):
    a = 1.0 - math.exp(-TWO_PI * fc / SR)
    y = 0.0
    out = []
    for s in x:
        y += a * (s - y)
        out.append(y)
    return out


def bandpass(x, cutoff, q):
    """State-variable filter; cutoff(i) gives the centre frequency in Hz."""
    low = band = 0.0
    out = []
    for i, s in enumerate(x):
        fc = min(cutoff(i), SR / 8.0)
        f = 2.0 * math.sin(math.pi * fc / SR)
        low += f * band
        high = s - low - q * band
        band += f * high
        out.append(band)
    return out


def add(*tracks):
    n = max(len(t) for t in tracks)
    out = [0.0] * n
    for t in tracks:
        for i, s in enumerate(t):
            out[i] += s
    return out


def finish(x, peak, fade=True):
    top = max(abs(s) for s in x) or 1.0
    x = [s * peak / top for s in x]
    if fade:
        k = int(SR * 0.004)
        for i in range(min(k, len(x))):
            w = i / k
            x[i] *= w
            x[-1 - i] *= w
    return x


def save(name, x):
    OUT.mkdir(parents=True, exist_ok=True)
    with wave.open(str(OUT / name), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(SR)
        f.writeframes(b"".join(
            struct.pack("<h", int(max(-1.0, min(1.0, s)) * 32767)) for s in x))
    print("wrote", name)


def step(rush):
    n = int(SR * (0.28 if rush else 0.40))
    f0 = random.uniform(85, 115) if rush else random.uniform(62, 90)
    f1 = f0 * 0.45
    phase = 0.0
    body = []
    for i in range(n):
        t = i / SR
        phase += TWO_PI * (f1 + (f0 - f1) * math.exp(-t * 25.0)) / SR
        body.append(math.sin(phase) * math.exp(-t * (16.0 if rush else 11.0)))
    thud = [s * math.exp(-i / SR * 30.0) * (1.5 if rush else 1.0)
            for i, s in enumerate(lowpass(noise(n), 500 if rush else 350))]
    crunch = [s * math.exp(-i / SR * 55.0) * 0.25
              for i, s in enumerate(lowpass(noise(n), 2400))]
    return finish(add(body, thud, crunch), 0.95 if rush else 0.85)


def growl():
    dur = 1.7
    n = int(SR * dur)
    p1 = p2 = 0.0
    raw = []
    for i in range(n):
        t = i / SR
        lfo = math.sin(TWO_PI * 6.5 * t)
        f = 52.0 + 8.0 * lfo + 10.0 * math.sin(TWO_PI * 0.9 * t)
        p1 += f / SR
        p2 += f * 1.5 / SR
        saw = 0.7 * (2.0 * (p1 % 1.0) - 1.0) + 0.3 * (2.0 * (p2 % 1.0) - 1.0)
        amp = min(t / 0.15, 1.0) * max(min((dur - t) / 0.5, 1.0), 0.0)
        raw.append(math.tanh(saw * (0.75 + 0.25 * lfo) * 2.5) * amp)
    body = lowpass(raw, 650)
    rumble = [s * 0.4 * min(i / (SR * 0.15), 1.0)
              for i, s in enumerate(lowpass(noise(n), 300))]
    return finish(add(body, rumble), 0.9)


def screech():
    dur = 1.3
    n = int(SR * dur)
    phase = mod = 0.0
    out = []
    for i in range(n):
        t = i / SR
        u = t / dur
        f = 700.0 + 1900.0 * math.sin(math.pi * u) ** 0.7
        phase += f / SR
        mod += f * 1.51 / SR
        s = math.sin(TWO_PI * phase + 2.5 * math.sin(TWO_PI * mod))
        s *= 0.7 + 0.3 * math.sin(TWO_PI * 28.0 * t)
        amp = min(t / 0.04, 1.0) * max(1.0 - u, 0.0) ** 0.6
        out.append((s + random.uniform(-0.15, 0.15)) * amp)
    return finish(out, 0.8)


def roots():
    n = int(SR * random.uniform(0.8, 1.1))
    centre = random.uniform(350, 600)
    speed = random.uniform(1.6, 3.0)
    rate = random.uniform(13, 20)
    band = bandpass(noise(n),
                    lambda i: centre * (1.0 + 0.9 * math.sin(TWO_PI * speed * i / SR)),
                    0.08)
    out = []
    for i, s in enumerate(band):
        t = i / SR
        pulse = max(0.0, math.sin(TWO_PI * (rate + 6.0 * t) * t)) ** 3
        out.append(s * (0.25 + 0.75 * pulse) * math.sin(math.pi * i / n) ** 0.5)
    return finish(out, 0.6)


def whisper():
    length = int(SR * 8.0)
    xfade = int(SR * 0.5)
    base = lowpass(noise(length + xfade), 3500)
    band = bandpass(base, lambda i: 1200.0 + 700.0 * math.sin(TWO_PI * 0.31 * i / SR)
                    + 400.0 * math.sin(TWO_PI * 0.83 * i / SR + 1.0), 0.5)
    y = []
    for i, s in enumerate(band):
        t = i / SR
        am = 0.55 + 0.45 * math.sin(TWO_PI * 0.25 * t) * math.sin(TWO_PI * 0.17 * t + 2.0)
        y.append(s * max(am, 0.0))
    out = y[:length]
    for i in range(xfade):  # make the loop seamless
        w = i / xfade
        out[i] = y[i] * math.sin(math.pi / 2 * w) + y[length + i] * math.cos(math.pi / 2 * w)
    return finish(out, 0.45, fade=False)


def thump():
    n = int(SR * 1.2)
    phase = 0.0
    body = []
    for i in range(n):
        t = i / SR
        phase += TWO_PI * (28.0 + 35.0 * math.exp(-t * 9.0)) / SR
        body.append(math.sin(phase) * math.exp(-t * 3.2))
    click = [s * math.exp(-i / SR * 40.0) * 0.5 for i, s in enumerate(lowpass(noise(n), 250))]
    return finish(add(body, click), 0.95)


def main():
    random.seed(2026)
    for i in range(1, 5):
        save(f"step{i}.wav", step(False))
    for i in range(1, 3):
        save(f"step_rush{i}.wav", step(True))
    save("growl.wav", growl())
    save("screech.wav", screech())
    for i in range(1, 4):
        save(f"roots{i}.wav", roots())
    save("whisper.wav", whisper())
    save("thump.wav", thump())
    print("Done ->", OUT)


if __name__ == "__main__":
    main()
