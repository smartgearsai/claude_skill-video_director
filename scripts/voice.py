#!/usr/bin/env python3
"""
voice.py - the voiceover, whichever way this computer and account allow, always with word timings.

usage:
  python3 voice.py --check                                   which voice engines work here (no key is printed)
  python3 voice.py --script vo.txt --out vo.wav [--lang en|es|pt|fr|it] [--engine auto|elevenlabs|kokoro|system|record]
                   [--voice ID_OR_NAME] [--speed 1.0] [--model eleven_multilingual_v2]
  python3 voice.py --take my_take.m4a --script vo.txt --out vo.wav [--lang es]     a recording -> cleaned, timed

Routes (a failure always falls through to the next one; it never stops the film):
  --engine elevenlabs   ElevenLabs, then the free routes below if it fails (no key, key rejected, quota used up)
  --engine auto         the free routes only: kokoro -> system -> record (ElevenLabs spends the user's credits, so it
                        runs only when the user chose it)
  1. elevenlabs  needs ELEVENLABS_API_KEY (environment, or a .env file in the project folder). Paid, the most natural,
                 any language; returns its own timings. --voice <voice_id> (else ELEVENLABS_VOICE_ID, else the
                 account's first voice). A rejected key or an empty quota falls through to the next engine.
  2. kokoro      free, local, Apache-2.0: pip install "kokoro>=0.9.4" soundfile  (+ espeak-ng for non-English:
                 apt/brew install espeak-ng, or the .msi on Windows). US/UK English, Spanish, French, Italian,
                 Brazilian Portuguese (no European Portuguese), Hindi, Japanese, Mandarin. Downloads ~330 MB once.
  3. system      the computer's own voice (macOS `say`, Windows SAPI, Linux espeak-ng). Robotic: for timing a draft,
                 not for posting. Replace it later with any of the others; the film re-times to the new take.
  4. record      no engine needed: writes vo_script.md (one line per shot, target seconds, delivery notes). The user
                 records on a phone, then `--take` turns the file into vo.wav + words.json.
An ElevenLabs connector in Claude (no API key): generate the speech there, save the file, then use `--take`.

Output: vo.wav (48 kHz stereo, cleaned, about -16 LUFS; stitch.py balances it) and words.json next to it, in the
transcribe.py format {"engine","lang","duration","words":[{"w","s","e","p"}]}. Word spellings come from the script
(brand names stay right); times come from the engine, or from transcribe.py aligned back onto the script.
"""
import argparse, base64, difflib, json, os, platform, re, shutil, subprocess, sys, tempfile, urllib.error, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
KOKORO = {"en": ("a", "af_heart"), "en-gb": ("b", "bf_emma"), "es": ("e", "ef_dora"), "fr": ("f", "ff_siwis"),
          "it": ("i", "if_sara"), "pt": ("p", "pf_dora"), "pt-br": ("p", "pf_dora"), "hi": ("h", "hf_alpha"),
          "ja": ("j", "jf_alpha"), "zh": ("z", "zf_xiaobei")}
ESPEAK = {"en": "en-us", "en-gb": "en-gb", "es": "es", "pt": "pt", "pt-br": "pt-br", "fr": "fr", "it": "it"}


def log(*a): print(*a, file=sys.stderr)


def env_key(name):
    if os.environ.get(name): return os.environ[name]
    for d in (os.getcwd(), os.path.dirname(os.getcwd())):
        p = os.path.join(d, ".env")
        if os.path.exists(p):
            for line in open(p, encoding="utf-8", errors="ignore"):
                k, _, v = line.strip().partition("=")
                if k.strip() == name and v.strip(): return v.strip().strip('"').strip("'")
    return None


def tokens(text):
    return [w for w in re.split(r"\s+", text.strip()) if w]


def norm(w):
    return re.sub(r"[^\w]", "", w.lower())


def finish(src, out, lang, engine, words=None, script=""):
    """clean + 48 kHz stereo + about -16 LUFS; then word times (engine's, else transcribed and aligned to the script)"""
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-af",
                    "highpass=f=70,loudnorm=I=-16:TP=-1.5:LRA=7,aresample=48000", "-ac", "2", out], check=True)
    d = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", out],
                             capture_output=True, text=True).stdout.strip() or 0)
    if not words:
        words, how = timed_from_transcript(out, lang, script, d)
        engine += "+" + how
    data = {"engine": engine, "lang": lang, "duration": round(d, 3), "words": words}
    wj = os.path.splitext(out)[0] + ".words.json"
    json.dump(data, open(wj, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    log(f"voice: {engine} -> {out} ({d:.2f} s, {len(words)} words) + {wj}")
    return data


def timed_from_transcript(wav, lang, script, d):
    """transcribe.py on the take, then the script's words get the transcript's times (difflib alignment)"""
    tw = []
    with tempfile.TemporaryDirectory() as tmp:
        j = os.path.join(tmp, "t.json")
        r = subprocess.run([sys.executable, os.path.join(HERE, "footage", "transcribe.py"), wav, "--out", j]
                           + (["--lang", lang.split("-")[0]] if lang else []) + (["--prompt", script[:400]] if script else []),
                           capture_output=True, text=True)
        if r.returncode == 0 and os.path.exists(j):
            tw = json.load(open(j, encoding="utf-8")).get("words", [])
    sw = tokens(script)
    if not sw:
        return tw, "transcript"
    if not tw:   # no speech model here: spread the script over the speech by word length (good enough for a draft)
        s0, s1 = speech_span(wav, d); n = sum(len(w) + 1 for w in sw); t, out = s0, []
        for w in sw:
            dt = (s1 - s0) * (len(w) + 1) / n; out.append({"w": w, "s": round(t, 3), "e": round(t + dt * .9, 3), "p": .3}); t += dt
        log("voice: no speech model (pip install faster-whisper) - word times are estimated from word lengths")
        return out, "estimated"
    sm = difflib.SequenceMatcher(a=[norm(w) for w in sw], b=[norm(w["w"]) for w in tw], autojunk=False)
    times = [None] * len(sw)
    for a0, b0, n in sm.get_matching_blocks():
        for k in range(n): times[a0 + k] = (tw[b0 + k]["s"], tw[b0 + k]["e"])
    for tag, a0, a1, b0, b1 in sm.get_opcodes():   # replaced words: share the transcript span between them
        if tag == "replace" and b1 > b0:
            s, e = tw[b0]["s"], tw[b1 - 1]["e"]; n = a1 - a0
            for k in range(n): times[a0 + k] = (s + (e - s) * k / n, s + (e - s) * (k + 1) / n)
    known = [i for i, x in enumerate(times) if x]
    out = []
    for i, w in enumerate(sw):   # words the transcript missed: between their neighbours
        if times[i] is None:
            lo = max([k for k in known if k < i], default=None); hi = min([k for k in known if k > i], default=None)
            s = times[lo][1] if lo is not None else 0.0; e = times[hi][0] if hi is not None else d
            times[i] = (s, max(s + .05, e)); p = .2
        else: p = .9
        out.append({"w": w, "s": round(times[i][0], 3), "e": round(times[i][1], 3), "p": p})
    return out, "aligned"


def speech_span(wav, d):
    r = subprocess.run(["ffmpeg", "-i", wav, "-af", "silencedetect=n=-40dB:d=0.25", "-f", "null", "-"], capture_output=True, text=True).stderr
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", r)]; starts = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", r)]
    s0 = ends[0] if starts and starts[0] < .05 and ends else 0.0
    s1 = starts[-1] if starts and (not ends or starts[-1] > ends[-1]) else d
    return s0, max(s0 + .1, s1)


# ---------------------------------------------------------------- engines
def http_json(req, timeout):
    try:
        return json.load(urllib.request.urlopen(req, timeout=timeout))
    except urllib.error.HTTPError as e:
        why = {401: "the API key was rejected", 402: "the plan doesn't allow this", 429: "the quota or rate limit is used up"}.get(e.code, "")
        raise RuntimeError(f"ElevenLabs answered {e.code}{': ' + why if why else ''} {e.read()[:160].decode(errors='ignore')}")
    except urllib.error.URLError as e:
        raise RuntimeError(f"ElevenLabs can't be reached from here ({e.reason})")


def eleven(text, out, a):
    key = env_key("ELEVENLABS_API_KEY")
    if not key: raise RuntimeError("no ELEVENLABS_API_KEY (environment or .env)")
    vid = a.voice or env_key("ELEVENLABS_VOICE_ID")
    if not vid:
        req = urllib.request.Request("https://api.elevenlabs.io/v1/voices", headers={"xi-api-key": key})
        voices = http_json(req, 30).get("voices", [])
        if not voices: raise RuntimeError("the account has no voices")
        vid = voices[0]["voice_id"]; log(f"voice: no --voice given, using '{voices[0].get('name')}' ({vid})")
    body = {"text": text, "model_id": a.model}
    if a.speed != 1.0: body["voice_settings"] = {"speed": max(.7, min(1.2, a.speed))}
    req = urllib.request.Request(f"https://api.elevenlabs.io/v1/text-to-speech/{vid}/with-timestamps?output_format=mp3_44100_128",
                                 data=json.dumps(body).encode(), headers={"xi-api-key": key, "Content-Type": "application/json"})
    r = http_json(req, 180)
    with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as f:
        f.write(base64.b64decode(r["audio_base64"])); mp3 = f.name
    return mp3, words_from_chars(r.get("alignment") or r.get("normalized_alignment") or {}, text)


def words_from_chars(al, text):
    """ElevenLabs character alignment -> words (spelling from the script)"""
    ch, st, en = al.get("characters", []), al.get("character_start_times_seconds", []), al.get("character_end_times_seconds", [])
    words, cur = [], None
    for c, s, e in zip(ch, st, en):
        if c.isspace():
            if cur: words.append(cur); cur = None
            continue
        if cur is None: cur = {"w": "", "s": s, "e": e}
        cur["w"] += c; cur["e"] = e
    if cur: words.append(cur)
    sw = tokens(text)
    if len(sw) == len(words):
        for w, s in zip(words, sw): w["w"] = s
    return [{"w": w["w"], "s": round(w["s"], 3), "e": round(w["e"], 3), "p": 1.0} for w in words]


def kokoro(text, out, a):
    try:
        from kokoro import KPipeline
        import numpy as np
    except ImportError:
        raise RuntimeError('kokoro not installed (pip install "kokoro>=0.9.4" soundfile)')
    code, default_voice = KOKORO.get(a.lang, KOKORO.get(a.lang.split("-")[0], ("a", "af_heart")))
    if a.lang == "pt": log("voice: Kokoro speaks Brazilian Portuguese only; for European Portuguese use ElevenLabs or a recording")
    pipe = KPipeline(lang_code=code)
    parts = [np.asarray(audio) for _, _, audio in pipe(text, voice=a.voice or default_voice, speed=a.speed, split_pattern=r"\n+")]
    if not parts: raise RuntimeError("kokoro produced no audio")
    x = np.concatenate([np.concatenate([p, np.zeros(int(.25 * 24000))]) for p in parts])
    import wave
    tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False).name
    with wave.open(tmp, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())
    return tmp, None


def system(text, out, a):
    tmp = tempfile.mkdtemp(); txt = os.path.join(tmp, "s.txt"); open(txt, "w", encoding="utf-8").write(text)
    osn = platform.system()
    if osn == "Darwin" and shutil.which("say"):
        f = os.path.join(tmp, "s.aiff"); subprocess.run(["say", "-f", txt, "-o", f] + (["-v", a.voice] if a.voice else []), check=True); return f, None
    if osn == "Windows":
        f = os.path.join(tmp, "s.wav")
        ps = ("Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
              f"$v = $s.GetInstalledVoices() | Where-Object {{ $_.VoiceInfo.Culture.Name -like '{a.lang.split('-')[0]}*' }} | Select-Object -First 1; "
              "if ($v) { $s.SelectVoice($v.VoiceInfo.Name) }; "
              f"$s.SetOutputToWaveFile('{f}'); $s.Speak([IO.File]::ReadAllText('{txt}')); $s.Dispose()")
        subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True); return f, None
    exe = shutil.which("espeak-ng") or shutil.which("espeak")
    if exe:
        f = os.path.join(tmp, "s.wav"); subprocess.run([exe, "-v", a.voice or ESPEAK.get(a.lang, "en-us"), "-s", str(int(165 * a.speed)), "-f", txt, "-w", f], check=True); return f, None
    raise RuntimeError("no system voice found (macOS say, Windows SAPI or espeak-ng)")


def record_sheet(text, out):
    lines = [l.strip() for l in re.split(r"(?<=[.!?])\s+|\n+", text) if l.strip()]
    p = os.path.join(os.path.dirname(os.path.abspath(out)) or ".", "vo_script.md")
    rows = ["# Voiceover to record", "", "Quiet room, phone 20 cm from the mouth, read each line once more if you stumble (the last take wins).",
            "Then: `python3 voice.py --take <your file> --script <this script> --out vo.wav`", "",
            "| # | Line | Target | Delivery |", "|---|---|---|---|"]
    for i, l in enumerate(lines, 1):
        rows.append(f"| {i} | {l} | {len(tokens(l)) / 2.2:.1f} s | {'punchy, first frame' if i == 1 else 'warm, clear' if i < len(lines) else 'slower, smile'} |")
    open(p, "w", encoding="utf-8").write("\n".join(rows) + "\n")
    log(f"voice: no engine used - recording sheet written: {p}")
    return p


def check():
    rows = []
    rows.append(("elevenlabs", "ready (key found)" if env_key("ELEVENLABS_API_KEY") else "no ELEVENLABS_API_KEY (optional, paid)"))
    try:
        import importlib.util as u; k = u.find_spec("kokoro") is not None
    except Exception: k = False
    rows.append(("kokoro", "ready" if k else 'not installed (free: pip install "kokoro>=0.9.4" soundfile)'))
    osn = platform.system()
    sysv = (osn == "Darwin" and shutil.which("say")) or osn == "Windows" or shutil.which("espeak-ng") or shutil.which("espeak")
    rows.append(("system", "ready (draft quality)" if sysv else "none found"))
    rows.append(("record", "always available (vo_script.md + --take)"))
    rows.append(("connector", "an ElevenLabs connector in Claude also works without a key: save its file, then --take"))
    try:
        import importlib.util as u; fw = u.find_spec("faster_whisper") is not None
    except Exception: fw = False
    rows.append(("timings", "faster-whisper ready" if fw else "faster-whisper missing: word times are estimated (pip install faster-whisper)"))
    for n, s in rows: print(f"{n:11} {s}")
    free = next((n for n, s in rows[1:3] if s.startswith("ready")), "record")
    print(f"auto (free) would use: {free}" + ("   ·   --engine elevenlabs is ready too" if rows[0][1].startswith("ready") else ""))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true"); ap.add_argument("--script"); ap.add_argument("--text"); ap.add_argument("--out", default="vo.wav")
    ap.add_argument("--lang", default="en"); ap.add_argument("--engine", default="auto", choices=["auto", "elevenlabs", "kokoro", "system", "record"])
    ap.add_argument("--voice"); ap.add_argument("--speed", type=float, default=1.0); ap.add_argument("--model", default="eleven_multilingual_v2")
    ap.add_argument("--take")
    a = ap.parse_args(); a.lang = a.lang.lower()
    if a.check: return check()
    text = a.text or (open(a.script, encoding="utf-8").read() if a.script else "")
    if a.take:
        return finish(a.take, a.out, a.lang, "recording", None, text)
    if not text.strip(): sys.exit("give --script FILE or --text \"...\"")
    order = {"auto": ["kokoro", "system"], "elevenlabs": ["elevenlabs", "kokoro", "system"],
             "kokoro": ["kokoro", "system"], "system": ["system"], "record": []}[a.engine]
    for name in order:
        if name == "record": break
        try:
            src, words = {"elevenlabs": eleven, "kokoro": kokoro, "system": system}[name](text, a.out, a)
            return finish(src, a.out, a.lang, name, words, text)
        except Exception as e:
            log(f"voice: {name} not available: {str(e).splitlines()[0][:200]}")
    record_sheet(text, a.out)
    sys.exit(2)


if __name__ == "__main__":
    main()
