#!/usr/bin/env python3
"""
captions.py - burned-in caption file (ASS) and an SRT, on the OUTPUT timeline of the cut.

usage:
  python3 captions.py words.json --edl edl.json --size 1080x1920 --out captions.ass [--srt master.srt]
                      [--style bold|box|karaoke] [--font "Plus Jakarta Sans"] [--max-words 3] [--max-chars 18]
                      [--upper] [--lang en] [--accent "#C8F25A"] [--speed 1.0] [--fps 30]
  (without --edl the words are used on their own timeline, e.g. for a voiceover laid over motion graphics)

Rules it follows:
  - 1 line, at most --max-words words / --max-chars characters; never across a cut
  - break on punctuation and on pauses of 0.25 s or more; don't end a line on an article/preposition (en, es, pt)
  - each caption appears 1 frame before its first word and stays at least 0.35 s
  - position inside the platform safe zone: 9:16 about 30 % up from the bottom, 3:4/4:5 about 16 %, 16:9 about 8 %
Burn it last, after every other picture change:  ffmpeg ... -vf "subtitles=captions.ass:fontsdir=FONTS_DIR"
libass needs TTF/OTF files for the font (fontsdir); otherwise it substitutes a system font.
"""
import argparse, json, re

WEAK = {"en": "a an the of to in on at for and or but with from by as is my your our",
        "es": "el la los las un una unos unas de del al a en y o que con por para su sus mi tu lo",
        "pt": "o a os as um uma uns umas de do da dos das no na nos nas em e ou que com por para seu sua meu"}


def ass_color(hexstr, alpha=0):
    h = hexstr.lstrip("#"); r, g, b = h[0:2], h[2:4], h[4:6]
    return f"&H{alpha:02X}{b}{g}{r}".upper()


def ts_ass(t):
    t = max(0, t); h = int(t // 3600); m = int(t % 3600 // 60); s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def ts_srt(t):
    t = max(0, t); ms = int(round(t * 1000)); return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("words"); ap.add_argument("--edl"); ap.add_argument("--size", default="1080x1920"); ap.add_argument("--out", required=True); ap.add_argument("--srt")
    ap.add_argument("--style", default="bold", choices=["bold", "box", "karaoke"]); ap.add_argument("--font", default="Plus Jakarta Sans")
    ap.add_argument("--max-words", type=int, default=3); ap.add_argument("--max-chars", type=int, default=18); ap.add_argument("--upper", action="store_true")
    ap.add_argument("--lang", default="en"); ap.add_argument("--accent", default="#C8F25A"); ap.add_argument("--speed", type=float, default=1.0); ap.add_argument("--fps", type=float, default=30)
    a = ap.parse_args()
    W, H = map(int, a.size.lower().split("x")); ar = W / H
    words = json.load(open(a.words, encoding="utf-8"))["words"]
    weak = set(WEAK.get(a.lang, WEAK["en"]).split())

    # map to the output timeline; tag each word with its segment so lines never cross a cut
    out = []
    if a.edl:
        acc = 0.0
        for k, sg in enumerate(json.load(open(a.edl, encoding="utf-8"))["segments"]):
            for w in words:
                if w["s"] >= sg["in"] - .02 and w["e"] <= sg["out"] + .02:
                    out.append({**w, "s": acc + (max(w["s"], sg["in"]) - sg["in"]) / a.speed, "e": acc + (min(w["e"], sg["out"]) - sg["in"]) / a.speed, "seg": k})
            acc += (sg["out"] - sg["in"]) / a.speed
    else:
        out = [{**w, "seg": 0} for w in words]

    lines, cur = [], []
    def flush():
        nonlocal cur
        if cur: lines.append(cur); cur = []
    for i, w in enumerate(out):
        if cur:
            prev = cur[-1]; text_len = len(" ".join(x["w"] for x in cur + [w]))
            if w["seg"] != prev["seg"] or w["s"] - prev["e"] >= .25 or len(cur) >= a.max_words or text_len > a.max_chars or re.search(r"[.!?,;:]$", prev["w"]):
                # don't leave a weak word dangling at the end of a line
                if len(cur) > 1 and re.sub(r"\W", "", cur[-1]["w"].lower()) in weak and w["seg"] == prev["seg"] and w["s"] - prev["e"] < .25:
                    carry = cur.pop(); flush(); cur = [carry]
                else:
                    flush()
        cur.append(w)
    flush()

    lead = 1 / a.fps; ev = []
    for k, ln in enumerate(lines):
        s = ln[0]["s"] - lead; e = max(ln[-1]["e"], s + .35)
        if k + 1 < len(lines): e = min(e, lines[k + 1][0]["s"] - lead)
        e = max(e, s + .2)
        ev.append((s, e, ln))

    fs = round(H * (0.046 if ar < .7 else 0.052 if ar < 1.2 else 0.06))
    mv = round(H * (0.30 if ar < .7 else 0.16 if ar < 1.2 else 0.08))
    white, ink, acc = ass_color("#FFFFFF"), ass_color("#0B0F0D"), ass_color(a.accent)
    if a.style == "box":
        style = f"Style: Cap,{a.font},{fs},{ink},{ink},{white},{ass_color('#FFFFFF', 0)},-1,0,0,0,100,100,0,0,3,{round(fs * .28)},0,2,60,60,{mv},1"
    else:
        style = f"Style: Cap,{a.font},{fs},{white},{white},{ink},{ass_color('#000000', 0x80)},-1,0,0,0,100,100,0,0,1,{max(3, round(fs * .07))},{round(fs * .04)},2,60,60,{mv},1"
    hdr = ["[Script Info]", "ScriptType: v4.00+", f"PlayResX: {W}", f"PlayResY: {H}", "WrapStyle: 2", "ScaledBorderAndShadow: yes", "",
           "[V4+ Styles]", "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
           style, "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]
    tx = lambda w: (w["w"].upper() if a.upper else w["w"]).replace("{", "(").replace("}", ")")
    body = []
    for s, e, ln in ev:
        if a.style == "karaoke":
            for j, w in enumerate(ln):
                ws = s if j == 0 else ln[j]["s"]; we = e if j == len(ln) - 1 else ln[j + 1]["s"]
                txt = " ".join(("{\\c" + acc + "&}" + tx(x) + "{\\c" + white + "&}") if q == j else tx(x) for q, x in enumerate(ln))
                body.append(f"Dialogue: 0,{ts_ass(ws)},{ts_ass(we)},Cap,,0,0,0,,{txt}")
        else:
            body.append(f"Dialogue: 0,{ts_ass(s)},{ts_ass(e)},Cap,,0,0,0,,{{\\fad(40,0)}}{' '.join(tx(w) for w in ln)}")
    open(a.out, "w", encoding="utf-8").write("\n".join(hdr + body) + "\n")
    if a.srt:
        open(a.srt, "w", encoding="utf-8").write("".join(f"{i + 1}\n{ts_srt(s)} --> {ts_srt(e)}\n{' '.join(w['w'] for w in ln)}\n\n" for i, (s, e, ln) in enumerate(ev)))
    print(f"captions: {len(ev)} lines ({a.style}, {fs}px, {mv}px above the bottom) -> {a.out}" + (f", {a.srt}" if a.srt else ""))


if __name__ == "__main__":
    main()
