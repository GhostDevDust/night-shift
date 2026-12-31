"""The sounds for the two new floors (Dec 30): the freight lift, Sub-level B's arena and its Hound, Level 2's offices.
Synthesised into Art/sounds/*.wav (44.1 kHz mono 16-bit) like make_sounds.py / make_machine_sounds.py, whose
modules run everything on import, so the few helpers are repeated here. Cartoony, not silly.

  python Tools/make_floor_sounds.py              everything
  python Tools/make_floor_sounds.py S_Roar ...   just those

S_LiftMotor is a seamless 2.0 s loop: every part of it repeats exactly every 2 s (tones on 0.5 Hz steps, noise
filtered round the loop in the frequency domain, rattles that wrap), so it needs no crossfade. It isn't in
ns_sounds.py's looping list yet. Everything else is a one-shot. Nothing is normalised above -1 dBFS.
"""
import os
import sys

import numpy as np
from scipy import signal
from scipy.io import wavfile

SR = 44100
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Art", "sounds")
SOUNDS = ("S_LiftMotor", "S_LiftDing", "S_LiftGate", "S_LiftThunk", "S_Keys", "S_Click", "S_Growl", "S_Roar", "S_Snarl", "S_Sniff",
          "S_BarSlam", "S_PAChime", "S_Buzzer", "S_Rip", "S_Squelch", "S_PhoneRing")


# ----------------------------------------------------------------------------------------------------- helpers
def t_(sec):
    return np.arange(int(round(SR * sec))) / SR


def lp(x, f, order=2):
    b, a = signal.butter(order, f / (SR / 2), "low")
    return signal.lfilter(b, a, x)


def hp(x, f, order=2):
    b, a = signal.butter(order, f / (SR / 2), "high")
    return signal.lfilter(b, a, x)


def bp(x, f, q=5.0):
    b, a = signal.iirpeak(f / (SR / 2), q)
    return signal.lfilter(b, a, x)


def band(x, f0, f1, order=2):
    b, a = signal.butter(order, [f0 / (SR / 2), f1 / (SR / 2)], "band")
    return signal.lfilter(b, a, x)


def fades(x, a=0.003, r=0.03):
    """Short fade in and out so a one-shot starts and ends on silence."""
    x = np.asarray(x, float).copy()
    na, nr = max(1, int(a * SR)), max(1, int(r * SR))
    x[:na] *= np.linspace(0, 1, na)
    x[-nr:] *= np.linspace(1, 0, nr) ** 2
    return x


def save(name, x, gain=0.8, loop=False):
    """Normalise to `gain` of full scale (never above -1 dBFS), 16-bit."""
    assert name in SOUNDS, name
    x = np.asarray(x, float)
    x = x - x.mean() if loop else hp(x, 22, 2)          # no DC; a loop keeps its exact period
    if not loop:
        x = fades(x, 0.002, 0.02)
    x = x / (np.max(np.abs(x)) + 1e-9) * min(gain, 0.89)
    wavfile.write(os.path.join(OUT, name + ".wav"), SR, np.round(x * 32767).astype(np.int16))
    print("  %s  %.2f s" % (name, len(x) / SR))


def at(buf, i, y):
    """Add y into buf starting at sample i (cut at the end)."""
    i = int(i)
    if i >= len(buf):
        return
    n = min(len(y), len(buf) - i)
    buf[i:i + n] += y[:n]


def at_wrap(buf, i, y):
    """Add y into buf at sample i, wrapping past the end to the start (for loops)."""
    idx = (int(i) + np.arange(len(y))) % len(buf)
    np.add.at(buf, idx, y)


def ring(freqs, decays, amps, dur, rng, detune=0.0):
    """A struck resonator: decaying partials (Hz, 1/s, linear amp), random phases, optional beating pairs."""
    t = t_(dur)
    y = np.zeros(len(t))
    for f, d, a in zip(freqs, decays, amps):
        e = np.exp(-d * t)
        if detune:   # a slightly mistuned pair: a gentle shimmer (unequal, so it never beats down to silence)
            y += a * e * (0.72 * np.sin(2 * np.pi * (f - detune) * t + rng.uniform(0, 6.3)) +
                          0.28 * np.sin(2 * np.pi * (f + detune) * t + rng.uniform(0, 6.3)))
        else:
            y += a * e * np.sin(2 * np.pi * f * t + rng.uniform(0, 6.3))
    return y


def burst(n, rng, lo=None, hi=None):
    """A short noise click: n samples, a fast decay, optionally band-limited."""
    x = rng.normal(0, 1, n) * np.exp(-np.linspace(0, 6, n))
    if lo and hi:
        x = band(x, lo, hi)
    elif hi:
        x = lp(x, hi)
    elif lo:
        x = hp(x, lo)
    return x


def periodic_noise(n, shape, rng):
    """Noise that loops perfectly over n samples, coloured by shape(freqs) (filtered round the circle in the
    frequency domain)."""
    X = np.fft.rfft(rng.normal(0, 1, n))
    f = np.fft.rfftfreq(n, 1 / SR)
    return np.fft.irfft(X * shape(f), n)


def reverb(x, mix=0.2, size=1.0, tail=0.6):
    """A small Schroeder room (four combs, two allpasses). tail = extra seconds to let it ring."""
    x = np.concatenate([x, np.zeros(int(tail * SR))])
    wet = np.zeros(len(x))
    for d_ms, g in ((29.7, 0.77), (37.1, 0.75), (41.1, 0.73), (43.7, 0.71)):
        d = int(d_ms * size * SR / 1000)
        b = np.zeros(d + 1)
        b[0] = 1
        a = np.zeros(d + 1)
        a[0], a[d] = 1, -g
        wet += signal.lfilter(b, a, x)
    for d_ms, g in ((5.0, 0.7), (1.7, 0.7)):
        d = int(d_ms * SR / 1000)
        b = np.zeros(d + 1)
        a = np.zeros(d + 1)
        b[0], b[d] = -g, 1
        a[0], a[d] = 1, -g
        wet = signal.lfilter(b, a, wet)
    wet = lp(wet, 5000)
    return x * (1 - mix) + wet * mix * 0.35


def voice(f0, amp, noise_amt, formants, rng, rough=0.0, rough_hz=30.0, sub=0.0, jitter=0.06):
    """A creature's voice: a buzzy glottal source with jitter and roughness, breath noise, shaped by formants
    [(freq, q, gain)]. f0 and amp are per-sample arrays."""
    n = len(f0)
    jit = 1 + jitter * lp(rng.normal(0, 1, n), 25) * 6
    ph = np.cumsum(f0 * jit) / SR
    src = 2 * (ph % 1.0) - 1                                   # sawtooth buzz
    src += 0.5 * np.sign(np.sin(2 * np.pi * ph * 0.5)) * sub   # a period-doubling subharmonic (vocal fry)
    if rough:
        tt = np.arange(n) / SR
        src *= 1 + rough * np.sin(2 * np.pi * rough_hz * tt + 2 * lp(rng.normal(0, 1, n), 8) * 3)
    pulse = np.clip(np.sin(2 * np.pi * ph), 0, 1) ** 2         # the breath puffs with each glottal pulse
    breath = rng.normal(0, 1, n) * (0.35 + 0.65 * pulse)
    exc = src * (1 - noise_amt) + breath * noise_amt * 1.6
    out = sum(bp(exc, f, q) * g for f, q, g in formants)
    return out * amp


# ---------------------------------------------------------------------------------------------------------- lift
def lift_motor():
    """An old freight lift's motor running: mains hum and its harmonics, a gearbox whine with shaft sidebands, a
    worm-gear throb, machine-room rumble, and a faint cable rattle over the sheave. 2.0 s, loops exactly."""
    rng = np.random.default_rng(30)
    n = int(2.0 * SR)
    t = np.arange(n) / SR
    hum = (0.55 * np.sin(2 * np.pi * 60 * t) + 0.32 * np.sin(2 * np.pi * 120 * t + 0.4) + 0.16 * np.sin(2 * np.pi * 180 * t + 1.1)
           + 0.08 * np.sin(2 * np.pi * 240 * t + 2.0))
    hum *= 1 + 0.12 * np.sin(2 * np.pi * 1.5 * t)                                     # 3 slow swells a loop
    shaft = 12.5                                                                      # rev/s: whine sidebands
    whine = (np.sin(2 * np.pi * 520 * t) * (1 + 0.5 * np.sin(2 * np.pi * shaft * t)) * 0.11
             + np.sin(2 * np.pi * 1040 * t + 0.7) * (1 + 0.4 * np.sin(2 * np.pi * shaft * t + 1)) * 0.035
             + np.sin(2 * np.pi * 1560.5 * t) * 0.012)
    throb = np.sin(2 * np.pi * 37.5 * t) * (0.5 + 0.5 * np.sin(2 * np.pi * 2.0 * t)) ** 2 * 0.25   # the worm gear, 4 a loop
    rumble = periodic_noise(n, lambda f: np.exp(-((np.log2(np.maximum(f, 1) / 90)) ** 2) / 1.2) * (f > 20), rng)
    rumble = rumble / np.std(rumble) * 0.22
    hiss = periodic_noise(n, lambda f: np.exp(-((np.log2(np.maximum(f, 1) / 2500)) ** 2) / 0.8), rng)
    hiss = hiss / np.std(hiss) * 0.018
    rattle = np.zeros(n)
    for k in range(16):                                                               # the cable ticking over the sheave
        i = int((k / 16 + rng.uniform(-0.012, 0.012)) * n)
        m = int(rng.uniform(0.004, 0.012) * SR)
        click = band(rng.normal(0, 1, m), 1800, 5200) * np.exp(-np.linspace(0, 5, m)) * rng.uniform(0.04, 0.1)
        at_wrap(rattle, i, click)
    for k in range(2):                                                                # a soft clunk each half turn
        m = int(0.12 * SR)
        tt = np.arange(m) / SR
        at_wrap(rattle, int((0.31 + 0.5 * k) * n), np.sin(2 * np.pi * 48 * tt) * np.exp(-tt * 30) * 0.18)
    save("S_LiftMotor", hum + whine + throb + rumble + hiss + rattle, 0.55, loop=True)


def lift_ding():
    """The arrival bell: one soft-mallet ding with a slow shimmer."""
    rng = np.random.default_rng(31)
    dur = 1.5
    f0 = 880.0
    x = ring([f0, 2 * f0, 3.01 * f0, 4.16 * f0, 5.43 * f0], [2.4, 3.6, 5.5, 7.0, 10.0], [1.0, 0.3, 0.06, 0.1, 0.04], dur, rng, detune=0.5)
    t = t_(dur)
    x *= np.minimum(1, t / 0.003)
    at(x, 0, burst(int(0.004 * SR), rng, lo=2000) * 0.25)
    save("S_LiftDing", reverb(x, 0.18, 0.8, 0.0)[:len(t)], 0.7)


def strap_clack(rng, base=1.0, dur=0.12, low=False):
    """One clack of a metal strap: a sharp knock exciting a few inharmonic partials."""
    fs = rng.uniform(650, 900) * base * np.array([1.0, 2.3, 3.7, 5.6])
    y = ring(fs, [50, 65, 90, 120], [1.0, 0.5, 0.25, 0.12], dur, rng)
    at(y, 0, burst(int(0.002 * SR), rng, lo=1500) * 0.8)
    if low:
        tt = t_(dur)
        y += np.sin(2 * np.pi * 160 * tt) * np.exp(-tt * 35) * 1.2
    return y


def lift_gate():
    """The scissor gate dragged shut: a run of clattering pivots, a scrape under it, then the latch."""
    rng = np.random.default_rng(32)
    dur = 0.8
    x = np.zeros(int(dur * SR))
    tt = 0.0
    k = 0
    while tt < 0.52:
        x_i = int(tt * SR)
        at(x, x_i, strap_clack(rng, rng.uniform(0.8, 1.3)) * rng.uniform(0.25, 0.6))
        tt += 0.05 - 0.02 * min(1, k / 8) + rng.uniform(-0.008, 0.008)
        k += 1
    t = t_(dur)
    scrape = band(rng.normal(0, 1, len(t)), 1500, 6000) * (np.clip(t / 0.05, 0, 1) * np.clip((0.56 - t) / 0.1, 0, 1)) * 0.12
    x += scrape * (0.7 + 0.3 * np.sin(2 * np.pi * 23 * t))
    at(x, int(0.58 * SR), strap_clack(rng, 0.7, 0.2, low=True) * 1.3)    # the latch
    at(x, int(0.615 * SR), strap_clack(rng, 1.4, 0.1) * 0.35)
    save("S_LiftGate", lp(x, 5500), 0.75)


def lift_thunk():
    """The car stopping: a heavy clunk with a pitch drop, the frame ringing, a little rebound and rattle."""
    rng = np.random.default_rng(33)
    dur = 0.6
    t = t_(dur)
    f = 50 + 45 * np.exp(-t * 25)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 9) * 1.2
    x += lp(rng.normal(0, 1, len(t)), 700) * np.exp(-t * 60) * 0.9
    x += ring([142, 311, 523, 868], [12, 16, 22, 30], [0.35, 0.25, 0.15, 0.08], dur, rng)
    i = int(0.11 * SR)
    reb = np.sin(2 * np.pi * 62 * t[:len(t) - i]) * np.exp(-t[:len(t) - i] * 22) * 0.35
    at(x, i, reb)
    for k in range(5):
        at(x, int((0.14 + k * 0.045 + rng.uniform(0, 0.01)) * SR), strap_clack(rng, rng.uniform(0.9, 1.6), 0.08) * 0.08 * (1 - k / 6))
    save("S_LiftThunk", fades(x, 0.001, 0.08), 0.85)


def keys():
    """A ring of keys jingling: two shakes of little metal ticks and pings."""
    rng = np.random.default_rng(34)
    dur = 0.6
    x = np.zeros(int(dur * SR))
    for (c0, c1, nhit) in ((0.0, 0.22, 26), (0.27, 0.46, 20)):
        for _ in range(nhit):
            tt = c0 + (c1 - c0) * rng.beta(1.3, 2.2)
            f = rng.uniform(2600, 5600)
            y = ring([f, f * 1.83, f * 2.71], [rng.uniform(25, 60), 70, 110], [1.0, 0.45, 0.25], 0.18, rng)
            at(y, 0, burst(int(0.0008 * SR), rng, lo=3000) * 0.6)
            at(x, int(tt * SR), y * rng.uniform(0.15, 0.6) * (1 if tt < 0.25 else 0.8))
    save("S_Keys", hp(x, 1200), 0.7)


def click():
    """A flashlight's tail switch: one firm click (and the switch settling)."""
    rng = np.random.default_rng(35)
    dur = 0.12
    x = np.zeros(int(dur * SR))
    snap = ring([2300, 3900, 6100], [140, 180, 260], [1.0, 0.7, 0.4], 0.05, rng)
    at(snap, 0, burst(int(0.0012 * SR), rng, lo=1500) * 1.4)
    body = np.sin(2 * np.pi * 420 * t_(0.05)) * np.exp(-t_(0.05) * 90) * 0.5
    at(x, int(0.004 * SR), snap + body)
    at(x, int(0.026 * SR), ring([2800, 4700], [200, 260], [1.0, 0.5], 0.03, rng) * 0.22)
    save("S_Click", x, 0.7)


# --------------------------------------------------------------------------------------------- the Hound (H-7)
def growl():
    """A low growl, deep in the chest: a rough, period-doubling buzz through a big closed throat, rising and
    falling twice. Menacing, not monstrous."""
    rng = np.random.default_rng(40)
    dur = 2.0
    t = t_(dur)
    f0 = 64 + 8 * np.sin(2 * np.pi * 0.6 * t) + 5 * lp(rng.normal(0, 1, len(t)), 3) * 8
    amp = np.clip(t / 0.25, 0, 1) * np.clip((dur - t) / 0.35, 0, 1) * (0.65 + 0.35 * np.sin(2 * np.pi * 1.05 * t - 1.2) ** 2)
    v = voice(f0, amp, 0.35, [(240, 3.5, 1.0), (620, 4.5, 0.55), (1300, 5, 0.22), (2400, 6, 0.08)], rng, rough=0.55, rough_hz=27,
              sub=0.5, jitter=0.07)
    v = np.tanh(v / np.max(np.abs(v)) * 2.2)
    v = lp(v, 3200)
    v += np.sin(2 * np.pi * np.cumsum(f0 / 2) / SR) * amp * 0.25        # weight
    save("S_Growl", v, 0.8)


def roar():
    """A big roar: the pitch climbs, holds with a rasp, and falls away; open-throated, noisy, saturated, with a
    little room on it."""
    rng = np.random.default_rng(41)
    dur = 1.8
    t = t_(dur)
    f0 = np.interp(t, [0, 0.12, 0.38, 1.0, 1.5, 1.8], [95, 140, 185, 165, 105, 80]) * (1 + 0.02 * np.sin(2 * np.pi * 6.5 * t))
    amp = np.clip(t / 0.1, 0, 1) ** 1.5 * np.interp(t, [0, 0.4, 1.1, 1.8], [1.0, 1.0, 0.8, 0.0])
    forms = [(520, 3.0, 1.0), (930, 3.5, 0.8), (1900, 4.0, 0.4), (2900, 5.0, 0.18)]
    v = voice(f0, amp, 0.55, forms, rng, rough=0.6, rough_hz=34, sub=0.35, jitter=0.08)
    v2 = voice(f0 * 0.74, amp, 0.6, forms, rng, rough=0.5, rough_hz=29, sub=0.6, jitter=0.1)   # a second, lower throat
    x = v / np.max(np.abs(v)) + 0.7 * v2 / np.max(np.abs(v2))
    x = np.tanh(x * 2.8)
    x = lp(x, 4200) + hp(band(rng.normal(0, 1, len(t)), 1500, 5000) * amp, 1500) * 0.05
    x += np.sin(2 * np.pi * np.cumsum(f0 / 2) / SR) * amp * 0.3
    save("S_Roar", reverb(x, 0.22, 1.3, 0.0)[:len(t)], 0.85)


def snarl():
    """A short snap: a quick rising snarl, then the jaws clack shut (twice)."""
    rng = np.random.default_rng(42)
    dur = 0.6
    t = t_(dur)
    f0 = np.interp(t, [0, 0.08, 0.3, 0.6], [120, 165, 150, 110])
    amp = np.clip(t / 0.04, 0, 1) * np.clip((0.33 - t) / 0.05, 0, 1)
    v = voice(f0, amp, 0.6, [(700, 3, 1.0), (1500, 4, 0.6), (2600, 5, 0.3)], rng, rough=0.7, rough_hz=38, sub=0.3)
    v = np.tanh(v / np.max(np.abs(v)) * 2.5) * 0.7
    for (when, a) in ((0.33, 1.0), (0.395, 0.55)):                       # teeth
        clack = ring([1750, 3100, 4600], [140, 200, 260], [1.0, 0.6, 0.3], 0.06, rng)
        at(clack, 0, burst(int(0.0015 * SR), rng, lo=800) * 1.5)
        clack += np.sin(2 * np.pi * 180 * t_(0.06)) * np.exp(-t_(0.06) * 70) * 0.8
        at(v, int(when * SR), clack * a)
    v += lp(rng.normal(0, 1, len(t)), 900) * np.clip((t - 0.33) / 0.01, 0, 1) * np.exp(-np.maximum(t - 0.33, 0) * 14) * 0.25
    save("S_Snarl", v, 0.85)


def sniff():
    """The Hound sniffing: three quick snuffs through a big wet nose, then a snort."""
    rng = np.random.default_rng(43)
    dur = 1.2
    t = t_(dur)
    x = np.zeros(len(t))
    for (t0, L, a) in ((0.02, 0.11, 0.8), (0.19, 0.1, 0.9), (0.35, 0.13, 1.0), (0.52, 0.09, 0.6)):
        n = int(L * SR)
        u = np.linspace(0, 1, n)
        e = np.sin(np.pi * u ** 0.6) ** 1.5
        nz = rng.normal(0, 1, n)
        y = (bp(nz, 2100, 2.5) + bp(nz, 3600, 3.5) * 0.6 + band(nz, 600, 1400) * 0.4) * e
        at(x, int(t0 * SR), y * a)
    n = int(0.3 * SR)                                                     # the snort out
    u = np.arange(n) / SR
    e = np.clip(u / 0.02, 0, 1) * np.exp(-u * 9)
    nz = rng.normal(0, 1, n)
    snort = (band(nz, 300, 1200) * 1.2 + bp(nz, 1700, 3) * 0.4) * e * (1 + 0.7 * np.sin(2 * np.pi * 42 * u))
    at(x, int(0.78 * SR), snort * 1.1)
    save("S_Sniff", lp(x, 6000), 0.75)


def bar_slam():
    """Heavy steel bars hit hard: a thump, the bars ringing (free-beam partials), then rattling in their frame."""
    rng = np.random.default_rng(44)
    dur = 1.2
    t = t_(dur)
    x = lp(rng.normal(0, 1, len(t)), 900) * np.exp(-t * 45) * 1.2
    x += np.sin(2 * np.pi * (55 + 40 * np.exp(-t * 30)) * t) * np.exp(-t * 10) * 1.0
    beam = np.array([1.0, 2.756, 5.404, 8.933])
    for b in range(6):
        f = rng.uniform(170, 290)
        x += ring(f * beam, [4.5, 7, 11, 16], [0.35, 0.28, 0.16, 0.08], dur, rng, detune=0.9) * rng.uniform(0.6, 1.0)
    for k in range(10):                                                    # rattling in the frame
        when = 0.06 + 0.07 * k + rng.uniform(0, 0.02) - 0.0016 * k * k
        f = rng.uniform(350, 620)
        y = ring(f * beam[:3], [30, 45, 60], [1.0, 0.5, 0.3], 0.15, rng)
        at(y, 0, burst(int(0.002 * SR), rng, lo=600) * 0.5)
        at(x, int(when * SR), y * 0.35 * (1 - k / 11) ** 1.4)
    x = np.tanh(x * 0.9)
    save("S_BarSlam", reverb(x, 0.15, 1.2, 0.0)[:len(t)], 0.85)


# ---------------------------------------------------------------------------------------------- PA, arena, misc.
def chime_note(f, dur, rng):
    t = t_(dur)
    x = np.sin(2 * np.pi * f * t) + 0.18 * np.sin(2 * np.pi * 2 * f * t + 0.3) + 0.07 * np.sin(2 * np.pi * 3.98 * f * t)
    return x * np.minimum(1, t / 0.004) * np.exp(-t * 2.6)


def pa_chime():
    """The PA's ding-dong-ding (G, E, high C), out of a ceiling speaker in a hall."""
    rng = np.random.default_rng(50)
    dur = 1.5
    x = np.zeros(int(dur * SR))
    for (when, f) in ((0.0, 783.99), (0.3, 659.25), (0.6, 1046.5)):
        at(x, int(when * SR), chime_note(f, dur - when, rng))
    x = band(x, 280, 6000)
    save("S_PAChime", reverb(x, 0.3, 1.1, 0.0)[:len(x)], 0.7)


def buzzer():
    """The arena's buzzer: a fat electromechanical blare, two slightly apart tones with a mains rasp."""
    dur = 1.0
    t = t_(dur)
    x = np.zeros(len(t))
    for f0, a in ((196.0, 1.0), (199.0, 0.8)):
        for h in range(1, 40, 2):                                         # band-limited square waves
            if f0 * h < 9000:
                x += a * np.sin(2 * np.pi * f0 * h * t) / h
    x *= 1 + 0.35 * np.sin(2 * np.pi * 120 * t)                           # the rasp
    x = np.tanh(x * 1.3)
    x = band(x, 160, 6500)
    x *= np.clip(t / 0.015, 0, 1) * np.clip((dur - t) / 0.08, 0, 1)
    save("S_Buzzer", reverb(x, 0.2, 1.4, 0.0)[:len(t)], 0.7)


def rip():
    """A dummy's overalls tearing and the stuffing pulled out: crackling tears in jerks, then a soft fwump."""
    rng = np.random.default_rng(52)
    dur = 0.8
    t = t_(dur)
    x = np.zeros(len(t))
    for (t0, t1, rate, a) in ((0.0, 0.2, 900, 0.8), (0.26, 0.5, 1400, 1.0), (0.55, 0.64, 2200, 0.7)):
        tt = t0
        while tt < t1:
            m = int(rng.uniform(0.0003, 0.0012) * SR)
            u = (tt - t0) / (t1 - t0)
            at(x, int(tt * SR), rng.normal(0, 1, m) * a * rng.uniform(0.3, 1.0) * (0.5 + 0.5 * np.sin(np.pi * u)))
            tt += rng.exponential(1 / rate)
    x = band(x, 900, 7000) + band(x, 250, 900) * 0.6
    n = int(0.25 * SR)                                                    # the stuffing
    u = np.arange(n) / SR
    fwump = lp(rng.normal(0, 1, n), 1100) * np.clip(u / 0.03, 0, 1) * np.exp(-u * 14) * 0.5
    at(x, int(0.56 * SR), fwump)
    save("S_Rip", x, 0.75)


def squelch():
    """Mopping up goo: a wet squish with a sweeping throat, a few bubbles popping, a little slurp."""
    rng = np.random.default_rng(53)
    dur = 0.5
    t = t_(dur)
    nz = rng.normal(0, 1, len(t))
    fc = np.interp(t, [0, 0.12, 0.3, 0.5], [320, 950, 520, 380])
    x = np.zeros(len(t))
    hop = 256                                                             # a resonant sweep, block by block
    zi = None
    for i in range(0, len(t), hop):
        b, a = signal.iirpeak(fc[i] / (SR / 2), 7)
        if zi is None:
            zi = signal.lfilter_zi(b, a) * 0
        seg, zi = signal.lfilter(b, a, nz[i:i + hop], zi=zi)
        x[i:i + hop] = seg
    x = x / (np.std(x) + 1e-9) * 0.3
    x *= np.clip(t / 0.015, 0, 1) * np.exp(-t * 5) * (0.75 + 0.25 * np.sin(2 * np.pi * 18 * t))
    for _ in range(6):                                                    # bubbles
        when = rng.uniform(0.05, 0.38)
        L = rng.uniform(0.012, 0.025)
        tt = t_(L)
        f = rng.uniform(250, 450) * (1 + 3 * tt / L)
        at(x, int(when * SR), np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * tt / L) * rng.uniform(0.08, 0.18))
    save("S_Squelch", lp(x, 5000), 0.75)


def phone_ring():
    """An old desk phone: the clapper hammering between two bells (20 strikes a second), then the bells
    ringing out."""
    rng = np.random.default_rng(54)
    dur = 2.0
    x = np.zeros(int(dur * SR))
    bells = [(1180.0, [1.0, 2.62, 4.3]), (1420.0, [1.0, 2.58, 4.4])]
    k = 0
    tt = 0.0
    while tt < 1.62:
        f, ratios = bells[k % 2]
        y = ring([f * r for r in ratios], [7, 12, 20], [1.0, 0.35, 0.15], dur - tt, rng, detune=1.2)
        at(y, 0, burst(int(0.0008 * SR), rng, lo=2000) * 0.3)
        at(x, int(tt * SR), y * (0.85 + 0.15 * rng.random()) * min(1, (tt + 0.05) / 0.08))
        tt += 0.05 + rng.uniform(-0.002, 0.002)
        k += 1
    x = band(x, 500, 7000)
    save("S_PhoneRing", x, 0.7)


JOBS = {
    "S_LiftMotor": lift_motor, "S_LiftDing": lift_ding, "S_LiftGate": lift_gate, "S_LiftThunk": lift_thunk, "S_Keys": keys,
    "S_Click": click, "S_Growl": growl, "S_Roar": roar, "S_Snarl": snarl, "S_Sniff": sniff, "S_BarSlam": bar_slam,
    "S_PAChime": pa_chime, "S_Buzzer": buzzer, "S_Rip": rip, "S_Squelch": squelch, "S_PhoneRing": phone_ring,
}

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for name in sys.argv[1:] or JOBS:
        JOBS[name]()
    print("floor sounds done")
