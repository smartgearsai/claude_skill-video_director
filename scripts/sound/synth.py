#!/usr/bin/env python3
"""
synth.py - designed sound effects made in code, aimed at how professional motion-design effects are built.

usage:
  python3 synth.py list                                   every sound and its variants
  python3 synth.py render pop.chirp --seed 3 --out pop.wav [--dur 1.2] [--pitch 1.0] [--step 2]
  python3 synth.py check                                  measure every recipe against its targets
  python3 synth.py audition --out DIR                     every sound as WAV + an HTML page to listen to them

The design targets come from measurements of professional launch and motion films (see references/sound.md):
one gesture per sound (a pitch move or a gate), band-limited on purpose (UI sounds stay out of 300 Hz-1 kHz,
typing has nothing under 2 kHz, thumps live under 150 Hz), hard ends instead of long ring-outs, mono for objects and
wide only for textures. Every sound is deterministic for a given seed, and a different seed gives a different take
(so repeated cues never sound like one sample on a loop).

Each recipe returns (stereo array, marks); marks["hit"] is the moment the sound "lands" (a riser's end, an impact's
body, a whoosh's peak), which sfx.py aligns to the frame.
"""
import argparse, json, os, sys, zlib
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dsp import (SR, secs, rng, noise, lp, hp, bp, tilt, moving_band, sweep, glide_curve, osc, modal, karplus,
                 env_ad, gate, concave_rise, fade, to_stereo, measure, peak_norm, write_wav)


def _out(x, hit=None, pan=0.0, width=0.0, r=None, ceil=-1.0):
    x = fade(np.asarray(x, float), .0005, .003)
    st = to_stereo(peak_norm(x, ceil), pan, width, r)
    m = measure(st)
    return st, {"hit": round(hit if hit is not None else m["peak"], 4)}


# ======================================================================= UI and taps
def tick(r, variant="ping", pitch=1.0, **_):
    """hover tick: 20-40 ms, a single high partial or a filtered noise tick whose peak falls."""
    if variant == "ping":
        f = r.uniform(7000, 10500) * pitch; t = secs(.03)
        x = np.sin(2 * np.pi * f * t) * np.exp(-t / .006)
        x += .25 * bp(noise(.03, r), 5000, 12000) * np.exp(-t / .002)
        return _out(x, 0.0)
    d = .035; n = noise(d, r)
    x = moving_band(n, [8000 * pitch, 5200 * pitch, 3600 * pitch], .6) * env_ad(d, .0008, .007)
    return _out(hp(x, 2200), 0.0)


def click(r, variant="tink", pitch=1.0, **_):
    """UI click: attack 0-3 ms, gone in 6-16 ms. 'tink' = tonal 5-8 kHz partials; 'mouse' = a body near 430 Hz."""
    if variant == "tink":
        d = .05; t = secs(d)
        x = modal([5200 * pitch, 6900 * pitch, 8300 * pitch], [.006, .004, .003], [1, .6, .35], d, r, .01)
        x += .5 * hp(noise(d, r), 4000) * np.exp(-t / .0012)
        return _out(gate(x, .04), 0.0)
    d = .07; t = secs(d)
    press = bp(noise(d, r), 300, 5000) * np.exp(-t / .004) + .6 * np.sin(2 * np.pi * 430 * pitch * t) * np.exp(-t / .009)
    rel = np.zeros_like(press); k = int(.045 * SR)
    rel[k:] = .35 * (bp(noise(d, r), 1500, 7000) * np.exp(-t / .002))[:len(rel) - k]
    return _out(press + rel, 0.0)


def key(r, variant="soft", pitch=1.0, **_):
    """typing key. 'soft' = designed: high-passed noise 3-12 kHz only, convex; 'mech' = adds a small thock body."""
    d = .07; t = secs(d)
    c = r.uniform(7000, 10000) * pitch
    x = bp(noise(d, r), c / 2.2, min(c * 1.6, 20000), 3) * env_ad(d, r.uniform(.002, .004), .011, hold=.006)
    x = hp(x, 2500, 4)
    if variant == "mech":
        x = x * .8 + .5 * modal([380 * pitch, 910 * pitch], [.012, .006], [1, .4], d, r, .03) * (t < .05)
    return _out(gate(x, .065), 0.0)


def pop(r, variant="soft", pitch=1.0, **_):
    """pop. 'chirp' = sine falling ~5 octaves in 110 ms after a 20 ms blip; 'blip' = a gated 1.2 kHz box;
    'soft' = a rounded mid pop (~550 Hz, 0.14 s) for elements arriving."""
    if variant == "chirp":
        pre_t = secs(.02); pre = .5 * np.sin(2 * np.pi * 3000 * pitch * pre_t) * np.exp(-pre_t / .006)
        s, _ = sweep(9800 * pitch, 350 * pitch, .11)
        s *= env_ad(.11, .03, .02, hold=.02)
        return _out(np.concatenate([pre, s]), .035)
    if variant == "blip":
        d = .075; t = secs(d); f = 1200 * pitch
        x = np.sin(2 * np.pi * f * t) + .35 * np.sin(4 * np.pi * f * t) + .15 * np.sin(6 * np.pi * f * t)
        g = np.clip(t / .002, 0, 1) * np.clip((.07 - t) / .007, 0, 1)
        return _out(x * g, 0.0)
    d = .16; f = glide_curve([(0, 760 * pitch), (.25, 560 * pitch), (1, 470 * pitch)], d)
    x = osc(f, ((1, 1), (2, .18), (3, .05))) * env_ad(d, .018, .035, hold=.03)
    return _out(gate(x, .15), .018)


def land(r, variant="round", pitch=1.0, **_):
    """element pop-in: a thump body at 80-150 Hz plus a short 1-10 kHz tick ~35 dB down; 'double' = two bodies 65 ms apart."""
    d = .22
    f = glide_curve([(0, 150 * pitch), (.3, 110 * pitch), (1, 92 * pitch)], d)
    body = fade(osc(f, ((1, 1), (2, .12))) * env_ad(d, .014, .04, hold=.03), 0, .03)
    tk = .02 * bp(noise(.03, r), 1000, 10000) * np.exp(-secs(.03) / .006)
    body[:len(tk)] += tk
    if variant == "double":
        k = int(.065 * SR); b2 = np.zeros(len(body) + k); b2[:len(body)] += body; b2[k:] += .7 * body
        body = b2
    return _out(gate(body, len(body) / SR - .002), .014, width=.25, r=r)


def tap(r, variant="finger", pitch=1.0, **_):
    """light tap: a ~150 Hz thump with a faint click, ~0.1 s."""
    d = .1; t = secs(d)
    x = np.sin(2 * np.pi * 150 * pitch * t) * env_ad(d, .01, .015) + .08 * hp(noise(d, r), 3000) * np.exp(-t / .002)
    return _out(gate(x, .095), .01)


def knock(r, variant="wood", pitch=1.0, **_):
    """a struck block: inharmonic modes near 400 Hz-2 kHz with short decays (wood, plastic)."""
    d = .16
    if variant == "plastic":
        fr = [2900, 4600, 6100]; dec = [.02, .012, .008]
    else:
        fr = [420, 1040, 1890]; dec = [.05, .025, .012]
    x = modal([f * pitch for f in fr], dec, [1, .55, .3], d, r, .02)
    x += .4 * bp(noise(d, r), 800, 6000) * np.exp(-secs(d) / .0015)
    return _out(gate(x, .15), 0.0)


def ding(r, variant="notify", pitch=1.0, step=0, **_):
    """notification: a struck tone near 2 kHz with one inharmonic partial near 3.4x; stops at ~0.3 s.
    Successive dings step up a semitone (step=1, 2, ...)."""
    f = 1900 * pitch * 2 ** (step / 12); d = .32; t = secs(d)
    x = (np.sin(2 * np.pi * f * t) * np.exp(-t / .05) + .4 * np.sin(2 * np.pi * f * 3.4 * t) * np.exp(-t / .02))
    x *= np.clip(t / .003, 0, 1)
    return _out(gate(x, .3, .02), .003, width=.15, r=r)


def chime(r, variant="glock", pitch=1.0, step=0, **_):
    """success: two struck bar notes a fifth apart (glockenspiel partials 1 : 2.76 : 5.4), gated at 0.9 s."""
    base = 1568 * pitch * 2 ** (step / 12); out = np.zeros(int(.95 * SR))
    for k, (f, at) in enumerate([(base, 0.0), (base * 1.5, .09)]):
        n = modal([f, f * 2.76, f * 5.4], [.35, .12, .05], [1, .35, .12], .8, r, .002)
        i = int(at * SR); out[i:i + len(n)] += n[:len(out) - i] * (1 if k else .8)
    return _out(gate(out, .9, .05), 0.0, width=.3, r=r)


def count(r, variant="blip", pitch=1.0, step=0, **_):
    """one step of a counter: a short pitched blip on a pentatonic ladder (step = rung)."""
    scale = [0, 2, 4, 7, 9]; semis = 12 * (step // 5) + scale[step % 5]
    f = 880 * pitch * 2 ** (semis / 12); d = .05; t = secs(d)
    x = (np.sin(2 * np.pi * f * t) + .2 * np.sin(4 * np.pi * f * t)) * env_ad(d, .002, .012)
    return _out(x, 0.0)


def error(r, variant="soft", pitch=1.0, **_):
    """a gentle 'no': two blips a semitone apart, falling."""
    out = []
    for f in (740 * pitch, 698 * pitch):
        d = .09; t = secs(d); out.append(np.sin(2 * np.pi * f * t) * env_ad(d, .004, .03) * .8)
        out.append(np.zeros(int(.03 * SR)))
    return _out(np.concatenate(out), 0.0)


# ======================================================================= movement
def whoosh(r, variant="air", pitch=1.0, dur=.42, **_):
    """fast whoosh: band-passed noise whose centre sweeps up and back, rising ~70 % of its length, falling fast."""
    d = max(.25, dur); n = tilt(noise(d, r), -3)
    x = moving_band(n, [380 * pitch, 800 * pitch, 1600 * pitch, 1000 * pitch, 520 * pitch], .75)
    x += .35 * lp(noise(d, r), 260, 2)
    u = np.linspace(0, 1, len(x)); pk = .68
    e = np.where(u < pk, (u / pk) ** 2.2, np.exp(-(u - pk) / .08))
    return _out(x * e, d * pk, width=.1, r=r)


def swell(r, variant="low", pitch=1.0, dur=.8, **_):
    """the designed 'big whoosh': a low swell (most energy under 150 Hz) whose centroid falls ~2 octaves,
    rising 0.2 s into the peak, -20 dB 0.1 s after, plus a faint air layer ~25 dB down."""
    d = max(.5, dur); t = secs(d); u = t / d; pk = .55
    e = np.where(u < pk, (u / pk) ** 2.5, np.exp(-(u - pk) * d / .07))
    sub_f = glide_curve([(0, 120 * pitch), (pk, 75 * pitch), (1, 45 * pitch)], d)
    low = osc(sub_f, ((1, 1), (2, .25))) * .7 + lp(noise(d, r), 160, 3) * 2.2
    air = .06 * moving_band(noise(d, r), [5000, 3000, 1800], .8)
    return _out((low + air) * e, d * pk, width=.1, r=r)


def zip_(r, variant="up", pitch=1.0, **_):
    """tonal zip: an exponential glide plus two harmonics. up = 100 Hz -> 6 kHz in 0.22 s, ending on its mark;
    down = 7 kHz -> 420 Hz in 70 ms; arc = 1 -> 3 -> 1 kHz in 0.25 s."""
    if variant == "down":
        d = .07; f = glide_curve([(0, 7200 * pitch), (1, 420 * pitch)], d); hit = .025
    elif variant == "arc":
        d = .25; f = glide_curve([(0, 1000 * pitch), (.5, 3000 * pitch), (1, 1000 * pitch)], d); hit = .125
    else:
        d = .22; f = glide_curve([(0, 100 * pitch), (1, 6000 * pitch)], d); hit = d
    x = osc(f, ((1, 1), (2, .25), (3, .1))) * env_ad(d, .025, 1e9) * np.clip((d - secs(d)) / .006, 0, 1)
    return _out(x, hit)


def riser(r, variant="stutter", pitch=1.0, dur=1.0, **_):
    """riser that ENDS on its mark: a stutter gate speeding up (24 -> 20 ms), a tonal layer climbing 2 -> 8 kHz
    and a low drone, rising concave (most of it in the last third). 'noise' = a plain high noise riser."""
    d = max(.6, dur); t = secs(d); u = t / d
    lvl = concave_rise(d, 3.0) * .97 + .03
    hi = moving_band(noise(d, r), [1500, 3000, 6000, 9000], .6)
    if variant == "noise":
        return _out(hi * lvl, d, width=.25, r=r)
    tone_f = glide_curve([(0, 2000 * pitch), (.66, 3600 * pitch), (1, 8000 * pitch)], d)
    tone = osc(tone_f, ((1, 1), (2, .2)))
    drone = lp(noise(d, r), 400, 2) * 1.5 + .4 * np.sin(2 * np.pi * 55 * pitch * t)
    period = .024 - .004 * u
    gate_sig = ((np.cumsum(1 / period) / SR) % 1 < .55).astype(float)
    gate_sig = lp(gate_sig, 900, 1)
    x = (hi * .9 + tone * .35) * gate_sig * lvl + drone * (.12 + .3 * lvl)
    x *= np.clip((d - t) / .004, 0, 1)
    return _out(x, d, width=.2, r=r)


def swish(r, variant="paper", pitch=1.0, dur=.3, **_):
    """paper / page swish: 1-6 kHz noise with a fast rise and a dull fall, plus a few crinkle grains."""
    d = max(.18, dur); t = secs(d); u = t / d
    x = moving_band(noise(d, r), [2500 * pitch, 4000 * pitch, 1800 * pitch], .9) * np.where(u < .35, (u / .35) ** 1.5, np.exp(-(u - .35) / .2))
    for _ in range(6):
        i = int(r.uniform(.1, .8) * len(x)); g = hp(noise(.006, r), 3000) * np.exp(-secs(.006) / .0015) * .4
        x[i:i + len(g)] += g[:len(x) - i]
    return _out(x, d * .35, width=.3, r=r)


# ======================================================================= weight
def hit(r, variant="punch", pitch=1.0, **_):
    """a short punchy cut hit (~0.28 s, two thirds under 150 Hz): a pitch-dropping body + a noise transient, gated."""
    d = .3; t = secs(d)
    f = glide_curve([(0, 180 * pitch), (.15, 70 * pitch), (1, 48 * pitch)], d)
    body = osc(f, ((1, 1), (2, .2))) * env_ad(d, .003, .07)
    tr = .5 * bp(noise(d, r), 800, 9000) * np.exp(-t / .006)
    return _out(gate(body + tr, .28, .015), .003)


def impact(r, variant="designed", pitch=1.0, **_):
    """reveal impact: a broadband transient, a sub body that swells to its peak ~0.1 s later, a granular low
    rumble tail (grains every ~28 ms, slowing) and a hard gate at ~1 s. The mark is the body's peak."""
    d = 1.1; t = secs(d)
    tr = .6 * bp(noise(d, r), 500, 12000) * np.exp(-t / .008)
    f = glide_curve([(0, 95 * pitch), (.2, 78 * pitch), (1, 58 * pitch)], d)
    body = osc(f, ((1, 1), (2, .3), (3, .08))) * env_ad(d, .09, .25, hold=.04, shape=.6)
    rumble = np.zeros(len(t)); tt = .12
    while tt < .95:
        g = lp(noise(.05, r), 300, 2) * np.exp(-secs(.05) / .012); i = int(tt * SR)
        rumble[i:i + len(g)] += g[:len(rumble) - i] * np.exp(-(tt - .12) / .35)
        tt += .028 * (1 + (tt - .12) * .3)
    x = tr + body + 1.6 * rumble
    st, m = _out(gate(x, 1.0, .03), None, width=.0, r=r)
    wide = to_stereo(peak_norm(1.6 * rumble, -12), 0, .9, r)[:len(st)]
    st[:len(wide)] += wide * .35
    return st, {"hit": .09}


def sub(r, variant="drop", pitch=1.0, **_):
    """sub drop: 64 -> 44 Hz over 0.75 s, blooming ~0.35 s after a bright transient; ~40 dB/s decay; narrow."""
    d = 1.3; t = secs(d)
    f = glide_curve([(0, 64 * pitch), (.58, 44 * pitch), (1, 42 * pitch)], d)
    body = osc(f, ((1, 1), (2, .15))) * env_ad(d, .35, .2, shape=.7)
    tr = .35 * bp(noise(d, r), 2000, 12000) * np.exp(-t / .01)
    return _out(gate(body + tr, 1.25, .05), 0.0)


def stamp(r, variant="rubber", pitch=1.0, **_):
    """a stamp landing: a pitch-dropping boom, a click and a little paper crackle."""
    d = .35; t = secs(d)
    f = glide_curve([(0, 110 * pitch), (1, 52 * pitch)], d)
    x = osc(f) * env_ad(d, .004, .06) + .5 * bp(noise(d, r), 1500, 8000) * np.exp(-t / .004)
    for _ in range(8):
        i = int(r.uniform(.005, .12) * SR); g = hp(noise(.004, r), 3500) * .15
        x[i:i + len(g)] += g
    return _out(gate(x, .33, .02), .004)


def shutter(r, variant="camera", pitch=1.0, **_):
    """camera shutter: two mechanical clicks ~45 ms apart with a little rattle."""
    d = .12; x = np.zeros(int(d * SR))
    for at, g in ((0, 1.0), (.045, .7)):
        c = bp(noise(.02, r), 1800, 9000) * np.exp(-secs(.02) / .003) * g
        c += .3 * modal([2300 * pitch, 3700 * pitch], [.008, .005], [1, .6], .02, r)
        i = int(at * SR); x[i:i + len(c)] += c
    return _out(x, 0.0)


# ======================================================================= tonal endings and textures
def sting(r, variant="chirp", pitch=1.0, **_):
    """logo sting. 'chirp' = a falling chirp 1.5 kHz -> 150 Hz in 85 ms landing on a low hum (~72 Hz with
    harmonics) that sinks ~0.6 octave and rings ~0.9 s; 'chord' = a struck mallet chord with a 2.5 s gated tail."""
    if variant == "chord":
        d = 2.8; out = np.zeros(int(d * SR)); root = 261.6 * pitch
        for k, ratio in enumerate([1, 1.26, 1.5, 2.0, 2.52]):
            f = root * ratio
            n = modal([f, f * 4.0, f * 9.2], [.9, .25, .06], [1, .25, .06], d, r, .001)
            i = int(k * .012 * SR); out[i:] += n[:len(out) - i] * (1 - k * .1)
        out += .3 * osc(glide_curve([(0, root / 2), (1, root / 2)], d)) * env_ad(d, .01, .8)
        return _out(gate(out, 2.6, .25), 0.0, width=.35, r=r)
    ch, _ = sweep(1500 * pitch, 150 * pitch, .085)
    ch *= env_ad(.085, .004, 1e9) * np.clip((.085 - secs(.085)) / .02, 0, 1)
    d = 1.0; f = glide_curve([(0, 76 * pitch), (1, 76 * pitch * 2 ** -.6)], d)
    hum = osc(f, ((1, .55), (2, .6), (3, .5), (4, .35), (5, .2))) * env_ad(d, .01, .22, hold=.05)
    out = np.zeros(len(ch) + len(hum))
    out[:len(ch)] += ch * 1.2; out[len(ch) - int(.01 * SR):len(ch) - int(.01 * SR) + len(hum)] += hum
    return _out(gate(out, len(out) / SR - .01, .08), .0)


def glitch(r, variant="burst", pitch=1.0, dur=.6, **_):
    """glitch that ENDS on its mark: sparse high crackle, then broadband bursts speeding up (32 -> 22 ms), fully wide."""
    d = max(.35, dur); x = np.zeros((int(d * SR), 2))
    crack_end = d * .35
    for _ in range(int(40 * crack_end)):
        i = int(r.uniform(0, crack_end) * SR); g = hp(noise(.002, r), 4000) * .3
        ch = r.integers(0, 2); x[i:i + len(g), ch] += g[:len(x) - i]
    tt = crack_end; per = .032
    while tt < d - .01:
        b = lp(tilt(noise(.012, r), 4), 12000, 2) * np.hanning(int(round(.012 * SR)))
        i = int(tt * SR); j = min(len(x), i + len(b))
        x[i:j, 0] += b[:j - i] * r.uniform(.5, 1); x[i:j, 1] += np.roll(b, 37)[:j - i] * r.uniform(.5, 1)
        tt += per; per = max(.022, per - .0012)
    x = peak_norm(x, -1); x[-int(.003 * SR):] *= np.linspace(1, 0, int(.003 * SR))[:, None]
    return x, {"hit": round(d, 4)}


def shimmer(r, variant="sparkle", pitch=1.0, dur=1.8, **_):
    """granular sparkle: short partial grains every ~20 ms between 1 and 10 kHz over one steady ~500 Hz tone; wide."""
    d = max(1.0, dur); n = int(d * SR); x = np.zeros((n, 2)); t = secs(d); u = t / d
    env = np.where(u < .28, u / .28, np.exp(-(u - .28) / .3))
    tone = .25 * np.sin(2 * np.pi * 500 * pitch * t) * env
    x += tone[:, None]
    tt = 0.0
    while tt < d - .05:
        f = 2 ** r.uniform(np.log2(1000), np.log2(10000)) * pitch; gd = .03; gt = secs(gd)
        g = np.sin(2 * np.pi * f * gt) * np.hanning(len(gt)) * .5 * np.interp(tt, t, env)
        i = int(tt * SR); p = r.uniform(-1, 1)
        x[i:i + len(g), 0] += g * np.cos((p + 1) * np.pi / 4); x[i:i + len(g), 1] += g * np.sin((p + 1) * np.pi / 4)
        tt += r.uniform(.014, .026)
    return peak_norm(x, -1), {"hit": round(d * .28, 4)}


def drop(r, variant="water", pitch=1.0, **_):
    """water drop: a resonant bubble whose pitch flicks up, decaying fast."""
    d = .12; t = secs(d)
    f = glide_curve([(0, 900 * pitch), (.12, 1700 * pitch), (1, 1900 * pitch)], d)
    x = osc(f) * env_ad(d, .001, .02)
    return _out(x, 0.0)


# ======================================================================= notes (accents, counting, beds)
def note(r, variant="marimba", pitch=1.0, step=0, dur=None, **_):
    """one musical note: marimba (1 : 3.9 : 9.2), glock (1 : 2.76 : 5.4), kalimba, pluck (Karplus-Strong), bell (FM-ish)."""
    f = 523.25 * pitch * 2 ** (step / 12)
    if variant == "pluck":
        d = dur or 1.2; x = karplus(f, d, r, .994, .55) * env_ad(d, .001, d)
        return _out(x, 0.0)
    if variant == "glock":
        d = dur or 1.0; x = modal([f * 2, f * 5.52, f * 10.8], [.45, .15, .05], [1, .3, .1], d, r)
    elif variant == "kalimba":
        d = dur or .9; x = modal([f, f * 5.9, f * 11.2], [.35, .05, .02], [1, .25, .08], d, r)
        x += .3 * bp(noise(d, r), 1500, 6000) * np.exp(-secs(d) / .002)
    elif variant == "bell":
        d = dur or 2.0; t = secs(d); mod = 1.4 * np.exp(-t / .4) * np.sin(2 * np.pi * f * 3.5 * t)
        x = np.sin(2 * np.pi * f * t + mod) * np.exp(-t / .7)
    else:
        d = dur or .8; x = modal([f, f * 3.9, f * 9.2], [.28, .06, .02], [1, .2, .05], d, r)
        x += .2 * lp(noise(d, r), 3000) * np.exp(-secs(d) / .003)
    x *= np.clip(secs(d) / .0015, 0, 1)
    return _out(x, 0.0)


def chip(r, variant="blip", pitch=1.0, step=0, **_):
    """8-bit sounds from square and noise channels: blip, up (arpeggio), down, coin (two notes), noise (a burst)."""
    f = 660 * pitch * 2 ** (step / 12)
    def sq(fr, d, duty=.5):
        ph = (np.cumsum(np.full(int(d * SR), fr)) / SR) % 1
        return np.where(ph < duty, .5, -.5)
    if variant == "noise":
        d = .12; n = np.sign(r.standard_normal(int(d * SR // 8))).repeat(8)[:int(d * SR)] * .5
        return _out(n * env_ad(d, .001, .03), 0.0)
    if variant == "coin":
        x = np.concatenate([sq(f * 2, .06), sq(f * 2 * 1.335, .16) * np.exp(-secs(.16) / .07)])
        return _out(x, 0.0)
    if variant in ("up", "down"):
        notes = [0, 4, 7, 12] if variant == "up" else [12, 7, 4, 0]
        x = np.concatenate([sq(f * 2 ** (k / 12), .045, .25) for k in notes]) * np.linspace(1, .6, int(.045 * SR) * 4)
        return _out(x, 0.0)
    d = .07; x = sq(f, d, .25) * env_ad(d, .001, .04)
    return _out(x, 0.0)


RECIPES = {
    "tick": (tick, ["ping", "noise"]), "click": (click, ["tink", "mouse"]), "key": (key, ["soft", "mech"]),
    "pop": (pop, ["soft", "chirp", "blip"]), "land": (land, ["round", "double"]), "tap": (tap, ["finger"]),
    "knock": (knock, ["wood", "plastic"]), "ding": (ding, ["notify"]), "chime": (chime, ["glock"]),
    "count": (count, ["blip"]), "error": (error, ["soft"]), "whoosh": (whoosh, ["air"]), "swell": (swell, ["low"]),
    "zip": (zip_, ["up", "down", "arc"]), "riser": (riser, ["stutter", "noise"]), "swish": (swish, ["paper"]),
    "hit": (hit, ["punch"]), "impact": (impact, ["designed"]), "sub": (sub, ["drop"]), "stamp": (stamp, ["rubber"]),
    "shutter": (shutter, ["camera"]), "sting": (sting, ["chirp", "chord"]), "glitch": (glitch, ["burst"]),
    "shimmer": (shimmer, ["sparkle"]), "drop": (drop, ["water"]),
    "note": (note, ["marimba", "glock", "kalimba", "pluck", "bell"]), "chip": (chip, ["blip", "up", "down", "coin", "noise"]),
}

# measured targets each recipe must stay inside (from the pro-film measurements; see references/sound.md)
TARGETS = {
    "tick.ping": {"dur": (.015, .06), "centroid_hz": (3000, 12000), "under2k_db": (-99, -15)},
    "tick.noise": {"dur": (.015, .06), "centroid_hz": (3000, 12000), "under2k_db": (-99, -12)},
    "click.tink": {"dur": (.02, .07), "centroid_hz": (4500, 11000), "attack_ms": (0, 4)},
    "key.soft": {"dur": (.04, .09), "under2k_db": (-99, -25), "attack_ms": (0, 6)},
    "pop.chirp": {"dur": (.1, .16)}, "pop.blip": {"dur": (.05, .09)},
    "pop.soft": {"dur": (.1, .18), "centroid_hz": (350, 1400)},
    "land.round": {"dur": (.14, .27), "low150_share": (.7, 1), "attack_ms": (5, 25)},
    "tap.finger": {"dur": (.07, .12), "low150_share": (.5, 1)},
    "ding.notify": {"dur": (.2, .4), "centroid_hz": (1500, 7000), "attack_ms": (0, 15)},
    "whoosh.air": {"dur": (.25, 1.0), "centroid_hz": (300, 2000)}, "swell.low": {"dur": (.5, 1.0), "low150_share": (.75, 1)},
    "zip.up": {"dur": (.15, .3)}, "zip.down": {"dur": (.05, .1)},
    "riser.stutter": {"dur": (.8, 1.6)}, "hit.punch": {"dur": (.2, .35), "low150_share": (.6, 1)},
    "impact.designed": {"dur": (.6, 1.3), "low150_share": (.75, 1)},
    "sub.drop": {"dur": (.8, 1.5), "low150_share": (.85, 1)},
    "sting.chirp": {"dur": (.8, 1.5), "centroid_hz": (100, 600)}, "glitch.burst": {"dur": (.35, .8), "centroid_hz": (4000, 16000)},
    "shimmer.sparkle": {"dur": (1.0, 2.6)},
}


def render(name, seed=1, **kw):
    role, _, variant = name.partition(".")
    if role not in RECIPES:
        raise KeyError(f"unknown sound '{role}' (try: {', '.join(RECIPES)})")
    fn, variants = RECIPES[role]
    variant = variant or variants[0]
    if variant not in variants:
        raise KeyError(f"'{role}' has variants {variants}")
    kw = {k: v for k, v in kw.items() if v is not None}
    x, marks = fn(rng(seed * 7919 + zlib.crc32(name.encode()) % 100000), variant=variant, **kw)
    return np.asarray(x, float), marks


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["list", "render", "check", "audition"])
    ap.add_argument("name", nargs="?"); ap.add_argument("--seed", type=int, default=1); ap.add_argument("--out")
    ap.add_argument("--dur", type=float); ap.add_argument("--pitch", type=float, default=1.0); ap.add_argument("--step", type=int, default=0)
    a = ap.parse_args()
    if a.cmd == "list":
        for k, (fn, v) in RECIPES.items():
            print(f"{k:8} {', '.join(v):28} {(fn.__doc__ or '').strip().splitlines()[0]}")
        return
    if a.cmd == "render":
        x, marks = render(a.name, a.seed, dur=a.dur, pitch=a.pitch, step=a.step)
        write_wav(a.out or f"{a.name}.wav", x); print(json.dumps({**measure(x), **marks}))
        return
    if a.cmd == "check":
        bad = 0
        for role, (fn, variants) in RECIPES.items():
            for v in variants:
                nm = f"{role}.{v}"; x, marks = render(nm, 1); m = measure(x)
                fails = [f"{k}={m.get(k)} not in {lo}-{hi}" for k, (lo, hi) in TARGETS.get(nm, {}).items() if not (lo <= m.get(k, -1e9) <= hi)]
                bad += bool(fails)
                print(f"{'FAIL' if fails else 'ok  '} {nm:18} dur {m['dur']:.3f}s  attack {m.get('attack_ms')} ms  centroid {m['centroid_hz']} Hz  "
                      f"<150Hz {m['low150_share']:.2f}  <2kHz {m['under2k_db']} dB  corr {m.get('correlation')}" + (f"  <- {'; '.join(fails)}" if fails else ""))
        sys.exit(1 if bad else 0)
    if a.cmd == "audition":
        out = a.out or "audition"; os.makedirs(out, exist_ok=True); rows = []
        for role, (fn, variants) in RECIPES.items():
            for v in variants:
                for s in (1, 2):
                    nm = f"{role}.{v}"; x, _ = render(nm, s); f = f"{nm}-{s}.wav"; write_wav(os.path.join(out, f), x)
                    rows.append((nm, s, f, (fn.__doc__ or "").strip().splitlines()[0]))
        html = ["<!doctype html><meta charset=utf-8><title>Sound audition</title><style>body{font:14px system-ui;background:#111;color:#eee;"
                "max-width:900px;margin:24px auto;padding:0 16px}td{padding:4px 10px;border-bottom:1px solid #333}audio{height:28px}</style>"
                "<h1>Synth sound audition</h1><p>Two takes of every sound. Listen on headphones; note the ones to keep or drop.</p><table>"]
        for nm, s, f, doc in rows:
            html.append(f"<tr><td>{nm}</td><td>take {s}</td><td><audio controls preload=none src='{f}'></audio></td><td>{doc}</td></tr>")
        open(os.path.join(out, "index.html"), "w").write("".join(html) + "</table>")
        print(f"{len(rows)} files + index.html in {out}")


if __name__ == "__main__":
    main()
