#!/usr/bin/env python3
"""
export_timeline.py - hand an approved cut to a human editor or another tool.

usage:
  python3 export_timeline.py edl.json --name "My cut" --outdir handoff/ [--size 1080x1920] [--fps 30] [--overlay overlay_alpha.mov]

writes:
  <name>.xml   FCP7 XML (xmeml v5)  - best for DaVinci Resolve (File > Import > Timeline) and Premiere Pro (File > Import)
  <name>.edl   CMX 3600, 1 video track - the universal fallback (Avid, Resolve, Premiere, older tools)
  <name>.otio  OpenTimelineIO, only if `pip install opentimelineio` is available
The cut is the master: these files reference the ORIGINAL media by absolute path, so keep the files where they are
(or relink in the editor). Crops/reframes and captions are not in these files: either render them (render_edit.py)
or apply them in the editor. An --overlay (transparent .mov from render.mjs --alpha) goes on video track 2 from 0.
"""
import argparse, json, os, subprocess
from xml.sax.saxutils import escape


def probe(p):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type,width,height", "-of", "json", p], capture_output=True, text=True).stdout
    d = json.loads(out); v = next((s for s in d.get("streams", []) if s.get("codec_type") == "video"), {})
    return float(d["format"]["duration"]), v.get("width", 1920), v.get("height", 1080), any(s.get("codec_type") == "audio" for s in d.get("streams", []))


def tc(fr, fps):
    f = int(round(fps)); return f"{fr // (3600 * f):02d}:{fr // (60 * f) % 60:02d}:{fr // f % 60:02d}:{fr % f:02d}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("edl"); ap.add_argument("--name", default="video-director cut"); ap.add_argument("--outdir", default=".")
    ap.add_argument("--size", default=None); ap.add_argument("--fps", type=float, default=None); ap.add_argument("--overlay")
    a = ap.parse_args()
    edl = json.load(open(a.edl, encoding="utf-8")); fps = a.fps or float(edl.get("fps", 30)); tb = int(round(fps))
    os.makedirs(a.outdir, exist_ok=True); base = os.path.join(a.outdir, a.name)
    files = {}
    for sg in edl["segments"]:
        src = os.path.abspath(sg.get("src") or edl["source"])
        if src not in files: files[src] = (f"file-{len(files) + 1}",) + probe(src)
    first_src = next(iter(files))
    SW, SH = (map(int, a.size.lower().split("x")) if a.size else (files[first_src][2], files[first_src][3]))
    rate = f"<rate><timebase>{tb}</timebase><ntsc>FALSE</ntsc></rate>"

    # ---- EDL (CMX 3600) ----
    rec = 3600 * tb; lines = [f"TITLE: {a.name}", "FCM: NON-DROP FRAME", ""]
    for i, sg in enumerate(edl["segments"], 1):
        src = os.path.abspath(sg.get("src") or edl["source"]); fi, fo = round(sg["in"] * fps), round(sg["out"] * fps); n = fo - fi
        lines += [f"{i:03d}  AX       AA/V  C        {tc(fi, fps)} {tc(fo, fps)} {tc(rec, fps)} {tc(rec + n, fps)}", f"* FROM CLIP NAME: {os.path.basename(src)}", ""]
        rec += n
    open(base + ".edl", "w").write("\n".join(lines))
    total = rec - 3600 * tb

    # ---- FCP7 XML ----
    seen = set()
    def file_el(src):
        fid, D, w, h, aud = files[src]
        if fid in seen: return f'<file id="{fid}"/>'
        seen.add(fid)
        url = "file://" + ("/" if not src.startswith("/") else "") + src.replace("\\", "/").replace(" ", "%20")
        return (f'<file id="{fid}"><name>{escape(os.path.basename(src))}</name><pathurl>{escape(url)}</pathurl>{rate}<duration>{round(D * fps)}</duration>'
                f'<media><video><samplecharacteristics><width>{w}</width><height>{h}</height></samplecharacteristics></video>'
                + ('<audio><channelcount>2</channelcount></audio>' if aud else '') + '</media></file>')
    vclips, aclips, t = [], [], 0
    for i, sg in enumerate(edl["segments"], 1):
        src = os.path.abspath(sg.get("src") or edl["source"]); fi, fo = round(sg["in"] * fps), round(sg["out"] * fps); n = fo - fi
        D = round(files[src][1] * fps); nm = escape(os.path.basename(src))
        common = f"<name>{nm}</name><enabled>TRUE</enabled><duration>{D}</duration>{rate}<start>{t}</start><end>{t + n}</end><in>{fi}</in><out>{fo}</out>"
        vclips.append(f'<clipitem id="v{i}">{common}{file_el(src)}</clipitem>')
        if files[src][4]:
            aclips.append(f'<clipitem id="a{i}">{common}<file id="{files[src][0]}"/><sourcetrack><mediatype>audio</mediatype><trackindex>1</trackindex></sourcetrack></clipitem>')
        t += n
    v2 = ""
    if a.overlay:
        ov = os.path.abspath(a.overlay); files[ov] = ("file-ov",) + probe(ov); od = min(round(files[ov][1] * fps), total)
        v2 = f'<track><clipitem id="ov1"><name>{escape(os.path.basename(ov))}</name><enabled>TRUE</enabled><duration>{round(files[ov][1] * fps)}</duration>{rate}<start>0</start><end>{od}</end><in>0</in><out>{od}</out>{file_el(ov)}</clipitem></track>'
    xml = ('<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE xmeml>\n<xmeml version="5"><sequence id="seq-1">'
           f'<name>{escape(a.name)}</name><duration>{total}</duration>{rate}'
           f'<timecode>{rate}<string>01:00:00:00</string><frame>{3600 * tb}</frame><displayformat>NDF</displayformat></timecode>'
           f'<media><video><format><samplecharacteristics>{rate}<width>{SW}</width><height>{SH}</height><pixelaspectratio>square</pixelaspectratio></samplecharacteristics></format>'
           f'<track>{"".join(vclips)}</track>{v2}</video>'
           f'<audio><track>{"".join(aclips)}</track></audio></media></sequence></xmeml>\n')
    open(base + ".xml", "w", encoding="utf-8").write(xml)
    made = [base + ".xml", base + ".edl"]
    try:
        import opentimelineio as otio
        tl = otio.schema.Timeline(name=a.name); tr = otio.schema.Track(name="V1"); tl.tracks.append(tr)
        for sg in edl["segments"]:
            src = os.path.abspath(sg.get("src") or edl["source"])
            tr.append(otio.schema.Clip(name=os.path.basename(src), media_reference=otio.schema.ExternalReference(target_url="file://" + src),
                                       source_range=otio.opentime.TimeRange(otio.opentime.RationalTime(round(sg["in"] * fps), fps), otio.opentime.RationalTime(round((sg["out"] - sg["in"]) * fps), fps))))
        otio.adapters.write_to_file(tl, base + ".otio"); made.append(base + ".otio")
    except Exception:
        pass
    print(f"export_timeline: {len(edl['segments'])} clips, {total / fps:.2f} s at {fps:g} fps, sequence {SW}x{SH} -> " + ", ".join(made))


if __name__ == "__main__":
    main()
