#!/usr/bin/env python3
"""Original synthesized winter cues; no third-party recordings, stdlib only.

Writes mono 48 kHz WAVs into sounds/:
  drawer-jingle.wav   the gift-wrapped cabinet unwrapping: three sleigh-bell
                      shakes under a quick rising glockenspiel run (C6 E6 G6 C7)
"""
import math
import random
import struct
import wave
from pathlib import Path

RATE = 48000
SOUNDS = Path(__file__).resolve().parents[1] / 'sounds'
random.seed(1857)


def note(midi):
    return 440 * 2 ** ((midi - 69) / 12)


def shake(buf, at, gain):
    """A handful of tiny bells struck a few ms apart, with a breath of noise."""
    for _ in range(random.randint(5, 8)):
        start = at + random.uniform(0, 0.025)
        base = random.uniform(3800, 5200)
        decay = random.uniform(0.035, 0.09)
        for i in range(int(0.22 * RATE)):
            t = i / RATE
            v = 0.0
            for ratio, amp in ((1.0, 1.0), (1.58, 0.6), (2.31, 0.35), (3.1, 0.2)):
                v += amp * math.sin(2 * math.pi * base * ratio * t) * math.exp(-t / (decay / ratio ** 0.5))
            k = int(start * RATE) + i
            if k < len(buf):
                buf[k] += gain * v / 6
    for i in range(int(0.03 * RATE)):
        k = int(at * RATE) + i
        if k < len(buf):
            buf[k] += gain * 0.05 * random.uniform(-1, 1) * math.exp(-i / RATE / 0.01)


def glock(buf, at, freq, gain):
    """A glockenspiel bar: fundamental plus its bright 2.76 partial, long ring."""
    for i in range(int(0.9 * RATE)):
        t = i / RATE
        attack = min(1.0, t / 0.002)
        v = math.sin(2 * math.pi * freq * t) * math.exp(-t / 0.45)
        v += 0.35 * math.sin(2 * math.pi * freq * 2.76 * t) * math.exp(-t / 0.12)
        k = int(at * RATE) + i
        if k < len(buf):
            buf[k] += gain * attack * v


def write(name, buf, peak=0.6):
    top = max(abs(x) for x in buf) or 1
    with wave.open(str(SOUNDS / name), 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE)
        w.writeframes(b''.join(struct.pack('<h', int(32767 * peak * x / top)) for x in buf))


if __name__ == '__main__':
    buf = [0.0] * int(1.2 * RATE)
    for i, at in enumerate((0.0, 0.16, 0.32)):
        shake(buf, at, 1.0 - 0.15 * i)
    for i, midi in enumerate((84, 88, 91, 96)):
        glock(buf, 0.06 + 0.075 * i, note(midi), 0.28 + 0.04 * i)
    for i in range(len(buf)):
        t = i / RATE
        if t > 1.0:
            buf[i] *= max(0.0, (1.2 - t) / 0.2)
    write('drawer-jingle.wav', buf)
    print('wrote drawer-jingle.wav')
