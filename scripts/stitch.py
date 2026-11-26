#!/usr/bin/env python3
"""
stitch.py - join rendered parts into one film and finish the sound.

usage:
  python3 stitch.py --parts out/part1 out/part2 [...] --out film.mp4
                    [--music track.mp3 [--music-start S] | --bed pulse|drive|ambient|minimal|mallets|chip|cinematic [--ending auto|loop|hit|fade]]
                    [--music-at S]   (the music enters at S s of the film: a drop teaser holds it back until the drop)
                    [--music-offset 0] [--duck duck.json]
                    [--vo voice.wav [--vo-at 0.0]] [--sfx placed.wav] [--lufs -14] [--tp -1.5] [--no-sfx] [--no-stems]

Each part folder holds picture.mp4 and sfx.wav from render.mjs (same size, fps and encoder settings).
One part is fine too: stitch.py then just adds music / voice and the loudness pass.

Sound balance (measured, not guessed):
  with a voiceover   voice is the anchor; sound effects sit 6 LU under it, music 15 LU under it and ducks while it speaks
  without            sound effects are the anchor; music sits 6 LU under them (--music-offset moves it, e.g. 3 = 3 dB louder)
  a "light" bed: --music-offset -2 to -4 (music further under)
--sfx replaces the parts' own sfx.wav with one file for the whole film.
Stop-downs: each part's duck.json (written by sound/sfx.py from "stop" cues) dips the music there (shifted by the
part's start); --duck adds a file with times for the whole film. The dip is 18 dB by default, with 15 ms / 40 ms ramps.
--bpm defaults to the tempo in out/partN/meta.json (FILM.bpm), so the bed lands on the film's beat grid.
Then the loudness pass: if the mix is too peaky to reach --lufs under the --tp ceiling with plain gain (sparse sound
effects often are), a look-ahead limiter at 4x oversampling shaves the peaks first (delay-compensated, so hits stay on
their frames), by at most --max-limit dB (default 8; more flattens the hits, so the film lands quieter and says so);
then a two-pass linear loudnorm to --lufs (YouTube, Instagram, TikTok all play at about -14 LUFS).
The encoded file is measured again and turned down if AAC pushed the true peak over --tp.
Stems (unless --no-stems) go to <out>-stems/: picture_silent.mp4, sfx.wav, music.wav, vo.wav, mix.wav, all as mixed.
"""
import argparse, json, os, re, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))


def run(cmd, capture=False):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f"command failed: {' '.join(cmd)}\n{r.stderr[-2000:]}")
    return r.stderr if capture else None


def duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path], capture_output=True, text=True).stdout
    return float(out.strip())


def loudness(path):
    err = subprocess.run(["ffmpeg", "-hide_banner", "-i", path, "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr
    i = re.findall(r"I:\s+(-?[\d.]+|-inf) LUFS", err); p = re.findall(r"Peak:\s+(-?[\d.]+|-inf) dBFS", err)
    f = lambda v: -70.0 if not v or v[-1] == "-inf" else float(v[-1])
    return f(i), f(p)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--parts", nargs="+", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--music"); ap.add_argument("--bed", choices=["pulse", "drive", "ambient", "minimal", "mallets", "chip", "cinematic"]);
    ap.add_argument("--ending", choices=["auto", "loop", "hit", "fade"], default="auto"); ap.add_argument("--music-start", type=float, default=0.0); ap.add_argument("--music-at", type=float, default=0.0); ap.add_argument("--bpm", type=float)
    ap.add_argument("--music-offset", type=float, default=0.0)
    ap.add_argument("--vo"); ap.add_argument("--vo-at", type=float, default=0.0)
    ap.add_argument("--lufs", type=float, default=-14.0); ap.add_argument("--tp", type=float, default=-1.5)
    ap.add_argument("--no-sfx", action="store_true"); ap.add_argument("--sfx"); ap.add_argument("--duck"); ap.add_argument("--no-stems", action="store_true"); ap.add_argument("--max-limit", type=float, default=8.0)
    a = ap.parse_args()
    notes = []
    if a.bpm is None:
        try: a.bpm = float(json.load(open(os.path.join(a.parts[0], "meta.json")))["film"]["bpm"])
        except Exception: a.bpm = 128.0; notes.append("no FILM.bpm in meta.json: bed at 128 bpm" if a.bed else None)
    if not shutil.which("ffmpeg"): sys.exit("ffmpeg not found")
    tmp = tempfile.mkdtemp(prefix="vdstitch-")

    pics, sfxs = [], []
    for p in a.parts:
        pic, sfx = os.path.join(p, "picture.mp4"), os.path.join(p, "sfx.wav")
        if not os.path.exists(pic): sys.exit(f"missing {pic} (run render.mjs --video on that part)")
        pics.append(os.path.abspath(pic)); sfxs.append(os.path.abspath(sfx) if os.path.exists(sfx) else None)

    # 1 · picture: concat demuxer, stream copy (all parts were encoded the same way)
    video = os.path.join(tmp, "video.mp4")
    if len(pics) == 1: shutil.copy(pics[0], video)
    else:
        lst = os.path.join(tmp, "list.txt"); open(lst, "w").write("".join(f"file '{p}'\n" for p in pics))
        run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", video])
    total = duration(video)

    # 2 · sound effects: concatenated part by part (silence where a part has none)
    sfx_all = os.path.join(tmp, "sfx.wav")
    ins, fl = [], []
    for k, (s, p) in enumerate(zip(sfxs, pics)):
        if s and not a.no_sfx: ins += ["-i", s]
        else: ins += ["-f", "lavfi", "-t", f"{duration(p):.3f}", "-i", "anullsrc=r=48000:cl=stereo"]
        fl.append(f"[{k}:a]aresample=48000,aformat=channel_layouts=stereo,apad=whole_dur={duration(p):.4f}[a{k}]")
    fl.append("".join(f"[a{k}]" for k in range(len(pics))) + f"concat=n={len(pics)}:v=0:a=1[out]")
    if a.sfx:
        run(["ffmpeg", "-v", "error", "-y", "-i", a.sfx, "-af", f"aresample=48000,aformat=channel_layouts=stereo,apad=whole_dur={total:.4f}", "-t", f"{total:.4f}", sfx_all])
    else:
        run(["ffmpeg", "-v", "error", "-y", *ins, "-filter_complex", ";".join(fl), "-map", "[out]", "-t", f"{total:.4f}", sfx_all])
    sfx_i, _ = loudness(sfx_all)
    has_sfx = sfx_i > -60

    # 3 · music: the user's track (looped/trimmed, faded) or a synthesised bed
    music = None
    if a.music:
        music = os.path.join(tmp, "music.wav")
        mlen = max(.1, total - a.music_at)
        run(["ffmpeg", "-v", "error", "-y", "-stream_loop", "-1", "-ss", f"{a.music_start:.3f}", "-i", a.music, "-t", f"{mlen:.4f}", "-af",
             f"aresample=48000,aformat=channel_layouts=stereo,afade=t=in:d=0.02,afade=t=out:st={max(0, mlen - 1.2):.3f}:d=1.2", music])
    elif a.bed:
        music = os.path.join(tmp, "music.wav")
        r = subprocess.run([sys.executable, os.path.join(HERE, "music_bed.py"), "--bpm", str(a.bpm), "--duration", f"{max(.1, total - a.music_at):.4f}", "--style", a.bed, "--ending", a.ending, "--out", music], capture_output=True, text=True)
        if r.returncode != 0: sys.exit("music_bed.py failed:\n" + r.stderr)
    if music and a.music_at > 0:   # silence until the music's entry, then the track on its own grid from there
        late = os.path.join(tmp, "music_late.wav")
        run(["ffmpeg", "-v", "error", "-y", "-i", music, "-af", f"adelay={int(round(a.music_at * 1000))}:all=1,apad", "-t", f"{total:.4f}", late])
        music = late

    # stop-downs: the music steps out of the way just before a big hit, and comes back on it
    ducks, t0 = [], 0.0
    for p, pic in zip(a.parts, pics):
        f = os.path.join(p, "duck.json")
        if os.path.exists(f):
            ducks += [{**d, "t": d["t"] + t0} for d in json.load(open(f))]
        t0 += duration(pic)
    if a.duck: ducks += json.load(open(a.duck))
    if music and ducks:
        import numpy as np
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", music, "-f", "f32le", "-ac", "2", "-ar", "48000", "-"], capture_output=True).stdout
        x = np.frombuffer(raw, np.float32).reshape(-1, 2).copy(); tt = np.arange(len(x)) / 48000.0; g = np.ones(len(x))
        for d in ducks:
            lo = 10 ** (d.get("depth_db", -18) / 20); a0, a1 = d["t"], d["t"] + d.get("dur", .25)
            ramp = np.clip(np.minimum((tt - (a0 - .015)) / .015, ((a1 + .04) - tt) / .04), 0, 1)
            g = np.minimum(g, 1 - (1 - lo) * ramp)
        x *= g[:, None]
        ducked = os.path.join(tmp, "music_ducked.wav")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", "48000", "-ac", "2", "-i", "-", ducked], input=x.astype(np.float32).tobytes())
        music = ducked

    vo = None
    if a.vo:
        vo = os.path.join(tmp, "vo.wav")
        run(["ffmpeg", "-v", "error", "-y", "-i", a.vo, "-af", f"aresample=48000,aformat=channel_layouts=stereo,adelay={int(a.vo_at * 1000)}:all=1,apad", "-t", f"{total:.4f}", vo])

    # 4 · balance by measurement
    gains = {}
    if vo:
        vo_i, _ = loudness(vo); anchor = vo_i
        gains["vo"] = 0.0
        if has_sfx: gains["sfx"] = (anchor - 6) - sfx_i
        if music: gains["music"] = (anchor - 15 + a.music_offset) - loudness(music)[0]
    else:
        anchor = sfx_i if has_sfx else -20.0
        if has_sfx: gains["sfx"] = 0.0
        if music: gains["music"] = (anchor - 6 + a.music_offset) - loudness(music)[0] if has_sfx else 0.0

    ins, fl, mixes = [], [], []
    k = 0
    if has_sfx: ins += ["-i", sfx_all]; fl.append(f"[{k}:a]volume={gains['sfx']:.2f}dB[sfx]"); mixes.append("[sfx]"); k += 1
    if vo: ins += ["-i", vo]; fl.append(f"[{k}:a]volume=0dB,asplit=2[vo][key]"); mixes.append("[vo]"); k += 1
    if music:
        ins += ["-i", music]; fl.append(f"[{k}:a]volume={gains['music']:.2f}dB[mus0]")
        if vo: fl.append("[mus0][key]sidechaincompress=threshold=0.03:ratio=6:attack=15:release=350[mus]")
        else: fl.append("[mus0]anull[mus]")
        mixes.append("[mus]"); k += 1
    if not mixes: ins += ["-f", "lavfi", "-t", f"{total:.3f}", "-i", "anullsrc=r=48000:cl=stereo"]; fl.append("[0:a]anull[mix0]")
    else: fl.append("".join(mixes) + f"amix=inputs={len(mixes)}:normalize=0:duration=longest[mix0]")
    premix = os.path.join(tmp, "premix.wav")
    run(["ffmpeg", "-v", "error", "-y", *ins, "-filter_complex", ";".join(fl), "-map", "[mix0]", "-t", f"{total:.4f}", "-ar", "48000", premix])
    stems = {}
    if not a.no_stems:   # each stem at its mix level (music after ducking), so an editor can rebalance
        for name in ("sfx", "vo", "mus"):
            if f"[{name}]" not in mixes: continue
            graph = ";".join(x for x in fl if not x.endswith("[mix0]")) + f";[{name}]anull[st]"
            # unused labels would make ffmpeg fail: route the others to nullsink
            others = [m for m in mixes if m != f"[{name}]"]
            graph += "".join(f";{m}anullsink" for m in others)
            stem = os.path.join(tmp, f"stem_{name}.wav")
            run(["ffmpeg", "-v", "error", "-y", *ins, "-filter_complex", graph, "-map", "[st]", "-t", f"{total:.4f}", "-ar", "48000", stem])
            stems[{"mus": "music"}.get(name, name)] = stem

    # 5 · loudness: limit only if needed, then two-pass linear loudnorm
    final_wav = os.path.join(tmp, "final.wav")
    norm, limited_db = None, 0.0
    def measure(f, target):
        err = run(["ffmpeg", "-hide_banner", "-i", f, "-af", f"loudnorm=I={target}:TP={a.tp}:LRA=20:print_format=json", "-f", "null", "-"], capture=True)
        return json.loads(err[err.rindex("{"):err.rindex("}") + 1])
    target = a.lufs
    if loudness(premix)[0] > -60:
        d = measure(premix, a.lufs); src = premix
        top = float(d["input_tp"]); ceiling = top
        for _ in range(8):   # limiting lowers the loudness too, so step until plain gain fits under the ceiling
            over = float(d["input_tp"]) + (a.lufs - float(d["input_i"])) - (a.tp - 0.6)
            if over <= 0.3: break
            new = max(ceiling - over, top - a.max_limit)
            if new >= ceiling - 0.05: break   # at the limiting cap
            ceiling = new; src = os.path.join(tmp, "limited.wav")
            run(["ffmpeg", "-v", "error", "-y", "-i", premix, "-af",
                 f"aresample=192000,alimiter=limit={10 ** (ceiling / 20):.5f}:attack=1:release=60:level=false:latency=1,aresample=48000", src])
            d = measure(src, a.lufs)
        limited_db = round(top - ceiling, 1)
        fits = float(d["input_i"]) + (a.tp - 0.6 - float(d["input_tp"]))   # the loudest it can go with plain gain
        if fits < a.lufs - 0.2:
            target = round(fits, 1)
            notes.append(f"landed at {target} LUFS, not {a.lufs}: more would need over {a.max_limit:g} dB of limiting and flatten the hits. "
                         f"Options: a denser or louder bed (--music-offset +3), quieter peaks in the page, or --max-limit 12 to force it")
            d = measure(src, target)
        err = run(["ffmpeg", "-hide_banner", "-y", "-i", src, "-af",
             f"loudnorm=I={target}:TP={a.tp}:LRA=20:measured_I={d['input_i']}:measured_TP={d['input_tp']}:measured_LRA={d['input_lra']}:measured_thresh={d['input_thresh']}:offset={d['target_offset']}:linear=true:print_format=json,aresample=48000",
             final_wav], capture=True)
        try: norm = json.loads(err[err.rindex("{"):err.rindex("}") + 1]).get("normalization_type")
        except Exception: norm = None
        if norm and norm != "linear": notes.append(f"loudnorm went {norm}: the mix may pump; check it on headphones")
    else: shutil.copy(premix, final_wav)

    # 6 · mux (picture copied untouched), then check the true peak of the ENCODED file (AAC can overshoot)
    out = os.path.abspath(a.out); part = out[:-4] + ".part.mp4" if out.endswith(".mp4") else out + ".part"
    def mux(wav):
        run(["ffmpeg", "-v", "error", "-y", "-i", video, "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "320k", "-ar", "48000", "-shortest", "-movflags", "+faststart", part])
        return loudness(part)
    I, P = mux(final_wav)
    if P > a.tp:
        trimmed = os.path.join(tmp, "final_trim.wav")
        run(["ffmpeg", "-v", "error", "-y", "-i", final_wav, "-af", f"volume={a.tp - P - 0.1:.2f}dB", trimmed])
        notes.append(f"AAC pushed the true peak to {P} dBTP: turned down {P - a.tp + 0.1:.1f} dB")
        I, P = mux(trimmed); final_wav = trimmed
    os.replace(part, out)
    if stems:
        sd = out[:-4] + "-stems" if out.endswith(".mp4") else out + "-stems"; os.makedirs(sd, exist_ok=True)
        shutil.copy(video, os.path.join(sd, "picture_silent.mp4"))
        for k, f in stems.items(): shutil.copy(f, os.path.join(sd, f"{k}.wav"))
        shutil.copy(final_wav, os.path.join(sd, "mix.wav"))
    print(json.dumps({"out": out, "duration": round(duration(out), 3), "parts": len(pics), "lufs": I, "true_peak_dbtp": P,
                      "limited_db": limited_db, "normalization": norm, "target_lufs": target, "gains_db": {k: round(v, 1) for k, v in gains.items()},
                      "music": a.music or (f"bed:{a.bed}@{a.bpm:g}bpm" if a.bed else None), "vo": a.vo,
                      "stems": (out[:-4] + "-stems") if stems else None, "stop_downs": len(ducks), "notes": [n for n in notes if n]}, indent=1))
    shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
