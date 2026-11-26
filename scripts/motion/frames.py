#!/usr/bin/env python3
"""
frames.py - turn a video or gif (a reference, a screen recording, an exported prototype, or our own render) into
numbered PNG frames at a known fps, so the reference and the clone can be read and compared frame by frame.

usage:
  python3 frames.py ref.mp4 --probe                                             # duration, size, fps; extracts nothing
  python3 frames.py ref.mp4 --out match/ref/frames --fps 25 --start 0:12 --end 0:15.5 --crop 320,180,1280,720 --width 540
  python3 frames.py out/part1/picture.mp4 --out match/clone-1/frames --fps 25 --crop ... --width 540   # the clone, same settings

Frame i (file 0001.png = i 0) sits at t = start + i/fps of the source. frames.json beside the frames records the
settings; compare.py reads it, and warns when the reference and the clone were extracted differently.
"""
import argparse, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mlib import ffmpeg, probe, parse_time, parse_rect, write_json  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video")
    ap.add_argument("--out"); ap.add_argument("--fps", type=float, default=25)
    ap.add_argument("--start"); ap.add_argument("--end")
    ap.add_argument("--crop", help="x,y,w,h in source pixels (find it on a full frame first)")
    ap.add_argument("--width", type=int, help="downscale to this width (keeps aspect); use the same for reference and clone")
    ap.add_argument("--probe", action="store_true")
    a = ap.parse_args()
    info = probe(a.video)
    if a.probe or not a.out:
        print(info); return
    os.makedirs(a.out, exist_ok=True)
    for f in os.listdir(a.out):
        if f.lower().endswith(".png"): os.remove(os.path.join(a.out, f))
    start = parse_time(a.start) or 0.0; end = parse_time(a.end); crop = parse_rect(a.crop)
    vf = [f"fps={a.fps}"]
    if crop: vf.append(f"crop={crop[2]}:{crop[3]}:{crop[0]}:{crop[1]}")
    if a.width: vf.append(f"scale={a.width}:-2:flags=area")
    args = ["-y", "-ss", f"{start}", "-i", a.video]
    if end is not None: args += ["-t", f"{end - start}"]
    args += ["-vf", ",".join(vf), "-fps_mode", "passthrough", os.path.join(a.out, "%04d.png")]
    ffmpeg(args)
    count = len([f for f in os.listdir(a.out) if f.lower().endswith(".png")])
    meta = {**info, "fps": a.fps, "count": count, "start": start, "end": end, "crop": crop, "width": a.width,
            "note": "frame i (file i+1) is at t = start + i/fps of the source"}
    write_json(os.path.join(a.out, "frames.json"), meta)
    print(f"{count} frames at {a.fps} fps -> {a.out}" + (f" (crop {crop})" if crop else "") + (f" (width {a.width})" if a.width else ""))


if __name__ == "__main__":
    main()
