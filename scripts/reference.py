#!/usr/bin/env python3
"""
reference.py - take a reference video apart before you recreate it (or when the user asks "how was this made?").

usage:
  python3 reference.py ref.mp4 --out ref/            # TEARDOWN.md + teardown.json + overview.jpg, shots.jpg, layers.jpg, sound.png
  python3 reference.py ref.mp4 --out ref/ --zoom 12.3,13.1   # extra: every frame (10/s) of that span as zoom.jpg

It measures what pixels and samples can tell, and leaves the judgement to you (references/teardown.md):
  - provenance: container tags and byte signatures (camera, editor, encoder, generator names, C2PA, AIGC labels).
    Platforms strip metadata, so a missing tag proves nothing; a present one is strong evidence;
  - shots: hard cuts, dissolves, fades through black or white, flashes; and, inside a shot, content switches (a block
    of the frame changes while the layout stays: a new word, a new card, a sticker), which cut detectors miss;
  - per shot: camera move (still, pan/tilt with direction, push in / pull out, handheld shake), how busy it is, the
    look (brightness, contrast, saturation, warm/cool, black and white levels, 4 main colours, a grade label) and
    production hints (flat colour + sharp edges + no sensor noise reads as code or screen; sensor noise + shake reads
    as camera; one smooth transform of an unchanging picture reads as a still being pushed);
  - layers that stay put across the whole video (title bars, handles, watermarks, a list, a frame);
  - sound: loudness, a music bed or not, tempo, speech-like stretches, and every transient (a sound effect candidate)
    tied to the nearest cut or switch (within 0.2 s);
  - pictures for your eyes: an overview strip (2 per second), first/middle/last of every shot, the layer mask, and a
    sound strip with cuts and switches marked.
numpy + ffmpeg only. Nothing leaves the machine.
"""
import argparse, json, math, os, re, subprocess, sys
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "sound"))
from beats import onset_env, tempo, track, png, SR as BSR, HOP as BHOP  # noqa: E402

AF = 10          # analysis frames per second
AW = 96          # analysis width (px)


def run(args, text=True):
    p = subprocess.run(args, capture_output=True, text=text)
    return p


# ----------------------------------------------------------------- provenance
SIGS = [  # (regex on tags/bytes, category, label)
    (r"c2pa|jumbf|contentauth", "provenance", "C2PA content credentials present"),
    (r"\baigc\b|ai_generated|aigc_label|contentproducer", "generator", "AIGC label (an AI generator declared itself)"),
    (r"kling|kuaishou", "generator", "Kling"), (r"\bsora\b", "generator", "OpenAI Sora"), (r"\bveo\b|synthid", "generator", "Google Veo"),
    (r"runway|gen-?[34]", "generator", "Runway"), (r"hailuo|minimax", "generator", "Hailuo / MiniMax"), (r"seedance|jimeng|doubao", "generator", "Seedance / Jimeng"),
    (r"pika\b|pika labs", "generator", "Pika"), (r"luma|dream machine", "generator", "Luma"), (r"wan2|wanx|tongyi", "generator", "Wan"), (r"midjourney", "generator", "Midjourney"),
    (r"heygen|synthesia|d-id\b|hedra", "generator", "talking-avatar service"),
    (r"capcut|jianying|剪映", "editor", "CapCut / Jianying"), (r"inshot", "editor", "InShot"), (r"premiere|adobe", "editor", "Adobe"),
    (r"davinci|resolve|blackmagic", "editor", "DaVinci Resolve"), (r"final cut|apple.*pro ?video|com\.apple\.proapps", "editor", "Final Cut"),
    (r"after effects|aftereffects", "renderer", "After Effects"), (r"blender", "renderer", "Blender"), (r"remotion|puppeteer|playwright|headless", "renderer", "browser render (code)"),
    (r"obs studio|obs-output", "editor", "OBS (screen capture)"), (r"iphone|apple iphone|com\.apple\.quicktime\.make", "camera", "iPhone"),
    (r"samsung|pixel \d|xiaomi|huawei|oneplus", "camera", "Android phone"), (r"\bgopro\b|\bdji\b|insta360", "camera", "action/drone camera"),
    (r"sony|canon|nikon|fujifilm|panasonic|lumix", "camera", "camera body"),
    (r"lavf|lavc|libx264|x264", "encoder", "ffmpeg/x264 (re-encoded somewhere; says little on its own)"),
]


def provenance(path, info):
    found, seen = [], set()
    tags = []
    for blk in [info.get("format", {})] + info.get("streams", []):
        for k, v in (blk.get("tags") or {}).items(): tags.append(f"{k}={v}")
    hay_tags = "\n".join(tags)
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        head = f.read(4 << 20)
        if size > 8 << 20: f.seek(size - (4 << 20))
        tail = f.read(4 << 20) if size > 4 << 20 else b""
    hay_bytes = "\n".join(m.group().decode("ascii") for m in re.finditer(rb"[\x20-\x7e]{8,}", head + tail))
    for rx, cat, label in SIGS:
        for where, hay in (("tags", hay_tags), ("bytes", hay_bytes)):
            m = re.search(rx, hay, re.I)
            if m and (label, where) not in seen and label not in {s[0] for s in seen}:
                seen.add((label, where)); ctx = hay[max(0, m.start() - 30): m.end() + 30].replace("\n", " ")
                found.append({"category": cat, "label": label, "where": where, "context": re.sub(r"[^\x20-\x7e]", ".", ctx)[:90]})
    return found, tags[:30]


# ----------------------------------------------------------------- frames
def probe(path):
    p = run(["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", path])
    info = json.loads(p.stdout or "{}")
    v = next((s for s in info.get("streams", []) if s.get("codec_type") == "video"), None)
    a = next((s for s in info.get("streams", []) if s.get("codec_type") == "audio"), None)
    if not v: sys.exit("no video stream")
    fr = lambda s: (lambda n, d: float(n) / float(d) if float(d) else 0)(*s.split("/")) if s and "/" in s else 0
    rot = 0
    for sd in v.get("side_data_list", []) or []:
        if "rotation" in sd: rot = int(sd["rotation"])
    w, h = int(v["width"]), int(v["height"])
    if abs(rot) in (90, 270): w, h = h, w
    dur = float(info.get("format", {}).get("duration") or v.get("duration") or 0)
    return info, {"width": w, "height": h, "fps": round(fr(v.get("avg_frame_rate")) or fr(v.get("r_frame_rate")), 3), "vcodec": v.get("codec_name"),
                  "duration": dur, "audio": bool(a), "acodec": a.get("codec_name") if a else None,
                  "sample_rate": int(a.get("sample_rate", 0)) if a else 0, "channels": a.get("channels") if a else 0,
                  "bitrate_kbps": round(int(info.get("format", {}).get("bit_rate", 0)) / 1000)}


def frames(path, fps, width):
    """RGB frames at a fixed rate and width, plus their height."""
    h = None
    p = run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:stream_side_data=rotation", "-of", "json", path])
    s = json.loads(p.stdout)["streams"][0]; W, H = s["width"], s["height"]
    rot = next((abs(int(d.get("rotation", 0))) for d in s.get("side_data_list", []) or []), 0)
    if rot in (90, 270): W, H = H, W
    h = int(round(H * width / W / 2) * 2)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vf", f"fps={fps},scale={width}:{h}:flags=area", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True).stdout
    n = len(raw) // (width * h * 3)
    return np.frombuffer(raw[: n * width * h * 3], np.uint8).reshape(n, h, width, 3), h


def gray(F): return (F[..., 0] * .299 + F[..., 1] * .587 + F[..., 2] * .114) / 255.0


# ----------------------------------------------------------------- shots
def hist(F):
    q = (F // 32).astype(np.int32); idx = q[..., 0] * 64 + q[..., 1] * 8 + q[..., 2]
    H = np.stack([np.bincount(i.ravel(), minlength=512) for i in idx]).astype(np.float64)
    return H / H.sum(1, keepdims=True)


def boundaries(F, G):
    n = len(G)
    if n < 3: return [], [], np.zeros(n)
    d = np.zeros(n); d[1:] = np.abs(G[1:] - G[:-1]).mean((1, 2))
    Hs = hist(F); hd = np.zeros(n); hd[1:] = 0.5 * np.abs(Hs[1:] - Hs[:-1]).sum(1)
    gb, gw = 8, 6; bh, bw = G.shape[1] // gb, G.shape[2] // gw
    B = G[:, : bh * gb, : bw * gw].reshape(n, gb, bh, gw, bw).mean((2, 4))
    bd = np.zeros((n, gb, gw)); bd[1:] = np.abs(np.diff(G[:, : bh * gb, : bw * gw], axis=0)).reshape(n - 1, gb, bh, gw, bw).mean((2, 4))
    frac = (bd > 0.06).reshape(n, -1).mean(1)
    cuts, switches = [], []
    for i in range(1, n):
        lo, hi = max(1, i - 6), min(n, i + 7)
        local = np.median(np.r_[d[lo:i], d[i + 1:hi]]) if hi - lo > 1 else 0
        if (hd[i] > 0.35 and frac[i] > 0.45 and d[i] > 2.5 * local + 0.015) or (frac[i] > 0.7 and d[i] > 0.12):
            cuts.append(i)
        else:
            base = float(np.median(d[max(1, i - 5):i])) if i > 1 else 0.0
            if not (d[i] > max(3 * base, base + 0.002) and d[i] > 1.5 * d[i - 1] and bd[i].max() > 0.03): continue
            ys, xs = np.nonzero(bd[i] > max(0.02, bd[i].max() * 0.3))
            if len(ys): switches.append((i, (xs.min() / gw, ys.min() / gb, (xs.max() + 1) / gw, (ys.max() + 1) / gb), float(frac[i])))
    # merge cuts closer than 2 frames (flash frames, two-frame transitions)
    merged = []
    for c in cuts:
        if merged and c - merged[-1] <= 2: continue
        merged.append(c)
    # switches too close to a cut belong to it
    sw = [s for s in switches if all(abs(s[0] - c) > 2 for c in merged)]
    out = []
    for s in sw:
        if out and s[0] - out[-1][0] <= 2: continue
        out.append(s)
    return merged, out, d


def gradual(F, G, d, cuts):
    """Fades through black/white and dissolves.
    Fade: the picture's brightness runs down to (near) black or up to white and back out.
    Dissolve: over 4-20 frames every frame moves the same way, from picture A towards picture B (the frame-to-frame
    differences all point along B - A), unlike a pan or a moving subject, whose differences keep changing direction."""
    n = len(G); found = []; L = G.mean((1, 2)); C = G.std((1, 2))
    taken = np.zeros(n, bool)
    k = 1
    while k < n - 1:   # fades: a run of near-flat frames (black or white) between two pictures
        if C[k] < 0.02 and (L[k] < 0.06 or L[k] > 0.94):
            j = k
            while j + 1 < n and C[j + 1] < 0.02 and abs(L[j + 1] - L[k]) < 0.05: j += 1
            a_ = k
            while a_ - 1 > 0 and C[a_ - 1] < C[a_] + 0.08 and a_ > k - 20 and (C[a_ - 1] - C[a_] > 0.002 or abs(L[a_ - 1] - L[a_]) > 0.004): a_ -= 1
            b_ = j
            while b_ + 1 < n - 1 and b_ < j + 20 and (C[b_ + 1] - C[b_] > 0.002 or abs(L[b_ + 1] - L[b_]) > 0.004): b_ += 1
            if k > 0 and j < n - 1:
                found.append((a_, b_ + 1, "fade through black" if L[k] < 0.5 else "fade through white", (k + j) // 2)); taken[a_:b_ + 2] = True
            k = j + 1
        else:
            k += 1
    for span in (20, 15, 12, 9, 6, 4):
        for i in range(1, n - span):
            j = i + span
            if taken[i - 1:j + 1].any() or any(i - 1 <= c <= j for c in cuts): continue
            A, Bf = G[i - 1], G[j]; dv = (Bf - A).ravel(); tot = np.abs(dv).mean()
            if tot < 0.08: continue
            steps = np.diff(G[i - 1:j + 1], axis=0).reshape(-1, dv.size)
            nrm = np.linalg.norm(steps, axis=1) * np.linalg.norm(dv) + 1e-9
            cos = (steps @ dv) / nrm
            t_ = np.linspace(0, 1, span + 2)[1:-1]
            resid = np.mean([np.abs(G[i + q] - ((1 - w_) * A + w_ * Bf)).mean() for q, w_ in enumerate(t_[:span])])
            norms = np.linalg.norm(steps, axis=1); act = np.nonzero(norms > 0.25 * norms.max())[0]
            if len(act) < 3: continue
            a0, a1 = i - 1 + act[0], i - 1 + act[-1] + 1            # the frames that actually change
            even = norms[act[0]:act[-1] + 1].std() / (norms[act[0]:act[-1] + 1].mean() + 1e-9) < 0.6
            if even and d[i:j + 1].max() < 0.5 * tot and ((cos.min() > 0.35 and cos.mean() > 0.6) or (resid < 0.35 * tot and cos.mean() > 0.4)):
                found.append((a0, a1, "dissolve", (a0 + a1) // 2)); taken[i - 1:j + 1] = True
    return sorted(found)


def flashes(G, cuts):
    L = G.mean((1, 2)); out = []
    for c in cuts:
        for k in (c, c + 1):
            if 0 < k < len(L) - 1 and L[k] - max(L[k - 1], L[k + 1]) > 0.25: out.append(k)
    return out


def phase_shift(a, b):
    A = np.fft.fft2(a * np.outer(np.hanning(a.shape[0]), np.hanning(a.shape[1])))
    Bf = np.fft.fft2(b * np.outer(np.hanning(b.shape[0]), np.hanning(b.shape[1])))
    R = A * np.conj(Bf); R /= np.abs(R) + 1e-9
    r = np.fft.ifft2(R).real; y, x = np.unravel_index(np.argmax(r), r.shape)
    if y > a.shape[0] // 2: y -= a.shape[0]
    if x > a.shape[1] // 2: x -= a.shape[1]
    return float(x), float(y), float(r.max())


def zoom_of(a, b):
    """Scale that best maps frame a onto frame b (centre crop), 0.80-1.25."""
    h, w = a.shape; best = (1.0, np.abs(a - b).mean())
    for s in np.r_[np.linspace(0.8, 0.98, 10), np.linspace(1.02, 1.25, 12)]:
        if s > 1:   # b is a's centre enlarged: crop a, resize up
            ch, cw = int(h / s), int(w / s); y0, x0 = (h - ch) // 2, (w - cw) // 2
            crop = a[y0: y0 + ch, x0: x0 + cw]
            yi = (np.arange(h) * ch / h).astype(int); xi = (np.arange(w) * cw / w).astype(int)
            err = np.abs(crop[yi][:, xi] - b).mean()
        else:
            ch, cw = int(h * s), int(w * s); y0, x0 = (h - ch) // 2, (w - cw) // 2
            crop = b[y0: y0 + ch, x0: x0 + cw]
            yi = (np.arange(h) * ch / h).astype(int); xi = (np.arange(w) * cw / w).astype(int)
            err = np.abs(a - crop[yi][:, xi]).mean()
        if err < best[1] * 0.92: best = (float(s), err)
    return best[0]


def kmeans(px, k=4, it=8, seed=3):
    r = np.random.default_rng(seed); px = px.astype(np.float64)
    c = px[r.choice(len(px), k, replace=False)]
    for _ in range(it):
        lab = np.argmin(((px[:, None] - c[None]) ** 2).sum(2), 1)
        for j in range(k):
            if (lab == j).any(): c[j] = px[lab == j].mean(0)
    share = np.bincount(lab, minlength=k) / len(lab); o = np.argsort(-share)
    err = np.sqrt(((px - c[lab]) ** 2).sum(1)).mean()
    return c[o], share[o], float(err)


def look(rgb):
    x = rgb.reshape(-1, 3).astype(np.float64) / 255
    mx, mn = x.max(1), x.min(1); sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0)
    Y = x @ np.array([.299, .587, .114])
    warm = float((x[:, 0] - x[:, 2]).mean())
    dark, bright = Y < np.percentile(Y, 25), Y > np.percentile(Y, 75)
    sh_cool = float((x[dark, 2] - x[dark, 0]).mean()) if dark.any() else 0
    hi_warm = float((x[bright, 0] - x[bright, 2]).mean()) if bright.any() else 0
    sub = (x[:: max(1, len(x) // 4000)] * 255)
    C, share, err = kmeans(sub)
    m = {"brightness": round(float(Y.mean()), 3), "contrast": round(float(Y.std()), 3), "saturation": round(float(sat.mean()), 3),
         "warm_cool": round(warm, 3), "black": round(float(np.percentile(Y, 2)), 3), "white": round(float(np.percentile(Y, 98)), 3),
         "colours": [["#%02x%02x%02x" % tuple(int(v) for v in c), round(float(s), 2)] for c, s in zip(C, share)], "colour_spread": round(err, 1)}
    g = []
    if m["saturation"] < 0.05: g.append("black and white")
    elif m["saturation"] > 0.42: g.append("high saturation")
    if m["brightness"] < 0.22: g.append("dark / low-key")
    elif m["brightness"] > 0.68 and m["contrast"] < 0.22: g.append("bright / high-key")
    if sh_cool > 0.04 and hi_warm > 0.06: g.append("teal-orange split")
    elif warm > 0.08: g.append("warm")
    elif warm < -0.05: g.append("cool")
    if m["black"] > 0.12 and m["contrast"] < 0.2: g.append("lifted blacks (film / faded)")
    if not g: g.append("natural")
    m["grade"] = g
    return m


def texture(G_full):
    """Sensor noise and edge character on one frame (grey, 0..1): noise in flat areas, share of flat pixels."""
    g = G_full; lap = np.abs(4 * g[1:-1, 1:-1] - g[:-2, 1:-1] - g[2:, 1:-1] - g[1:-1, :-2] - g[1:-1, 2:])
    grad = np.abs(np.diff(g, axis=1))[1:-1, :-1] + np.abs(np.diff(g, axis=0))[:-1, 1:-1]
    flat = grad < 0.01
    noise = float(np.median(lap[flat[: lap.shape[0], : lap.shape[1]]])) if flat.any() else float(np.median(lap))
    return {"flat_share": round(float(flat.mean()), 3), "noise": round(noise * 1000, 2)}


# ----------------------------------------------------------------- sound
def sound(path, dur):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vn", "-ac", "1", "-ar", str(BSR), "-f", "f32le", "-"], capture_output=True).stdout
    x = np.frombuffer(raw, np.float32).astype(np.float64)
    if len(x) < BSR: return None, x
    e = run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"]).stderr
    I = re.findall(r"I:\s+(-?[\d.]+) LUFS", e); TP = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", e); LRA = re.findall(r"LRA:\s+(-?[\d.]+) LU", e)
    win = BSR // 20; n = len(x) // win
    rms = np.sqrt((x[: n * win].reshape(n, win) ** 2).mean(1)) + 1e-9; db = 20 * np.log10(rms)
    sec = db[: (n // 20) * 20].reshape(-1, 20)
    floor = np.percentile(sec, 10, axis=1)                       # quietest part of each second
    bed = bool((floor > -45).mean() > 0.7) if len(floor) else False
    # voiced stretches: 40 ms frames with a clear pitch (80-400 Hz autocorrelation) above the noise floor.
    # Speech is long runs of voiced frames with gaps; tonal sound effects are voiced too, so this is a hint only.
    fl = int(BSR * .04); nfr = len(x) // fl; voiced = np.zeros(nfr, bool)
    gate_db = max(np.percentile(db, 30), -50) if len(db) else -50
    for k in range(nfr):
        seg = x[k * fl:(k + 1) * fl]; e_ = 20 * np.log10(np.sqrt((seg ** 2).mean()) + 1e-9)
        if e_ < gate_db: continue
        seg = seg - seg.mean(); ac = np.correlate(seg, seg, "full")[fl - 1:]
        lo_, hi_ = BSR // 400, BSR // 80
        if ac[0] <= 0 or hi_ >= len(ac): continue
        lags = np.arange(lo_, hi_); r_ = ac[lo_:hi_] / ac[0] * fl / (fl - lags)   # unbiased: long lags are not penalised
        voiced[k] = r_.max() > 0.5
    spans, run_ = [], None
    for k, v in enumerate(voiced):
        t = k * .04
        if v and run_ is None: run_ = [t, t + .04]
        elif v: run_[1] = t + .04
        elif run_ is not None and t - run_[1] > .25: spans.append(run_); run_ = None
    if run_: spans.append(run_)
    spans = [s_ for s_ in spans if s_[1] - s_[0] >= .2]
    env, low, lowE = onset_env(x)
    bpm = None; beats = []
    if dur >= 6 and bed:
        bpm, period = tempo(env); beats = [round(b * BHOP / BSR, 3) for b in track(env, period)]
    # transients: peaks of the full-band flux well above their surroundings
    ofps = BSR / BHOP; on = []
    for i in range(2, len(env) - 2):
        lo, hi = max(0, i - int(ofps * .5)), min(len(env), i + int(ofps * .5))
        if env[i] == env[lo:hi].max() and env[i] > 2.2 and env[i] > np.median(env[lo:hi]) + 2.0:
            t = i / ofps
            if on and t - on[-1]["t"] < 0.12: continue
            seg = x[int(t * BSR): int(t * BSR) + BSR // 5]
            if len(seg) < 64: continue
            sp = np.abs(np.fft.rfft(seg * np.hanning(len(seg)))); fq = np.fft.rfftfreq(len(seg), 1 / BSR)
            cen = float((sp * fq).sum() / (sp.sum() + 1e-9))
            kind = "low thud/hit" if cen < 400 else "mid (pop, knock, tick)" if cen < 2500 else "bright (click, swish, glitch)"
            on.append({"t": round(t, 3), "strength": round(float(env[i]), 1), "band": kind, "centroid_hz": int(cen)})
    return {"lufs": float(I[-1]) if I else None, "true_peak": float(TP[-1]) if TP else None, "lra": float(LRA[-1]) if LRA else None,
            "music_bed_likely": bed, "bpm": round(bpm, 1) if bpm else None, "beats": beats, "voiced": [[round(a, 2), round(b, 2)] for a, b in spans], "voiced_share": round(float(voiced.mean()), 2),
            "transients": on}, x


# ----------------------------------------------------------------- pictures
GLYPH = {  # 3x5 bitmap digits and a few signs, for time stamps
    "0": "111101101101111", "1": "010110010010111", "2": "111001111100111", "3": "111001111001111", "4": "101101111001001",
    "5": "111100111001111", "6": "111100111101111", "7": "111001010010010", "8": "111101111101111", "9": "111101111001111",
    ".": "000000000000010", "s": "000011010001110", "#": "101111101111101", "-": "000000111000000", " ": "000000000000000"}


def stamp(img, text, x=3, y=3, k=2, fg=(255, 255, 255)):
    w = (len(text) * 4 + 1) * k; img[y: y + 7 * k, x: x + w] = (0, 0, 0)
    for i, ch in enumerate(text):
        g = GLYPH.get(ch, GLYPH[" "])
        for r in range(5):
            for c in range(3):
                if g[r * 3 + c] == "1":
                    img[y + k + r * k: y + k + r * k + k, x + k + (i * 4 + c) * k: x + k + (i * 4 + c) * k + k] = fg
    return img


def grid(tiles, cols, pad=4, bg=255):
    h, w, _ = tiles[0].shape; rows = math.ceil(len(tiles) / cols)
    out = np.full((rows * (h + pad) + pad, cols * (w + pad) + pad, 3), bg, np.uint8)
    for i, t in enumerate(tiles):
        r, c = divmod(i, cols); out[pad + r * (h + pad): pad + r * (h + pad) + h, pad + c * (w + pad): pad + c * (w + pad) + w] = t
    return out


def save_jpg(path, img):
    tmp = path + ".png"; png(tmp, img)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", tmp, "-q:v", "3", path]); os.remove(tmp)


def sound_strip(x, dur, cuts_t, sw_t, trans, beats, width=1600, height=220):
    img = np.full((height, width, 3), 255, np.uint8)
    if len(x):
        n = len(x) // width; env = np.abs(x[: n * width]).reshape(width, n).max(1)
        env = env / (env.max() + 1e-9)
        for i, v in enumerate(env):
            h = int(v * (height // 2 - 10)); img[height // 2 - h: height // 2 + h, i] = (90, 90, 90)
    X = lambda t: min(width - 1, int(t / max(dur, 1e-6) * width))
    for b in beats: img[height - 12: height, X(b)] = (180, 180, 180)
    for t in sw_t: img[:, X(t)] = (60, 160, 255)
    for t in cuts_t: img[:, X(t)] = (230, 40, 40); img[:, min(width - 1, X(t) + 1)] = (230, 40, 40)
    for o in trans: img[0:14, max(0, X(o["t"]) - 1): X(o["t"]) + 2] = (20, 160, 60)
    return img


# ----------------------------------------------------------------- main
def fmt(t): return f"{t:5.2f}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video"); ap.add_argument("--out", required=True); ap.add_argument("--zoom", help="start,end in seconds: every frame of that span")
    a = ap.parse_args(); os.makedirs(a.out, exist_ok=True)
    info, meta = probe(a.video); dur = meta["duration"]
    prov, tags = provenance(a.video, info)

    F, h = frames(a.video, AF, AW); G = gray(F); n = len(G)
    cuts, switches, d = boundaries(F, G)
    grad_tr = gradual(F, G, d, cuts); fl = flashes(G, cuts)
    cuts = [c for c in cuts if not any(g[0] - 1 <= c <= g[1] + 1 for g in grad_tr)]
    grad_tr = [(g[3], g[1], g[2], g[0]) for g in grad_tr]          # (boundary frame, end, kind, start)
    bounds = sorted(set([0] + cuts + [g[0] for g in grad_tr] + [n]))
    shots = []
    big_w = 320; Fb, hb = frames(a.video, AF, big_w); Gb = gray(Fb)
    for si in range(len(bounds) - 1):
        s, e = bounds[si], bounds[si + 1]
        if e - s < 1: continue
        t0, t1 = s / AF, min(dur, e / AF)
        how_in = "start" if s == 0 else next((g[2] for g in grad_tr if g[0] == s), "flash cut" if s in fl or s + 1 in fl else "cut")
        # camera move
        dx = dy = 0.0; shake = []; zoom = 1.0
        if e - s >= 3:
            for k in range(s + 1, e):
                if G[k].std() < 0.03 or G[k - 1].std() < 0.03: continue        # flat frames carry no motion
                x_, y_, pk = phase_shift(G[k - 1], G[k])
                if pk < 0.08: continue                                       # no clear match: don't guess
                dx += x_; dy += y_; shake.append((x_, y_))
            zoom = zoom_of(G[s], G[e - 1])
        sh = np.array(shake) if shake else np.zeros((1, 2))
        jitter = float(np.abs(np.diff(sh, axis=0)).mean()) if len(sh) > 2 else 0.0
        moves = []
        span_px = math.hypot(dx, dy)
        if zoom > 1.04: moves.append(f"push in x{zoom:.2f}")
        elif zoom < 0.96: moves.append(f"pull out x{zoom:.2f}")
        if span_px > AW * 0.12:
            # the picture moving right means the camera turned left (and picture moving down: camera tilted up)
            dirn = ("pans left" if dx < 0 else "pans right") if abs(dx) >= abs(dy) else ("tilts up" if dy < 0 else "tilts down")
            moves.append(f"camera {dirn} ({span_px / AW * 100:.0f}% of the width)")
        if jitter > 0.8: moves.append("handheld shake")
        busy = float(d[s + 1: e].mean()) if e - s > 1 else 0.0
        if not moves: moves.append("locked off" if busy < 0.004 else "still camera, things move in frame")
        mid = (s + e) // 2
        lk = look(Fb[min(mid, len(Fb) - 1)]); tx = texture(Gb[min(mid, len(Gb) - 1)])
        frozen = float((d[s + 1: e] < 0.0015).mean()) if e - s > 1 else 1.0
        sw_in = [{"t": round(i / AF, 2), "box": [round(v, 2) for v in box], "area": round(fr, 3)} for i, box, fr in switches if s < i < e]
        hints = []
        if tx["noise"] < 1.2 and tx["flat_share"] > 0.55 and lk["colour_spread"] < 22: hints.append("flat colour, clean edges, no sensor noise: code/motion graphics, a template, or a screen")
        if tx["noise"] > 3.0: hints.append("sensor noise: camera footage (or footage-like AI video)")
        if jitter > 0.8: hints.append("handheld shake: a person held the camera (or a simulated shake)")
        if frozen > 0.9 and zoom == 1.0: hints.append("the picture hardly changes: a still frame or a card")
        elif frozen < 0.9 and len(moves) == 1 and moves[0].startswith(("push", "pull")) and busy < 0.01: hints.append("one smooth transform of an unchanging picture: a still being pushed (Ken Burns)")
        if len(sw_in) >= 2: hints.append(f"{len(sw_in)} content switches inside one layout: a template/catalog or UI being driven")
        shots.append({"n": len(shots) + 1, "start": round(t0, 2), "end": round(t1, 2), "dur": round(t1 - t0, 2), "in": how_in, "moves": moves,
                      "busy": round(busy, 4), "frozen_share": round(frozen, 2), "switches": sw_in, "look": lk, "texture": tx, "hints": hints})

    # persistent layers: blocks that keep the same detailed picture in every shot
    layers = []
    if len(shots) >= 2 or len(switches) >= 3:
        pick = sorted(set([min(len(Gb) - 1, int((sh["start"] + sh["dur"] / 2) * AF)) for sh in shots] +
                          [min(len(Gb) - 1, int(i)) for i, _, _ in switches[:: max(1, len(switches) // 12)]]))
        stack = Gb[pick]; gb_, gw_ = 24, 14; bh, bw = Gb.shape[1] // gb_, Gb.shape[2] // gw_
        blk = stack[:, : bh * gb_, : bw * gw_].reshape(len(pick), gb_, bh, gw_, bw)
        var = blk.std(0).mean((1, 3)); med = np.median(stack, 0)
        det = np.abs(np.diff(med, axis=1))[: bh * gb_, : bw * gw_ - 1]
        detail = np.pad(det, ((0, 0), (0, 1))).reshape(gb_, bh, gw_, bw).mean((1, 3))
        keep = (var < 0.02) & (detail > 0.02)
        seen = np.zeros_like(keep)
        for y in range(gb_):
            for x in range(gw_):
                if keep[y, x] and not seen[y, x]:
                    st = [(y, x)]; seen[y, x] = True; cells = []
                    while st:
                        cy, cx = st.pop(); cells.append((cy, cx))
                        for ny, nx in ((cy + 1, cx), (cy - 1, cx), (cy, cx + 1), (cy, cx - 1)):
                            if 0 <= ny < gb_ and 0 <= nx < gw_ and keep[ny, nx] and not seen[ny, nx]: seen[ny, nx] = True; st.append((ny, nx))
                    if len(cells) >= 2:
                        ys = [c[0] for c in cells]; xs = [c[1] for c in cells]
                        box = [min(xs) / gw_, min(ys) / gb_, (max(xs) + 1) / gw_, (max(ys) + 1) / gb_]
                        cy_ = (box[1] + box[3]) / 2
                        where = "top band (title, header, handle)" if cy_ < 0.25 else "bottom band (caption bar, CTA, watermark)" if cy_ > 0.75 else "middle (frame, list, panel)"
                        layers.append({"box": [round(v, 2) for v in box], "cells": len(cells), "where": where})
        lay = (np.stack([med] * 3, -1) * 255).astype(np.uint8)
        for L in layers:
            x0, y0, x1, y1 = [int(v * s) for v, s in zip(L["box"], (Gb.shape[2], Gb.shape[1], Gb.shape[2], Gb.shape[1]))]
            lay[y0:y1, x0:x1] = (lay[y0:y1, x0:x1] * .45 + np.array([255, 120, 0]) * .55).astype(np.uint8)
        save_jpg(os.path.join(a.out, "layers.jpg"), lay)

    snd, x = sound(a.video, dur) if meta["audio"] else (None, np.zeros(0))
    events = [(c / AF, "cut") for c in cuts] + [(g[0] / AF, g[2]) for g in grad_tr] + [(i / AF, "switch") for i, _, _ in switches]
    if snd:
        for o in snd["transients"]:
            near = min(events, key=lambda ev: abs(ev[0] - o["t"]), default=None)
            o["tied_to"] = f"{near[1]} @{near[0]:.2f}" if near and abs(near[0] - o["t"]) <= 0.2 else "free (no visual event within 0.2 s)"
            if any(a_ <= o["t"] <= b_ for a_, b_ in snd["voiced"]): o["tied_to"] += "; inside a voiced stretch (may be a consonant or a note)"
        if snd["beats"] and cuts:
            bt = np.array(snd["beats"]); errs = [float(np.min(np.abs(bt - c / AF))) for c in cuts]
            snd["cuts_on_beat"] = f"{sum(e < 0.07 for e in errs)}/{len(errs)} cuts within 70 ms of a beat"
        tied = sum(1 for o in snd["transients"] if not o["tied_to"].startswith("free"))
        snd["visual_events_with_sound"] = f"{len({o['tied_to'] for o in snd['transients'] if not o['tied_to'].startswith('free')})}/{len(events)}"
        snd["transients_tied"] = f"{tied}/{len(snd['transients'])}"

    # pictures
    step = max(1, int(round(AF / 2)));
    if n / step > 72: step = int(math.ceil(n / 72))
    tiles = [stamp(Fb[i].copy(), f"{i / AF:.1f}s") for i in range(0, len(Fb), step)]
    if tiles: save_jpg(os.path.join(a.out, "overview.jpg"), grid(tiles, 8 if Fb.shape[1] > Fb.shape[2] else 6))
    rows = []
    for sh in shots:
        s_, e_ = int(sh["start"] * AF), max(int(sh["start"] * AF), int(sh["end"] * AF) - 1)
        picks = [s_, (s_ + e_) // 2, e_]
        row = [stamp(Fb[min(p, len(Fb) - 1)].copy(), f"#{sh['n']} {p / AF:.1f}s") for p in picks]
        rows += row
    if rows: save_jpg(os.path.join(a.out, "shots.jpg"), grid(rows, 6 if Fb.shape[1] > Fb.shape[2] else 3))
    if snd: save_jpg(os.path.join(a.out, "sound.jpg"), sound_strip(x, dur, [c / AF for c in cuts] + [g[0] / AF for g in grad_tr], [i / AF for i, _, _ in switches], snd["transients"], snd["beats"]))
    if a.zoom:
        z0, z1 = [float(v) for v in a.zoom.split(",")]
        zt = [stamp(Fb[i].copy(), f"{i / AF:.1f}s") for i in range(int(z0 * AF), min(len(Fb), int(z1 * AF) + 1))]
        if zt: save_jpg(os.path.join(a.out, "zoom.jpg"), grid(zt, 6))

    # report
    cpm = len(cuts + grad_tr) / max(dur, 1e-6) * 60; spm = len(switches) / max(dur, 1e-6) * 60
    durs = [s["dur"] for s in shots]
    longest = max(shots, key=lambda s: s["dur"]) if shots else None
    data = {"file": os.path.basename(a.video), "meta": meta, "provenance": prov, "tags": tags, "shots": shots, "cuts": [round(c / AF, 2) for c in cuts],
            "gradual": [{"start": round(g[3] / AF, 2), "end": round(g[1] / AF, 2), "kind": g[2]} for g in grad_tr],
            "switches": [{"t": round(i / AF, 2), "box": [round(v, 2) for v in b], "area": round(fr, 3)} for i, b, fr in switches],
            "layers": layers, "sound": snd,
            "rhythm": {"shots": len(shots), "cuts_per_min": round(cpm, 1), "switches_per_min": round(spm, 1),
                       "median_shot_s": round(float(np.median(durs)), 2) if durs else None, "first_change_s": round(min([c / AF for c in cuts] + [i / AF for i, _, _ in switches] + [dur]), 2)}}
    json.dump(data, open(os.path.join(a.out, "teardown.json"), "w"), indent=1)

    L = [f"# Teardown · {data['file']}", "",
         f"{meta['width']}x{meta['height']} · {meta['fps']} fps · {dur:.2f} s · {meta['vcodec']} {meta['bitrate_kbps']} kb/s · "
         + (f"audio {meta['acodec']} {meta['sample_rate']} Hz" if meta["audio"] else "no audio"), "",
         "## Provenance (a found tag is strong evidence; a missing one proves nothing, platforms strip metadata)"]
    L += [f"- {p['category']}: {p['label']} ({p['where']}: `{p['context']}`)" for p in prov] or ["- nothing found"]
    r = data["rhythm"]
    L += ["", "## Rhythm",
          f"- {r['shots']} shots · {r['cuts_per_min']} cuts/min · {r['switches_per_min']} in-shot switches/min · median shot {r['median_shot_s']} s",
          f"- first change at {r['first_change_s']} s" + (f" · longest hold: shot {longest['n']} ({longest['dur']} s)" if longest else ""),
          f"- transitions: {len(cuts)} cuts" + "".join(f", {g['kind']} @{g['start']}" for g in data["gradual"]) + (f"; flash frames at {', '.join(f'{f_ / AF:.2f}' for f_ in fl)}" if fl else ""),
          "", "## Shots (one line each; `switches` = something changed inside the layout)",
          "| # | time | in | camera | switches | look | hints |", "|---|---|---|---|---|---|---|"]
    for s in shots:
        sw = ", ".join(f"{w['t']}" for w in s["switches"][:8]) + (" …" if len(s["switches"]) > 8 else "")
        col = " ".join(f"{c} {int(p * 100)}%" for c, p in s["look"]["colours"][:3])
        L.append(f"| {s['n']} | {fmt(s['start'])}-{fmt(s['end'])} ({s['dur']} s) | {s['in']} | {'; '.join(s['moves'])} | {sw or '-'} | "
                 f"{', '.join(s['look']['grade'])}; {col} | {'; '.join(s['hints']) or '-'} |")
    L += ["", "## Layers that stay put across the video"]
    L += [f"- {l_['where']}: x {int(l_['box'][0] * 100)}-{int(l_['box'][2] * 100)}%, y {int(l_['box'][1] * 100)}-{int(l_['box'][3] * 100)}%" for l_ in layers] or ["- none found (or one shot only)"]
    L += ["", "## Sound"]
    if snd:
        L += [f"- loudness {snd['lufs']} LUFS, true peak {snd['true_peak']} dBFS, range {snd['lra']} LU",
              f"- music bed: {'likely (a continuous floor under everything)' if snd['music_bed_likely'] else 'no continuous bed'}" + (f" · tempo ~{snd['bpm']} BPM" if snd["bpm"] else "") + (f" · {snd.get('cuts_on_beat')}" if snd.get("cuts_on_beat") else ""),
              f"- voiced stretches (speech, singing or tonal effects; {int(snd['voiced_share'] * 100)}% of the time): " + (", ".join(f"{a_}-{b_}" for a_, b_ in snd["voiced"][:14]) or "none") + "  (words: footage/transcribe.py)",
              f"- transients (sound-effect candidates): {len(snd['transients'])}, tied to a visual event: {snd['transients_tied']}; visual events with a sound: {snd['visual_events_with_sound']}",
              "", "| t | strength | band | tied to |", "|---|---|---|---|"]
        L += [f"| {o['t']} | {o['strength']} | {o['band']} | {o['tied_to']} |" for o in snd["transients"][:60]]
    else:
        L.append("- no audio track" if not meta["audio"] else "- audio too short to read")
    L += ["", "## Pictures", "- overview.jpg (2 per second), shots.jpg (first/middle/last of each shot), layers.jpg (orange = stays put), sound.jpg (red cuts, blue switches, green transients, grey beats)",
          "", "## Now look, then fill the teardown (references/teardown.md): method per shot, what is laid on top, the sound sources, the narrative line, what to keep and what to change."]
    open(os.path.join(a.out, "TEARDOWN.md"), "w").write("\n".join(L) + "\n")
    print(f"teardown: {os.path.join(a.out, 'TEARDOWN.md')}  ({len(shots)} shots, {len(switches)} switches, {len(snd['transients']) if snd else 0} transients)")


if __name__ == "__main__":
    main()
