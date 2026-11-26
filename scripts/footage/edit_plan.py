#!/usr/bin/env python3
"""
edit_plan.py - propose a tight cut of talking footage. Nothing is rendered: the user approves the plan first.

usage:
  python3 edit_plan.py input.mp4 --words words.json --out edl.json [--md plan.md]
                       [--min-gap 0.40] [--pad-in 0.08] [--pad-out 0.12] [--fps 30] [--no-fillers] [--no-retakes]
                       [--remove "3.2-5.1,40.0-41.5"]
  python3 edit_plan.py input.mp4 --silence-only --out edl.json [--threshold -35]     (no transcript)

What it removes (each with a reason in plan.md):
  silence   gaps between words longer than --min-gap (default 0.40 s; 0.15-0.40 s only with a visual check)
  filler    um, uh, erm, ah, eh, em, mm, hmm (stand-alone words only; never real words that can be fillers)
  retake    when a phrase restarts within 10 s (same first 3 words, or 60 %+ the same words), the LAST take wins
  manual    --remove ranges (source seconds)
How edges are placed: 80 ms before the first kept word, 120 ms after the last; each edge moves to the quietest
10 ms within 80 ms (never into a word) and onto a frame boundary; cuts shorter than 0.1 s are skipped.
Rule for the review: on the approved text the user may only remove or restore. Never add or reorder words.
"""
import argparse, difflib, json, re, subprocess, sys
import numpy as np

FILLERS = {"um", "uh", "uhm", "umm", "erm", "er", "ah", "eh", "em", "mm", "mmm", "hmm", "ehm"}
norm = lambda w: re.sub(r"[^\w']+", "", w.lower())


def load_env(src, sr=16000):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", src, "-vn", "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"], capture_output=True).stdout
    a = np.frombuffer(raw, np.float32)
    hop = sr // 100                                   # 10 ms frames
    n = len(a) // hop
    rms = np.sqrt((a[: n * hop].reshape(n, hop) ** 2).mean(1) + 1e-12)
    return 20 * np.log10(rms + 1e-9), len(a) / sr     # dB per 10 ms, duration


def snap(t, env, lo, hi, fps):
    """move edge t to the quietest 10 ms inside [lo, hi] within +-80 ms, then onto a frame boundary"""
    a, b = max(lo, t - .08), min(hi, t + .08)
    if b > a:
        i0, i1 = int(a * 100), max(int(a * 100) + 1, int(b * 100))
        seg = env[i0:i1]
        if len(seg): t = (i0 + int(np.argmin(seg))) / 100
    t = round(t * fps) / fps
    return min(max(t, lo), hi)


def phrases(words, gap=.5):
    out, cur = [], []
    for i, w in enumerate(words):
        if cur and w["s"] - words[cur[-1]]["e"] >= gap: out.append(cur); cur = []
        cur.append(i)
    if cur: out.append(cur)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("input"); ap.add_argument("--words"); ap.add_argument("--out", required=True); ap.add_argument("--md")
    ap.add_argument("--min-gap", type=float, default=.40); ap.add_argument("--pad-in", type=float, default=.08); ap.add_argument("--pad-out", type=float, default=.12)
    ap.add_argument("--fps", type=float, default=30); ap.add_argument("--no-fillers", action="store_true"); ap.add_argument("--no-retakes", action="store_true")
    ap.add_argument("--remove", default=""); ap.add_argument("--silence-only", action="store_true"); ap.add_argument("--threshold", type=float, default=-35)
    a = ap.parse_args()
    env, total = load_env(a.input)
    removed, segs = [], []
    manual = [tuple(map(float, r.split("-"))) for r in a.remove.split(",") if r.strip()]

    if a.silence_only or not a.words:
        loud = env > (env.max() + a.threshold)        # threshold relative to the loudest moment
        on = np.where(loud)[0]
        if not len(on): sys.exit("no speech found above the threshold")
        groups, gs, prev = [], on[0], on[0]
        for i in on[1:]:
            if (i - prev) / 100 > a.min_gap: groups.append((gs, prev)); gs = i
            prev = i
        groups.append((gs, prev))
        last = 0.0
        for s, e in groups:
            if (e - s) / 100 < .12: continue                       # clicks and breaths, not speech
            st, en = max(0, s / 100 - a.pad_in), min(total, (e + 1) / 100 + a.pad_out)
            if st > last + .05: removed.append({"in": round(last, 3), "out": round(st, 3), "reason": f"silence {st - last:.2f}s"})
            segs.append([st, en, ""]); last = en
        words = []
    else:
        data = json.load(open(a.words, encoding="utf-8")); words = data["words"]
        keep = [True] * len(words)
        if not a.no_fillers:
            for i, w in enumerate(words):
                if norm(w["w"]) in FILLERS: keep[i] = False; removed.append({"in": w["s"], "out": w["e"], "reason": f"filler '{w['w']}'"})
        if not a.no_retakes:
            ph = phrases(words)
            for k in range(len(ph) - 1):
                A = [norm(words[i]["w"]) for i in ph[k] if keep[i]]; B = [norm(words[i]["w"]) for i in ph[k + 1] if keep[i]]
                if not A or not B or words[ph[k + 1][0]]["s"] - words[ph[k][0]]["s"] > 10: continue
                same3 = len(A) >= 3 and A[:3] == B[:3]
                sim = difflib.SequenceMatcher(None, A, B[:len(A) + 2]).ratio()
                if same3 or sim >= .6:
                    for i in ph[k]: keep[i] = False
                    removed.append({"in": words[ph[k][0]]["s"], "out": words[ph[k][-1]]["e"], "reason": "retake (kept the later take): " + " ".join(words[i]["w"] for i in ph[k])})
        for (s, e) in manual:
            for i, w in enumerate(words):
                if w["s"] >= s - .01 and w["e"] <= e + .01: keep[i] = False
            removed.append({"in": s, "out": e, "reason": "manual"})
        kept = [i for i in range(len(words)) if keep[i]]
        if not kept: sys.exit("every word was removed")
        run = [kept[0]]
        for i in kept[1:]:
            prev = run[-1]
            if i == prev + 1 and words[i]["s"] - words[prev]["e"] < a.min_gap: run.append(i); continue
            segs.append([words[run[0]]["s"] - a.pad_in, words[run[-1]]["e"] + a.pad_out, " ".join(words[j]["w"] for j in run)])
            gap = words[i]["s"] - words[prev]["e"]
            if i == prev + 1: removed.append({"in": words[prev]["e"], "out": words[i]["s"], "reason": f"silence {gap:.2f}s"})
            run = [i]
        segs.append([words[run[0]]["s"] - a.pad_in, words[run[-1]]["e"] + a.pad_out, " ".join(words[j]["w"] for j in run)])

    # edges: snap to quiet points, never into a kept word, onto frames; merge cuts shorter than 0.1 s
    word_spans = [(w["s"], w["e"]) for w in words]
    out = []
    for s, e, txt in segs:
        lo_s = max([0] + [we for (ws, we) in word_spans if we <= s + a.pad_in - 1e-3 and we > s - .3]) if words else 0
        hi_e = min([total] + [ws for (ws, we) in word_spans if ws >= e - a.pad_out + 1e-3 and ws < e + .3]) if words else total
        s2 = snap(max(0, s), env, lo_s, s + a.pad_in, a.fps); e2 = snap(min(total, e), env, e - a.pad_out, hi_e, a.fps)
        if out and s2 - out[-1]["out"] < .1:
            out[-1]["out"] = max(out[-1]["out"], e2); out[-1]["text"] = (out[-1]["text"] + " " + txt).strip()
        else:
            out.append({"src": a.input, "in": round(s2, 4), "out": round(e2, 4), "text": txt})
    # name every gap that isn't explained yet (pauses before, between and after the kept parts)
    edges = [0.0] + [v for x in out for v in (x["in"], x["out"])] + [total]
    for g0, g1 in zip(edges[0::2], edges[1::2]):
        if g1 - g0 < .05: continue
        covered = sum(max(0, min(g1, r["out"]) - max(g0, r["in"])) for r in removed)
        if covered < (g1 - g0) * .5: removed.append({"in": round(g0, 3), "out": round(g1, 3), "reason": f"pause {g1 - g0:.2f}s"})
    removed.sort(key=lambda r: r["in"])
    new_len = sum(x["out"] - x["in"] for x in out)
    edl = {"source": a.input, "fps": a.fps, "duration_in": round(total, 3), "duration_out": round(new_len, 3), "segments": out, "removed": removed}
    json.dump(edl, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if a.md:
        L = [f"# Edit plan · {a.input}", "", f"{total:.1f} s -> {new_len:.1f} s ({len(out)} segments, {len(removed)} removals)", "",
             "| # | Keep (source s) | Text |", "|---|---|---|"]
        L += [f"| {i + 1} | {x['in']:.2f}-{x['out']:.2f} | {x['text']} |" for i, x in enumerate(out)]
        L += ["", "| Removed (source s) | Why |", "|---|---|"] + [f"| {r['in']:.2f}-{r['out']:.2f} | {r['reason']} |" for r in removed]
        L += ["", "Review rule: you can remove more or restore something; nothing gets added or reordered."]
        open(a.md, "w", encoding="utf-8").write("\n".join(L) + "\n")
    print(f"edit_plan: {total:.1f}s -> {new_len:.1f}s, {len(out)} segments, {len(removed)} removals -> {a.out}" + (f", {a.md}" if a.md else ""))


if __name__ == "__main__":
    main()
