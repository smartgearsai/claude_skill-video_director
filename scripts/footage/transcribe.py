#!/usr/bin/env python3
"""
transcribe.py - word-level transcript for cutting and captions.

usage:
  python3 transcribe.py input.mp4 --out words.json [--model small] [--lang es] [--prompt "SmartGears, n8n, Dataverse"]
  python3 transcribe.py input.mp4 --out words.json --from-srt existing.srt      (no speech model: approximate word times)

Engines, first that works:
  1. faster-whisper   pip install faster-whisper   (downloads the model from Hugging Face on first use, ~0.5-3 GB)
  2. whisper.cpp      `whisper-cli` on PATH plus --wcpp-model path/to/ggml-*.bin  (fast on Apple Silicon)
  3. Parakeet v3      pip install sherpa-onnx   (NVIDIA Parakeet TDT 0.6B v3 int8, 25 European languages incl. en/es/pt;
                      the model, ~640 MB, comes from GitHub releases, not Hugging Face, so it works where HF is blocked;
                      cached in ~/.cache/video-director/parakeet, or set VD_PARAKEET to an unpacked model folder)
  4. --from-srt       an SRT you already have; word times are spread across each line (good enough for captions,
                      not for cutting on word edges)
Brand names: pass them in --prompt, then check the transcript; fix spellings in words.json before captions.

Output: {"engine","lang","duration","words":[{"w","s","e","p"}],"segments":[{"s","e","text"}]}
"""
import argparse, json, os, re, shutil, subprocess, sys, tempfile


def audio16k(src, dst):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", dst], check=True)


def dur(path):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path], capture_output=True, text=True).stdout.strip() or 0)


def via_faster_whisper(wav, a):
    from faster_whisper import WhisperModel
    m = WhisperModel(a.model, device="auto", compute_type="auto")
    segs, info = m.transcribe(wav, language=a.lang, word_timestamps=True, vad_filter=True, initial_prompt=a.prompt or None, condition_on_previous_text=False)
    words, segments = [], []
    for sg in segs:
        segments.append({"s": round(sg.start, 3), "e": round(sg.end, 3), "text": sg.text.strip()})
        for w in sg.words or []:
            words.append({"w": w.word.strip(), "s": round(w.start, 3), "e": round(w.end, 3), "p": round(w.probability, 3)})
    return "faster-whisper:" + a.model, info.language, words, segments


def via_whisper_cpp(wav, a):
    exe = shutil.which("whisper-cli") or shutil.which("whisper-cpp")
    if not exe or not a.wcpp_model: raise RuntimeError("whisper.cpp needs whisper-cli on PATH and --wcpp-model")
    base = os.path.join(tempfile.mkdtemp(), "out")
    cmd = [exe, "-m", a.wcpp_model, "-f", wav, "-ojf", "-of", base, "-sow"]
    if a.lang: cmd += ["-l", a.lang]
    if a.prompt: cmd += ["--prompt", a.prompt]
    subprocess.run(cmd, check=True, capture_output=True)
    data = json.load(open(base + ".json"))
    words, segments = [], []
    for sg in data.get("transcription", []):
        segments.append({"s": sg["offsets"]["from"] / 1000, "e": sg["offsets"]["to"] / 1000, "text": sg["text"].strip()})
        cur = None
        for tk in sg.get("tokens", []):
            t = tk.get("text", "")
            if t.startswith("[") or not t.strip(): continue
            s, e, p = tk["offsets"]["from"] / 1000, tk["offsets"]["to"] / 1000, tk.get("p", 1)
            if t.startswith(" ") or cur is None:
                if cur: words.append(cur)
                cur = {"w": t.strip(), "s": s, "e": e, "p": p}
            else:
                cur["w"] += t; cur["e"] = e; cur["p"] = min(cur["p"], p)
        if cur: words.append(cur)
    return "whisper.cpp", a.lang or data.get("result", {}).get("language", ""), words, segments


PARAKEET_URL = ("https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/"
                "sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8.tar.bz2")


def parakeet_dir():
    d = os.environ.get("VD_PARAKEET")
    if d and os.path.exists(os.path.join(d, "tokens.txt")): return d
    base = os.path.join(os.path.expanduser("~"), ".cache", "video-director", "parakeet")
    d = os.path.join(base, "sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8")
    if os.path.exists(os.path.join(d, "tokens.txt")): return d
    import tarfile, urllib.request
    os.makedirs(base, exist_ok=True)
    tgz = os.path.join(base, "model.tar.bz2")
    print("transcribe: downloading Parakeet v3 (~640 MB, once)...", file=sys.stderr)
    urllib.request.urlretrieve(PARAKEET_URL, tgz + ".part"); os.replace(tgz + ".part", tgz)
    with tarfile.open(tgz) as t: t.extractall(base)
    os.remove(tgz)
    return d


def via_parakeet(wav, a):
    """Parakeet TDT v3 through sherpa-onnx. Audio in ~60 s chunks cut at the quietest point near each boundary;
    tokens are joined into words (a token starting with a space or the SentencePiece mark opens a new word)."""
    import sherpa_onnx, numpy as np, wave
    d = parakeet_dir()
    f = lambda pat: next(os.path.join(d, x) for x in sorted(os.listdir(d)) if x.startswith(pat) and x.endswith(".onnx"))
    rec = sherpa_onnx.OfflineRecognizer.from_transducer(encoder=f("encoder"), decoder=f("decoder"), joiner=f("joiner"),
                                                       tokens=os.path.join(d, "tokens.txt"), model_type="nemo_transducer",
                                                       num_threads=max(1, min(8, (os.cpu_count() or 2) // 2)))
    with wave.open(wav) as w: x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768.0
    SR, L, cuts, pos = 16000, 60 * 16000, [0], 0
    while len(x) - pos > L:                       # boundary = quietest 50 ms within +-3 s of the 60 s mark
        lo, hi = pos + L - 3 * SR, min(len(x), pos + L + 3 * SR); win = 800
        e = np.convolve(x[lo:hi] ** 2, np.ones(win) / win, "valid"); pos = lo + int(np.argmin(e)) + win // 2; cuts.append(pos)
    cuts.append(len(x))
    words, segments = [], []
    for c0, c1 in zip(cuts, cuts[1:]):
        st = rec.create_stream(); st.accept_waveform(SR, x[c0:c1]); rec.decode_stream(st)
        r, off = st.result, c0 / SR
        toks, ts = list(r.tokens), [t + off for t in r.timestamps]
        durs = list(getattr(r, "durations", []) or [])
        chunk = []
        for i, (tk, t) in enumerate(zip(toks, ts)):
            end_t = t + (durs[i] if i < len(durs) and durs[i] > 0 else 0.08)
            text = tk.replace("\u2581", " ")
            core = text.strip()
            if tk.startswith(" ") or tk.startswith("\u2581") or not chunk:
                chunk.append({"w": "", "s": None, "e": None, "p": 1.0})
            w = chunk[-1]; w["w"] += core
            if core and re.fullmatch(r"[^\w]+", core) and w["s"] is not None:
                continue                              # punctuation is emitted in the pause after a word: keep its end
            if core:
                if w["s"] is None: w["s"] = round(t, 3)
                w["e"] = round(end_t, 3)
        chunk = [w for w in chunk if w["w"] and w["s"] is not None]
        for j, w in enumerate(chunk):                # a word lasts at least to its last token, at most to the next word
            nxt = chunk[j + 1]["s"] if j + 1 < len(chunk) else c1 / SR
            w["e"] = round(min(max(w["e"], w["s"] + 0.12), nxt), 3)
        chunk = [w for w in chunk if w["w"]]
        words += chunk
        if chunk: segments.append({"s": chunk[0]["s"], "e": chunk[-1]["e"], "text": " ".join(w["w"] for w in chunk)})
    return "parakeet-tdt-0.6b-v3", a.lang or "", words, segments


def via_srt(path):
    txt = open(path, encoding="utf-8-sig").read()
    blocks = re.split(r"\n\s*\n", txt.strip())
    ts = lambda x: sum(float(v) * m for v, m in zip(re.split(r"[:,.]", x)[:4], [3600, 60, 1, .001]))
    words, segments = [], []
    for b in blocks:
        lines = [l for l in b.splitlines() if l.strip()]
        m = next((l for l in lines if "-->" in l), None)
        if not m: continue
        s, e = [ts(x.strip()) for x in m.split("-->")]
        text = " ".join(lines[lines.index(m) + 1:]); toks = text.split()
        segments.append({"s": s, "e": e, "text": text})
        total = sum(len(t) for t in toks) or 1; t0 = s
        for tk in toks:
            d = (e - s) * len(tk) / total
            words.append({"w": tk, "s": round(t0, 3), "e": round(t0 + d, 3), "p": 0.5}); t0 += d
    return "srt", "", words, segments


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("input"); ap.add_argument("--out", required=True)
    ap.add_argument("--model", default="small"); ap.add_argument("--lang"); ap.add_argument("--prompt")
    ap.add_argument("--wcpp-model"); ap.add_argument("--from-srt")
    a = ap.parse_args()
    if a.from_srt:
        eng, lang, words, segs = via_srt(a.from_srt)
    else:
        wav = os.path.join(tempfile.mkdtemp(), "a.wav"); audio16k(a.input, wav)
        errs = []
        for fn in (via_faster_whisper, via_whisper_cpp, via_parakeet):
            try:
                eng, lang, words, segs = fn(wav, a); break
            except Exception as e:
                errs.append(f"{fn.__name__}: {str(e).splitlines()[0][:160]}")
        else:
            sys.exit("No speech-to-text engine worked:\n  " + "\n  ".join(errs) +
                     "\nInstall one:  pip install faster-whisper   (needs to download a model once from Hugging Face)\n"
                     "or:  pip install sherpa-onnx   (Parakeet v3, model from GitHub; works where Hugging Face is blocked)\n"
                     "or give an existing transcript:  --from-srt file.srt\n"
                     "or cut by silence only:  edit_plan.py --silence-only")
    low = [w for w in words if w.get("p", 1) < 0.4]
    json.dump({"engine": eng, "lang": lang, "duration": dur(a.input), "words": words, "segments": segs}, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"transcribe: {len(words)} words, {len(segs)} segments via {eng} -> {a.out}" + (f"; {len(low)} low-confidence words to check: " + ", ".join(w['w'] for w in low[:12]) if low else ""))


if __name__ == "__main__":
    main()
