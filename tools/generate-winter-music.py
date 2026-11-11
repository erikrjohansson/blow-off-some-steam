#!/usr/bin/env python3
"""Synthwave Jingle Bells for the Winter Fly Hunt (draft).

Original synthesis, no samples. Jingle Bells (Pierpont, 1857) is public domain.

The round music IS the 40 s round: 120 BPM, 20 bars, starting on GO.
  bar   0     ( 0- 2 s) intro: drums, pulsing bass, arp, a snare pickup
  bars  1-8   ( 2-18 s) chorus, first half
  bars  9-16  (18-34 s) chorus, second half, lead doubled an octave up
  bars 15-19  (30-40 s) last ten seconds: sleigh bells in 16ths, four-on-the-floor
  bars 17-19  (34-40 s) tag "one horse open sleigh" twice, snare roll
  40.0 s                final hit on the buzzer, which tape-stops down (bullet time)

Needs numpy (python-numpy). Writes into tools/out (not packaged):
  winter-round.wav     the 40 s round + final hit and tape stop
  winter-briefing.wav  8 s seamless loop of sleigh bells + pad for the briefing card
  preview.wav          briefing -> real countdown beeps -> round -> slowmo, for listening
  preview-gunfire.wav  same with Glock shots and splats, to judge the mix

The plugin ships them encoded (the worker plays music through a MediaPlayer, and
the briefing loop as a gapless SoundEffect):
  ffmpeg -i out/winter-round.wav -c:a libmp3lame -b:a 192k ../sounds/winter-round.mp3
  ffmpeg -i out/winter-briefing.wav -ac 1 -ar 32000 -c:a pcm_s16le ../sounds/winter-briefing.wav
"""
import math
import random
import wave
from pathlib import Path

import numpy as np

SR = 48000
BPM = 120
BEAT = 60 / BPM
BAR = 4 * BEAT
HERE = Path(__file__).resolve().parent
OUT = HERE / 'out'
SOUNDS = Path.home() / 'Work/Projects/omarchy-plugins/blow-off-some-steam/sounds'
rng = np.random.default_rng(1857)
random.seed(1857)


def hz(midi):
    return 440.0 * 2 ** ((midi - 69) / 12)


def name(n):
    """'C4' -> midi."""
    steps = {'C': 0, 'D': 2, 'E': 4, 'F': 5, 'G': 7, 'A': 9, 'B': 11}
    s = steps[n[0]]
    i = 1
    if n[i] == '#':
        s += 1; i += 1
    elif n[i] == 'b':
        s -= 1; i += 1
    return 12 * (int(n[i:]) + 1) + s


def track(seconds):
    return np.zeros((2, int(seconds * SR)), dtype=np.float32)


def add(bus, sig, at, pan=0.0, gain=1.0):
    """Mix mono or stereo `sig` into stereo `bus` at time `at` (s), equal-power pan."""
    start = int(round(at * SR))
    if sig.ndim == 1:
        a = (pan + 1) * math.pi / 4
        sig = np.vstack([sig * math.cos(a), sig * math.sin(a)]) * math.sqrt(2)
    if start < 0:
        sig, start = sig[:, -start:], 0
    end = min(bus.shape[1], start + sig.shape[1])
    if end <= start:
        return
    bus[:, start:end] += gain * sig[:, :end - start]


# ---------------------------------------------------------------- oscillators

def additive(freq, cutoff, shape='saw', res=0.0, phase=0.0):
    """Band-limited saw/square from harmonics, each weighted by a 3-pole lowpass
    (with optional resonant bump) at a time-varying cutoff. freq/cutoff: arrays."""
    n = len(freq)
    ph = 2 * np.pi * np.cumsum(freq) / SR + phase
    out = np.zeros(n, dtype=np.float32)
    fmin = float(freq.min())
    kmax = int(min(SR * 0.45, float(cutoff.max()) * 4) / fmin)
    for k in range(1, max(2, kmax + 1)):
        if shape == 'square' and k % 2 == 0:
            continue
        x = k * freq / cutoff
        g = 1 / np.sqrt(1 + x ** 6)
        if res:
            g = g + res * np.exp(-((x - 1) / 0.18) ** 2)
        g = g * (k * freq < SR * 0.45)
        out += (g / k * np.sin(k * ph)).astype(np.float32)
    return out


def env_adsr(n, a, d, s, r, hold):
    """Attack/decay/sustain for `hold` seconds, then release; length n samples."""
    t = np.arange(n) / SR
    e = np.where(t < a, t / max(a, 1e-4), s + (1 - s) * np.exp(-(t - a) / max(d, 1e-4)))
    rel = np.clip((t - hold) / max(r, 1e-4), 0, None)
    e = e * np.where(t > hold, np.exp(-rel * 4.6), 1)
    return e.astype(np.float32)


def detuned(f0, n, cutoff, cents=(-9, 0, 9), shape='saw', res=0.0, vib=None):
    """Several slightly detuned voices; returns (left, right)."""
    left = np.zeros(n, np.float32)
    right = np.zeros(n, np.float32)
    for i, c in enumerate(cents):
        f = np.full(n, f0 * 2 ** (c / 1200), np.float32)
        if vib is not None:
            f = f * vib
        v = additive(f, cutoff, shape, res, phase=rng.uniform(0, 2 * np.pi))
        p = (i / max(1, len(cents) - 1)) * 2 - 1 if len(cents) > 1 else 0
        left += v * (1 - 0.5 * p)
        right += v * (1 + 0.5 * p)
    return np.vstack([left, right]) / len(cents)


# ---------------------------------------------------------------- effects

def fft_band(x, lo=0, hi=None):
    n = len(x)
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(n, 1 / SR)
    g = np.ones_like(f)
    if lo:
        g *= 1 / np.sqrt(1 + (lo / np.maximum(f, 1)) ** 4)
    if hi:
        g *= 1 / np.sqrt(1 + (f / hi) ** 4)
    return np.fft.irfft(X * g, n).astype(np.float32)


def convolve(x, ir):
    n = x.shape[-1] + ir.shape[-1] - 1
    size = 1 << (n - 1).bit_length()
    return np.fft.irfft(np.fft.rfft(x, size) * np.fft.rfft(ir, size), size)[..., :n].astype(np.float32)


def reverb_ir(seconds=2.6, predelay=0.025, bright=6500, dense=False):
    n = int(seconds * SR)
    t = np.arange(n) / SR
    ir = np.zeros((2, n + int(predelay * SR)), np.float32)
    for ch in range(2):
        noise = rng.standard_normal(n).astype(np.float32)
        noise = fft_band(noise, 200, bright)
        ir[ch, int(predelay * SR):] = noise * np.exp(-6.9 * t / seconds)
    ir /= np.sqrt((ir ** 2).sum(axis=1, keepdims=True))
    return ir


def reverb(bus, ir):
    wet = np.vstack([convolve(bus[0], ir[0]), convolve(bus[1], ir[1])])
    return wet[:, :bus.shape[1]]


def pingpong(bus, delay, feedback=0.38, taps=5, tone=4000):
    out = np.zeros_like(bus)
    d = int(delay * SR)
    src = bus.copy()
    for i in range(1, taps + 1):
        src = np.vstack([fft_band(src[1], 150, tone), fft_band(src[0], 150, tone)]) * feedback
        out[:, d * i:] += src[:, :bus.shape[1] - d * i]
    return out


# ---------------------------------------------------------------- instruments

def kick(gain=1.0):
    n = int(0.45 * SR)
    t = np.arange(n) / SR
    f = 45 + 120 * np.exp(-t / 0.035)
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.22)
    click = fft_band(rng.standard_normal(n).astype(np.float32), 1500, 7000) * np.exp(-t / 0.004) * 0.3
    return (np.tanh(1.6 * body) + click).astype(np.float32) * gain


SNARE_IR = None


def snare(gain=1.0):
    """80s gated-reverb snare: noise + tone through a dense room, chopped off."""
    global SNARE_IR
    if SNARE_IR is None:
        SNARE_IR = reverb_ir(0.9, 0.004, 9000)
    n = int(0.5 * SR)
    t = np.arange(n) / SR
    noise = fft_band(rng.standard_normal(n).astype(np.float32), 900, 9000) * np.exp(-t / 0.07)
    tone = np.sin(2 * np.pi * 185 * t) * np.exp(-t / 0.05) * 0.8
    dry = (noise + tone).astype(np.float32)
    room = np.vstack([convolve(dry, SNARE_IR[0])[:n], convolve(dry, SNARE_IR[1])[:n]]) * 2.2
    gate = np.clip(1 - (t - 0.24) / 0.03, 0, 1).astype(np.float32)
    return (np.vstack([dry, dry]) * 0.8 + room) * gate * gain


def hat(open_=False, gain=1.0):
    n = int((0.3 if open_ else 0.06) * SR)
    t = np.arange(n) / SR
    x = fft_band(rng.standard_normal(n).astype(np.float32), 7000)
    return (x * np.exp(-t / (0.11 if open_ else 0.014))).astype(np.float32) * gain


def crash(gain=1.0):
    n = int(3.0 * SR)
    t = np.arange(n) / SR
    x = np.vstack([fft_band(rng.standard_normal(n).astype(np.float32), 3500, 14000) for _ in range(2)])
    return (x * np.exp(-t / 0.9)).astype(np.float32) * gain


def sleigh_shake(gain=1.0):
    """One shake: a handful of tiny bells struck a few ms apart."""
    n = int(0.22 * SR)
    out = np.zeros((2, n), np.float32)
    t = np.arange(n) / SR
    for _ in range(random.randint(5, 8)):
        off = random.uniform(0, 0.025)
        dec = random.uniform(0.035, 0.09)
        tt = t - off
        m = tt >= 0
        bell = np.zeros(n, np.float32)
        base = random.uniform(3800, 5200)
        for ratio, amp in ((1.0, 1.0), (1.58, 0.6), (2.31, 0.35), (3.1, 0.2)):
            bell += amp * np.sin(2 * np.pi * base * ratio * tt) * np.exp(-np.maximum(tt, 0) / (dec / ratio ** 0.5))
        bell *= m
        p = random.uniform(-0.6, 0.6)
        out[0] += bell * (1 - p) * 0.5
        out[1] += bell * (1 + p) * 0.5
    noise = fft_band(rng.standard_normal(n).astype(np.float32), 6000) * np.exp(-t / 0.02) * 0.25
    out += noise
    return out * gain / 4


def bass_note(midi, length, gain=1.0):
    n = int((length + 0.05) * SR)
    t = np.arange(n) / SR
    cut = (250 + 1100 * np.exp(-t / 0.07)).astype(np.float32)
    f = np.full(n, hz(midi), np.float32)
    v = additive(f, cut, 'saw', res=0.5) + 0.5 * np.sin(2 * np.pi * np.cumsum(f) / SR).astype(np.float32)
    return v * env_adsr(n, 0.003, 0.12, 0.55, 0.03, length) * gain


def pad_chord(midis, length, gain=1.0):
    n = int((length + 0.8) * SR)
    t = np.arange(n) / SR
    cut = (900 + 500 * np.sin(2 * np.pi * t / (length * 2))).astype(np.float32)
    out = np.zeros((2, n), np.float32)
    for m in midis:
        out += detuned(hz(m), n, cut, cents=(-12, -4, 5, 13))
    return out * env_adsr(n, 0.25, 0.6, 0.8, 0.6, length) * gain / len(midis)


def arp_note(midi, gain=1.0):
    n = int(0.2 * SR)
    t = np.arange(n) / SR
    cut = (600 + 2600 * np.exp(-t / 0.05)).astype(np.float32)
    v = additive(np.full(n, hz(midi), np.float32), cut, 'square', res=0.3)
    return v * np.exp(-t / 0.07).astype(np.float32) * gain


def lead_note(midi, length, gain=1.0, glide_to=None):
    n = int((length + 0.35) * SR)
    t = np.arange(n) / SR
    depth = np.clip((t - 0.18) / 0.25, 0, 1) * 0.0045
    vib = (1 + depth * np.sin(2 * np.pi * 5.6 * t)).astype(np.float32)
    if glide_to is not None:
        vib = vib * (2 ** (glide_to / 12 * np.clip((t - length * 0.1) / 1.6, 0, 1) ** 1.6)).astype(np.float32)
    cut = (1600 + 2200 * np.exp(-t / 0.18)).astype(np.float32)
    v = detuned(hz(midi), n, cut, cents=(-8, 0, 8), res=0.35, vib=vib)
    sub = additive(np.full(n, hz(midi - 12), np.float32) * vib, cut * 0.5, 'square')
    v = v + 0.25 * sub
    return v * env_adsr(n, 0.008, 0.25, 0.75, 0.12, length) * gain


# ---------------------------------------------------------------- the song (C major)

# Jingle Bells chorus: (note, beats); 'R' = rest. 16 bars.
CHORUS = [
    ('E5', 1), ('E5', 1), ('E5', 2),
    ('E5', 1), ('E5', 1), ('E5', 2),
    ('E5', 1), ('G5', 1), ('C5', 1.5), ('D5', 0.5),
    ('E5', 4),
    ('F5', 1), ('F5', 1), ('F5', 1.5), ('F5', 0.5),
    ('F5', 1), ('E5', 1), ('E5', 1), ('E5', 0.5), ('E5', 0.5),
    ('E5', 1), ('D5', 1), ('D5', 1), ('E5', 1),
    ('D5', 2), ('G5', 2),
    ('E5', 1), ('E5', 1), ('E5', 2),
    ('E5', 1), ('E5', 1), ('E5', 2),
    ('E5', 1), ('G5', 1), ('C5', 1.5), ('D5', 0.5),
    ('E5', 4),
    ('F5', 1), ('F5', 1), ('F5', 1), ('F5', 1),
    ('F5', 1), ('E5', 1), ('E5', 1), ('E5', 0.5), ('E5', 0.5),
    ('G5', 1), ('G5', 1), ('F5', 1), ('D5', 1),
    ('C5', 4),
]
# Tag (bars 17-19): "one horse o-pen sleigh" twice, landing on the buzzer.
TAG = [('G5', 1), ('G5', 1), ('F5', 1), ('D5', 1),
       ('G5', 1), ('G5', 1), ('F5', 1), ('D5', 1),
       ('E5', 2), ('D5', 2)]

# One chord per bar for bars 0..19, then the final C on the buzzer.
CHORDS = (['G'] +
          ['C', 'Am', 'F', 'Em', 'F', 'C', 'D', 'G'] +
          ['C', 'Am', 'F', 'Em', 'F', 'C', 'G', 'C'] +
          ['Dm', 'Dm', 'G'])
CHORD_NOTES = {  # pad voicing (with the synthwave 7ths/9ths) and bass root
    'C': (['C4', 'E4', 'G4', 'B4'], 'C2'),
    'Am': (['A3', 'C4', 'E4', 'G4'], 'A1'),
    'F': (['F3', 'A3', 'C4', 'E4'], 'F1'),
    'Em': (['E3', 'G3', 'B3', 'D4'], 'E2'),
    'D': (['D4', 'F#4', 'A4', 'C5'], 'D2'),
    'G': (['G3', 'B3', 'D4', 'F4'], 'G1'),
    'Dm': (['D4', 'F4', 'A4', 'C5'], 'D2'),
}
ROUND = 40.0


def build_round():
    length = ROUND + 4.0
    drums, bass, pad, arp, lead, bells, fx = (track(length) for _ in range(7))
    duck = np.ones(int(length * SR), np.float32)

    def duck_at(t, depth=0.55):
        s = int(t * SR)
        n = int(0.25 * SR)
        tt = np.arange(n) / SR
        e = 1 - depth * np.exp(-tt / 0.08)
        end = min(len(duck), s + n)
        duck[s:end] = np.minimum(duck[s:end], e[:end - s])

    for bar in range(20):
        t0 = bar * BAR
        last10 = t0 >= 30
        chord = CHORDS[bar]
        pads, root = CHORD_NOTES[chord]
        # Drums
        for b in range(4):
            tb = t0 + b * BEAT
            if b in (0, 2) or last10:
                add(drums, kick(0.9), tb); duck_at(tb)
            if b in (1, 3):
                add(drums, snare(0.55), tb)
            if not (bar == 0 and b >= 2):
                add(drums, hat(False, 0.16), tb + BEAT / 2, pan=0.3)
                add(drums, hat(False, 0.08), tb, pan=0.3)
            if last10 and b == 3:
                add(drums, hat(True, 0.12), tb + BEAT / 2, pan=0.3)
        if bar == 0:  # snare pickup into the chorus
            for i, x in enumerate((2.5, 2.75, 3.0, 3.25, 3.5, 3.75)):
                add(drums, snare(0.25 + 0.05 * i), t0 + x * BEAT)
        if bar == 19:  # roll into the buzzer
            for i in range(16):
                add(drums, snare(0.18 + 0.03 * i), t0 + 2 * BEAT + i * BEAT / 8)
        # Bass: pulsing root/octave eighths
        r = name(root)
        for e in range(8):
            add(bass, bass_note(r + (12 if e % 2 else 0), BEAT / 2 * 0.85, 0.5), t0 + e * BEAT / 2)
        # Pad
        add(pad, pad_chord([name(p) for p in pads], BAR, 0.5), t0)
        # Arp: 16ths up and down the chord, an octave above the pad
        tones = [name(p) + 12 for p in pads]
        pattern = tones + tones[-2:0:-1]
        for s in range(16):
            add(arp, arp_note(pattern[s % len(pattern)], 0.22), t0 + s * BEAT / 4,
                pan=-0.35 if s % 2 else 0.35)
        # Sleigh bells: eighths, sixteenths in the last ten seconds
        steps = 16 if last10 else 8
        for s in range(steps):
            accent = 1.0 if s % (steps // 4) == 0 else 0.6
            add(bells, sleigh_shake(accent * (0.55 if last10 else 0.35)), t0 + s * BAR / steps + random.uniform(-0.004, 0.004))

    # Lead melody: chorus from bar 1, tag from bar 17
    def play(notes, start, doubled):
        t = start
        for n_, beats in notes:
            if n_ != 'R':
                m = name(n_)
                dur = beats * BEAT * 0.92
                add(lead, lead_note(m, dur, 0.42), t)
                if doubled(t):
                    add(lead, lead_note(m + 12, dur, 0.17), t, pan=0.15)
            t += beats * BEAT
    play(CHORUS, 1 * BAR, lambda t: t >= 9 * BAR)
    play(TAG, 17 * BAR, lambda t: True)

    # Buzzer: the final C hit, then a tape-stop slide down (bullet time)
    tb = ROUND
    pads, root = CHORD_NOTES['C']
    hit = track(4.0)
    for m in [name(p) for p in pads] + [name('C3')]:
        n = int(3.5 * SR)
        tt = np.arange(n) / SR
        slide = (2 ** (-24 / 12 * np.clip((tt - 0.25) / 1.6, 0, 1) ** 1.8)).astype(np.float32)
        cut = (2400 * slide).astype(np.float32)
        v = detuned(hz(m), n, cut, cents=(-12, 0, 12), vib=slide)
        add(hit, v * env_adsr(n, 0.004, 0.9, 0.5, 0.4, 1.6) * 0.28, 0)
    add(fx, hit, tb)
    add(lead, lead_note(name('C6'), 0.5, 0.35, glide_to=-24), tb)
    add(drums, kick(1.1), tb); duck_at(tb, 0.3)
    add(drums, crash(0.35), tb)
    add(bells, sleigh_shake(0.8), tb)

    bass *= duck; pad *= duck; arp *= np.sqrt(duck)
    room = reverb_ir(2.8)
    mix = drums * 0.95 + bass * 0.9 + pad * 0.55 + arp * 0.5 + lead * 0.85 + bells * 0.6 + fx * 0.8
    mix += pingpong(arp, BEAT * 0.75, 0.35) * 0.35 + pingpong(lead, BEAT * 0.75, 0.3) * 0.3
    mix += reverb(lead * 0.4 + pad * 0.35 + arp * 0.3 + bells * 0.35 + fx * 0.6 + drums * 0.08, room) * 0.9
    return master(mix)


def build_briefing():
    """8 s of soft bells + pad; the tail is folded back so it loops seamlessly."""
    loop = 4 * BAR
    bus = track(loop + 3)
    bells = track(loop + 3)
    for bar, chord in enumerate(['C', 'Am', 'F', 'G']):
        t0 = bar * BAR
        add(bus, pad_chord([name(p) for p in CHORD_NOTES[chord][0]], BAR, 0.32), t0)
        for s in range(8):
            add(bells, sleigh_shake(0.35 if s % 2 == 0 else 0.2), t0 + s * BAR / 8 + random.uniform(-0.004, 0.004))
    mix = bus + bells * 0.7
    mix += reverb(bus * 0.4 + bells * 0.4, reverb_ir(2.8)) * 0.9
    n = int(loop * SR)
    out = mix[:, :n].copy()
    out[:, :mix.shape[1] - n] += mix[:, n:]
    return master(out, loud=-26)


def master(mix, loud=-16):
    mix = np.tanh(mix * 1.1) / 1.1
    rms = np.sqrt(np.mean(mix ** 2)) + 1e-9
    mix = mix * (10 ** (loud / 20) / rms)
    peak = np.abs(mix).max()
    if peak > 0.95:
        mix *= 0.95 / peak
    return mix.astype(np.float32)


# ---------------------------------------------------------------- files

def write(path, stereo):
    data = (np.clip(stereo, -1, 1).T * 32767).astype('<i2')
    with wave.open(str(path), 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(data.tobytes())


def read(path):
    with wave.open(str(path), 'rb') as w:
        ch, rate, n = w.getnchannels(), w.getframerate(), w.getnframes()
        x = np.frombuffer(w.readframes(n), '<i2').astype(np.float32) / 32768
    x = x.reshape(-1, ch).T
    if rate != SR:
        idx = np.arange(0, x.shape[1], rate / SR)
        x = np.vstack([np.interp(idx, np.arange(x.shape[1]), c) for c in x])
    return x if ch == 2 else np.vstack([x[0], x[0]])


def preview(round_, briefing, gunfire, music_vol=0.45):
    lead_in = 6.0
    countdown = 3 * 0.65
    go = lead_in + countdown
    out = track(go + round_.shape[1] / SR + 1.0)
    reps = int(math.ceil(go / (briefing.shape[1] / SR))) + 1
    brief = np.tile(briefing, reps)[:, :int((go + 0.3) * SR)]
    fade = np.ones(brief.shape[1], np.float32)
    f = int(0.3 * SR)
    fade[-f:] = np.linspace(1, 0, f)
    add(out, brief * fade * music_vol, 0)
    beep, go_cue, slow = read(SOUNDS / 'countdown-beep.wav'), read(SOUNDS / 'countdown-go.wav'), read(SOUNDS / 'slowmo.wav')
    for i in range(3):
        add(out, beep * 0.62, lead_in + i * 0.65)
    add(out, go_cue * 0.37, go)
    add(out, round_ * music_vol, go)
    add(out, slow * 0.6, go + ROUND)
    if gunfire:
        shot, splat = read(SOUNDS / 'pistol-shot.wav'), read(SOUNDS / 'bug-splat.wav')
        t = go + 0.6
        while t < go + ROUND - 0.3:
            add(out, shot * 1.0, t)
            if random.random() < 0.55:
                add(out, splat * 0.67, t + 0.03)
            t += random.uniform(0.25, 1.1)
    peak = np.abs(out).max()
    if peak > 0.99:
        out *= 0.99 / peak
    return out


if __name__ == '__main__':
    OUT.mkdir(exist_ok=True)
    print('round...'); r = build_round(); write(OUT / 'winter-round.wav', r)
    print('briefing...'); b = build_briefing(); write(OUT / 'winter-briefing.wav', b)
    print('previews...')
    write(OUT / 'preview.wav', preview(r, b, False))
    write(OUT / 'preview-gunfire.wav', preview(r, b, True))
    print('done', OUT)
