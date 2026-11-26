#!/usr/bin/env python3
"""
blur_check.py - prove that motion blur only blurred motion.

usage:
  node render.mjs part1.html --out out/sharp --video --draft      (no blur; same --scale as the blurred render if you can)
  python3 blur_check.py out/part1/picture.mp4 out/sharp/picture.mp4 [--tol 6] [--px 12]

A blurred frame averages sub-frames taken between frame i and i+1, so every pixel of it must sit between the darkest
and brightest of the sharp frames around it (i-1 .. i+1). A pixel far outside that range means something went wrong
in some sub-frames: a layer missing from a screenshot (it shows as dimmed or flickering elements), text that changed
between sub-frames (a ghosted counter), or a random value that isn't seeded. Real motion only smears edges and stays
inside the range.

Prints the suspicious frames (time, how many pixels, how far out) and exits 1 if there are any.
Both files are compared at a small size, so they don't need the same resolution, only the same length and fps.
"""
import argparse, json, subprocess, sys
import numpy as np


def probe(path):
    p = json.loads(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,r_frame_rate",
                                   "-of", "json", path], capture_output=True, text=True).stdout)["streams"][0]
    n, d = p["r_frame_rate"].split("/")
    return p["width"], p["height"], float(n) / float(d)


def frames(path, w, h):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vf", f"scale={w}:{h}:flags=area", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                         capture_output=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, h, w).astype(np.float32)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("blurred"); ap.add_argument("sharp")
    ap.add_argument("--tol", type=float, default=6, help="grey levels of slack for compression noise")
    ap.add_argument("--px", type=int, default=12, help="pixels (at the small size) far outside the range before a frame is flagged")
    a = ap.parse_args()
    W, H, fps = probe(a.sharp)
    w = 240; h = max(2, round(H * w / W / 2) * 2)
    b, s = frames(a.blurred, w, h), frames(a.sharp, w, h)
    n = min(len(b), len(s))
    if abs(len(b) - len(s)) > 1:
        print(f"note: frame counts differ ({len(b)} vs {len(s)}); compared the first {n}")
    bad = []
    for i in range(n):
        near = s[max(0, i - 1):min(n, i + 2)]
        lo, hi = near.min(axis=0) - a.tol, near.max(axis=0) + a.tol
        out = np.maximum(lo - b[i], 0) + np.maximum(b[i] - hi, 0)
        far = int((out > 25).sum())
        if far > a.px:
            ys, xs = np.nonzero(out > 25)
            where = f"around x {xs.mean() / w:.0%}, y {ys.mean() / h:.0%}"
            bad.append((i, i / fps, far, float(out.max()), where))
    print(f"{n} frames compared; suspicious: {len(bad)}")
    for i, t, far, mx, where in bad[:40]:
        print(f"  frame {i} ({t:.3f} s): {far} px outside the sharp range (max {mx:.0f} levels), {where}")
    if bad:
        print("Look at those frames in both files. Usual causes: a layer missing in some screenshots (re-render; keep the paint\n"
              "wait in render.mjs), per-frame text not in syncText, unseeded randomness, a CSS animation/transition on the page.")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
