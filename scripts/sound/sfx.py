#!/usr/bin/env python3
"""
sfx.py - the sound pass: turn a film's cue list into a finished effects stem, placed to the frame.

usage:
  python3 sfx.py out/part1/cues.json --duration 6 --out out/part1/sfx.wav
                 [--events out/part1/events.json] [--kit soft] [--source mix|lib|synth] [--lib ~/Sounds/UI ...]
                 [--room 0.3] [--seed 1] [--swap 4=lib:pop/fs202230.ogg] [--sheet out/part1/sound] [--fps 30]
  python3 sfx.py --kits                       the kits and what each role uses in them

cues.json (written by `render.mjs --events` from the page's SFX list, or by hand):
  [{"at": 2.0, "role": "whoosh"}, {"event": "cardIn", "role": "land", "x": 0.3},
   {"at": 4.2, "role": "typing", "dur": 1.1}, {"at": 5.0, "role": "riser", "dur": 1.2},
   {"at": 6.2, "role": "stop", "dur": 0.25}, {"at": 6.45, "role": "impact", "db": 2}]
  at / event     when the visual event happens (events.json maps names to times)
  role           what the sound does (sfx.py --kits lists them); it decides the sound, where it sits against the
                 frame (taps lead it, pop-ins land just after, risers END on it), how close repeats may go and its level
  src            optional: "synth:pop.chirp", "lib:<part of a file name>", "lib", "synth" (else the kit decides)
  db, pitch, pan / x (0..1 screen position), dur, step (rising rungs for counts/dings), offset (ms), keys (typing)
  "stop"         not a sound: the music dips for `dur` seconds (a stop-down before a big reveal); see duck.json

What it writes next to --out:
  sfx.wav        the placed, mixed effects (one shared room, soft-limited under -1 dBFS)
  placed.json    every cue: when it lands, what played, its level, the landing error; dropped cues and why
  duck.json      stop-downs for stitch.py (--duck)
  credits.txt    every recording used, with its source and licence
  --sheet DIR    sound.html: a listening page (the stem, each cue with its sound and 2 alternatives to compare),
                 sound.png: waveform + spectrogram with the cue marks, for checking placement by eye
"""
import argparse, json, os, shutil, subprocess, sys, zlib
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from dsp import SR, rng, decode, measure, to_stereo, room_ir, convolve, hp, write_wav, db, envelope
import synth as S
import library as L

# role: (align, offset ms, min gap ms, level dB, width, room send)
#   align: onset = the attack lands on the frame, hit = the sound's landing mark (peak, body), end = it finishes there
ROLES = {
    "tick": ("onset", 0, 66, -15, .3, .10), "click": ("onset", -15, 80, -10, 0, .08), "tap": ("onset", -50, 110, -11, .1, .08),
    "key": ("onset", 0, 55, -16, 0, .05), "typing": ("onset", 0, 0, -15, 0, .05), "pop": ("onset", 5, 110, -9, .1, .12),
    "land": ("onset", 30, 150, -6, .25, .12), "knock": ("onset", -40, 100, -8, 0, .12), "ding": ("onset", 0, 200, -9, .15, .18),
    "chime": ("onset", 0, 300, -8, .3, .2), "count": ("onset", 0, 60, -15, 0, .08), "error": ("onset", 0, 300, -10, 0, .1),
    "whoosh": ("hit", 35, 250, -8, .1, .12), "swell": ("hit", 100, 600, -4, .1, .15), "swish": ("hit", 20, 200, -9, .3, .12),
    "zip": ("end", 20, 200, -12, 0, .10), "riser": ("end", 20, 1000, -8, .2, .15), "hit": ("onset", 0, 200, -3, 0, .15),
    "impact": ("hit", 10, 800, 0, 0, .2), "sub": ("onset", 0, 800, -2, 0, .05), "stamp": ("onset", 0, 150, -4, 0, .12),
    "shutter": ("onset", 0, 150, -10, 0, .1), "sting": ("onset", 28, 2000, -1, 0, .25), "glitch": ("end", 0, 300, -8, .9, .1),
    "shimmer": ("hit", 0, 800, -14, .9, .3), "drop": ("onset", 0, 120, -10, .2, .15), "note": ("onset", 0, 80, -10, .2, .2),
    "chip": ("onset", 0, 60, -12, 0, .05), "bed": ("onset", 0, 0, -30, .6, 0),
}
SYNTH_DEFAULT = {"tick": "tick.ping", "click": "click.tink", "tap": "tap.finger", "key": "key.soft", "typing": "key.soft",
                 "pop": "pop.soft", "land": "land.round", "knock": "knock.wood", "ding": "ding.notify", "chime": "chime.glock",
                 "count": "count.blip", "error": "error.soft", "whoosh": "whoosh.air", "swell": "swell.low", "swish": "swish.paper",
                 "zip": "zip.up", "riser": "riser.stutter", "hit": "hit.punch", "impact": "impact.designed", "sub": "sub.drop",
                 "stamp": "stamp.rubber", "shutter": "shutter.camera", "sting": "sting.chirp", "glitch": "glitch.burst",
                 "shimmer": "shimmer.sparkle", "drop": "drop.water", "note": "note.marimba", "chip": "chip.blip"}

# a kit = what each role is made of + a level trim. "synth:x.y", "lib" (best recording for the role), or a list (layered)
KITS = {
    "soft":    {"about": "calm, premium, editorial: rounded designed sounds, recorded air for whooshes, a struck-chord ending",
                "whoosh": ("lib", -2), "riser": ("lib", -2), "sting": ("synth:sting.chord", 0), "impact": ("synth:impact.designed", -3),
                "hit": ("synth:land.round", 0), "click": ("synth:click.tink", -2)},
    "crisp":   {"about": "UI-heavy product films: recorded clicks, ticks and pops, mechanical keys, tonal zips",
                "click": ("lib", 0), "tick": ("lib", 0), "pop": ("lib", 0), "ding": ("lib", 0), "whoosh": ("lib", 0),
                "key": ("synth:key.mech", 0), "typing": ("synth:key.mech", 0), "impact": ("lib", 0)},
    "punch":   {"about": "high energy: cut hits, sub drops under reveals, glitch bursts, stutter risers",
                "impact": (["synth:impact.designed", "synth:sub.drop@-5"], 0), "hit": ("synth:hit.punch", 0),
                "whoosh": ("synth:swell.low", -2), "glitch": ("synth:glitch.burst", 0), "riser": ("synth:riser.stutter", 0),
                "pop": ("synth:pop.chirp", 0)},
    "paper":   {"about": "collage, print, editorial: paper swishes, stamps, shutters, pen-like ticks",
                "whoosh": ("synth:swish.paper", 0), "swish": ("synth:swish.paper", 0), "impact": (["synth:stamp.rubber", "synth:sub.drop@-8"], 0),
                "hit": ("synth:stamp.rubber", 0), "tick": ("synth:tick.noise", 0), "pop": ("synth:pop.blip", -2), "land": ("synth:knock.wood", 0)},
    "organic": {"about": "warm and handmade: wood knocks, water drops, marimba and kalimba notes",
                "pop": ("synth:drop.water", 0), "land": ("synth:knock.wood", 0), "ding": ("synth:note.marimba", 0),
                "chime": ("synth:note.kalimba", 0), "count": ("synth:note.kalimba", -4), "tick": ("synth:knock.plastic", -4),
                "sting": ("synth:sting.chord", 0), "whoosh": ("lib", -3)},
    "retro":   {"about": "8-bit, CRT, pixel: square-wave blips and arpeggios, noise bursts",
                "pop": ("synth:chip.blip", 0), "tick": ("synth:chip.blip", -6), "count": ("synth:chip.blip", -4), "ding": ("synth:chip.coin", 0),
                "chime": ("synth:chip.up", 0), "error": ("synth:chip.down", 0), "hit": ("synth:chip.noise", 0), "glitch": ("synth:chip.noise", 0),
                "whoosh": ("synth:zip.up", -4), "impact": (["synth:chip.noise", "synth:sub.drop@-6"], 0), "sting": ("synth:chip.up", 0)},
    "real":    {"about": "recordings wherever the library has one (CC0 or the user's), designed sounds only where it has none",
                **{r: ("lib", 0) for r in ROLES if r not in ("bed", "about")}},
}


def resample(x, ratio):
    """pitch by speed (ratio > 1 = higher and shorter), linear interpolation."""
    if abs(ratio - 1) < 1e-3:
        return x
    n = int(len(x) / ratio); src = np.arange(n) * ratio
    return np.stack([np.interp(src, np.arange(len(x)), x[:, c]) for c in range(2)], 1)


def loud(x):
    """loudest 100 ms (a rough K-weighted level), so recordings and designed sounds sit at comparable levels."""
    m = x.mean(1) if x.ndim == 2 else x
    w = hp(m, 80, 2); w = w + .6 * hp(w, 1500, 1)
    k = int(.1 * SR)
    if len(w) < k:
        return db(np.sqrt(np.mean(w ** 2)) + 1e-12)
    c = np.convolve(w ** 2, np.ones(k) / k, "valid")
    return db(np.sqrt(c.max()) + 1e-12)


def lib_pick(idx, role, cue, counters, last_file, want_dur=None):
    pool = L.candidates(idx, role, want_dur)
    if not pool:
        return None
    if cue.get("libmatch"):
        m = [s for s in idx["sounds"] if cue["libmatch"].lower() in s["file"].lower()]
        if m: pool = m
    top = pool[:3]
    if cue.get("step") is not None:      # a rising sequence: the same sound, pitched up step by step
        return top[0]
    k = counters.get(role, 0); counters[role] = k + 1
    choice = top[k % len(top)]
    if choice["file"] == last_file.get(role) and len(top) > 1:
        choice = top[(k + 1) % len(top)]
    last_file[role] = choice["file"]
    return choice


def typing_run(cue, r, src_name, dur):
    """one key per character: spacing 60-150 ms, level and timing jittered, never the same take twice in a row."""
    keys = cue.get("keys") or max(1, int(dur / .09))
    t, parts = 0.0, []
    for i in range(keys):
        x, _ = S.render(src_name, seed=int(r.integers(1, 10 ** 6)), pitch=float(r.uniform(.94, 1.06)))
        parts.append((t, x * 10 ** (r.uniform(-2.5, 1) / 20)))
        t += float(r.uniform(.06, .15)) * (dur / (keys * .09) if cue.get("keys") and dur else 1)
    n = int((t + .2) * SR); out = np.zeros((n, 2))
    for at, x in parts:
        i = int(at * SR); out[i:i + len(x)] += x[:n - i]
    return out


def make_sound(cue, role, srcspec, idx_list, r, counters, last_file, notes):
    """returns (stereo array, align_index, description, credit or None)"""
    align = ROLES[role][0]
    dur = cue.get("dur"); pitch = float(cue.get("pitch", 1.0)) * float(r.uniform(.97, 1.03))
    step = int(cue.get("step", 0))
    spec = srcspec.partition("@")[0]
    if spec.startswith("lib"):
        want = spec.split(":", 1)[1] if ":" in spec else None
        if want: cue = {**cue, "libmatch": want}
        for idx in idx_list:
            if role == "typing":
                ch = lib_pick(idx, "typing", cue, counters, last_file)
            else:
                ch = lib_pick(idx, role, cue, counters, last_file, dur if role in ("whoosh", "swell", "riser") else None)
            if ch:
                x = decode(os.path.join(idx["root"], ch["file"]))
                if len(ch.get("takes") or []) > 1:   # a multi-take file: one take per cue, the next one on a repeat
                    key = "take:" + ch["file"]; k = counters.get(key, 0); counters[key] = k + 1
                    a0, a1 = ch["takes"][k % len(ch["takes"])]; x = x[int(a0 * SR):int(a1 * SR)].copy()
                    f = min(len(x) // 4, int(.012 * SR))
                    if f > 1: x[-f:] *= np.linspace(1, 0, f)[:, None]
                    ch = {**ch, "peak": measure(x)["peak"]}
                x = resample(x, pitch * 2 ** (step / 12 if role in ("ding", "count", "note", "chime") else 0))
                if dur and role in ("typing", "bed", "riser", "glitch", "shimmer") and len(x) > dur * SR:
                    if role == "riser":   # keep the climax: take the last `dur` seconds up to the peak
                        pk = int(ch["peak"] / pitch * SR); a0 = max(0, pk - int(dur * SR)); x = x[a0:pk + int(.05 * SR)]
                    else:
                        x = x[:int(dur * SR)]
                    f = min(len(x), int(.03 * SR)); x[-f:] *= np.linspace(1, 0, f)[:, None]
                m = measure(x)
                ai = {"onset": m["onset"], "hit": m["peak"], "end": m["peak"] if role == "riser" else m["end"]}[align]
                cred = f"{ch['file']}: {ch.get('credit') or ch.get('creator') or ''} ({ch.get('license', 'licence unknown')}) {ch.get('source_url', '')}".strip()
                return x, int(ai * SR), f"lib:{ch['file']}", cred
        notes.append(f"no recording for '{role}' in the libraries: used the designed sound")
        spec = "synth"
    name = spec.split(":", 1)[1] if ":" in spec else SYNTH_DEFAULT.get(role)
    if not name:
        raise SystemExit(f"no sound for role '{role}'")
    if cue.get("variant"):
        name = name.split(".")[0] + "." + cue["variant"]
    seed = int(r.integers(1, 10 ** 6))
    if role == "typing":
        x = typing_run(cue, r, name, dur or .8); return x, 0, f"synth:{name} x{cue.get('keys') or int((dur or .8) / .09)}", None
    x, marks = S.render(name, seed=seed, pitch=pitch, dur=dur, step=step)
    m = measure(x)
    rol_align = align
    if role == "zip" and not name.endswith(".up"):
        rol_align = "hit"
    ai = {"onset": m["onset"], "hit": marks["hit"], "end": len(x) / SR}[rol_align]
    return x, int(ai * SR), f"synth:{name}", None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cues", nargs="?"); ap.add_argument("--duration", type=float); ap.add_argument("--out")
    ap.add_argument("--events"); ap.add_argument("--kit", default="soft"); ap.add_argument("--source", choices=["mix", "lib", "synth"], default="mix")
    ap.add_argument("--lib", action="append", default=[]); ap.add_argument("--no-bundled", action="store_true")
    ap.add_argument("--room", type=float, default=.3); ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--swap", action="append", default=[]); ap.add_argument("--sheet"); ap.add_argument("--fps", type=float, default=30)
    ap.add_argument("--kits", action="store_true")
    a = ap.parse_args()
    if a.kits:
        for k, v in KITS.items():
            print(f"{k:8} {v['about']}")
            for role in ROLES:
                if role == "bed": continue
                src, trim = v.get(role, ("synth:" + SYNTH_DEFAULT.get(role, "?"), 0))
                print(f"           {role:8} {src if isinstance(src, str) else ' + '.join(src)}{f' ({trim:+g} dB)' if trim else ''}")
        return
    if not (a.cues and a.duration and a.out):
        ap.error("cues, --duration and --out are needed")
    cues = json.load(open(a.cues)); ev = json.load(open(a.events)) if a.events else {}
    kit = KITS.get(a.kit) or sys.exit(f"unknown kit '{a.kit}' (try: {', '.join(KITS)})")
    idx_list = [L.load(d) for d in a.lib]
    if not a.no_bundled:
        idx_list.append(L.load())
    swaps = {}
    for s in a.swap:
        k, _, v = s.partition("="); swaps[int(k)] = v
    r = rng(a.seed)

    # 1 · resolve times
    todo, notes, dropped, ducks = [], [], [], []
    for i, c in enumerate(cues):
        role = c.get("role") or ("bed" if c.get("file", "").startswith("amb") else None)
        if not role and c.get("file"):        # the old place_sounds.py format: a file name fragment
            role = "pop"; c = {**c, "src": "lib:" + c["file"]}
        if role == "stop":
            t = c.get("at", ev.get(c.get("event"), None))
            if t is not None: ducks.append({"t": round(float(t), 4), "dur": float(c.get("dur", .25)), "depth_db": float(c.get("db", -18))})
            continue
        if role not in ROLES:
            notes.append(f"cue {i}: unknown role '{role}', skipped"); continue
        t = c.get("at")
        if t is None:
            if c.get("event") not in ev:
                notes.append(f"cue {i}: event '{c.get('event')}' not in events.json, skipped"); continue
            t = ev[c["event"]]
        off = c.get("offset", ROLES[role][1]) / 1000.0
        todo.append({**c, "i": i, "role": role, "t_event": float(t), "t": float(t) + off})
    todo.sort(key=lambda c: c["t"])

    # 2 · thin runs that come too close (per role)
    last_t, kept = {}, []
    for c in todo:
        gap = ROLES[c["role"]][2] / 1000.0
        if gap and c["role"] in last_t and c["t"] - last_t[c["role"]] < gap:
            dropped.append({"i": c["i"], "role": c["role"], "t": round(c["t"], 3), "why": f"{ROLES[c['role']][2]} ms minimum gap"}); continue
        last_t[c["role"]] = c["t"]; kept.append(c)

    # 3 · make, level, pan, place
    n = int((a.duration + 3) * SR); dry = np.zeros((n, 2)); send = np.zeros((n, 2))
    placed, credits, counters, last_file = [], set(), {}, {}
    REF = -18.0
    for c in kept:
        role = c["role"]
        spec = swaps.get(c["i"]) or c.get("src")
        if not spec:
            ks = kit.get(role)
            spec = ks[0] if ks else "synth"
            ktrim = ks[1] if ks else 0
        else:
            ktrim = 0
        if a.source == "lib": spec = "lib"
        if a.source == "synth": spec = "synth" if (isinstance(spec, str) and spec.startswith("lib")) else spec
        layers = spec if isinstance(spec, list) else [spec]
        lvl = ROLES[role][3] + ktrim + float(c.get("db", 0)) + float(r.uniform(-1, 1))
        width, sendv = ROLES[role][4], ROLES[role][5]
        pan = c.get("pan")
        if pan is None and c.get("x") is not None:
            pan = float(np.clip((float(c["x"]) - .5) * 1.2, -.6, .6))
        pan = float(pan or 0)
        descs = []
        for li, sp in enumerate(layers):
            x, ai, desc, cred = make_sound(c, role, sp, idx_list, r, counters, last_file, notes)
            if cred: credits.add(cred)
            x = x / (10 ** (loud(x) / 20) + 1e-12) * 10 ** ((REF + lvl) / 20)
            if "@" in sp:                     # a layer's own trim, e.g. "synth:sub.drop@-5"
                x = x * 10 ** (float(sp.partition("@")[2]) / 20)
            wide = len(x) > 64 and x[:, 0].std() > 0 and x[:, 1].std() > 0 and np.corrcoef(x[:, 0], x[:, 1])[0, 1] < .9
            if wide:                          # textures keep their own width; pan by balance
                th = (pan + 1) * np.pi / 4; st = x * np.array([np.cos(th), np.sin(th)]) * np.sqrt(2)
            else:                             # objects: mono, panned, with the role's width
                st = to_stereo(x.mean(1), pan, width, r)
            start = int(round(c["t"] * SR)) - ai
            land_err = (start + ai) / SR - c["t"]
            if start < 0:
                st = st[-start:]; start = 0
            end = min(n, start + len(st))
            dry[start:end] += st[:end - start]; send[start:end] += st[:end - start] * sendv
            descs.append(desc)
        placed.append({"i": c["i"], "role": role, "event_s": round(c["t_event"], 4), "lands_s": round(c["t"], 4),
                       "offset_ms": round((c["t"] - c["t_event"]) * 1000), "sound": " + ".join(descs), "level_db": round(lvl, 1),
                       "pan": round(pan, 2), "landing_error_ms": round(land_err * 1000, 2)})

    # 4 · one room for everything, then a soft ceiling
    if a.room > 0:
        wet = convolve(send, room_ir(size=a.room, seed=a.seed))[:n] * .8
        mix = dry + wet
    else:
        mix = dry
    mix = mix[:int(a.duration * SR)]
    pk = np.abs(mix).max() if len(mix) else 0
    if pk > 0:
        mix = mix / pk * 10 ** (-3 / 20)            # leave headroom; stitch.py does loudness
        lim = 10 ** (-1 / 20); mix = np.where(np.abs(mix) > lim * .9, np.sign(mix) * (lim * .9 + (lim * .1) * np.tanh((np.abs(mix) - lim * .9) / (lim * .1))), mix)
    out = os.path.abspath(a.out); os.makedirs(os.path.dirname(out), exist_ok=True)
    write_wav(out, mix)
    d = os.path.dirname(out)
    json.dump({"kit": a.kit, "source": a.source, "cues": placed, "dropped": dropped, "notes": notes}, open(os.path.join(d, "placed.json"), "w"), indent=1)
    json.dump(ducks, open(os.path.join(d, "duck.json"), "w"), indent=1)
    with open(os.path.join(d, "credits.txt"), "w") as f:
        f.write("Sound effects\n" + ("\n".join(sorted(credits)) if credits else "all effects designed in code (no recordings)") + "\n")
    errs = [abs(p["landing_error_ms"]) for p in placed]
    print(json.dumps({"out": out, "kit": a.kit, "cues": len(placed), "dropped": len(dropped), "stop_downs": len(ducks),
                      "max_landing_error_ms": round(max(errs), 2) if errs else 0, "recordings": len(credits), "notes": notes}, indent=1))
    if a.sheet:
        sheet(a, out, placed, kit, idx_list)


def sheet(a, stem, placed, kit, idx_list):
    """sound.html (listen and compare) + sound.png (look at the placement)."""
    d = os.path.abspath(a.sheet); os.makedirs(os.path.join(d, "sounds"), exist_ok=True)
    shutil.copy(stem, os.path.join(d, "stem.wav"))
    rows = []
    r = rng(a.seed + 99)
    for p in placed:
        role = p["role"]; alts = []
        # alternatives: the other designed variants and the best recordings for the role
        base = S.RECIPES.get(SYNTH_DEFAULT.get(role, "").split(".")[0])
        if base:
            for v in base[1][:3]:
                nm = f"{SYNTH_DEFAULT[role].split('.')[0]}.{v}"
                if nm in p["sound"]: continue
                x, _ = S.render(nm, seed=3); f = f"sounds/{nm}.wav"
                if not os.path.exists(os.path.join(d, f)): write_wav(os.path.join(d, f), x)
                alts.append((f"synth:{nm}", f))
        for idx in idx_list:
            for s in L.candidates(idx, role)[:2]:
                if s["file"] in p["sound"]: continue
                f = "sounds/" + s["file"].replace("/", "__")
                if not os.path.exists(os.path.join(d, f)): shutil.copy(os.path.join(idx["root"], s["file"]), os.path.join(d, f))
                alts.append((f"lib:{s['file']}", f))
        alts = alts[:3]
        # the chosen sound alone
        cur = p["sound"].split(" + ")[0]
        if cur.startswith("lib:"):
            src = None
            for idx in idx_list:
                pth = os.path.join(idx["root"], cur[4:])
                if os.path.exists(pth): src = pth
            f = "sounds/" + cur[4:].replace("/", "__")
            if src and not os.path.exists(os.path.join(d, f)): shutil.copy(src, os.path.join(d, f))
        else:
            nm = cur[6:].split(" ")[0]; f = f"sounds/{nm}.wav"
            if not os.path.exists(os.path.join(d, f)):
                x, _ = S.render(nm, seed=1); write_wav(os.path.join(d, f), x)
        rows.append((p, f, alts))
    html = ["<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'><title>Sound check</title>",
            "<style>body{font:14px/1.45 system-ui;background:#141416;color:#ececec;max-width:980px;margin:24px auto;padding:0 16px}"
            "table{border-collapse:collapse;width:100%}td,th{padding:6px 8px;border-bottom:1px solid #2c2c30;text-align:left;vertical-align:top}"
            "audio{height:30px;max-width:230px}.m{color:#9a9aa2;font-size:12px}code{color:#c9f}</style>",
            f"<h1>Sound check</h1><p>Kit <b>{a.kit}</b>. Listen on headphones. To change one, tell Claude e.g. <code>cue 4 → alt 2</code> "
            f"or <code>cue 7 quieter</code>.</p><p><b>All effects together</b><br><audio controls src='stem.wav'></audio></p>",
            "<img src='sound.png' style='width:100%;border-radius:6px;margin:8px 0 18px' alt='waveform and spectrogram with cue marks'>",
            "<table><tr><th>cue</th><th>at</th><th>role</th><th>playing now</th><th>alternatives</th></tr>"]
    for p, f, alts in rows:
        alt_html = "".join(f"<div><span class=m>alt {k + 1}: {lab}</span><br><audio controls preload=none src='{af}'></audio></div>" for k, (lab, af) in enumerate(alts))
        html.append(f"<tr><td>{p['i']}</td><td>{p['lands_s']:.2f}s<div class=m>{p['offset_ms']:+d} ms</div></td><td>{p['role']}<div class=m>{p['level_db']} dB</div></td>"
                    f"<td><span class=m>{p['sound']}</span><br><audio controls preload=none src='{f}'></audio></td><td>{alt_html}</td></tr>")
    open(os.path.join(d, "sound.html"), "w").write("".join(html) + "</table>")
    # picture: waveform over spectrogram, cue marks as thin lines
    W, H = 1600, 520; dur = a.duration
    marks = "".join(f",drawbox=x={int(p['lands_s'] / dur * W)}:y=0:w=2:h={H}:color=0x6be1ff@0.85:t=fill" for p in placed if p['lands_s'] < dur)
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", stem, "-filter_complex",
           f"[0:a]asplit[a][b];[a]showwavespic=s={W}x180:split_channels=0:colors=0xdddddd[w];"
           f"[b]showspectrumpic=s={W}x340:legend=0:scale=log:fscale=log:color=intensity[s];[w][s]vstack{marks}[v]",
           "-map", "[v]", os.path.join(d, "sound.png")]
    subprocess.run(cmd, capture_output=True)
    print(f"sheet: {os.path.join(d, 'sound.html')} (+ sound.png)")


if __name__ == "__main__":
    main()
