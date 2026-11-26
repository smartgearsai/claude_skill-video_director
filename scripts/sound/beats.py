#!/usr/bin/env python3
"""
beats.py - the beat grid of a music track, checked against its kick drums, and how well the film's cuts sit on it.

usage:
  python3 beats.py track.mp3 --out beats.json [--plot beatgrid.png]
  python3 beats.py track.mp3 --events out/part1/events.json [--names cut1,cut2,mark]   cut-to-beat errors + best start

What it does:
  - tempo from the onset envelope (70-180 BPM), then beats by dynamic programming (follows small tempo drift);
  - the off-beat check: beat trackers sometimes lock half a beat late. It compares the kick-band energy on the beats
    with the energy half a beat away and shifts the grid when the kicks sit between the lines (and says so);
  - downbeats: the beat phase (of 4) with the strongest low end;
  - with --events: for each named event, the distance to the nearest beat, and the music start offset (where to begin
    the track, stitch.py --music-start) that puts the most cuts on beats. Move the picture if it is a big cut that
    misses; move the music start if most of them miss by the same amount.
  - --plot: the first 4 bars as a picture (low-passed waveform, beat lines, downbeats thicker) to check the grid by eye.
numpy only.
"""
import argparse, json, os, subprocess, sys, zlib, struct
import numpy as np

SR = 22050; HOP = 256; NFFT = 1024


def load(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True).stdout
    return np.frombuffer(raw, np.float32).astype(np.float64)


def onset_env(x):
    n = 1 + (len(x) - NFFT) // HOP
    idx = np.arange(NFFT)[None, :] + HOP * np.arange(n)[:, None]
    S = np.abs(np.fft.rfft(x[idx] * np.hanning(NFFT), axis=1))
    L = np.log1p(100 * S)
    flux = np.maximum(0, np.diff(L, axis=0, prepend=L[:1]))
    f = np.fft.rfftfreq(NFFT, 1 / SR)
    full = flux.sum(1); low = flux[:, f < 150].sum(1); lowE = S[:, f < 150].sum(1)
    norm = lambda v: (v - v.mean()) / (v.std() + 1e-9)
    return norm(full), norm(low), lowE


def tempo(env):
    fps = SR / HOP; ac = np.correlate(env, env, "full")[len(env) - 1:]
    lags = np.arange(len(ac)); bpm = 60 * fps / np.maximum(lags, 1)
    ok = (bpm >= 70) & (bpm <= 180)
    w = np.exp(-.5 * (np.log2(np.maximum(bpm, 1) / 120) / .9) ** 2)
    score = np.where(ok, ac * w, -np.inf)
    lag = int(np.argmax(score))
    return 60 * fps / lag, lag


def track(env, period, alpha=100.0):
    n = len(env); score = env.copy(); back = -np.ones(n, int)
    lo, hi = int(period / 2), int(period * 2)
    for t in range(lo, n):
        a, b = max(0, t - hi), t - lo
        if b <= a: continue
        prev = np.arange(a, b)
        cand = score[prev] - alpha * np.log((t - prev) / period) ** 2
        k = int(np.argmax(cand)); score[t] = env[t] + cand[k]; back[t] = prev[k]
    t = int(np.argmax(score[-int(period * 2):])) + n - int(period * 2)
    beats = []
    while t >= 0:
        beats.append(t); t = back[t]
    return np.array(beats[::-1])


def png(path, img):
    h, w, _ = img.shape
    raw = b"".join(b"\x00" + img[y].astype(np.uint8).tobytes() for y in range(h))
    def chunk(t, d): return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    open(path, "wb").write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) +
                           chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("track"); ap.add_argument("--out"); ap.add_argument("--plot"); ap.add_argument("--events"); ap.add_argument("--names")
    a = ap.parse_args()
    x = load(a.track)
    if len(x) < SR * 2: sys.exit("track too short")
    full, low, lowE = onset_env(x); fps = SR / HOP
    env = full + .7 * low
    bpm, lag = tempo(env)
    beats = track(env, lag)
    # off-beat check against the kicks
    half = lag // 2
    on = lowE[np.clip(beats, 0, len(lowE) - 1)].mean(); off = lowE[np.clip(beats + half, 0, len(lowE) - 1)].mean()
    shifted = bool(off > on * 1.25)
    if shifted:
        beats = beats + half
    beats = beats[beats < len(env)]
    bt = beats * HOP / SR + NFFT / 2 / SR
    # 1) for steady music, a straight line through the tracked beats (one tempo, no frame jitter)
    idx = np.arange(len(bt)); steady = False
    if len(bt) > 6:
        keep = np.ones(len(bt), bool)
        for _ in range(3):
            A = np.polyfit(idx[keep], bt[keep], 1); res = bt - np.polyval(A, idx)
            keep = np.abs(res) < max(.02, 2.5 * np.median(np.abs(res[keep])))
        if np.median(np.abs(res[keep])) < .015:
            bt = np.polyval(A, idx); steady = True
    # 2) then move the whole grid onto the kicks: where the low band (< 150 Hz) envelope starts its rise
    X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / SR); H = X * (f < 150) * 2; H[0] /= 2
    lowenv = np.abs(np.fft.ifft(np.concatenate([H, np.zeros(len(x) - len(H))]), len(x)))
    w = int(SR / 1000); k = len(lowenv) // w; e1 = lowenv[:k * w].reshape(k, w).mean(1)
    shifts = []
    for b in bt:
        c = int(b * 1000); lo, hi = max(0, c - 45), min(len(e1), c + 45)
        if hi - lo < 20: continue
        j = lo + int(np.argmax(e1[lo:hi])); pk = e1[j]; i = j
        while i > lo and e1[i - 1] <= e1[i] + 1e-9: i -= 1           # back to the foot of the rise
        base = e1[i]
        while i < j and e1[i] < base + .15 * (pk - base): i += 1     # where the attack starts (15 % up)
        shifts.append(i / 1000.0 - b)
    if shifts:
        sh = float(np.median(shifts))
        bt = bt + (float(np.clip(sh, -.012, .012)) if steady else 0)   # only nudge: the tracked grid is already within a few ms
        if not steady:   # drifting music: refine beat by beat instead
            bt = np.array([b + s for b, s in zip(bt, shifts)]) if len(shifts) == len(bt) else bt
    # downbeats: the phase of 4 with the most low end
    ph = [lowE[beats[k::4]].mean() if len(beats[k::4]) else 0 for k in range(4)]
    k0 = int(np.argmax(ph)); conf = (max(ph) / (np.mean(ph) + 1e-9))
    downs = bt[k0::4]
    if len(bt) > 3:   # tempo from a straight line through the refined beats
        slope = np.polyfit(np.arange(len(bt)), bt, 1)[0]
    else:
        slope = 60 / bpm
    res = {"track": os.path.abspath(a.track), "bpm": round(float(60 / slope), 2), "bpm_autocorr": round(float(bpm), 2),
           "beats": [round(float(b), 4) for b in bt], "downbeats": [round(float(b), 4) for b in downs],
           "offbeat_shifted": shifted, "steady_tempo": steady, "downbeat_confidence": round(float(conf), 2),
           "downbeats_note": "unsure: kicks on every beat; take the bar from the music's first strong hit" if conf < 1.15 else "clear",
           "kick_on_beats_vs_offbeats": round(float(on / (off + 1e-9)), 2)}
    if a.events:
        ev = json.load(open(a.events)); names = a.names.split(",") if a.names else list(ev)
        times = np.array([float(ev[k]) for k in names if k in ev])
        def errs(S):
            b = bt - S; b = b[b > -1]
            return np.array([np.min(np.abs(b - t)) for t in times])
        cur = errs(0.0)
        period = 60 / res["bpm"]; best, bestS = 1e9, 0.0
        for S in np.arange(0, period * 4, .005):
            e = errs(S).mean()
            if e < best: best, bestS = e, float(S)
        res["cuts"] = {k: round(float(e * 1000), 1) for k, e in zip([k for k in names if k in ev], cur)}
        res["best_music_start_s"] = round(bestS, 3)
        res["mean_error_ms_now"] = round(float(cur.mean() * 1000), 1)
        res["mean_error_ms_best"] = round(float(best * 1000), 1)
    if a.out:
        json.dump(res, open(a.out, "w"), indent=1)
    if a.plot:
        W, H = 1400, 300; span = min(len(x) / SR, 16 * 60 / res["bpm"]); n = int(span * SR)
        y = x[:n]; spec = np.fft.rfft(y); f = np.fft.rfftfreq(n, 1 / SR); y = np.fft.irfft(spec * (f < 150), n)
        img = np.full((H, W, 3), 20, np.uint8); cols = np.linspace(0, n, W + 1).astype(int)
        amp = np.array([np.abs(y[cols[i]:cols[i + 1]]).max() if cols[i + 1] > cols[i] else 0 for i in range(W)]); amp /= amp.max() + 1e-9
        for i in range(W):
            hgt = int(amp[i] * (H / 2 - 10)); img[H // 2 - hgt:H // 2 + hgt, i] = (200, 200, 200)
        for b in bt[bt < span]:
            xx = int(b / span * W); thick = 3 if any(abs(b - d) < 1e-3 for d in downs) else 1
            img[:, max(0, xx - thick // 2):xx + thick // 2 + 1] = (90, 220, 255) if thick > 1 else (255, 140, 60)
        png(a.plot, img)
    print(json.dumps({k: v for k, v in res.items() if k not in ("beats", "downbeats")}, indent=1))


if __name__ == "__main__":
    main()
