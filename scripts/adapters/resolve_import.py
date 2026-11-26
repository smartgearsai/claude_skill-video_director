#!/usr/bin/env python3
"""
resolve_import.py - build (and optionally render) a DaVinci Resolve timeline from the skill's hand-off files.

Runs on the user's computer with DaVinci Resolve STUDIO open (external scripting is Studio-only; since 21.1 the free
version can't run Python scripts at all). With the free version, import the .xml by hand: File > Import > Timeline.

usage:
  python3 resolve_import.py --xml "handoff/My cut.xml" --project "Brand promo" [--fps 30] [--size 1080x1920]
                            [--media clip1.mp4 clip2.mp4 overlay_alpha.mov] [--events events.json]
                            [--render out_dir --name final] [--preset "YouTube - 1080p"]

Setup (once):
  macOS:   export RESOLVE_SCRIPT_API="/Library/Application Support/Blackmagic Design/DaVinci Resolve/Developer/Scripting"
           export RESOLVE_SCRIPT_LIB="/Applications/DaVinci Resolve/DaVinci Resolve.app/Contents/Libraries/Fusion/fusionscript.so"
  Windows: set RESOLVE_SCRIPT_API=%PROGRAMDATA%\\Blackmagic Design\\DaVinci Resolve\\Support\\Developer\\Scripting
           set RESOLVE_SCRIPT_LIB=C:\\Program Files\\Blackmagic Design\\DaVinci Resolve\\fusionscript.dll
  Linux:   RESOLVE_SCRIPT_API=/opt/resolve/Developer/Scripting  RESOLVE_SCRIPT_LIB=/opt/resolve/libs/Fusion/fusionscript.so
  then PYTHONPATH must include "$RESOLVE_SCRIPT_API/Modules". In Resolve: Preferences > System > General >
  External scripting using = Local. Python 3.10-3.12 is the safe range.
Known traps: a reused timeline name makes ImportTimelineFromFile return None (this script makes names unique);
set the frame rate BEFORE the first timeline exists; one Resolve per machine.
"""
import argparse, json, os, sys, time


def connect():
    api = os.environ.get("RESOLVE_SCRIPT_API")
    if api: sys.path.append(os.path.join(api, "Modules"))
    try:
        import DaVinciResolveScript as dvr
    except ImportError:
        sys.exit("Can't import DaVinciResolveScript. Set RESOLVE_SCRIPT_API / RESOLVE_SCRIPT_LIB / PYTHONPATH (see the top of this file).")
    r = dvr.scriptapp("Resolve")
    if not r: sys.exit("Resolve didn't answer. Open DaVinci Resolve Studio and set External scripting to Local (Preferences > System > General).")
    return r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--xml", required=True); ap.add_argument("--project", required=True)
    ap.add_argument("--fps", type=float, default=30); ap.add_argument("--size", default=None)
    ap.add_argument("--media", nargs="*", default=[]); ap.add_argument("--events")
    ap.add_argument("--render"); ap.add_argument("--name", default="final"); ap.add_argument("--preset")
    a = ap.parse_args()
    resolve = connect(); pm = resolve.GetProjectManager()
    proj = pm.LoadProject(a.project) or pm.CreateProject(a.project)
    if not proj: sys.exit(f"Couldn't create or open project '{a.project}' (is another project with unsaved changes open?)")
    if not proj.GetTimelineCount():   # frame rate can only be set before the first timeline
        proj.SetSetting("timelineFrameRate", str(int(a.fps)) if a.fps == int(a.fps) else str(a.fps))
    if a.size:
        w, h = a.size.lower().split("x"); proj.SetSetting("timelineResolutionWidth", w); proj.SetSetting("timelineResolutionHeight", h)
    mp = proj.GetMediaPool()
    if a.media:
        items = mp.ImportMedia([os.path.abspath(m) for m in a.media]) or []
        print(f"imported {len(items)} media items")
    name = f"{os.path.splitext(os.path.basename(a.xml))[0]} {time.strftime('%H%M%S')}"
    tl = mp.ImportTimelineFromFile(os.path.abspath(a.xml), {"timelineName": name, "importSourceClips": True})
    if not tl: sys.exit("ImportTimelineFromFile returned None: check the media paths inside the XML, or that the name isn't taken.")
    proj.SetCurrentTimeline(tl)
    print(f"timeline '{tl.GetName()}': {tl.GetTrackCount('video')} video / {tl.GetTrackCount('audio')} audio tracks")
    if a.events:
        ev = json.load(open(a.events)); fps = float(proj.GetSetting("timelineFrameRate") or a.fps)
        for k, t in ev.items():
            try: tl.AddMarker(int(round(float(t) * fps)), "Blue", k, "video-director beat", 1)
            except Exception: pass
        print(f"added {len(ev)} beat markers")
    if a.render:
        os.makedirs(a.render, exist_ok=True)
        if a.preset and not proj.LoadRenderPreset(a.preset): print(f"render preset '{a.preset}' not found; using H.264 MP4")
        if not a.preset: proj.SetCurrentRenderFormatAndCodec("mp4", "H264")
        proj.SetRenderSettings({"SelectAllFrames": True, "TargetDir": os.path.abspath(a.render), "CustomName": a.name})
        job = proj.AddRenderJob()
        if not job: sys.exit("AddRenderJob failed (check the render settings in the Deliver page).")
        proj.StartRendering(job); print("rendering", end="", flush=True)
        while proj.IsRenderingInProgress(): print(".", end="", flush=True); time.sleep(2)
        st = proj.GetRenderJobStatus(job); print("\n", st)
    pm.SaveProject(); print("saved project", a.project)


if __name__ == "__main__":
    main()
