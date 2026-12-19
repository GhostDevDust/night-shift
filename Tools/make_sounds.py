"""Synthesises the demo's cartoon sound effects into Art/sounds/*.wav (numpy + scipy)."""
import os

import numpy as np
from scipy import signal
from scipy.io import wavfile

SR = 44100
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Art", "sounds")
os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(7)


def t_(sec):
    return np.arange(int(SR * sec)) / SR


def env(n, a=0.01, r=0.1, sus=1.0):
    e = np.ones(n) * sus
    na, nr = max(1, int(a * SR)), max(1, int(r * SR))
    e[:na] = np.linspace(0, sus, na)
    e[-nr:] = np.linspace(sus, 0, nr) * (e[-nr] if n > nr else 1)
    return e


def bp(x, f, q=5.0):
    b, a = signal.iirpeak(f / (SR / 2), q)
    return signal.lfilter(b, a, x)


def lp(x, f, order=2):
    b, a = signal.butter(order, f / (SR / 2), "low")
    return signal.lfilter(b, a, x)


def hp(x, f, order=2):
    b, a = signal.butter(order, f / (SR / 2), "high")
    return signal.lfilter(b, a, x)


def save(name, x, gain=0.8):
    x = np.asarray(x, float)
    x = x / (np.max(np.abs(x)) + 1e-9) * gain
    wavfile.write(os.path.join(OUT, name + ".wav"), SR, (x * 32767).astype(np.int16))


def saw(freq_curve):
    ph = np.cumsum(freq_curve) / SR
    return 2 * (ph % 1.0) - 1


def moo(name, f0=120, dur=1.3, panic=False):
    t = t_(dur)
    u = t / dur
    if panic:
        f = f0 * (1.5 + 0.35 * np.sin(2 * np.pi * 7 * t)) * (1 + 0.3 * u)
    else:
        f = f0 * (0.92 + 0.22 * np.sin(np.pi * np.clip(u * 1.2, 0, 1)) - 0.12 * u) * (1 + 0.012 * np.sin(2 * np.pi * 5.5 * t))
    src = saw(f) + 0.3 * saw(f * 2.003)
    # "mmm" closed -> "ooo" open: the formants glide up as the mouth opens
    open_ = np.clip(u * 3, 0, 1)
    out = bp(src, 280, 3) * 1.0 + bp(src, 650, 4) * (0.3 + 0.5 * open_) + bp(src, 1100, 6) * 0.15 * open_
    out = lp(out, 2200)
    e = env(len(t), 0.12, 0.35)
    save(name, out * e)


def shutter():
    t = t_(0.7)
    x = np.zeros(len(t))
    for at, amp in ((0.0, 1.0), (0.055, 0.7)):
        i = int(at * SR)
        n = int(0.012 * SR)
        x[i:i + n] += hp(rng.normal(0, 1, n), 1500) * np.linspace(1, 0, n) * amp
    whine = np.sin(2 * np.pi * np.cumsum(2200 + 3800 * (t / 0.7) ** 0.6) / SR) * 0.08 * env(len(t), 0.05, 0.2)
    save("S_Shutter", x + whine)


def scrub():
    t = t_(0.5)
    n = rng.normal(0, 1, len(t))
    am = (0.5 + 0.5 * np.sin(2 * np.pi * 7 * t)) ** 2
    x = bp(n, 2400, 1.2) * am + bp(n, 900, 2) * am * 0.4
    save("S_Scrub", x * env(len(t), 0.02, 0.12), 0.5)


def sparkle():
    t = t_(1.1)
    x = np.zeros(len(t))
    for k, f in enumerate((1046.5, 1318.5, 1568.0, 2093.0)):
        i = int(k * 0.07 * SR)
        tt = t[: len(t) - i]
        x[i:] += (np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(2 * np.pi * f * 2.01 * tt)) * np.exp(-tt * 5)
    save("S_Sparkle", x, 0.55)


def pickup():
    t = t_(0.25)
    f = np.where(t < 0.09, 660, 990)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * env(len(t), 0.005, 0.12)
    save("S_Pickup", x, 0.5)


def boop():
    t = t_(0.45)
    x = sum(np.sin(2 * np.pi * f * t) * np.exp(-t * 6) for f in (523.25, 659.25, 783.99))
    save("S_Laptop", x, 0.45)


def grind():
    t = t_(2.6)
    rumble = lp(rng.normal(0, 1, len(t)), 140, 3) * 3
    crunch = np.zeros(len(t))
    for _ in range(40):
        i = rng.integers(0, len(t) - 3000)
        n = rng.integers(600, 2500)
        crunch[i:i + n] += bp(rng.normal(0, 1, n), rng.uniform(500, 1600), 2) * np.linspace(1, 0, n) * rng.uniform(0.3, 1)
    motor = signal.sawtooth(2 * np.pi * 55 * t) * 0.15
    x = (rumble + crunch * 1.4 + lp(motor, 400)) * env(len(t), 0.05, 0.6)
    save("S_Grind", x, 0.75)


def clank():
    t = t_(0.9)
    x = sum(np.sin(2 * np.pi * f * t) * np.exp(-t * d) * a for f, d, a in
            ((420, 6, 1), (1130, 9, 0.6), (2210, 12, 0.35), (3370, 16, 0.2)))
    n = int(0.01 * SR)
    x[:n] += rng.normal(0, 1, n) * np.linspace(1, 0, n)
    save("S_Clank", x, 0.6)


def whir():
    t = t_(1.2)
    f = 180 + 40 * np.sin(np.pi * t / 1.2)
    x = lp(signal.sawtooth(2 * np.pi * np.cumsum(f) / SR), 900) * 0.6 + lp(rng.normal(0, 1, len(t)), 600) * 0.3
    save("S_Whir", x * env(len(t), 0.15, 0.3), 0.35)


def bubble():
    t = t_(0.18)
    f = 300 + 1400 * (t / 0.18) ** 1.5
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * env(len(t), 0.005, 0.06)
    save("S_Bubble", x, 0.4)


def glug():
    t = t_(1.6)
    x = np.zeros(len(t))
    for k in range(9):
        i = int((k * 0.16 + rng.uniform(0, 0.05)) * SR)
        tt = t[: min(len(t) - i, int(0.14 * SR))]
        f = rng.uniform(140, 260) * (1 + 1.5 * tt / 0.14)
        x[i:i + len(tt)] += np.sin(2 * np.pi * np.cumsum(f) / SR) * env(len(tt), 0.01, 0.05)
    x += lp(rng.normal(0, 1, len(t)), 500) * 0.25
    save("S_Pour", x * env(len(t), 0.1, 0.4), 0.45)


def hum():
    """Factory room tone: mains hum, a slow machine throb and soft air; 8 s, seamless (integer cycles)."""
    dur = 8.0
    t = t_(dur)
    x = 0.5 * np.sin(2 * np.pi * 60 * t) + 0.25 * np.sin(2 * np.pi * 120 * t) + 0.1 * np.sin(2 * np.pi * 180 * t)
    x *= 0.8 + 0.2 * np.sin(2 * np.pi * 0.5 * t)
    air = lp(rng.normal(0, 1, len(t)), 700, 2)
    fade = int(0.5 * SR)       # loop the noise seamlessly by crossfading its tail into its head
    air[:fade] = air[:fade] * np.linspace(0, 1, fade) + air[-fade:] * np.linspace(1, 0, fade)
    air = air[:-fade]
    x = x[:len(air)] * 0.6 + air * 1.2
    save("S_Hum", x, 0.35)


def footstep():
    for k in range(3):
        t = t_(0.16)
        n = rng.normal(0, 1, len(t))
        x = lp(n, 900 + k * 150) * np.exp(-t * 40) + bp(n, 2500, 3) * np.exp(-t * 60) * 0.2
        save("S_Step%d" % k, x, 0.5)


moo("S_Moo0", 118)
moo("S_Moo1", 96, 1.5)
moo("S_Moo2", 140, 1.1)
moo("S_MooPanic", 150, 1.0, panic=True)
for fn in (shutter, scrub, sparkle, pickup, boop, grind, clank, whir, bubble, glug, hum, footstep):
    fn()
print("sounds:", sorted(os.listdir(OUT)))
