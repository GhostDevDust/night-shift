"""The machines' sounds for the refinery and the flavour lab (Dec 26), synthesised into Art/sounds/*.wav like
make_sounds.py (whose module runs everything on import, so its few helpers are repeated here).
S_Rumble and S_Rattle loop (Tools/ns_sounds.py marks them); the rest are one-shots NSMachine plays on its cycle.

  python Tools/make_machine_sounds.py
"""
import os

import numpy as np
from scipy import signal
from scipy.io import wavfile

SR = 44100
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Art", "sounds")
rng = np.random.default_rng(26)


def t_(sec):
    return np.arange(int(SR * sec)) / SR


def lp(x, f, order=2):
    b, a = signal.butter(order, f / (SR / 2), "low")
    return signal.lfilter(b, a, x)


def hp(x, f, order=2):
    b, a = signal.butter(order, f / (SR / 2), "high")
    return signal.lfilter(b, a, x)


def bp(x, f, q=5.0):
    b, a = signal.iirpeak(f / (SR / 2), q)
    return signal.lfilter(b, a, x)


def save(name, x, gain=0.8):
    x = np.asarray(x, float)
    x = x / (np.max(np.abs(x)) + 1e-9) * gain
    wavfile.write(os.path.join(OUT, name + ".wav"), SR, (x * 32767).astype(np.int16))
    print("  " + name)


def seamless(x, fade_s=0.4):
    """Crossfade the tail into the head so the clip loops without a click."""
    n = int(fade_s * SR)
    x = x.copy()
    x[:n] = x[:n] * np.linspace(0, 1, n) + x[-n:] * np.linspace(1, 0, n)
    return x[:-n]


def rumble():
    """A machine room loop: a motor's 30 Hz drone and its harmonics, a gearbox whine, a slow throb. 4 s, loops."""
    dur = 4.4
    t = t_(dur)
    x = 0.6 * np.sin(2 * np.pi * 30 * t) + 0.35 * np.sin(2 * np.pi * 60 * t) + 0.18 * np.sin(2 * np.pi * 90 * t)
    x += 0.08 * np.sin(2 * np.pi * 412 * t + 0.6 * np.sin(2 * np.pi * 0.5 * t))
    x *= 0.85 + 0.15 * np.sin(2 * np.pi * 1.0 * t)
    x += lp(rng.normal(0, 1, len(t)), 260, 2) * 1.4
    save("S_Rumble", seamless(x), 0.5)


def rattle():
    """Seeds and grit going round a screw or up a bucket elevator: a dry patter on a low hum. Loops."""
    dur = 3.4
    t = t_(dur)
    x = np.zeros(len(t))
    for _ in range(900):
        i = rng.integers(0, len(t) - 400)
        n = rng.integers(80, 300)
        x[i:i + n] += bp(rng.normal(0, 1, n), rng.uniform(1800, 4200), 3) * np.linspace(1, 0, n) * rng.uniform(0.2, 1)
    x += lp(rng.normal(0, 1, len(t)), 180, 2) * 0.6
    save("S_Rattle", seamless(hp(x, 60)), 0.4)


def hiss():
    """A steam valve letting go: a burst of filtered noise that tails off."""
    t = t_(1.3)
    n = rng.normal(0, 1, len(t))
    e = np.minimum(1, t / 0.03) * np.exp(-t * 2.6)
    x = hp(lp(n, 7000, 2), 1500, 2) * e + bp(n, 3200, 1.2) * e * 0.5
    save("S_Hiss", x, 0.5)


def thunk():
    """A heavy press closing: a low knock with a metal ring on top."""
    t = t_(0.9)
    x = np.sin(2 * np.pi * (70 + 40 * np.exp(-t * 18)) * t) * np.exp(-t * 7)
    x += sum(np.sin(2 * np.pi * f * t) * np.exp(-t * d) * a for f, d, a in ((310, 9, 0.35), (870, 14, 0.18), (1650, 20, 0.08)))
    n = int(0.012 * SR)
    x[:n] += lp(rng.normal(0, 1, n), 1200) * np.linspace(1, 0, n) * 1.5
    save("S_Thunk", x, 0.7)


def chug():
    """One stroke of a piston pump: a breathy chuff and a knock."""
    t = t_(0.5)
    n = rng.normal(0, 1, len(t))
    e = np.minimum(1, t / 0.02) * np.exp(-t * 9)
    x = lp(n, 900, 2) * e * 1.2 + np.sin(2 * np.pi * 95 * t) * np.exp(-t * 22) * 0.8
    save("S_Chug", x, 0.6)


def drip():
    """A drop landing in oil: a soft, low plip."""
    t = t_(0.25)
    f = 900 - 1400 * t
    x = np.sin(2 * np.pi * np.cumsum(np.maximum(f, 200)) / SR) * np.exp(-t * 28)
    save("S_Drip", x, 0.4)


def song():
    """What Flavor #9 hums when nobody's looking: a soft, wordless three-note tune with a wobble. Loops (8 s)."""
    dur = 8.0
    t = t_(dur)
    notes = [(0.0, 2.0, 392.0), (2.0, 4.0, 466.2), (4.0, 6.0, 349.2), (6.0, 8.0, 392.0)]
    x = np.zeros(len(t))
    for (a, b, f) in notes:
        m = (t >= a) & (t < b)
        tt = t[m] - a
        env = np.minimum(1, tt / 0.4) * np.minimum(1, (b - a - tt) / 0.5)
        vib = 1 + 0.012 * np.sin(2 * np.pi * 5.2 * tt)
        ph = 2 * np.pi * np.cumsum(f * vib) / SR
        x[m] += (np.sin(ph) + 0.3 * np.sin(2 * ph) + 0.12 * np.sin(3 * ph)) * env
    x = lp(x, 2400) + lp(rng.normal(0, 1, len(t)), 500) * 0.05
    save("S_Song", x, 0.4)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for fn in (rumble, rattle, hiss, thunk, chug, drip, song):
        fn()
