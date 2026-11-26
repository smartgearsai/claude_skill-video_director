#!/usr/bin/env python3
"""
render_edit.py - render an approved edit plan (edl.json) to a finished video.

usage:
  python3 render_edit.py edl.json --out final.mp4 [--size 1080x1920] [--fps 30] [--crop crop.json] [--speed 1.0]
                         [--captions captions.ass [--fontsdir DIR]] [--music bed.mp3 [--music-db -18]] [--overlay overlay.mov]
                         [--lufs -14] [--tp -1.5] [--draft]

Order (each step only touches what it must):
  1. every segment is cut from the source with its own frame-accurate trim (source timestamps kept, so a
     tracking crop from reframe.py stays in sync), cropped BEFORE scaling, scaled/padded to --size, set to --fps
  2. audio gets a 20 ms fade at every cut (no clicks); pictures are joined losslessly, audio sample-accurately
  3. optional overlay (a transparent .mov from render.mjs --alpha) and captions are burned LAST
  4. music (optional) ducks under the voice; a two-pass loudness pass to --lufs with a --tp ceiling
It prints the audio/video length difference (should be under one frame).
"""
import argparse, json, os, re, shutil, subprocess, sys, tempfile


def run(cmd, capture=False):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode: sys.exit("ffmpeg failed: " + " ".join(cmd[:12]) + " ...\n" + r.stderr[-1500:])
    return r.stderr


def dur(p, stream=None):
    args = ["ffprobe", "-v", "error"] + (["-select_streams", stream] if stream else []) + ["-show_entries", ("stream" if stream else "format") + "=duration", "-of", "csv=p=0", p]
    out = subprocess.run(args, capture_output=True, text=True).stdout.strip().splitlines()
    return float(out[0]) if out and out[0] not in ("", "N/A") else 0.0


def has_audio(p):
    return bool(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", p], capture_output=True, text=True).stdout.strip())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("edl"); ap.add_argument("--out", required=True); ap.add_argument("--size", default="1080x1920"); ap.add_argument("--fps", type=float, default=30)
    ap.add_argument("--crop"); ap.add_argument("--speed", type=float, default=1.0); ap.add_argument("--captions"); ap.add_argument("--fontsdir")
    ap.add_argument("--music"); ap.add_argument("--music-db", type=float, default=-18); ap.add_argument("--overlay")
    ap.add_argument("--lufs", type=float, default=-14); ap.add_argument("--tp", type=float, default=-1.5); ap.add_argument("--draft", action="store_true")
    a = ap.parse_args()
    edl = json.load(open(a.edl, encoding="utf-8")); W, H = map(int, a.size.lower().split("x"))
    if a.draft: W, H = W // 2 // 2 * 2, H // 2 // 2 * 2
    crop = json.load(open(a.crop)) if a.crop else None
    tmp = tempfile.mkdtemp(prefix="vdedit-"); vids, auds = [], []
    crf, preset = ("26", "ultrafast") if a.draft else ("17", "veryfast")
    for k, sg in enumerate(edl["segments"]):
        src, i0, i1 = sg.get("src") or edl["source"], float(sg["in"]), float(sg["out"])
        pre = max(0.0, i0 - 1.0)
        vf = f"[0:v]trim=start={i0}:end={i1}"
        if crop: vf += "," + crop["filter"]
        vf += f",setpts=(PTS-STARTPTS)/{a.speed},scale={W}:{H}:force_original_aspect_ratio=decrease:flags=lanczos,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1,fps={a.fps},format=yuv420p[v]"
        L = (i1 - i0) / a.speed; fade = min(.02, L / 4)
        af = f"[0:a]atrim=start={i0}:end={i1},asetpts=PTS-STARTPTS" + (f",atempo={a.speed}" if a.speed != 1 else "") + \
             f",aresample=48000,aformat=channel_layouts=stereo,afade=t=in:d={fade:.3f},afade=t=out:st={max(0, L - fade):.3f}:d={fade:.3f},apad=whole_dur={L:.4f},atrim=end={L:.4f}[a]"
        v, au = os.path.join(tmp, f"v{k:03d}.mp4"), os.path.join(tmp, f"a{k:03d}.wav")
        cmd = ["ffmpeg", "-v", "error", "-y", "-ss", f"{pre:.3f}", "-copyts", "-i", src, "-filter_complex", vf, "-map", "[v]", "-c:v", "libx264", "-crf", crf, "-preset", preset, "-g", str(int(a.fps)), "-an", v]
        run(cmd)
        if has_audio(src): run(["ffmpeg", "-v", "error", "-y", "-ss", f"{pre:.3f}", "-copyts", "-i", src, "-filter_complex", af, "-map", "[a]", "-c:a", "pcm_s16le", au])
        else: run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-t", f"{L:.4f}", "-i", "anullsrc=r=48000:cl=stereo", "-c:a", "pcm_s16le", au])
        vids.append(v); auds.append(au)
    lst = os.path.join(tmp, "v.txt"); open(lst, "w").write("".join(f"file '{v}'\n" for v in vids))
    video = os.path.join(tmp, "video.mp4"); run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", video])
    voice = os.path.join(tmp, "voice.wav")
    run(["ffmpeg", "-v", "error", "-y", *sum([["-i", x] for x in auds], []), "-filter_complex", "".join(f"[{i}:a]" for i in range(len(auds))) + f"concat=n={len(auds)}:v=0:a=1[o]", "-map", "[o]", voice])
    total = dur(video)

    # picture finish: overlay, then captions last
    vfin = video
    if a.overlay or a.captions:
        ins = ["-i", video]
        if a.overlay:
            ins += ["-i", a.overlay]
            chain = f"[1:v]scale={W}:{H}[ov];[0:v][ov]overlay=0:0:eof_action=pass:format=auto"
        else:
            chain = "[0:v]null"
        if a.captions:
            esc = a.captions.replace("\\", "/").replace(":", "\\:")
            chain += f",subtitles='{esc}'" + (f":fontsdir='{a.fontsdir}'" if a.fontsdir else "")
        chain += ",format=yuv420p[vo]"
        vfin = os.path.join(tmp, "video_fin.mp4")
        run(["ffmpeg", "-v", "error", "-y", *ins, "-filter_complex", chain, "-map", "[vo]", "-c:v", "libx264", "-crf", crf, "-preset", preset, "-g", str(int(a.fps)), "-t", f"{total:.4f}", vfin])

    # sound finish: optional music under the voice, then two-pass loudness
    mix = voice
    if a.music:
        mix = os.path.join(tmp, "mix.wav")
        run(["ffmpeg", "-v", "error", "-y", "-i", voice, "-stream_loop", "-1", "-i", a.music, "-filter_complex",
             f"[1:a]aresample=48000,aformat=channel_layouts=stereo,volume={a.music_db}dB,atrim=end={total:.4f},afade=t=out:st={max(0, total - 1.5):.3f}:d=1.5[m];"
             "[0:a]asplit=2[v][k];[m][k]sidechaincompress=threshold=0.03:ratio=8:attack=15:release=350[md];[v][md]amix=inputs=2:normalize=0:duration=first[o]",
             "-map", "[o]", "-t", f"{total:.4f}", mix])
    err = run(["ffmpeg", "-hide_banner", "-i", mix, "-af", f"loudnorm=I={a.lufs}:TP={a.tp}:LRA=11:print_format=json", "-f", "null", "-"])
    d = json.loads(err[err.rindex("{"):err.rindex("}") + 1])
    final_a = os.path.join(tmp, "final.wav")
    if float(d["input_i"]) > -60:
        run(["ffmpeg", "-v", "error", "-y", "-i", mix, "-af", f"loudnorm=I={a.lufs}:TP={a.tp}:LRA=11:measured_I={d['input_i']}:measured_TP={d['input_tp']}:measured_LRA={d['input_lra']}:measured_thresh={d['input_thresh']}:offset={d['target_offset']}:linear=true,aresample=48000", final_a])
    else: shutil.copy(mix, final_a)
    out = os.path.abspath(a.out); part = re.sub(r"\.mp4$", "", out) + ".part.mp4"
    run(["ffmpeg", "-v", "error", "-y", "-i", vfin, "-i", final_a, "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", "-shortest", part])
    os.replace(part, out)
    dv, da = dur(out, "v:0"), dur(out, "a:0")
    print(json.dumps({"out": out, "segments": len(vids), "duration": round(dur(out), 3), "size": f"{W}x{H}", "av_diff_ms": round(abs(dv - da) * 1000, 1),
                      "one_frame_ms": round(1000 / a.fps, 1), "crop": crop["mode"] if crop else None, "captions": bool(a.captions), "music": a.music}, indent=1))
    shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
