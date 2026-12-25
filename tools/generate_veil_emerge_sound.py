#!/usr/bin/env python3
"""Generates emerge.wav: ground impact + cracking stone + a huge scream + echo."""
import math
import random

from generate_veil_sounds import SR, TWO_PI, add, finish, lowpass, noise, save


def emerge():
    dur = 3.6
    n = int(SR * dur)

    # Deep impact.
    impact = []
    phase = 0.0
    for i in range(n):
        t = i / SR
        phase += TWO_PI * (26.0 + 50.0 * math.exp(-t * 7.0)) / SR
        impact.append(math.sin(phase) * math.exp(-t * 2.6) * 1.2)

    # Rock crash and a train of cracks.
    crash = [s * math.exp(-i / SR * 3.2) for i, s in enumerate(lowpass(noise(n), 1100))]
    crack = [0.0] * n
    for _ in range(46):
        start = int(SR * random.uniform(0.0, 1.3))
        length = max(int(SR * random.uniform(0.01, 0.05)), 8)
        amp = random.uniform(0.2, 0.7) * max(1.0 - start / (SR * 1.5), 0.1)
        for k in range(min(length, n - start)):
            crack[start + k] += random.uniform(-1, 1) * amp * math.exp(-k / length * 5.0)

    # The scream: rising FM voice + saw growl underneath.
    s0 = int(SR * 0.35)
    scream = [0.0] * n
    p = mod = g = 0.0
    total = dur - 0.35
    for i in range(n - s0):
        t = i / SR
        u = t / total
        rise = 1.0 - math.exp(-t * 4.5)
        f = 360.0 + 1500.0 * rise + 90.0 * math.sin(TWO_PI * 5.5 * t) * rise
        p += f / SR
        mod += f * 1.41 / SR
        g += 58.0 / SR
        voice = math.sin(TWO_PI * p + 3.0 * rise * math.sin(TWO_PI * mod))
        saw = 2.0 * (g % 1.0) - 1.0
        s = voice * 0.75 + saw * 0.45 * (1.0 - 0.5 * rise)
        s *= 0.75 + 0.25 * math.sin(TWO_PI * 31.0 * t)
        tail = 1.0 if u < 0.55 else max(0.0, 1.0 - (u - 0.55) / 0.45)
        amp = min(t / 0.12, 1.0) * tail ** 0.8
        scream[s0 + i] = (math.tanh(s * 1.8) + random.uniform(-0.12, 0.12)) * amp * 0.9

    dry = add(impact, [s * 0.8 for s in crash], [s * 0.9 for s in crack], scream)

    # Cave echo.
    wet = [0.0] * n
    for delay, gain in ((0.19, 0.42), (0.41, 0.24), (0.67, 0.12)):
        d = int(SR * delay)
        for i in range(n - d):
            wet[i + d] += dry[i] * gain
    return finish(add(dry, lowpass(wet, 2500)), 0.98)


if __name__ == "__main__":
    random.seed(7)
    save("emerge.wav", emerge())
