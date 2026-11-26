#!/usr/bin/env python3
"""
music_bed.py - a simple synthesised music bed: no samples, no licences, deterministic.

usage:
  python3 music_bed.py --bpm 128 --duration 30 --style pulse --out bed.wav [--key A] [--beats beats.json]

styles:
  pulse    kick on every beat, off-beat hats, pumping sub bass, soft pad   (default; tech, launch)
  drive    pulse + clap on 2 and 4 + 16th hats                              (high energy, promos)
  ambient  pad + soft sub, no drums                                         (calm, editorial, explainer)
  minimal  kick + sub only                                                  (lets the sound effects lead)
  mallets  marimba ostinato + glockenspiel on the bars, soft kick, shaker; one layer enters every 2 bars
           (calm product films, isometric, teardown, dark keynote, data stories)
  chip     square-wave arpeggio, triangle bass, noise drums                 (8-bit, pixel, retro screens)
  cinematic low drone, pulsing sub, a struck low hit on each bar, a swell into the end (teasers, reveals)

--ending  loop  = no fade; the last bar's tails wrap onto the start, so a looping Reel/feed video restarts seamlessly
          hit   = the music stops on the last bar line and lands one struck chord that rings to the end
          fade  = a short fade-out (the old default)
          auto  = loop when the length is whole bars, else hit

Pick a tempo that fits whole bars into each 15 s part: 96 bpm = 6 bars, 112 = 7 bars, 128 = 8 bars.
It is a functional bed, not a composed track: offer the user their own licensed track or a
music-generator prompt when the music matters.
"""
import argparse, json, os, sys, wave
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "sound"))

SR = 48000
NOTE = {"C": -9, "C#": -8, "D": -7, "D#": -6, "E": -5, "F": -4, "F#": -3, "G": -2, "G#": -1, "A": 0, "A#": 1, "B": 2}


def saw_soft(f, t, harmonics=7):
    """band-limited, soft saw built from a few harmonics (no filter needed)."""
    out = np.zeros_like(t)
    for k in range(1, harmonics + 1):
        out += np.sin(2 * np.pi * f * k * t) / (k ** 1.3)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bpm", type=float, default=128)
    ap.add_argument("--duration", type=float, required=True)
    ap.add_argument("--style", default="pulse", choices=["pulse", "drive", "ambient", "minimal", "mallets", "chip", "cinematic"])
    ap.add_argument("--ending", default="auto", choices=["auto", "loop", "hit", "fade"])
    ap.add_argument("--key", default="A")
    ap.add_argument("--out", required=True)
    ap.add_argument("--beats", default=None, help="write beat and bar times as JSON")
    ap.add_argument("--seed", type=int, default=7)
    a = ap.parse_args()

    beat = 60.0 / a.bpm
    bars_exact = a.duration / (beat * 4)
    ending = a.ending if a.ending != "auto" else ("loop" if abs(bars_exact - round(bars_exact)) * 4 < .25 else "hit")
    n_out = int(round(a.duration * SR))
    tail = int(2.5 * SR)
    n = n_out + tail                       # render past the end; loop wraps it, others cut it
    t = np.arange(n) / SR
    stop_at = a.duration if ending != "hit" else max(beat * 4, np.floor(a.duration / (beat * 4) - 1e-6) * beat * 4)
    if ending == "hit" and a.duration - stop_at < 1.0:
        stop_at = max(beat * 4, stop_at - beat * 4)
    rng = np.random.default_rng(a.seed)
    L = np.zeros(n); R = np.zeros(n)
    base = 55.0 * 2 ** (NOTE.get(a.key.upper(), 0) / 12)        # A1 = 55 Hz
    prog = [(0, (0, 3, 7)), (-4, (0, 4, 7)), (3, (0, 4, 7)), (-2, (0, 4, 7))]   # i - VI - III - VII
    drums = a.style in ("pulse", "drive", "minimal", "mallets", "cinematic")
    beats = np.arange(0, stop_at - 1e-6, beat)
    bars = np.arange(0, stop_at - 1e-6, beat * 4)
    all_beats = np.arange(0, a.duration, beat); all_bars = np.arange(0, a.duration, beat * 4)

    def add(sig, start, gain=1.0, pan=0.0):
        i0 = int(round(start * SR))
        if i0 >= n: return
        seg = sig[: n - i0] * gain
        L[i0:i0 + len(seg)] += seg * (1 - max(0, pan))
        R[i0:i0 + len(seg)] += seg * (1 + min(0, pan))

    # ---- drums ----
    kt = np.arange(int(.45 * SR)) / SR
    kick = np.sin(2 * np.pi * (45 * kt + (120 - 45) * .03 * (1 - np.exp(-kt / .03)))) * np.exp(-kt / .16)
    kick[:120] += np.linspace(.6, 0, 120) * rng.standard_normal(120) * .3
    ht = np.arange(int(.05 * SR)) / SR
    hat = np.diff(rng.standard_normal(len(ht) + 1)) * np.exp(-ht / .012) * .5
    ct = np.arange(int(.2 * SR)) / SR
    clap = np.diff(rng.standard_normal(len(ct) + 1)) * (np.exp(-ct / .05) + .6 * np.exp(-np.maximum(ct - .012, 0) / .03) * (ct > .012)) * .35
    if a.style in ("mallets", "cinematic"):
        drums = False   # these styles have their own percussion below
    if drums:
        for i, b in enumerate(beats):
            add(kick, b, .9)
            if a.style != "minimal":
                add(hat, b + beat / 2, .55, pan=.15)
            if a.style == "drive":
                if i % 4 in (1, 3): add(clap, b, .9, pan=-.05)
                add(hat, b + beat / 4, .25, pan=-.2); add(hat, b + 3 * beat / 4, .25, pan=-.2)

    # ---- sidechain pump (applied to bass and pad when there is a kick) ----
    pump = np.ones(n)
    if drums:
        for b in beats:
            i0 = int(b * SR); seg = np.arange(min(int(beat * SR), n - i0)) / SR
            pump[i0:i0 + len(seg)] = 1 - .65 * np.exp(-seg / .11)

    bar_len = beat * 4
    if a.style in ("mallets", "chip", "cinematic"):
        other_styles(a, bars, beats, beat, base, prog, add, n, rng)
        bars_for_pad = [] if a.style == "chip" else bars
    else:
        bars_for_pad = bars

    # ---- sub bass + pad, one chord per bar ----
    for j, b0 in enumerate(bars_for_pad):
        root, chord = prog[j % len(prog)]
        i0 = int(b0 * SR); i1 = min(n, int((b0 + bar_len) * SR) + int(.25 * SR))
        tt = (np.arange(i1 - i0)) / SR
        envb = np.minimum(1, tt / .02) * np.minimum(1, np.maximum(0, (bar_len + .2 - tt) / .2))
        fb = base * 2 ** (root / 12)
        if a.style not in ("ambient", "mallets"):   # bass follows the kick: 8th-note pulse
            gate = .55 + .45 * (np.cos(2 * np.pi * tt / (beat / 2)) > -.2)
        else:
            gate = np.ones_like(tt)
        sub = (np.sin(2 * np.pi * fb * tt) + .25 * np.sin(2 * np.pi * fb * 2 * tt)) * envb * gate * {"mallets": .22, "cinematic": .4}.get(a.style, .55)
        L[i0:i1] += sub * pump[i0:i1]; R[i0:i1] += sub * pump[i0:i1]
        if a.style != "minimal":
            envp = np.minimum(1, tt / .35) * np.minimum(1, np.maximum(0, (bar_len + .25 - tt) / .5))
            padL = np.zeros_like(tt); padR = np.zeros_like(tt)
            for iv in chord:
                f = base * 4 * 2 ** ((root + iv) / 12)
                padL += saw_soft(f * .997, tt); padR += saw_soft(f * 1.003, tt)
            g = {"ambient": .11, "mallets": .045, "cinematic": .06}.get(a.style, .07)
            pm = pump[i0:i1] * .5 + .5
            L[i0:i1] += padL * envp * g * pm; R[i0:i1] += padR * envp * g * pm

    # ---- ending ----
    if ending == "hit":
        import synth as SY
        i0 = int(stop_at * SR)
        for k, iv in enumerate((0, 7, 12, 16, 19)):
            x, _ = SY.render("note.marimba" if a.style != "chip" else "chip.blip", seed=k + 3, pitch=base * 4 * 2 ** (iv / 12) / 523.25, dur=3.0)
            m = x.mean(1) * (.35 if k else .45); add(m, stop_at + k * .012, 1.0, pan=(-.3 + .15 * k))
        lt = np.arange(int(2.5 * SR)) / SR
        low = np.sin(2 * np.pi * base * lt) * np.exp(-lt / .9) * .6; add(low, stop_at, 1.0)
    if ending == "loop":
        L[:tail] += L[n_out:n_out + tail]; R[:tail] += R[n_out:n_out + tail]
    L = L[:n_out]; R = R[:n_out]; n = n_out
    fade = np.ones(n); fi = int(.01 * SR)
    if ending != "loop":
        fade[:fi] = np.linspace(0, 1, fi)
        fo = int((min(1.2, a.duration / 6) if ending == "fade" else .25) * SR)
        fade[-fo:] = np.linspace(1, 0, fo) ** 1.5
    L *= fade; R *= fade
    peak = max(np.abs(L).max(), np.abs(R).max(), 1e-9)
    g = 10 ** (-3 / 20) / peak
    pcm = (np.stack([L, R], 1) * g * 32767).clip(-32768, 32767).astype("<i2")
    with wave.open(a.out, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
    if a.beats:
        json.dump({"bpm": a.bpm, "beat": beat, "beats": [round(x, 4) for x in all_beats], "bars": [round(x, 4) for x in all_bars],
                   "ending": ending, "music_stops": round(stop_at, 4) if ending == "hit" else None}, open(a.beats, "w"), indent=1)
    print(f"music_bed: {a.out}  {a.duration:.2f}s  {a.bpm:g} bpm  style={a.style}  bars={len(all_bars)}  ending={ending}"
          + (f" (final chord at {stop_at:.2f}s)" if ending == "hit" else ""))


def other_styles(a, bars, beats, beat, base, prog, add, n, rng):
    """mallets, chip and cinematic layers (the shared sub/pad pass runs after this)."""
    import synth as SY
    pent = [0, 3, 5, 7, 10]            # minor pentatonic over the chord root: any order stays consonant
    if a.style == "mallets":
        sh_t = np.arange(int(.04 * 48000)) / 48000
        shaker = np.diff(rng.standard_normal(len(sh_t) + 1)) * np.exp(-sh_t / .008) * .12
        kt = np.arange(int(.35 * 48000)) / 48000
        soft_kick = np.sin(2 * np.pi * (50 * kt + 40 * .02 * (1 - np.exp(-kt / .02)))) * np.exp(-kt / .12) * .5
        pattern = [0, 2, 4, 1, 3, 2, 4, 0]            # 8 eighths, re-voiced per bar
        for j, b0 in enumerate(bars):
            root, _ = prog[j % len(prog)]
            layer = j // 2                              # additive build: one layer more every 2 bars
            for e in range(8):
                deg = pent[pattern[(e + j) % 8]]; f = base * 8 * 2 ** ((root + deg) / 12)
                x, _ = SY.render("note.marimba", seed=j * 8 + e + 1, pitch=f / 523.25, dur=.6)
                add(x.mean(1), b0 + e * beat / 2, .3 * (1 if e % 2 == 0 else .7), pan=(-.25 if e % 2 else .25))
            if layer >= 1:
                for e in range(16): add(shaker, b0 + e * beat / 4, .7 if e % 2 else 1.0, pan=.3)
            if layer >= 2:
                for k in (0, 2): add(soft_kick, b0 + k * beat, 1.0)
            if layer >= 1:
                x, _ = SY.render("note.glock", seed=j + 50, pitch=base * 16 * 2 ** (root / 12) / 523.25 / 2, dur=1.2)
                add(x.mean(1), b0, .1, pan=.1)
    elif a.style == "chip":
        def sq(f, d, duty=.25):
            ph = (np.cumsum(np.full(int(d * 48000), f)) / 48000) % 1; return np.where(ph < duty, .5, -.5)
        def tri(f, d):
            ph = (np.cumsum(np.full(int(d * 48000), f)) / 48000) % 1; return (2 * np.abs(2 * ph - 1) - 1) * .6
        nz_t = int(.06 * 48000)
        for j, b0 in enumerate(bars):
            root, chord = prog[j % len(prog)]
            for e in range(16):
                iv = (list(chord) + [12])[e % 4]; f = base * 8 * 2 ** ((root + iv) / 12)
                add(sq(f, beat / 4 * .9) * np.linspace(1, .5, int(beat / 4 * .9 * 48000)), b0 + e * beat / 4, .12)
            for e in range(8):
                f = base * 2 * 2 ** (root / 12) * (2 if e % 2 else 1)
                add(tri(f, beat / 2 * .95), b0 + e * beat / 2, .35)
            for k in range(4):
                nzz = np.sign(rng.standard_normal(nz_t // 6)).repeat(6)[:nz_t] * np.exp(-np.arange(nz_t) / 48000 / (.04 if k % 2 else .012))
                add(nzz, b0 + k * beat, .25 if k % 2 else .12)
    elif a.style == "cinematic":
        lt = np.arange(int(1.6 * 48000)) / 48000
        boom = (np.sin(2 * np.pi * (base * .9) * lt) + .3 * np.sin(2 * np.pi * base * 1.8 * lt)) * np.exp(-lt / .5)
        for j, b0 in enumerate(bars):
            add(boom, b0, .55)
            for e in range(8):
                pt = np.arange(int(beat / 2 * 48000)) / 48000
                pulse = np.sin(2 * np.pi * base * 2 ** (prog[j % len(prog)][0] / 12) * pt) * np.exp(-pt / .09)
                add(pulse, b0 + e * beat / 2, .25 * (1 + .6 * (e % 2 == 0)))
        if len(bars):
            d = min(4 * beat * 2, bars[-1] + 4 * beat)
            st = np.arange(int(d * 48000)) / 48000
            sw = sum(np.sin(2 * np.pi * base * 4 * r * st) / (k + 1) for k, r in enumerate((1, 1.5, 2, 3))) * (st / d) ** 3 * .25
            add(sw, bars[-1] + 4 * beat - d, 1.0)


if __name__ == "__main__":
    main()
