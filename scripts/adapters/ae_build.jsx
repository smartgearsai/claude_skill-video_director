/*
  ae_build.jsx - build an After Effects comp from the skill's manifest, save the .aep and queue the render.

  Run on the user's computer (After Effects 2023+, Windows or macOS):
    Windows: "C:\Program Files\Adobe\Adobe After Effects 2026\Support Files\AfterFX.exe" -r "C:\path\ae_build.jsx"
    macOS:   osascript -l JavaScript -e 'Application("Adobe After Effects 2026").doscriptfile("/path/ae_build.jsx")'
  First: Settings > Scripting & Expressions > "Allow Scripts to Write Files and Access Network" ON.
  The script reads ae_manifest.json from ITS OWN folder and writes ae_result.json next to it.
  Render afterwards (or let the queue run):  aerender -project "<aep>" -comp "<name>" -output "<out.mov>"

  ae_manifest.json:
  { "name": "Brand promo", "width": 1920, "height": 1080, "fps": 30, "duration": 15, "aep": "Brand promo.aep",
    "layers": [                                   // bottom to top
      {"file": "picture.mp4", "start": 0},        // footage / the native render
      {"file": "picture_alpha.mov", "start": 0, "name": "Motion overlay"},
      {"file": "music.wav", "start": 0, "audioOnly": true},
      {"text": "Always final.", "start": 12.5, "end": 15, "x": 960, "y": 860, "size": 96, "font": "PlusJakartaSans-ExtraBold", "color": [1,1,1]}
    ],
    "markers": {"cut1": 2.0, "reveal": 4.2},      // window.film.events from render.mjs --events
    "render": {"output": "Brand promo.mov", "template": "High Quality"} }
  Text layers stay editable in AE; the font name is the PostScript name (check it in AE's Character panel).
*/
(function () {
  function readText(f) { f.encoding = "UTF-8"; f.open("r"); var s = f.read(); f.close(); return s; }
  function parse(s) { return (typeof JSON !== "undefined" && JSON.parse) ? JSON.parse(s) : eval("(" + s + ")"); }   // ES3 has no JSON
  function str(v) {
    if (v === null || v === undefined) return "null";
    if (typeof v === "number" || typeof v === "boolean") return String(v);
    if (typeof v === "string") return '"' + v.replace(/\\/g, "\\\\").replace(/"/g, '\\"').replace(/\n/g, "\\n") + '"';
    if (v instanceof Array) { var a = []; for (var i = 0; i < v.length; i++) a.push(str(v[i])); return "[" + a.join(",") + "]"; }
    var o = []; for (var k in v) if (v.hasOwnProperty(k)) o.push(str(k) + ":" + str(v[k])); return "{" + o.join(",") + "}";
  }
  var here = new File($.fileName).parent, result = { ok: false, log: [] };
  function log(m) { result.log.push(m); }
  app.beginSuppressDialogs();
  try {
    var mf = new File(here.fsName + "/ae_manifest.json");
    if (!mf.exists) throw new Error("ae_manifest.json not found next to the script");
    var M = parse(readText(mf));
    app.beginUndoGroup("video-director build");
    var proj = app.project || app.newProject();
    var comp = proj.items.addComp(M.name, M.width, M.height, 1, M.duration, M.fps);
    for (var i = 0; i < M.layers.length; i++) {
      var L = M.layers[i], layer = null;
      if (L.file) {
        var f = new File(here.fsName + "/" + L.file); if (!f.exists) f = new File(L.file);
        if (!f.exists) { log("missing file: " + L.file); continue; }
        var item = proj.importFile(new ImportOptions(f));
        layer = comp.layers.add(item);
        layer.startTime = L.start || 0;
        if (L.name) layer.name = L.name;
        if (L.audioOnly && layer.hasVideo) layer.enabled = false;
      } else if (L.text) {
        layer = comp.layers.addText(L.text);
        var td = layer.property("Source Text").value;
        if (L.size) td.fontSize = L.size; if (L.font) td.font = L.font; if (L.color) td.fillColor = L.color;
        td.justification = ParagraphJustification.CENTER_JUSTIFY;
        layer.property("Source Text").setValue(td);
        layer.property("Position").setValue([L.x || M.width / 2, L.y || M.height / 2]);
        layer.startTime = 0; layer.inPoint = L.start || 0; layer.outPoint = L.end || M.duration;
        // a soft rise-in so the layer isn't a hard pop; edit freely in AE
        var op = layer.property("Opacity"), t0 = layer.inPoint;
        op.setValueAtTime(t0, 0); op.setValueAtTime(t0 + 0.3, 100);
      }
      if (layer) layer.moveToBeginning();
    }
    if (M.markers) for (var k in M.markers) if (M.markers.hasOwnProperty(k)) comp.markerProperty.setValueAtTime(Number(M.markers[k]), new MarkerValue(k));
    var aep = new File(here.fsName + "/" + (M.aep || (M.name + ".aep")));
    proj.save(aep); result.aep = aep.fsName;
    if (M.render) {
      var rq = proj.renderQueue.items.add(comp), om = rq.outputModule(1);
      try { if (M.render.template) om.applyTemplate(M.render.template); } catch (e) { log("output template not found: " + M.render.template); }
      om.file = new File(here.fsName + "/" + (M.render.output || (M.name + ".mov")));
      proj.save(aep); result.queued = om.file.fsName;
    }
    app.endUndoGroup(); result.ok = true; result.comp = comp.name;
  } catch (err) { result.error = String(err); }
  app.endSuppressDialogs(false);
  var out = new File(here.fsName + "/ae_result.json"); out.encoding = "UTF-8"; out.open("w"); out.write(str(result)); out.close();
})();
