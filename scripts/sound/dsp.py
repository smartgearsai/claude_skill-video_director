"""
dsp.py - the small numpy toolkit the sound scripts share (no scipy, no models).

Everything works on float32/float64 arrays at SR = 48000. Mono sounds are 1-D; stereo is (n, 2).
Filters are applied in the frequency domain (zero-padded FFT, Butterworth-shaped magnitudes): fast and exact for the
static filters sound design needs. Moving filters are built by crossfading a few static bands.
"""
import numpy as np

SR = 48000


def secs(d):
    return np.arange(int(round(d * SR))) / SR


def rng(seed):
    return np.random.default_rng(int(seed) & 0xFFFFFFFF)


def noise(d, r):
    return r.standard_normal(int(round(d * SR)))


# ---------------------------------------------------------------- filters (frequency domain)
def _spectrum(x, pad=4096):
    n = len(x) + pad
    nfft = 1 << int(np.ceil(np.log2(max(n, 2))))
    return np.fft.rfft(x, nfft), nfft


def _apply(x, mag_fn):
    if len(x) == 0:
        return x
    X, nfft = _spectrum(x)
    f = np.fft.rfftfreq(nfft, 1 / SR)
    y = np.fft.irfft(X * mag_fn(np.maximum(f, 1e-3)), nfft)[:len(x)]
    return y


def lp(x, fc, order=2):
    return _apply(x, lambda f: 1 / np.sqrt(1 + (f / fc) ** (2 * order)))


def hp(x, fc, order=2):
    return _apply(x, lambda f: 1 / np.sqrt(1 + (fc / f) ** (2 * order)))


def bp(x, lo, hi, order=2):
    return _apply(x, lambda f: 1 / np.sqrt(1 + (f / hi) ** (2 * order)) / np.sqrt(1 + (lo / f) ** (2 * order)))


def peak_eq(x, fc, q, gain_db):
    g = 10 ** (gain_db / 20) - 1
    return _apply(x, lambda f: 1 + g / (1 + ((f / fc - fc / f) * q) ** 2))


def tilt(x, db_per_oct, pivot=1000.0):
    return _apply(x, lambda f: (np.clip(f, 20, 20000) / pivot) ** (db_per_oct / 6.0206))


def moving_band(x, centres, widths=1.0, order=2):
    """band-pass whose centre moves through `centres` (Hz, one per equal time slice), crossfaded slices."""
    k = len(centres)
    if k == 1:
        c = centres[0]
        return bp(x, c / 2 ** widths, c * 2 ** widths, order)
    n = len(x); out = np.zeros(n)
    pos = np.linspace(0, n, k)
    for i, c in enumerate(centres):
        y = bp(x, c / 2 ** widths, c * 2 ** widths, order)
        w = np.clip(1 - np.abs(np.arange(n) - pos[i]) / (n / (k - 1)), 0, 1)
        out += y * w
    return out


# ---------------------------------------------------------------- sources
def sweep(f0, f1, d, shape="exp", phase=0.0):
    """sine glide; exp = constant octaves per second (how designed zips and chirps sweep)."""
    n = int(round(d * SR)); u = np.linspace(0, 1, n, endpoint=False)
    if shape == "exp":
        f = f0 * (f1 / f0) ** u
    else:
        f = f0 + (f1 - f0) * u
    return np.sin(phase + 2 * np.pi * np.cumsum(f) / SR), f


def glide_curve(points, d):
    """frequency curve from [(u, Hz), ...] (u in 0..1), interpolated in log-frequency."""
    n = int(round(d * SR)); u = np.linspace(0, 1, n, endpoint=False)
    us = np.array([p[0] for p in points]); fs = np.log(np.array([p[1] for p in points]))
    return np.exp(np.interp(u, us, fs))


def osc(freq_curve, harmonics=((1, 1.0),), wave="sine"):
    ph = 2 * np.pi * np.cumsum(freq_curve) / SR
    if wave == "square":
        return np.sign(np.sin(ph)) * .6
    if wave == "triangle":
        return 2 / np.pi * np.arcsin(np.sin(ph))
    return sum(a * np.sin(h * ph) for h, a in harmonics)


def modal(freqs, decays, amps, d, r=None, detune=0.0):
    """struck object: a sum of exponentially damped partials (wood, glass, metal, bars, bells)."""
    t = secs(d); out = np.zeros(len(t))
    for f, tau, a in zip(freqs, decays, amps):
        if f >= SR / 2 - 200:
            continue
        ff = f * (1 + (r.uniform(-detune, detune) if r is not None and detune else 0))
        out += a * np.exp(-t / tau) * np.sin(2 * np.pi * ff * t + (r.uniform(0, 6.28) if r is not None else 0))
    return out


def karplus(freq, d, r, damp=.996, bright=.5):
    """plucked string, vectorised one period at a time."""
    N = max(2, int(round(SR / freq))); n = int(round(d * SR))
    buf = r.uniform(-1, 1, N)
    buf = lp(buf, 1500 + 9000 * bright, 1) if N > 64 else buf
    out = np.zeros(n + N); out[:N] = buf
    prev_last = 0.0
    for k in range(N, n + N, N):
        blk = out[k - N:k]
        shifted = np.concatenate(([prev_last], blk[:-1]))
        m = min(N, n + N - k)
        out[k:k + m] = (damp * .5 * (blk + shifted))[:m]
        prev_last = blk[-1]
    return out[N:N + n]


# ---------------------------------------------------------------- envelopes
def env_ad(d, attack, decay_tau, hold=0.0, shape=1.0):
    t = secs(d)
    a = np.clip(t / max(attack, 1e-4), 0, 1) ** shape
    dec = np.where(t < attack + hold, 1.0, np.exp(-(t - attack - hold) / max(decay_tau, 1e-4)))
    return a * dec


def gate(x, end_s, release=0.004):
    """hard end: pro UI sounds and designed impacts stop, they don't ring out."""
    n = len(x); e = int(end_s * SR); r = max(1, int(release * SR))
    g = np.ones(n); g[min(n, e):] = 0
    if e < n:
        g[max(0, e - r):e] = np.linspace(1, 0, min(r, e))
    return x[:min(n, e + 1)] * g[:min(n, e + 1)]


def concave_rise(d, power=3.0):
    """level that accelerates into the end (risers: most of the rise in the last third)."""
    u = np.linspace(0, 1, int(round(d * SR)))
    return u ** power


def fade(x, fin=0.002, fout=0.004):
    x = x.copy(); n = len(x)
    a = min(n, int(fin * SR)); b = min(n, int(fout * SR))
    if a: x[:a] *= np.linspace(0, 1, a)
    if b: x[n - b:] *= np.linspace(1, 0, b)
    return x


# ---------------------------------------------------------------- stereo and space
def to_stereo(x, pan=0.0, width=0.0, r=None):
    """equal-power pan; width > 0 adds a decorrelated side (textures are wide, objects are mono)."""
    x = np.asarray(x, float)
    if x.ndim == 2:
        return x
    th = (pan + 1) * np.pi / 4
    L, R = x * np.cos(th), x * np.sin(th)
    if width > 0 and len(x) > 64:
        rr = r if r is not None else rng(7)
        ir = rr.standard_normal(256) * np.exp(-np.arange(256) / 40.0); ir /= np.sqrt((ir ** 2).sum())
        side = np.convolve(x, ir)[:len(x)] * width * .7
        L, R = L + side, R - side
    return np.stack([L, R], 1)


def room_ir(size=.35, damp=.55, seed=11, predelay=.012):
    """a small synthetic room: early reflections + a decaying, darkening stereo tail."""
    r = rng(seed); t60 = .18 + size * 1.3; n = int((t60 + predelay) * SR)
    t = np.arange(n) / SR; ir = np.zeros((n, 2))
    pre = int(predelay * SR)
    for k in range(2):
        tail = r.standard_normal(n - pre) * np.exp(-6.91 * t[:n - pre] / t60)
        # higher frequencies die sooner: blend a low-passed copy in over time
        dark = lp(tail, 2500 + 6000 * (1 - damp), 1)
        mix = np.clip(t[:n - pre] / (t60 * .6), 0, 1)
        ir[pre:, k] = tail * (1 - mix) + dark * mix
        for j in range(6):   # early reflections
            d = int((.004 + r.uniform(0, .025) * (1 + size)) * SR) + pre
            if d < n: ir[d, k] += r.uniform(.25, .6) * (1 if r.uniform() > .5 else -1)
    ir /= np.sqrt((ir ** 2).sum(0, keepdims=True)) + 1e-9
    return ir


def convolve(x, ir):
    """FFT convolution, x (n,2) or (n,), ir (m,2): returns (n+m-1, 2)."""
    x = to_stereo(x) if x.ndim == 1 else x
    n = len(x) + len(ir) - 1; nfft = 1 << int(np.ceil(np.log2(n)))
    out = np.zeros((n, 2))
    for c in range(2):
        out[:, c] = np.fft.irfft(np.fft.rfft(x[:, c], nfft) * np.fft.rfft(ir[:, c], nfft), nfft)[:n]
    return out


# ---------------------------------------------------------------- levels and measurement
def db(x):
    return 20 * np.log10(max(float(x), 1e-12))


def peak_norm(x, dbfs=-1.0):
    m = np.abs(x).max()
    return x * (10 ** (dbfs / 20) / m) if m > 0 else x


def envelope(x, ms=1.0):
    m = x if x.ndim == 1 else np.abs(x).max(1)
    m = np.abs(m); w = max(1, int(ms * SR / 1000))
    k = len(m) // w
    return m[:k * w].reshape(k, w).max(1), w / SR


def measure(x):
    """onset / peak / end times and spectral shape, for aligning a sound on a frame and checking a recipe."""
    mono = x if x.ndim == 1 else x.mean(1)
    if len(mono) == 0 or np.abs(mono).max() == 0:
        return {"dur": len(mono) / SR, "onset": 0.0, "peak": 0.0, "end": 0.0}
    e, step = envelope(mono, 1.0)
    pk = e.max(); ip = int(e.argmax())
    above = np.nonzero(e >= pk * 10 ** (-20 / 20))[0]
    onset = float(above[0] * step)
    end40 = ip
    for i in range(len(e) - 1, ip, -1):
        if e[i] >= pk * 10 ** (-40 / 20):
            end40 = i; break
    t20 = ip
    for i in range(ip, len(e)):
        if e[i] < pk * 0.1:
            t20 = i; break
    spec = np.abs(np.fft.rfft(mono * np.hanning(len(mono)))) ** 2
    f = np.fft.rfftfreq(len(mono), 1 / SR)
    tot = spec.sum() + 1e-20
    out = {"dur": round(len(mono) / SR, 4), "onset": round(onset, 4), "peak": round(ip * step, 4),
           "end": round(end40 * step, 4), "attack_ms": round((ip * step - onset) * 1000, 1),
           "t20_ms": round((t20 - ip) * step * 1000, 1),
           "centroid_hz": round(float((f * spec).sum() / tot)), "low150_share": round(float(spec[f < 150].sum() / tot), 3),
           "under2k_db": round(10 * np.log10(spec[f < 2000].sum() / tot + 1e-12), 1),
           "peak_dbfs": round(db(np.abs(x).max()), 1)}
    if x.ndim == 2 and len(x) > 32:
        L, R = x[:, 0], x[:, 1]; c = np.corrcoef(L, R)[0, 1] if L.std() > 0 and R.std() > 0 else 1.0
        out["correlation"] = round(float(c), 2)
    return out


def takes(x, floor_db=-36.0, gap=0.3, min_len=0.02, min_level_db=-20.0):
    """separate takes in one file: stretches above floor_db (relative to the file's peak) split by >= gap s of quiet.
    Stock packs often hold 3-4 takes per file ("swipe various", "menu sounds"); placing the whole file plays them all.
    gap 0.3 s keeps one gesture whole (an arpeggio, a two-tone blip has shorter gaps between its notes).
    Returns [(start_s, end_s), ...]; one entry when the file is a single sound. Takes quieter than min_level_db
    (relative to the loudest) are treated as tails or noise, not takes."""
    mono = x if x.ndim == 1 else np.abs(x).max(1)
    if len(mono) == 0 or np.abs(mono).max() == 0:
        return [(0.0, len(mono) / SR)]
    e, step = envelope(mono, 5.0)
    pk = e.max(); on = e >= pk * 10 ** (floor_db / 20)
    segs, i, n = [], 0, len(e)
    while i < n:
        if not on[i]:
            i += 1; continue
        j = i
        while j < n:
            k = j
            while k < n and not on[k]:
                k += 1
            if k < n and (k - j) * step < gap and k > j:
                j = k; continue
            if k == j:
                j += 1; continue
            break
        while j < n and on[j]:
            j += 1
        segs.append([i, j]); i = j
    segs = [s for s in segs if (s[1] - s[0]) * step >= min_len and e[s[0]:s[1]].max() >= pk * 10 ** (min_level_db / 20)]
    if not segs:
        return [(0.0, len(mono) / SR)]
    out = []
    for a, b in segs:   # pad: 5 ms before the attack, let the tail ring until the next take (at most 0.4 s)
        out.append([max(0.0, a * step - .005), b * step])
    for k in range(len(out)):
        nxt = out[k + 1][0] if k + 1 < len(out) else len(mono) / SR
        out[k][1] = round(min(nxt - .005, out[k][1] + .4, len(mono) / SR), 4); out[k][0] = round(out[k][0], 4)
    return [tuple(t) for t in out]


def decode(path):
    """any audio file -> (n, 2) float at SR, via ffmpeg."""
    import subprocess
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"],
                         capture_output=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2).astype(np.float64)


def write_wav(path, x, sr=SR):
    import wave
    x = to_stereo(x) if x.ndim == 1 else x
    pcm = (np.clip(x, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(sr); w.writeframes(pcm.tobytes())
