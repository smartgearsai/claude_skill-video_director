#!/usr/bin/env python3
"""
sheet.py - labelled sheets for reading motion frame by frame.

usage:
  python3 sheet.py filmstrip --frames match/ref/frames --out match/ref/sheets [--every 1] [--cols 6] [--per-sheet 36] [--width 300]
  python3 sheet.py compare --ref match/ref/frames --clone match/clone-1/frames --diff match/compare-1/diff \
                           --out match/compare-1/sheets [--every 2] [--offset K] [--rows 8] [--width 280]

filmstrip: every frame (or every Nth) with its index and time, in reading order, several sheets if needed. Read every
sheet: the easing lives in the middle frames, not the first and the last.
compare: one row per frame: reference | clone | diff (red = differs), with the time and the mismatch. --offset is the
clone frame matched to reference frame 0 (compare.py prints it; read from report.json when left out).
"""
import argparse, json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mlib import load_frames, frames_meta, stamp, grid, fit_width, write_jpg, list_frames, read_png  # noqa: E402


def filmstrip(a):
    F = load_frames(a.frames); fps = float(frames_meta(a.frames).get("fps") or a.fps)
    idx = list(range(0, len(F), max(1, a.every)))
    os.makedirs(a.out, exist_ok=True)
    tiles = []
    for i in idx:
        t = fit_width(F[i].copy(), a.width)
        stamp(t, f"#{i} {i / fps:.2f}S", 3, 3, 2)
        tiles.append(t)
    paths = []
    for s in range(0, len(tiles), a.per_sheet):
        p = os.path.join(a.out, f"filmstrip-{s // a.per_sheet + 1:02d}.jpg")
        write_jpg(p, grid(tiles[s: s + a.per_sheet], a.cols)); paths.append(p)
    print("\n".join(paths)); print(f"{len(idx)} frames on {len(paths)} sheet(s) at {fps} fps")


def compare(a):
    R = load_frames(a.ref); C = load_frames(a.clone)
    fps = float(frames_meta(a.ref).get("fps") or a.fps)
    rep = {}
    rp = os.path.join(os.path.dirname(a.diff.rstrip("/\\")) if a.diff else "", "report.json")
    if a.diff and os.path.exists(rp): rep = json.load(open(rp, encoding="utf-8"))
    off = a.offset if a.offset is not None else int(rep.get("offset", 0))
    per = {f["i"]: f.get("mismatch") for f in rep.get("frameDetails", [])}
    diffs = {os.path.basename(p): p for p in (list_frames(a.diff) if a.diff and os.path.isdir(a.diff) else [])}
    if C.shape[1:] != R.shape[1:]:
        C = load_frames(a.clone, width=R.shape[2])
        if C.shape[1] != R.shape[1]:
            h = min(C.shape[1], R.shape[1]); C = C[:, :h]; R = R[:, :h]
    os.makedirs(a.out, exist_ok=True)
    rows = []
    blank = np.full_like(R[0], 40)
    for i in range(0, len(R), max(1, a.every)):
        j = i + off
        c = C[j] if 0 <= j < len(C) else blank
        dname = f"{i:04d}.png"
        d = read_png(diffs[dname]) if dname in diffs else np.abs(R[i].astype(int) - c.astype(int)).astype(np.uint8)
        if d.shape != R[i].shape: d = blank
        cells = [fit_width(x.copy(), a.width) for x in (R[i], c, d)]
        m = per.get(i)
        stamp(cells[0], f"REF #{i} {i / fps:.2f}S", 3, 3, 2); stamp(cells[1], f"CLONE #{j}", 3, 3, 2)
        stamp(cells[2], "DIFF" + (f" {m * 100:.1f}%" if m is not None else ""), 3, 3, 2)
        rows.append(np.concatenate([cells[0], np.full((cells[0].shape[0], 4, 3), 255, np.uint8), cells[1],
                                    np.full((cells[0].shape[0], 4, 3), 255, np.uint8), cells[2]], 1))
    paths = []
    for s in range(0, len(rows), a.rows):
        p = os.path.join(a.out, f"compare-{s // a.rows + 1:02d}.jpg")
        write_jpg(p, grid(rows[s: s + a.rows], 1)); paths.append(p)
    print("\n".join(paths)); print(f"{len(rows)} rows on {len(paths)} sheet(s), clone offset {off}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("filmstrip"); f.add_argument("--frames", required=True); f.add_argument("--out", required=True)
    f.add_argument("--every", type=int, default=1); f.add_argument("--cols", type=int, default=6); f.add_argument("--per-sheet", type=int, default=36)
    f.add_argument("--width", type=int, default=300); f.add_argument("--fps", type=float, default=25)
    c = sub.add_parser("compare"); c.add_argument("--ref", required=True); c.add_argument("--clone", required=True); c.add_argument("--diff")
    c.add_argument("--out", required=True); c.add_argument("--every", type=int, default=2); c.add_argument("--offset", type=int)
    c.add_argument("--rows", type=int, default=8); c.add_argument("--width", type=int, default=280); c.add_argument("--fps", type=float, default=25)
    a = ap.parse_args()
    filmstrip(a) if a.cmd == "filmstrip" else compare(a)


if __name__ == "__main__":
    main()
