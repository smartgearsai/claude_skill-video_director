#!/usr/bin/env python3
"""
track.py - follow elements through a video's frames, so their motion can be measured (easing.py) instead of guessed.
For a live website the browser capture gives an exact track; for a video, a gif or our own render this is the way.

usage:
  python3 track.py --frames match/ref/frames --box "card=120,340,300,180" --box "title=60,120,420,90" --at 40 \
                   [--empty 0] [--search 120] [--scales 0.7:1.3:0.05] [--rotate] --out match/ref/track.json

  --box NAME=x,y,w,h  the element, boxed on frame --at (pick a frame where it is fully visible and at rest, usually
                      the last one). Repeat for several elements. Box tightly: background inside the box is tracked too.
  --at N              the frame the boxes were drawn on (default: the last frame)
  --empty N           a frame where the elements are absent (often 0): opacity is then estimated per frame
                      (0 = gone, 1 = as on frame --at), which catches fades that a position track can't see
  --search PX         how far an element may move between two frames (default: 15 % of the frame width)
  --scales a:b:step   scale range to search (default 0.6:1.5:0.04); --no-scale for position only
  --rotate            also search rotation (-30..30 degrees, slower)
  --px-scale F        multiply positions by F (e.g. CSS px per video px) before writing

Writes samples in the shape easing.py reads (same as a browser capture's track.json): per frame t (ms) and, per
element, x, y (top-left), cx, cy (centre), w, h, scale, rotate, opacity, score (match quality 0..1). Frames where
the element can't be found (score < --min-score) are marked lost. Treat values as measurements with about ±1 px of
noise; motion blur, compression and look changes (a colour shift during the move) lower the score.
"""
import argparse, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mlib import load_frames, frames_meta, write_json  # noqa: E402


def gray(F): return (F[..., 0] * .299 + F[..., 1] * .587 + F[..., 2] * .114).astype(np.float32)


def resize(img, s, angle=0.0):
    """bilinear resize (and rotate) of a 2-D patch about its centre"""
    h, w = img.shape
    nh, nw = max(4, int(round(h * s))), max(4, int(round(w * s)))
    yy, xx = np.mgrid[0:nh, 0:nw].astype(np.float32)
    cy, cx = (nh - 1) / 2, (nw - 1) / 2
    if angle:
        c, si = np.cos(np.radians(angle)), np.sin(np.radians(angle))
        dx, dy = xx - cx, yy - cy
        xx, yy = c * dx + si * dy + cx, -si * dx + c * dy + cy
    sx, sy = xx / s, yy / s
    sx = sx + (w - 1) / 2 - cx / s; sy = sy + (h - 1) / 2 - cy / s
    x0, y0 = np.clip(np.floor(sx).astype(int), 0, w - 2), np.clip(np.floor(sy).astype(int), 0, h - 2)
    fx, fy = np.clip(sx - x0, 0, 1), np.clip(sy - y0, 0, 1)
    v = (img[y0, x0] * (1 - fx) * (1 - fy) + img[y0, x0 + 1] * fx * (1 - fy) + img[y0 + 1, x0] * (1 - fx) * fy + img[y0 + 1, x0 + 1] * fx * fy)
    valid = (sx >= -0.5) & (sx <= w - 0.5) & (sy >= -0.5) & (sy <= h - 0.5)
    return v, valid


def ncc(area, tpl):
    """normalised cross-correlation of a template over an area (valid positions), via FFT + integral images"""
    H, W = area.shape; h, w = tpl.shape
    if h > H or w > W: return None
    t = tpl - tpl.mean(); tn = np.sqrt((t * t).sum()) + 1e-6
    sh = (H + h, W + w)
    corr = np.fft.irfft2(np.fft.rfft2(area, sh) * np.conj(np.fft.rfft2(t, sh)), sh)[: H - h + 1, : W - w + 1]
    ii = np.pad(area, ((1, 0), (1, 0))).cumsum(0).cumsum(1); ii2 = np.pad(area * area, ((1, 0), (1, 0))).cumsum(0).cumsum(1)
    s = ii[h:, w:] - ii[:-h, w:] - ii[h:, :-w] + ii[:-h, :-w]
    s2 = ii2[h:, w:] - ii2[:-h, w:] - ii2[h:, :-w] + ii2[:-h, :-w]
    var = np.maximum(s2 - s * s / (h * w), 1e-6)
    return corr / (np.sqrt(var) * tn)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--frames", required=True); ap.add_argument("--box", action="append", required=True)
    ap.add_argument("--at", type=int); ap.add_argument("--empty", type=int); ap.add_argument("--search", type=int)
    ap.add_argument("--scales", default="0.6:1.5:0.04"); ap.add_argument("--no-scale", action="store_true"); ap.add_argument("--rotate", action="store_true")
    ap.add_argument("--min-score", type=float, default=0.45); ap.add_argument("--px-scale", type=float, default=1.0)
    ap.add_argument("--fps", type=float); ap.add_argument("--out", required=True)
    a = ap.parse_args()
    F = load_frames(a.frames); G = gray(F); n, H, W = G.shape
    fps = float(a.fps or frames_meta(a.frames).get("fps") or 25)
    at = n - 1 if a.at is None else a.at
    search = a.search or max(24, int(W * 0.15))
    if a.no_scale: scales = [1.0]
    else:
        lo, hi, st = [float(v) for v in a.scales.split(":")]
        scales = list(np.round(np.arange(lo, hi + 1e-9, st), 3))
    angles = list(range(-30, 31, 3)) if a.rotate else [0]
    boxes = []
    for b in a.box:
        name, rect = b.split("=", 1) if "=" in b else (f"el{len(boxes) + 1}", b)
        x, y, w, h = [int(round(float(v))) for v in rect.split(",")]
        boxes.append((name, x, y, w, h))
    samples = [{"t": round(i * 1000 / fps, 1), "frame": i, "els": {}} for i in range(n)]
    summary = {}
    for name, bx, by, bw, bh in boxes:
        tpl = G[at, by:by + bh, bx:bx + bw]
        bank = {}
        for s in scales:
            for ang in angles:
                v, valid = resize(tpl, s, ang)
                if valid.all(): bank[(s, ang)] = v
        res = {at: (bx + bw / 2, by + bh / 2, 1.0, 0.0, 1.0)}

        def find(i, prev):
            px, py, ps, pa, _ = prev
            best = (-2, px, py, ps, pa)
            for (s, ang), t in bank.items():
                if abs(s - ps) > 0.25 and len(bank) > 1: continue   # scale changes smoothly frame to frame
                th, tw = t.shape
                x0, y0 = int(max(0, px - tw / 2 - search)), int(max(0, py - th / 2 - search))
                x1, y1 = int(min(W, px + tw / 2 + search)), int(min(H, py + th / 2 + search))
                c = ncc(G[i, y0:y1, x0:x1], t)
                if c is None or not c.size: continue
                k = int(np.argmax(c)); yy, xx = divmod(k, c.shape[1])
                if c[yy, xx] > best[0]: best = (float(c[yy, xx]), x0 + xx + tw / 2, y0 + yy + th / 2, s, ang)
            return best

        for rng in (range(at - 1, -1, -1), range(at + 1, n)):
            prev = res[at]
            for i in rng:
                sc, cx, cy, s, ang = find(i, prev)
                res[i] = (cx, cy, s, ang, sc)
                if sc >= a.min_score: prev = res[i]
        lost = 0
        good = [i for i in range(n) if res[i][4] >= a.min_score]
        for i in range(n):
            cx, cy, s, ang, sc = res[i]
            if sc < a.min_score and good:   # not found (e.g. still faded out): measure opacity where it is next seen
                g = min(good, key=lambda k: abs(k - i)); cx, cy, s, ang = res[g][:4]
            w, h = bw * s, bh * s
            el = {"x": round((cx - w / 2) * a.px_scale, 2), "y": round((cy - h / 2) * a.px_scale, 2), "cx": round(cx * a.px_scale, 2),
                  "cy": round(cy * a.px_scale, 2), "w": round(w * a.px_scale, 2), "h": round(h * a.px_scale, 2), "scale": round(s, 3),
                  "rotate": ang, "score": round(sc, 3), "transform": "none"}
            if a.empty is not None:
                # opacity: frame ≈ alpha·element + (1−alpha)·empty, solved on the box at the element's rest place and size
                x0, y0 = int(round(cx - bw / 2)), int(round(cy - bh / 2))
                x0, y0 = min(max(0, x0), W - bw), min(max(0, y0), H - bh)
                I, B = G[i, y0:y0 + bh, x0:x0 + bw], G[a.empty, y0:y0 + bh, x0:x0 + bw]
                T = G[at, by:by + bh, bx:bx + bw]; Bt = G[a.empty, by:by + bh, bx:bx + bw]
                dT = T - Bt; den = float((dT * dT).sum()) + 1e-6
                el["opacity"] = round(float(np.clip(((I - B) * dT).sum() / den, -0.2, 1.3)), 3)
            else:
                el["opacity"] = 1.0 if sc >= a.min_score else 0.0
            if sc < a.min_score: el["lost"] = True; lost += 1
            samples[i]["els"][name] = el
        summary[name] = {"box": [bx, by, bw, bh], "lostFrames": lost, "meanScore": round(float(np.mean([res[i][4] for i in range(n)])), 3)}
    out = {"kind": "video-track", "fps": fps, "frames": n, "size": [W, H], "at": at, "empty": a.empty, "pxScale": a.px_scale,
           "elements": summary, "samples": samples}
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    write_json(a.out, out)
    for k, v in summary.items():
        print(f"{k}: mean match {v['meanScore']}, lost on {v['lostFrames']}/{n} frames")
    print("->", a.out, "(next: python3 easing.py --track", a.out, "--el <name> --prop cy|cx|scale|opacity)")


if __name__ == "__main__":
    main()
