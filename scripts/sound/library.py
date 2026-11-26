#!/usr/bin/env python3
"""
library.py - index sound-effect folders so the sound pass can pick real recordings by role.

usage:
  python3 library.py scan ~/Sounds/UI --out ~/Sounds/UI/index.json [--licence "Mixkit SFX Free License"]
  python3 library.py list [--lib DIR] [--role pop]          what the bundled CC0 library (or DIR) offers for a role

Scanning measures every file (length, where it starts, peaks and ends, brightness, how much is sub-bass) and guesses
the roles it can play from its folder and file name, then its measurements. A file holding several takes (stock packs
often put 3-4 in one file) gets a "takes" list; it is measured on its loudest take, and the sound pass uses one take
per cue (rotating on repeats) instead of playing the whole file. The bundled library in assets/sfx/ is
CC0 (Kenney packs and Freesound sounds marked CC0); its index.json already carries each sound's source and credit.
A user's folder keeps the user's licence: pass it with --licence so CREDITS.txt can say it.
"""
import argparse, glob, json, os, sys
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dsp import decode, measure, takes, SR

HERE = os.path.dirname(os.path.abspath(__file__))
BUNDLED = os.path.normpath(os.path.join(HERE, "..", "..", "assets", "sfx"))
EXT = (".wav", ".mp3", ".ogg", ".flac", ".aif", ".aiff", ".m4a")

# words in a folder or file name -> roles (first match wins, then measurements refine)
WORDS = [
    (("typing", "keyboard", "keys", "type"), ["typing"]), (("riser", "rise", "build", "swell"), ["riser"]),
    (("glitch", "static", "digital", "error"), ["glitch"]), (("ding", "chime", "bell", "notif", "success", "confirm"), ["ding", "chime"]),
    (("impact", "hit", "boom", "slam", "thud"), ["impact", "hit"]), (("whoosh", "swoosh", "swish", "woosh", "transition", "swipe"), ["whoosh"]),
    (("pop", "plop", "bubble"), ["pop"]), (("tick", "blip", "beep", "ui"), ["tick"]), (("click", "tap", "press", "button", "select"), ["click"]),
    (("ambience", "ambient", "roomtone", "room-tone", "room tone", "bed"), ["bed"]), (("shutter", "camera"), ["shutter"]),
    (("stamp",), ["stamp"]), (("paper", "page", "flip"), ["swish"]),
]


def guess_roles(rel, m):
    low = rel.lower(); roles = []
    for words, rs in WORDS:
        if any(w in low for w in words):
            roles = list(rs); break
    d, c, sub = m["dur"], m.get("centroid_hz", 1000), m.get("low150_share", 0)
    if "whoosh" in roles:
        roles = ["whoosh"] if d <= .9 else ["swell", "whoosh"]
        if c > 2500 and d < .6: roles.append("swish")
    if "impact" in roles:
        if d < .45: roles = ["hit", "impact"]
        if sub > .6: roles.append("sub")
        roles.append("stamp") if d < .5 else None
    if "pop" in roles and c < 350: roles.append("land")
    if "tick" in roles:
        roles += ["count"] if d < .15 else []
        if d > .15: roles.append("pop")
    if "click" in roles and d < .15: roles.append("tap")
    if not roles:
        roles = ["hit"] if sub > .6 and d < 1.2 else ["tick"] if d < .08 else ["pop"] if d < .3 else ["whoosh"]
    return roles


def scan(folder, licence=None, extra=None):
    folder = os.path.expanduser(folder)
    files = sorted(f for f in glob.glob(os.path.join(folder, "**", "*"), recursive=True) if f.lower().endswith(EXT))
    out = []
    for f in files:
        x = decode(f)
        if len(x) < 32:
            continue
        m = measure(x); rel = os.path.relpath(f, folder).replace(os.sep, "/")
        roles = guess_roles(rel, m)
        tk = takes(x) if not set(roles) & {"typing", "bed"} else []
        if len(tk) > 1:   # several takes in one file: measure the loudest, keep the list for the sound pass
            a, b = max(tk, key=lambda t: abs(x[int(t[0] * SR):int(t[1] * SR)]).max())
            m = measure(x[int(a * SR):int(b * SR)])
        e = {"file": rel, "roles": roles, **{k: m[k] for k in ("dur", "onset", "peak", "end", "centroid_hz", "low150_share", "peak_dbfs")}}
        if len(tk) > 1:
            e["takes"] = [list(t) for t in tk]
        if extra and rel in extra:
            e.update(extra[rel])
        elif licence:
            e["license"] = licence
        out.append(e)
    multi = [e["file"] for e in out if e.get("takes")]
    if multi:
        print(f"{len(multi)} file(s) hold several takes; the sound pass plays one take per cue: " + ", ".join(multi[:8]) + (" ..." if len(multi) > 8 else ""), file=sys.stderr)
    return {"version": 1, "root": folder, "count": len(out), "sounds": out}


def load(folder=None):
    folder = os.path.expanduser(folder or BUNDLED)
    p = os.path.join(folder, "index.json")
    if not os.path.exists(p):
        idx = scan(folder)
    else:
        idx = json.load(open(p))
    idx["root"] = folder
    return idx


# what a good recording for each role measures like: (length range s, brightness range Hz)
FIT = {"tick": ((.01, .12), (2000, 14000)), "click": ((.02, .2), (1500, 12000)), "tap": ((.03, .2), (100, 3000)),
       "pop": ((.04, .35), (300, 4000)), "land": ((.08, .4), (60, 600)), "ding": ((.15, 1.5), (800, 6000)),
       "chime": ((.3, 2.0), (600, 6000)), "count": ((.02, .15), (500, 6000)), "whoosh": ((.2, .9), (300, 4000)),
       "swell": ((.6, 2.5), (60, 1500)), "swish": ((.15, .6), (1500, 8000)), "riser": ((.7, 4.5), (500, 9000)),
       "hit": ((.1, .6), (40, 2000)), "impact": ((.3, 2.5), (40, 1500)), "sub": ((.5, 2.5), (30, 200)),
       "stamp": ((.1, .5), (60, 2500)), "glitch": ((.15, 1.5), (1500, 14000)), "typing": ((.5, 6), (1500, 10000)),
       "shutter": ((.05, .4), (1500, 9000)), "bed": ((5, 60), (50, 3000))}


def candidates(idx, role, want_dur=None):
    """sounds that can play `role`, best fit first."""
    pool = [s for s in idx["sounds"] if role in s.get("roles", [])]
    (d0, d1), (c0, c1) = FIT.get(role, ((0, 99), (0, 99999)))

    def score(s):
        d, c = s["dur"], s.get("centroid_hz", 1000)
        p = 0.0
        p += 0 if d0 <= d <= d1 else min(abs(d - d0), abs(d - d1)) / max(d1, .1)
        p += 0 if c0 <= c <= c1 else abs(np.log2(max(c, 1) / (c0 if c < c0 else c1)))
        if want_dur: p += abs(np.log2(max(d, .01) / want_dur)) * .5
        if s["file"].startswith("kit/"): p -= .3       # the hand-picked default kit first
        return p
    return sorted(pool, key=score)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["scan", "list"]); ap.add_argument("folder", nargs="?")
    ap.add_argument("--out"); ap.add_argument("--licence"); ap.add_argument("--lib"); ap.add_argument("--role")
    a = ap.parse_args()
    if a.cmd == "scan":
        if not a.folder: sys.exit("scan needs a folder")
        idx = scan(a.folder, a.licence)
        out = a.out or os.path.join(os.path.expanduser(a.folder), "index.json")
        json.dump(idx, open(out, "w"), indent=1); print(f"{idx['count']} sounds indexed -> {out}")
        roles = {}
        for s in idx["sounds"]:
            for r in s["roles"]: roles[r] = roles.get(r, 0) + 1
        print("roles:", ", ".join(f"{k} {v}" for k, v in sorted(roles.items())))
        return
    idx = load(a.lib)
    rs = [a.role] if a.role else sorted({r for s in idx["sounds"] for r in s["roles"]})
    for r in rs:
        c = candidates(idx, r)
        print(f"{r} ({len(c)}):")
        for s in c[:8]:
            print(f"   {s['file']:55} {s['dur']:5.2f}s  {s.get('centroid_hz', 0):5d} Hz  {s.get('license', '?')}")


if __name__ == "__main__":
    main()
