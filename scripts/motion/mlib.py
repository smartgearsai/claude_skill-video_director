"""mlib.py - shared helpers for the motion-match scripts (numpy + ffmpeg only, works on Windows, macOS and Linux)."""
import json, os, re, struct, subprocess, zlib
import numpy as np


def ffmpeg(args, quiet=True):
    p = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", *(["-v", "error"] if quiet else []), *args], capture_output=True, text=True)
    if p.returncode != 0:
        raise SystemExit("ffmpeg failed: " + (p.stderr.strip().splitlines() or ["?"])[-1])
    return p


def probe(path):
    err = subprocess.run(["ffmpeg", "-hide_banner", "-i", path], capture_output=True, text=True).stderr
    d = re.search(r"Duration:\s*(\d+):(\d+):([\d.]+)", err)
    v = re.search(r"Video:.*?(\d{2,5})x(\d{2,5})", err)
    f = re.search(r"([\d.]+) (?:fps|tbr)", err)
    return {"input": os.path.abspath(path), "durationS": (int(d[1]) * 3600 + int(d[2]) * 60 + float(d[3])) if d else None,
            "width": int(v[1]) if v else None, "height": int(v[2]) if v else None, "sourceFps": float(f[1]) if f else None}


def parse_time(s):
    """'0:03', '3.5', '1500ms', '1:02.5' -> seconds"""
    if s is None or s == "": return None
    s = str(s).strip()
    if s.endswith("ms"): return float(s[:-2]) / 1000
    if ":" in s:
        parts = [float(p) for p in s.split(":")]
        t = 0.0
        for p in parts: t = t * 60 + p
        return t
    return float(s)


def parse_rect(s):
    if not s: return None
    x, y, w, h = [int(round(float(v))) for v in str(s).split(",")]
    return x, y, w, h


def list_frames(d):
    fs = sorted(f for f in os.listdir(d) if f.lower().endswith(".png") and not f.startswith("."))
    return [os.path.join(d, f) for f in fs]


def read_png(path):
    """decode one image to an HxWx3 uint8 array through ffmpeg (no Pillow needed)"""
    info = probe(path)
    w, h = info["width"], info["height"]
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
    return np.frombuffer(raw, np.uint8)[: w * h * 3].reshape(h, w, 3)


def load_frames(d, width=None):
    """all PNG frames of a folder as one (N,H,W,3) uint8 array, decoded in one ffmpeg call when the names are numbered"""
    files = list_frames(d)
    if not files: raise SystemExit(f"no PNG frames in {d}")
    first = read_png(files[0]); h, w, _ = first.shape
    names = [os.path.basename(f) for f in files]
    m = [re.fullmatch(r"(\d+)\.png", n, re.I) for n in names]
    out_w, out_h = w, h
    vf = []
    if width and width != w:
        out_w = int(width); out_h = int(round(h * width / w / 2) * 2); vf = ["-vf", f"scale={out_w}:{out_h}:flags=area"]
    if all(m) and len({len(x[1]) for x in m}) == 1:
        nums = [int(x[1]) for x in m]
        if nums == list(range(nums[0], nums[0] + len(nums))):
            pat = os.path.join(d, f"%0{len(m[0][1])}d.png")
            raw = subprocess.run(["ffmpeg", "-v", "error", "-start_number", str(nums[0]), "-i", pat, *vf, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
            n = len(raw) // (out_w * out_h * 3)
            if n == len(files):
                return np.frombuffer(raw, np.uint8)[: n * out_w * out_h * 3].reshape(n, out_h, out_w, 3)
    arr = []
    for f in files:
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", f, *vf, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
        arr.append(np.frombuffer(raw, np.uint8)[: out_w * out_h * 3].reshape(out_h, out_w, 3))
    return np.stack(arr)


def frames_meta(d):
    for p in (os.path.join(d, "frames.json"), os.path.join(d, "..", "frames.json")):
        if os.path.exists(p):
            try: return json.load(open(p, encoding="utf-8"))
            except Exception: pass
    return {}


def write_png(path, img):
    img = np.ascontiguousarray(img.astype(np.uint8)); h, w = img.shape[:2]
    if img.ndim == 2: img = np.repeat(img[..., None], 3, 2)
    raw = b"".join(b"\x00" + img[y].tobytes() for y in range(h))
    def chunk(t, dd): return struct.pack(">I", len(dd)) + t + dd + struct.pack(">I", zlib.crc32(t + dd) & 0xffffffff)
    with open(path, "wb") as fh:
        fh.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))


def write_jpg(path, img, q=3):
    tmp = path + ".tmp.png"; write_png(tmp, img)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", tmp, "-q:v", str(q), path]); os.remove(tmp)


def write_json(path, obj):
    with open(path, "w", encoding="utf-8") as fh: json.dump(obj, fh, indent=2, ensure_ascii=False)


# 3x5 bitmap font: digits, upper-case letters and a few signs, for labels on sheets
_G = {
    "0": "111101101101111", "1": "010110010010111", "2": "111001111100111", "3": "111001111001111", "4": "101101111001001",
    "5": "111100111001111", "6": "111100111101111", "7": "111001010010010", "8": "111101111101111", "9": "111101111001111",
    ".": "000000000000010", "-": "000000111000000", " ": "000000000000000", "#": "101111101111101", "%": "101001010100101",
    "/": "001001010100100", ":": "000010000010000", "+": "000010111010000", "=": "000111000111000",
    "A": "010101111101101", "B": "110101110101110", "C": "011100100100011", "D": "110101101101110", "E": "111100110100111",
    "F": "111100110100100", "G": "011100101101011", "H": "101101111101101", "I": "111010010010111", "J": "001001001101010",
    "K": "101101110101101", "L": "100100100100111", "M": "101111111101101", "N": "110101101101101", "O": "010101101101010",
    "P": "110101110100100", "Q": "010101101110011", "R": "110101110101101", "S": "011100010001110", "T": "111010010010010",
    "U": "101101101101111", "V": "101101101101010", "W": "101101111111101", "X": "101101010101101", "Y": "101101010010010",
    "Z": "111001010100111"}


def stamp(img, text, x=3, y=3, k=2, fg=(255, 255, 255), bg=(0, 0, 0)):
    text = str(text).upper()
    w = (len(text) * 4 + 1) * k
    h, W = img.shape[:2]
    if bg is not None: img[y: min(h, y + 7 * k), x: min(W, x + w)] = bg
    for i, ch in enumerate(text):
        g = _G.get(ch, _G[" "])
        for r in range(5):
            for c in range(3):
                if g[r * 3 + c] == "1":
                    yy, xx = y + k + r * k, x + k + (i * 4 + c) * k
                    img[yy: yy + k, xx: xx + k] = fg
    return img


def grid(tiles, cols, pad=4, bg=255):
    h, w, _ = tiles[0].shape; rows = -(-len(tiles) // cols)
    out = np.full((rows * (h + pad) + pad, cols * (w + pad) + pad, 3), bg, np.uint8)
    for i, t in enumerate(tiles):
        r, c = divmod(i, cols)
        out[pad + r * (h + pad): pad + r * (h + pad) + t.shape[0], pad + c * (w + pad): pad + c * (w + pad) + t.shape[1]] = t
    return out


def fit_width(img, width):
    """nearest-neighbour downscale to a width (sheets only)"""
    h, w = img.shape[:2]
    if w <= width: return img
    ys = (np.arange(int(h * width / w)) * w / width).astype(int); xs = (np.arange(width) * w / width).astype(int)
    return img[ys][:, xs]
