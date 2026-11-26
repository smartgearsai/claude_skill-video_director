#!/usr/bin/env python3
"""
compare.py - our clone against the reference, frame by frame: per-frame pixel mismatch, an activity curve (how much
changes from one frame to the next, which captures timing and easing whatever the colours or copy), the motion window
and its timing error, diff images and a report.

usage:
  python3 compare.py --ref match/ref/frames --clone match/clone-1/frames --out match/compare-1 [options]

  --offset K           clone frame = reference frame + K (default: auto-align on the first 10 frames, within --max-shift)
  --max-shift N        auto-align search range in frames, default 15
  --region x,y,w,h     compare only this region (reference pixels)
  --pixel-threshold T  colour sensitivity 0..1 (pixelmatch's YIQ measure), default 0.1; raise to 0.15 for compressed video
  --threshold T        pass if mean mismatch <= T (fraction of pixels), default 0.05; 0.02 for pixel-faithful work
  --motion-threshold S pass if start/end/duration error <= S seconds, default 0.08
  --blur R             box-blur both sets by R px first: grain, particles and compression noise that differ in place but
                       not in density stop counting (try 4-8); the sharp number is reported beside it
  --no-diffs           skip the diff PNGs

Writes <out>/report.json, report.md and diff/NNNN.png (red = differs). Both sets must share fps and crop; the clone is
rescaled to the reference width if it differs (prefer extracting both at the same --width).
The measure follows reanimate's compare.ts (MIT, Niaz Morshed), rewritten in numpy.
"""
import argparse, json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mlib import load_frames, frames_meta, parse_rect, write_png, write_json  # noqa: E402


def yiq(img):
    f = img.astype(np.float32)
    r, g, b = f[..., 0], f[..., 1], f[..., 2]
    return (r * 0.29889531 + g * 0.58662247 + b * 0.11448223, r * 0.59597799 - g * 0.27417610 - b * 0.32180189,
            r * 0.21147017 - g * 0.52261711 + b * 0.31114694)


def delta_mask(a, b, thr):
    ya, ia, qa = yiq(a); yb, ib, qb = yiq(b)
    d = 0.5053 * (ya - yb) ** 2 + 0.299 * (ia - ib) ** 2 + 0.1957 * (qa - qb) ** 2
    return d > 35215.0 * thr * thr


def box_blur(F, r):
    if r <= 0: return F
    x = F.astype(np.float32)
    for axis in (1, 2):
        for _ in range(2):
            c = np.cumsum(np.pad(x, [(0, 0)] * axis + [(r + 1, r)] + [(0, 0)] * (3 - axis), mode="edge"), axis=axis)
            hi = np.take(c, range(2 * r + 1, c.shape[axis]), axis=axis); lo = np.take(c, range(0, c.shape[axis] - 2 * r - 1), axis=axis)
            x = (hi - lo) / (2 * r + 1)
    return np.clip(x, 0, 255).astype(np.uint8)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ref", required=True); ap.add_argument("--clone", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--offset", type=int); ap.add_argument("--max-shift", type=int, default=15); ap.add_argument("--region")
    ap.add_argument("--pixel-threshold", type=float, default=0.1); ap.add_argument("--threshold", type=float, default=0.05)
    ap.add_argument("--motion-threshold", type=float, default=0.08); ap.add_argument("--blur", type=int, default=0)
    ap.add_argument("--fps", type=float); ap.add_argument("--no-diffs", action="store_true")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    mr, mc = frames_meta(a.ref), frames_meta(a.clone)
    fps = float(a.fps or mr.get("fps") or 25)
    warnings = []
    for k in ("fps", "width"):
        if mr.get(k) is not None and mc.get(k) is not None and mr.get(k) != mc.get(k):
            warnings.append(f"{k}: reference {mr.get(k)}, clone {mc.get(k)}")
    for p in ("capture.json",):  # reanimate web captures sit one level up from frames/
        cr, cc = os.path.join(a.ref, "..", p), os.path.join(a.clone, "..", p)
        if os.path.exists(cr) and os.path.exists(cc):
            jr, jc = json.load(open(cr)), json.load(open(cc))
            for k in ("viewport", "scale", "fps", "trigger", "duration", "preRoll", "clock", "seed", "gpu", "rafHz", "rate"):
                if json.dumps(jr.get(k)) != json.dumps(jc.get(k)): warnings.append(f"{k}: reference {jr.get(k)}, clone {jc.get(k)}")
    for w in warnings: print("warning: captures differ in", w, file=sys.stderr)

    R = load_frames(a.ref); C = load_frames(a.clone)
    if C.shape[2] != R.shape[2]:
        print(f"clone frames are {C.shape[2]}x{C.shape[1]}, reference {R.shape[2]}x{R.shape[1]}: rescaling the clone", file=sys.stderr)
        C = load_frames(a.clone, width=R.shape[2])
    if C.shape[1] != R.shape[1]:
        h = min(C.shape[1], R.shape[1]); warnings.append(f"height: reference {R.shape[1]}, clone {C.shape[1]} (compared the top {h} px)")
        R, C = R[:, :h], C[:, :h]
    reg = parse_rect(a.region)
    if reg:
        x, y, w, h = reg; R, C = R[:, y:y + h, x:x + w], C[:, y:y + h, x:x + w]
    Rb, Cb = (box_blur(R, a.blur), box_blur(C, a.blur)) if a.blur else (R, C)
    npx = R.shape[1] * R.shape[2]
    mm = lambda p, q: float(delta_mask(p, q, a.pixel_threshold).sum()) / npx

    def activity(F): return [0.0] + [mm(F[i - 1], F[i]) for i in range(1, len(F))]
    ra, ca = activity(R), activity(C)

    def window(act, floor=0.002):
        idx = [i for i, v in enumerate(act) if v > floor]
        first, last = (idx[0], idx[-1]) if idx else (-1, -1)
        return {"first": first, "last": last, "peak": int(np.argmax(act)) if act else -1, "durationS": 0 if first < 0 else round((last - first + 1) / fps, 3)}

    off = a.offset
    if off is None:
        best, off = 1e9, 0; probe_n = min(10, len(Rb))
        for k in range(-a.max_shift, a.max_shift + 1):
            s = [mm(Rb[i], Cb[i + k]) for i in range(probe_n) if 0 <= i + k < len(Cb)]
            # ties (static first frames match at many shifts) go to the smallest shift
            if len(s) >= min(5, probe_n) and (np.mean(s) < best - 1e-4 or (abs(np.mean(s) - best) <= 1e-4 and abs(k) < abs(off))):
                best, off = min(best, float(np.mean(s))), k
    ddir = None if a.no_diffs else os.path.join(a.out, "diff")
    if ddir:
        os.makedirs(ddir, exist_ok=True)
        for f in os.listdir(ddir):
            if f.endswith(".png"): os.remove(os.path.join(ddir, f))
    frames = []
    for i in range(len(R)):
        j = i + off
        if not 0 <= j < len(C):
            frames.append({"i": i, "t": round(i / fps, 3), "cloneIndex": None, "mismatch": None}); continue
        mask = delta_mask(Rb[i], Cb[j], a.pixel_threshold)
        row = {"i": i, "t": round(i / fps, 3), "cloneIndex": j, "mismatch": round(float(mask.sum()) / npx, 4)}
        if a.blur: row["sharpMismatch"] = round(mm(R[i], C[j]), 4)
        frames.append(row)
        if ddir:
            g = (R[i].astype(np.float32) @ np.array([.299, .587, .114], np.float32))
            d = np.repeat((255 - (255 - g) * 0.1)[..., None], 3, 2).astype(np.uint8)
            d[mask] = (255, 0, 0)
            write_png(os.path.join(ddir, f"{i:04d}.png"), d)
    comp = [f for f in frames if f["mismatch"] is not None]
    mean = float(np.mean([f["mismatch"] for f in comp])) if comp else 1.0
    sharp = float(np.mean([f["sharpMismatch"] for f in comp])) if a.blur and comp else None
    worst = sorted(comp, key=lambda f: -f["mismatch"])[:5]
    rw, cw = window(ra), window(ca[max(0, off):])
    err = {"startS": round((cw["first"] - rw["first"]) / fps, 3), "endS": round((cw["last"] - rw["last"]) / fps, 3),
           "peakS": round((cw["peak"] - rw["peak"]) / fps, 3), "durationS": round(cw["durationS"] - rw["durationS"], 3)}
    maxerr = max(abs(err["startS"]), abs(err["endS"]), abs(err["durationS"]))
    ok = {"pixels": mean <= a.threshold, "timing": maxerr <= a.motion_threshold}
    rep = {"fps": fps, "size": [int(R.shape[2]), int(R.shape[1])], "region": reg, "offset": off, "threshold": a.threshold,
           "motionThreshold": a.motion_threshold, "pixelThreshold": a.pixel_threshold, "blur": a.blur or None,
           "sharpMeanMismatch": None if sharp is None else round(sharp, 4), "setupWarnings": warnings,
           "frames": len(frames), "compared": len(comp), "meanMismatch": round(mean, 4), "maxMismatch": worst[0]["mismatch"] if worst else 0,
           "worstFrames": worst, "motion": {"reference": rw, "clone": cw, "timingError": err},
           "activity": {"reference": [round(v, 4) for v in ra], "clone": [round(v, 4) for v in ca]}, "pass": ok, "frameDetails": frames}
    write_json(os.path.join(a.out, "report.json"), rep)
    bar = lambda v: ("█" * min(40, round(v * 400))) or "·"
    md = [f"# compare: {a.ref} vs {a.clone}", "",
          f"- frames compared: {len(comp)}/{len(frames)} at {fps} fps, clone offset {off}",
          *[f"- **warning, the two were captured differently ({w})**: re-extract with the same settings before reading the numbers" for w in warnings],
          f"- mean mismatch{f' (blurred {a.blur} px)' if a.blur else ''}: **{mean * 100:.2f}%** (limit {a.threshold * 100:.1f}%) -> {'PASS' if ok['pixels'] else 'FAIL'}" + (f"; sharp {sharp * 100:.2f}%" if sharp is not None else ""),
          f"- motion window: reference frames {rw['first']}-{rw['last']} ({rw['durationS']:.2f}s, peak #{rw['peak']}); clone {cw['first']}-{cw['last']} ({cw['durationS']:.2f}s, peak #{cw['peak']})",
          f"- timing error (clone - reference): start {err['startS']}s, end {err['endS']}s, duration {err['durationS']}s, peak {err['peakS']}s -> {'PASS' if ok['timing'] else 'FAIL'} (limit {a.motion_threshold}s)",
          "- worst frames: " + ", ".join(f"#{w['i']} ({w['mismatch'] * 100:.1f}% at {w['t']}s)" for w in worst), "",
          "## activity per frame (how much changed since the previous frame)", "", "```",
          "frame   t(s)   reference                                 clone",
          *[f"{f['i']:5d} {f['t']:6.2f}   {bar(ra[f['i']]):<40}  {'' if f['cloneIndex'] is None else bar(ca[f['cloneIndex']])}" for f in frames], "```", "",
          f"Diff images: {ddir or '(skipped)'} (red = differs). Sheets: python3 sheet.py compare --ref ... --clone ... --diff {ddir or '...'} --out ..."]
    open(os.path.join(a.out, "report.md"), "w", encoding="utf-8").write("\n".join(md) + "\n")
    print("\n".join(md[:8]))


if __name__ == "__main__":
    main()
