#!/usr/bin/env python3
"""
reframe.py - face-aware crop from a wide shot to 9:16, 3:4, 4:5 or 1:1 (no zooming out, ever).

usage:
  python3 reframe.py input.mp4 --aspect 9:16 --out crop.json [--mode static|track] [--max-zoom 1.35] [--every 0.5]
  then: render_edit.py ... --crop crop.json      (the crop is applied to the full-resolution source before scaling)

Face finder: MediaPipe if installed (pip install mediapipe), else OpenCV's bundled Haar cascade
(pip install opencv-python-headless). No face found -> centre crop, and it says so.
static  one crop for the whole clip: the median face position (the safe default for talking heads)
track   follows the face, smoothed over 2 s so it glides instead of jittering
Framing: face height about 22 % of the frame, eyes about 38 % from the top, zoom clamped to 1.0-max-zoom.
"""
import argparse, json, os, subprocess, sys, tempfile
import numpy as np


def probe(src):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:format=duration", "-of", "json", src], capture_output=True, text=True).stdout
    d = json.loads(out); s = d["streams"][0]; return s["width"], s["height"], float(d["format"]["duration"])


def detector():
    try:
        import mediapipe as mp
        fd = mp.solutions.face_detection.FaceDetection(model_selection=1, min_detection_confidence=.5)
        def run(img):
            r = fd.process(img[:, :, ::-1])
            if not r.detections: return None
            b = max(r.detections, key=lambda d: d.score[0]).location_data.relative_bounding_box
            return b.xmin + b.width / 2, b.ymin + b.height / 2, b.height
        return "mediapipe", run
    except Exception:
        pass
    try:
        import cv2
        cc = cv2.CascadeClassifier(os.path.join(cv2.data.haarcascades, "haarcascade_frontalface_default.xml"))
        def run(img):
            g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY); h, w = g.shape
            f = cc.detectMultiScale(g, 1.1, 5, minSize=(int(h * .06), int(h * .06)))
            if len(f) == 0: return None
            x, y, fw, fh = max(f, key=lambda r: r[2] * r[3]); return (x + fw / 2) / w, (y + fh / 2) / h, fh / h
        return "opencv-haar", run
    except Exception:
        return None, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("input"); ap.add_argument("--aspect", default="9:16"); ap.add_argument("--out", required=True)
    ap.add_argument("--mode", default="static", choices=["static", "track"]); ap.add_argument("--max-zoom", type=float, default=1.35); ap.add_argument("--every", type=float, default=.5)
    a = ap.parse_args()
    W, H, D = probe(a.input); tw, th = map(float, a.aspect.split(":")); ta = tw / th
    name, find = detector()
    samples = []
    if find:
        import cv2
        tmp = tempfile.mkdtemp()
        subprocess.run(["ffmpeg", "-v", "error", "-i", a.input, "-vf", f"fps=1/{a.every},scale=640:-2", os.path.join(tmp, "f%05d.jpg")], check=True)
        for i, f in enumerate(sorted(os.listdir(tmp))):
            r = find(cv2.imread(os.path.join(tmp, f)))
            if r: samples.append((i * a.every, *r))
    hit = len(samples)
    # base crop: the largest window of the target aspect that fits the source
    base_h = min(H, W / ta); base_w = base_h * ta
    if hit:
        fh = float(np.median([s[3] for s in samples])) * H
        zoom = float(np.clip(base_h / max(1.0, fh / .22), 1.0, a.max_zoom))   # face ~22 % of the crop height
    else:
        zoom = 1.0
    ch, cw = base_h / zoom, base_w / zoom
    def place(cx, cy):
        x = np.clip(cx * W - cw / 2, 0, W - cw); y = np.clip(cy * H - .40 * ch, 0, H - ch)   # face centre ~40 % down = eyes ~38 %
        return float(x), float(y)
    if not hit:
        keys = [[0.0, (W - cw) / 2, (H - ch) / 2]]
    elif a.mode == "static":
        keys = [[0.0, *place(float(np.median([s[1] for s in samples])), float(np.median([s[2] for s in samples])))]]
    else:
        t = np.array([s[0] for s in samples]); xs = np.array([s[1] for s in samples]); ys = np.array([s[2] for s in samples])
        k = max(1, int(round(2.0 / a.every)))
        sm = lambda v: np.convolve(np.pad(v, (k // 2, k - 1 - k // 2), mode="edge"), np.ones(k) / k, mode="valid")
        keys = [[float(ti), *place(float(x), float(y))] for ti, x, y in zip(t, sm(xs), sm(ys))]
    cw_i, ch_i = int(round(cw / 2) * 2), int(round(ch / 2) * 2)
    if len(keys) == 1:
        filt = f"crop={cw_i}:{ch_i}:{int(keys[0][1])}:{int(keys[0][2])}"
    else:   # piecewise-linear x/y over time
        def expr(idx):
            e = f"{keys[-1][idx]:.1f}"
            for (t0, *p0), (t1, *p1) in reversed(list(zip(keys[:-1], keys[1:]))):
                v0, v1 = p0[idx - 1], p1[idx - 1]
                e = f"if(lt(t,{t1:.3f}),{v0:.1f}+({v1 - v0:.1f})*(t-{t0:.3f})/{max(1e-3, t1 - t0):.3f},{e})"
            return e
        filt = f"crop={cw_i}:{ch_i}:'{expr(1)}':'{expr(2)}'"
    json.dump({"source": a.input, "aspect": a.aspect, "detector": name, "faces_found": hit, "samples": int(D / a.every) + 1,
               "zoom": round(zoom, 3), "w": cw_i, "h": ch_i, "mode": a.mode if hit else "centre", "keys": keys, "filter": filt}, open(a.out, "w"), indent=1)
    note = f"{hit} face samples via {name}" if hit else "NO FACE FOUND: centre crop (check the framing by eye)"
    print(f"reframe: {W}x{H} -> {a.aspect} crop {cw_i}x{ch_i}, zoom {zoom:.2f}, {a.mode if hit else 'centre'}; {note} -> {a.out}")


if __name__ == "__main__":
    main()
