#!/usr/bin/env python3
"""
analyze.py - measure a finished video (or a reference) instead of guessing: rhythm, stillness, cuts, black frames,
loudness over time, mono safety, and one review image (filmstrip + motion + waveform).

usage:
  python3 analyze.py film.mp4 [--out DIR] [--lufs -14] [--tp -1.5] [--reference]
writes report.json and review.png into DIR (default: a review/ folder next to the video) and prints the flags.

Flags it raises (each is a question to look at, not a verdict):
  - no calm moment: no stretch of 1 s or more with little motion (viewers need a breath; fast-then-slow reads better)
  - monotonous rhythm: shot lengths all alike (coefficient of variation under 0.25)
  - black frames, dead air (2 s+ of near-silence), loudness off target by more than 1 LU, true peak above --tp,
    mono fold-down more than 6 LU quieter than stereo (3 LU is normal for a centred mix; more means phase problems)
A film with no cuts (one continuous camera) gets no cut or shot-length metrics: they mean nothing there; read the
motion curve instead.
With --reference it skips the delivery checks and prints a rhythm profile to copy (cuts per minute, average shot,
where the energy peaks), e.g. to match a reference reel the user likes.
"""
import argparse, json, os, re, subprocess
import numpy as np


def ff(args):
    return subprocess.run(["ffmpeg", "-hide_banner", "-nostats", *args], capture_output=True, text=True).stderr


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video"); ap.add_argument("--out"); ap.add_argument("--lufs", type=float, default=-14); ap.add_argument("--tp", type=float, default=-1.5)
    ap.add_argument("--reference", action="store_true")
    a = ap.parse_args()
    a.out = a.out or os.path.join(os.path.dirname(os.path.abspath(a.video)), "review"); os.makedirs(a.out, exist_ok=True)
    pr = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type,r_frame_rate,width,height", "-of", "json", a.video], capture_output=True, text=True).stdout)
    D = float(pr["format"]["duration"]); vs = next(s for s in pr["streams"] if s["codec_type"] == "video")
    fps = eval(vs["r_frame_rate"]); has_a = any(s["codec_type"] == "audio" for s in pr["streams"])

    # motion energy per frame (mean abs difference of consecutive frames at 160 px) and scene cuts
    err = ff(["-i", a.video, "-vf", "scale=160:-2,tblend=all_mode=difference,signalstats,metadata=print:key=lavfi.signalstats.YAVG", "-an", "-f", "null", "-"])
    energy = np.array([float(x) for x in re.findall(r"lavfi\.signalstats\.YAVG=([\d.]+(?:[eE][-+]?\d+)?)", err)]) if err else np.zeros(1)
    err = ff(["-i", a.video, "-vf", "select='gt(scene,0.30)',showinfo", "-an", "-f", "null", "-"])
    cuts = [float(x) for x in re.findall(r"pts_time:([\d.]+)", err)]
    bounds = [0.0] + cuts + [D]; shots = np.diff(bounds); shots = shots[shots > 1 / fps]
    still = energy < 1.0
    longest_still, run = 0, 0
    for s in still: run = run + 1 if s else 0; longest_still = max(longest_still, run)
    longest_still /= fps
    blacks = re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", ff(["-i", a.video, "-vf", "blackdetect=d=0.1:pix_th=0.06", "-an", "-f", "null", "-"]))

    rep = {"file": a.video, "duration": round(D, 3), "fps": round(fps, 3), "size": f"{vs['width']}x{vs['height']}",
           "cuts": [round(c, 3) for c in cuts], "cuts_per_min": round(len(cuts) / D * 60, 1), "avg_shot_s": round(float(shots.mean()), 2) if len(shots) else D,
           "shot_cv": round(float(shots.std() / shots.mean()), 2) if len(shots) > 1 else 0, "still_share": round(float(still.mean()), 2),
           "longest_calm_s": round(longest_still, 2), "energy_peak_s": round(float(np.argmax(energy)) / fps, 2) if len(energy) else 0,
           "black": [[round(float(s), 2), round(float(e), 2)] for s, e in blacks]}
    flags = []
    if has_a:
        err = ff(["-i", a.video, "-af", "ebur128=peak=true:framelog=verbose", "-vn", "-f", "null", "-"])
        I = re.findall(r"I:\s+(-?[\d.]+) LUFS", err); P = re.findall(r"Peak:\s+(-?[\d.]+|-inf) dBFS", err)
        st = [float(x) for x in re.findall(r"S:\s*(-?[\d.]+)", err)]
        mono = re.findall(r"I:\s+(-?[\d.]+) LUFS", ff(["-i", a.video, "-af", "pan=mono|c0=0.5*c0+0.5*c1,ebur128", "-vn", "-f", "null", "-"]))
        rep.update({"lufs": float(I[-1]) if I else None, "true_peak_dbfs": float(P[-1]) if P and P[-1] != "-inf" else None,
                    "mono_lufs": float(mono[-1]) if mono else None})
        sil = re.findall(r"silence_start: ([\d.]+)[\s\S]*?silence_end: ([\d.]+)", ff(["-i", a.video, "-af", "silencedetect=n=-50dB:d=2", "-vn", "-f", "null", "-"]))
        rep["dead_air"] = [[round(float(s), 2), round(float(e), 2)] for s, e in sil]
        if not a.reference:
            if rep["lufs"] is not None and abs(rep["lufs"] - a.lufs) > 1: flags.append(f"loudness {rep['lufs']} LUFS, target {a.lufs}")
            if rep["true_peak_dbfs"] is not None and rep["true_peak_dbfs"] > a.tp + 0.05: flags.append(f"true peak {rep['true_peak_dbfs']} dBTP, ceiling {a.tp}")
            # identical L/R measure 3 LU lower when folded to one channel; more than 6 LU means cancellation
            if rep["mono_lufs"] is not None and rep["lufs"] is not None and rep["lufs"] - rep["mono_lufs"] > 6: flags.append(f"mono fold-down {rep['lufs'] - rep['mono_lufs']:.1f} LU quieter (3 is normal): check phase/stereo width")
            if rep["dead_air"]: flags.append(f"dead air at {rep['dead_air']}")
    if not a.reference:
        if longest_still < 1.0 and D > 6: flags.append(f"no calm moment of 1 s+ (longest {longest_still:.2f} s): let something hold")
        if not cuts: rep["note"] = "no cuts found (one continuous camera?): cut and shot metrics don't apply; read the motion curve"
        if len(shots) > 3 and rep["shot_cv"] < .25: flags.append(f"monotonous rhythm (shot CV {rep['shot_cv']}): vary shot lengths, fast then slow")
        if rep["black"]: flags.append(f"black frames at {rep['black']}")
    rep["flags"] = flags
    json.dump(rep, open(os.path.join(a.out, "report.json"), "w"), indent=1)

    # review image: filmstrip (12 frames), motion curve with cut marks, waveform
    strip = os.path.join(a.out, "_strip.png"); wave = os.path.join(a.out, "_wave.png")
    ff(["-y", "-i", a.video, "-vf", f"fps=12/{D:.3f},scale=240:-2,tile=12x1:padding=2", "-frames:v", "1", strip])
    if has_a: ff(["-y", "-i", a.video, "-filter_complex", "aformat=channel_layouts=mono,showwavespic=s=2900x160:colors=0x9ad14b", "-frames:v", "1", wave])
    try:
        from PIL import Image, ImageDraw
        im_s = Image.open(strip); Wd = im_s.width; Hc = 140
        curve = Image.new("RGB", (Wd, Hc), (16, 20, 18)); d = ImageDraw.Draw(curve)
        if len(energy) > 1:
            e = energy / max(1e-6, energy.max()); xs = np.linspace(0, Wd - 1, len(e))
            d.line([(float(x), Hc - 8 - float(v) * (Hc - 16)) for x, v in zip(xs, e)], fill=(200, 242, 90), width=2)
        for c in cuts: x = c / D * Wd; d.line([(x, 0), (x, Hc)], fill=(255, 90, 70), width=1)
        parts = [im_s, curve] + ([Image.open(wave).resize((Wd, 120))] if has_a and os.path.exists(wave) else [])
        out = Image.new("RGB", (Wd, sum(p.height for p in parts)), (0, 0, 0)); y = 0
        for p in parts: out.paste(p, (0, y)); y += p.height
        out.save(os.path.join(a.out, "review.png"))
    except Exception as ex:
        flags.append(f"(review image skipped: {ex})")
    for f in (strip, wave):
        if os.path.exists(f): os.remove(f)
    print(json.dumps({k: rep[k] for k in rep if k not in ("cuts",)}, indent=1))
    print("FLAGS:" if flags else "no flags", *[f"\n  - {f}" for f in flags])


if __name__ == "__main__":
    main()
