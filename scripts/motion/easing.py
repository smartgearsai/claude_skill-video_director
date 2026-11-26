#!/usr/bin/env python3
"""
easing.py - which easing is this? Fits a measured motion curve to the named easings and reports delay, duration,
overshoot, the best fits, and the same curve as GSAP / CSS / Framer Motion values to paste into the clone.

usage:
  python3 easing.py --track match/ref/track.json --el card --prop cy           # a track from track.py
  python3 easing.py --track web/ref/track.json --el ".hero h1" --prop translateY  # a browser capture's track
  python3 easing.py --track web/ref/gl-track.json --channel uHover                 # a WebGL channel (capture with --gl)
  python3 easing.py --series '[[0,0],[40,12],[80,40],...]'                       # [t_ms, value] pairs
  ... --compare-track match/clone-1/track.json                                    # also diff the clone's curve

  --prop    x y cx cy w h scale rotate opacity (video tracks); also translateX translateY scaleX scaleY (browser tracks)
  --from-ms / --to-ms   limit the window (one move at a time: a card that rises then later leaves is two fits)

Overshoot over 2 % means a spring or a back ease: the spring line gives stiffness/damping (mass 1) that reproduce the
measured overshoot and settle time. Fits follow reanimate's easing.ts (MIT, Niaz Morshed), rewritten in Python.
"""
import argparse, json, math, re, sys


def bez(x1, y1, x2, y2):
    def f(t):
        lo, hi, u = 0.0, 1.0, t
        for _ in range(30):
            u = (lo + hi) / 2
            x = 3 * (1 - u) ** 2 * u * x1 + 3 * (1 - u) * u ** 2 * x2 + u ** 3
            if x < t: lo = u
            else: hi = u
        return 3 * (1 - u) ** 2 * u * y1 + 3 * (1 - u) * u ** 2 * y2 + u ** 3
    return f


# name: (curve, gsap, css/framer bezier or None)
EASINGS = {
    "linear": (lambda t: t, "none", "linear"),
    "ease": (bez(.25, .1, .25, 1), "power1.inOut (approx.)", "ease"),
    "ease-in": (bez(.42, 0, 1, 1), "power1.in (approx.)", "ease-in"),
    "ease-out": (bez(0, 0, .58, 1), "power1.out (approx.)", "ease-out"),
    "ease-in-out": (bez(.42, 0, .58, 1), "power1.inOut", "ease-in-out"),
    "easeOutQuad": (bez(.5, 1, .89, 1), "power1.out", "cubic-bezier(0.5,1,0.89,1)"),
    "easeOutCubic": (bez(.33, 1, .68, 1), "power2.out", "cubic-bezier(0.33,1,0.68,1)"),
    "easeOutQuart": (bez(.25, 1, .5, 1), "power3.out", "cubic-bezier(0.25,1,0.5,1)"),
    "easeOutQuint": (bez(.22, 1, .36, 1), "power4.out", "cubic-bezier(0.22,1,0.36,1)"),
    "easeOutExpo": (bez(.16, 1, .3, 1), "expo.out", "cubic-bezier(0.16,1,0.3,1)"),
    "expo (landing-page variant)": (bez(.19, 1, .22, 1), "expo.out", "cubic-bezier(0.19,1,0.22,1)"),
    "easeOutCirc": (bez(.075, .82, .165, 1), "circ.out", "cubic-bezier(0.075,0.82,0.165,1)"),
    "material standard": (bez(.4, 0, .2, 1), "power2.inOut (approx.)", "cubic-bezier(0.4,0,0.2,1)"),
    "material emphasized": (bez(.2, 0, 0, 1), "power3.out (approx.)", "cubic-bezier(0.2,0,0,1)"),
    "easeInOutQuad": (bez(.45, 0, .55, 1), "power1.inOut", "cubic-bezier(0.45,0,0.55,1)"),
    "easeInOutCubic": (bez(.65, 0, .35, 1), "power2.inOut", "cubic-bezier(0.65,0,0.35,1)"),
    "easeInOutQuart": (bez(.76, 0, .24, 1), "power3.inOut", "cubic-bezier(0.76,0,0.24,1)"),
    "easeInOutQuint": (bez(.83, 0, .17, 1), "power4.inOut", "cubic-bezier(0.83,0,0.17,1)"),
    "easeInOutExpo": (bez(.87, 0, .13, 1), "expo.inOut", "cubic-bezier(0.87,0,0.13,1)"),
    "power3.inOut (gsap)": (bez(.77, 0, .175, 1), "power3.inOut", "cubic-bezier(0.77,0,0.175,1)"),
    "easeInQuad": (bez(.11, 0, .5, 0), "power1.in", "cubic-bezier(0.11,0,0.5,0)"),
    "easeInCubic": (bez(.32, 0, .67, 0), "power2.in", "cubic-bezier(0.32,0,0.67,0)"),
    "easeInExpo": (bez(.7, 0, .84, 0), "expo.in", "cubic-bezier(0.7,0,0.84,0)"),
    "easeOutBack": (bez(.34, 1.56, .64, 1), "back.out(1.7)", "cubic-bezier(0.34,1.56,0.64,1)"),
    "easeInOutBack": (bez(.68, -.6, .32, 1.6), "back.inOut(1.7)", "cubic-bezier(0.68,-0.6,0.32,1.6)"),
}


def matrix_part(tr):
    m = re.match(r"matrix(3d)?\(([^)]+)\)", tr or "")
    if not m: return {"translateX": 0, "translateY": 0, "scaleX": 1, "scaleY": 1, "rotate": 0}
    v = [float(x) for x in m[2].split(",")]
    if m[1]: return {"translateX": v[12], "translateY": v[13], "scaleX": math.hypot(v[0], v[1]), "scaleY": math.hypot(v[4], v[5]), "rotate": math.degrees(math.atan2(v[1], v[0]))}
    return {"translateX": v[4], "translateY": v[5], "scaleX": math.hypot(v[0], v[1]), "scaleY": math.hypot(v[2], v[3]), "rotate": math.degrees(math.atan2(v[1], v[0]))}


def series_from(path, el, prop, channel=None):
    t = json.load(open(path, encoding="utf-8"))
    out = []
    if t.get("kind") == "gl-track":
        if not channel: raise SystemExit("this is a gl-track.json: pass --channel <key>")
        keys = [k for k in t["channels"] if k == channel or k.endswith("." + channel) or k.endswith(channel)]
        if len(keys) != 1: raise SystemExit(f"channel '{channel}': {'ambiguous: ' + ', '.join(keys[:12]) if keys else 'not found'}")
        return [(s["t"], s["v"][keys[0]]) for s in t["samples"] if keys[0] in s.get("v", {})]
    for s in t["samples"]:
        e = (s.get("els") or {}).get(el)
        if not e or (e.get("lost") and not (prop == "opacity" and t.get("empty") is not None)): continue
        v = {**{k: e.get(k) for k in ("x", "y", "cx", "cy", "w", "h", "opacity", "rotate")}, **matrix_part(e.get("transform"))}
        v["scale"] = e.get("scale", v["scaleX"]) if t.get("kind") == "video-track" else v["scaleX"]
        if t.get("kind") == "video-track": v["rotate"] = e.get("rotate", 0)
        if v.get(prop) is None: raise SystemExit(f"unknown or missing prop {prop}; try one of {', '.join(k for k in v if v[k] is not None)}")
        out.append((s["t"], float(v[prop])))
    return out


def spring_for(overshoot, settle_ms):
    """mass-1 spring with this overshoot (fraction) and 2 % settle time"""
    if overshoot <= 0.001 or settle_ms <= 0: return None
    lo = math.log(overshoot); z = -lo / math.sqrt(math.pi ** 2 + lo * lo)
    w = 4 / (z * settle_ms / 1000)
    return {"stiffness": round(w * w, 1), "damping": round(2 * z * w, 1), "dampingRatio": round(z, 3),
            "framer": f"type: 'spring', stiffness: {round(w * w)}, damping: {round(2 * z * w, 1)}, mass: 1",
            "gsap": f"elastic.out(1, {max(.1, min(1, round(z * 1.1, 2)))}) or back.out({round(1 + overshoot * 10, 1)}) when it overshoots once"}


def analyse(series, origin=None, tol=0.01):
    t0 = series[0][0] if origin is None else origin; start, end = series[0][1], series[-1][1]; rng = end - start
    eps = max(abs(rng) * tol, 0.002)
    first = next((i for i, (_, v) in enumerate(series) if abs(v - start) > eps), -1)
    last = len(series) - 1
    for i in range(len(series) - 1, 0, -1):
        if abs(series[i][1] - end) > eps: last = min(len(series) - 1, i + 1); break
    if first < 1: first = 1
    delay = series[first - 1][0] - t0; dur = series[last][0] - series[first - 1][0]
    sgn = 1 if rng >= 0 else -1
    over = 0.0 if rng == 0 else max(0.0, (max((v - start) * sgn for _, v in series) - abs(rng)) / abs(rng))
    fits = []
    if rng and dur > 0:
        base = series[first - 1][0]
        raw = [(t - base, (v - start) / rng) for t, v in series[first - 1:]]
        for name, (fn, gs, css) in EASINGS.items():
            best = (1e9, dur)
            k = 1.0
            while k <= 2.0001:
                d = dur * k; pts = [(t, y) for t, y in raw if t <= d * 1.05]
                if pts:
                    err = math.sqrt(sum((fn(min(1, max(0, t / d))) - y) ** 2 for t, y in pts) / len(pts))
                    if err < best[0]: best = (err, round(d))
                k += 0.05
            fits.append({"name": name, "rmse": round(best[0], 4), "durationMs": best[1], "gsap": gs, "css": css})
        fits.sort(key=lambda f: f["rmse"])
    settle = None
    if over > 0.02:
        tol = abs(rng) * 0.02; base = series[first - 1][0]
        for i in range(len(series) - 1, -1, -1):
            if abs(series[i][1] - end) > tol: settle = series[min(i + 1, len(series) - 1)][0] - base; break
    if over > 0.02: verdict = f"spring-like or back ease (overshoots {over * 100:.1f} %)"
    elif fits: verdict = f"{fits[0]['name']} over ~{fits[0]['durationMs']} ms" + (" (good fit)" if fits[0]["rmse"] < .03 else " (approximate)" if fits[0]["rmse"] < .08 else " (poor fit: several moves, a spring, or scroll-linked)")
    else: verdict = "no motion"
    res = {"samples": len(series), "firstSampleMs": round(series[0][0]), "start": round(start, 3), "end": round(end, 3), "change": round(rng, 3), "delayMs": round(delay),
           "visibleDurationMs": round(dur), "overshootPct": round(over * 100, 1), "verdict": verdict,
           "note": f"visibleDurationMs = until within {tol * 100:g} % of the final value; durationMs in bestFits = the fitted (declared) duration",
           "bestFits": fits[:5]}
    if fits and over <= 0.02:
        b = fits[0]
        res["useInClone"] = {"gsap": f"{{ duration: {b['durationMs'] / 1000:.3f}, ease: '{b['gsap']}', delay: {delay / 1000:.3f} }}",
                             "css": f"{b['durationMs']}ms {b['css']} {round(delay)}ms", "framer": f"duration: {b['durationMs'] / 1000:.3f}, ease: {b['css']}"}
    if origin is not None and series[0][0] > origin + 1:
        res["warning"] = (f"no sample before {round(series[0][0])} ms (the element was lost or not yet visible, e.g. still fading in): "
                          "the move may have started earlier; read the opacity track or the frames for the true start")
    if settle: res["settleMs"] = round(settle); res["spring"] = spring_for(over, settle)
    return res


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--track"); ap.add_argument("--el", "--selector", dest="el"); ap.add_argument("--prop", default="cy")
    ap.add_argument("--channel"); ap.add_argument("--series"); ap.add_argument("--from-ms", type=float, default=-1e18); ap.add_argument("--to-ms", type=float, default=1e18)
    ap.add_argument("--tolerance", type=float, help="rest band as a fraction of the travel (default 0.01; 0.04 for video tracks)")
    ap.add_argument("--compare-track"); ap.add_argument("--compare-el"); ap.add_argument("--compare-channel")
    a = ap.parse_args()
    if not a.track and not a.series: ap.error("--track or --series")
    s = [tuple(p) for p in json.loads(a.series)] if a.series else series_from(a.track, a.el, a.prop, a.channel)
    s = [(t, v) for t, v in s if a.from_ms <= t <= a.to_ms]
    if len(s) < 4: sys.exit("not enough samples (element lost, wrong name, or window too narrow)")
    origin = None if a.series else 0.0   # tracks: t = 0 is the first frame / the trigger
    kind = json.load(open(a.track, encoding="utf-8")).get("kind") if a.track else None
    tol = a.tolerance if a.tolerance is not None else (0.04 if kind == "video-track" else 0.01)   # measured video is noisier
    res = analyse(s, origin, tol)
    if a.compare_track:
        o = series_from(a.compare_track, a.compare_el or a.el, a.prop, a.compare_channel or a.channel)
        o = [(t, v) for t, v in o if a.from_ms <= t <= a.to_ms]
        at = lambda ser, t: min(ser, key=lambda p: abs(p[0] - t))[1]
        diffs = [round(at(o, t) - v, 2) for t, v in s]
        travel = abs(res["change"]) or 1
        res["compare"] = {"otherSamples": len(o), "maxAbsDiff": max(abs(d) for d in diffs), "meanAbsDiff": round(sum(abs(d) for d in diffs) / len(diffs), 2),
                          "meanAbsDiffPctOfTravel": round(100 * sum(abs(d) for d in diffs) / len(diffs) / travel, 1),
                          "clone": analyse(o, origin, tol) if len(o) >= 4 else None, "sampledDiffs": diffs[:: max(1, len(diffs) // 20)]}
        if res["compare"]["clone"]: res["compare"]["clone"] = {k: res["compare"]["clone"][k] for k in ("delayMs", "visibleDurationMs", "overshootPct", "verdict")}
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
