"""Build the HyperFrames composition (index.html) for the Flood OS curriculum video.

Inputs:  script.json, assets/vo/<scene>.wav (narration), assets/renders/*.png + anchors_extra.json
Output:  index.html, timing.json

Scene length follows the narration: lead-in + voice + tail. Re-run after swapping
in new voice files (e.g. ElevenLabs) and the cut re-times itself.
"""
import html
import json
import os
import re
import wave

HERE = os.path.dirname(os.path.abspath(__file__))
LEAD, TAIL, XFADE = 0.6, 1.2, 0.6
MIN_DUR = {"s11_close": 7.5}

script = json.load(open(os.path.join(HERE, "script.json")))
anchors = json.load(open(os.path.join(HERE, "assets", "renders", "anchors_extra.json")))
E = html.escape


def vo_file(sid):
    for ext in ("mp3", "scratch.mp3", "wav"):  # ElevenLabs first, then the scratch voice
        p = os.path.join("assets", "vo", f"{sid}.{ext}")
        if os.path.exists(os.path.join(HERE, p)):
            return p
    raise SystemExit(f"missing narration for {sid}")


def audio_len(path):
    full = os.path.join(HERE, path)
    if path.endswith(".wav"):
        with wave.open(full) as w:
            return w.getnframes() / w.getframerate()
    import subprocess
    out = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                   "-of", "csv=p=0", full])
    return float(out)


_cues = os.path.join(HERE, "assets", "vo", "cues.json")
CUES = json.load(open(_cues)) if os.path.exists(_cues) else {}
exact = {}  # phrase -> fraction of narration, for the scene being built


def cue(vo, phrase, after=0):
    """Time (fraction of narration) at which `phrase` is spoken: exact if known, else estimated."""
    if phrase.lower() in exact:
        return exact[phrase.lower()], after
    low = vo.lower()
    for p in [phrase.lower()] + phrase.lower().split():
        i = low.find(p.strip(".,"), after)
        if i >= 0:
            return i / len(low), i + 1
    return None, after


# ------------------------------------------------------------ timing
t = 0.0
timing = []
for s in script["scenes"]:
    vf = vo_file(s["id"])
    vlen = audio_len(vf)
    dur = max(LEAD + vlen + TAIL, MIN_DUR.get(s["id"], 0))
    timing.append({"id": s["id"], "start": round(t, 3), "dur": round(dur, 3), "vo": vf, "vo_len": round(vlen, 3)})
    t += dur
TOTAL = round(t, 3)
json.dump({"total": TOTAL, "lead": LEAD, "scenes": timing}, open(os.path.join(HERE, "timing.json"), "w"), indent=1)

# ------------------------------------------------------------ markup + motion
scenes_html, audio_html, motion = [], [], []


def at(T, frac, vlen, fallback):
    return round(T + LEAD + frac * vlen - 0.15, 3) if frac is not None else round(fallback, 3)


def pill(cls, x, y, text, align="center", num=None):
    tx = {"center": "-50%", "left": "0", "right": "-100%"}[align]
    n = f'<b>{E(num)}</b>' if num else ""
    return (f'<div class="{cls}" style="left:{x}px;top:{y}px;--tx:{tx}">'
            f'<span class="pill">{n}{E(text)}</span></div>')


for i, (s, tm) in enumerate(zip(script["scenes"], timing)):
    sid, T, D, vlen, vo = s["id"], tm["start"], tm["dur"], tm["vo_len"], s["vo"]
    # measured word times only fit the exact clip they came from; otherwise fall back to estimates
    c = CUES.get(sid)
    exact = {k: v / vlen for k, v in c["at"].items()} if c and abs(c["len"] - vlen) < 0.01 else {}
    img = s.get("image", sid)
    layout = "top" if sid == "s10_outcomes" else "left"
    col_w = {"s10_outcomes": 1300, "s03_stack": 520, "s05_filter": 640, "s07_skill": 640, "s09_steps": 600}.get(sid, 720)
    parts = []
    parts.append(f'<img class="bg" src="assets/renders/{img}.png" alt="">')
    parts.append(f'<div class="shade {layout}"></div>')

    txt = [f'<div class="kicker"><i></i>{E(s["kicker"])}</div>']
    big = " hero" if sid in ("s01_hero",) else ""
    txt.append(f'<h1 class="headline{big}">{E(s["headline"])}</h1>')
    if "sub" in s:
        txt.append(f'<p class="sub">{E(s["sub"])}</p>')
    pos = 0
    items = s.get("bullets") or (s.get("rings") if sid == "s05_filter" else None)
    cues = []
    if items:
        lis = []
        for k, b in enumerate(items):
            f, pos = cue(vo, b, pos)
            cues.append(at(T, f, vlen, T + 2.0 + k * 0.9))
            num = f'<em>{k + 1}</em>' if sid == "s05_filter" else '<em class="tick"></em>'
            lis.append(f'<li id="{sid}-b{k}">{num}{E(b)}</li>')
        txt.append(f'<ul class="list">{"".join(lis)}</ul>')
    if "example" in s:
        txt.append(f'<p class="example" id="{sid}-ex"><span>Example</span>{E(s["example"])}</p>')
    if "punch" in s:
        txt.append(f'<p class="punch" id="{sid}-punch">{E(s["punch"])}</p>')
    if "url" in s:
        txt.append(f'<p class="url" id="{sid}-url">{E(s["url"])}</p>')
    parts.append(f'<div class="copy {layout}" style="width:{col_w}px">{"".join(txt)}</div>')

    # module tracker
    if sid in ("s04_file", "s05_filter", "s06_workflow", "s07_skill", "s08_registry"):
        active = ["s04_file", "s05_filter", "s06_workflow", "s07_skill", "s08_registry"].index(sid)
        dots = "".join(f'<span class="{"on" if k == active else ""}">0{k + 1}</span>' for k in range(5))
        parts.append(f'<div class="tracker">Module {dots}</div>')

    # labels pinned to the 3D renders
    labels = []  # (html, time)
    A = anchors.get(sid, {})
    if sid == "s03_stack":
        for k, name in enumerate(s["layers"]):
            x, y = A[f"L{k + 1}"]
            labels.append((pill("lbl", x - 40, y, name, "right", f"0{k + 1}"), T + 1.6 + k * 0.45))
            labels.append((f'<div class="dot" style="left:{x}px;top:{y}px"></div>', T + 1.6 + k * 0.45))
    elif sid == "s05_filter":
        for k in range(4):
            x, y = A[f"R{k + 1}"]
            labels.append((f'<div class="num" style="left:{x}px;top:{y}px">{k + 1}</div>', cues[k]))
    elif sid == "s06_workflow":
        p = 0
        for k, name in enumerate(s["nodes"]):
            x, y = A[f"N{k + 1}"]
            f, p = cue(vo, name, p)
            labels.append((pill("lbl", x, y - 64, name, "center", f"0{k + 1}"), at(T, f, vlen, T + 2 + k * 0.5)))
    elif sid == "s07_skill":
        cx, cy = A["C"]
        p = 0
        for k, name in enumerate(s["beads"]):
            x, y = A[f"B{k + 1}"]
            dx, dy = x - cx, y - cy
            n = (dx * dx + dy * dy) ** 0.5 or 1
            lx, ly = x + dx / n * 78, y + dy / n * 62
            align = "left" if dx / n > 0.35 else ("right" if dx / n < -0.35 else "center")
            if name == "Test cases":  # too wide to sit beside its bead without leaving the frame
                lx, ly, align = x, y + 104, "center"
            f, p = cue(vo, name, p)
            labels.append((pill("lbl", round(lx), round(ly), name, align, f"0{k + 1}"), at(T, f, vlen, T + 2 + k * 0.5)))
    elif sid == "s09_steps":
        for k, (name, c) in enumerate(zip(s["steps"], ["watch me", "build your", "test it", "log the"])):
            x, y = A[f"S{k + 1}"]
            f, _ = cue(vo, c)
            labels.append((pill("lbl", x, y - 46, name, "center", f"0{k + 1}"), at(T, f, vlen, T + 2 + k * 0.6)))
    elif sid == "s10_outcomes":
        for k, (name, c) in enumerate(zip(s["items"], ["operating file", "automated workflow", "tested skill", "a log"])):
            x, y = A[f"P{k + 1}"]
            f, _ = cue(vo, c)
            labels.append((pill("lbl wrap", x, y + 58, name, "center"), at(T, f, vlen, T + 2 + k * 0.6)))

    lab_ids = []
    for k, (h, when) in enumerate(labels):
        lid = f"{sid}-l{k}"
        h = h.replace('<div class="', f'<div id="{lid}" class="', 1)
        parts.append(h)
        lab_ids.append((lid, when))

    z = i + 1
    scenes_html.append(
        f'<section id="{sid}" class="scene clip" style="z-index:{z}" data-start="{T}" '
        f'data-duration="{round(D + (XFADE if i < len(timing) - 1 else 0), 3)}" data-track-index="0">{"".join(parts)}</section>')
    audio_html.append(
        f'<audio id="vo-{sid}" src="{tm["vo"]}" data-start="{round(T + LEAD, 3)}" '
        f'data-duration="{round(vlen + 0.05, 3)}" data-track-index="1" data-volume="1"></audio>')

    # ---- motion for this scene
    q = f"#{sid}"
    if i == 0:
        motion.append(f'tl.fromTo("{q}", {{opacity:0}}, {{opacity:1, duration:1.0, ease:"power1.out"}}, {T});')
    else:
        motion.append(f'tl.fromTo("{q}", {{opacity:0}}, {{opacity:1, duration:{XFADE}, ease:"power1.inOut"}}, {T});')
    motion.append(f'tl.fromTo("{q} .bg", {{scale:1.07}}, {{scale:1.0, duration:{round(D + XFADE, 3)}, ease:"sine.out"}}, {T});')
    motion.append(f'tl.from("{q} .kicker", {{opacity:0, x:-24, duration:0.7, ease:"power3.out"}}, {T + 0.35});')
    motion.append(f'tl.from("{q} .kicker i", {{scaleX:0, duration:0.7, ease:"power3.out"}}, {T + 0.35});')
    motion.append(f'tl.from("{q} .headline", {{opacity:0, y:36, duration:0.9, ease:"power3.out"}}, {T + 0.55});')
    if "sub" in s:
        motion.append(f'tl.from("{q} .sub", {{opacity:0, y:20, duration:0.8, ease:"power2.out"}}, {T + 1.1});')
    for k, c in enumerate(cues):
        motion.append(f'tl.from("#{sid}-b{k}", {{opacity:0, x:-18, duration:0.55, ease:"power2.out"}}, {c});')
    if "example" in s:
        f, _ = cue(vo, "a form")
        motion.append(f'tl.from("#{sid}-ex", {{opacity:0, y:16, duration:0.6, ease:"power2.out"}}, {at(T, f, vlen, T + D - 5)});')
    if "punch" in s:
        f, _ = cue(vo, {"s02_scattered": "infrastructure", "s04_file": "one file", "s05_filter": "it gets cut",
                        "s07_skill": "built once", "s08_registry": "the system gets", "s09_steps": "one lesson", "s11_close": "run it every day"}.get(sid, s["punch"]))
        motion.append(f'tl.from("#{sid}-punch", {{opacity:0, y:18, duration:0.7, ease:"power3.out"}}, {at(T, f, vlen, T + D - 3.5)});')
    if "url" in s:
        motion.append(f'tl.from("#{sid}-url", {{opacity:0, duration:0.8}}, {T + 2.2});')
    if sid in ("s04_file", "s05_filter", "s06_workflow", "s07_skill", "s08_registry"):
        motion.append(f'tl.from("{q} .tracker", {{opacity:0, y:-12, duration:0.6, ease:"power2.out"}}, {T + 0.4});')
    for lid, when in lab_ids:
        motion.append(f'tl.from("#{lid}", {{opacity:0, scale:0.85, duration:0.45, ease:"back.out(1.8)"}}, {when});')

# final fade to black
motion.append(f'tl.to("#fade", {{opacity:1, duration:1.0, ease:"power1.in"}}, {round(TOTAL - 1.0, 3)});')
footer_start = timing[1]["start"]
footer_end = timing[-1]["start"]
motion.append(f'tl.fromTo("#brandbar", {{opacity:0}}, {{opacity:1, duration:0.8}}, {footer_start});')

CSS = open(os.path.join(HERE, "styles.css")).read()

doc = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=1920, height=1080" />
<title>{E(script['title'])}</title>
<script src="assets/vendor/gsap.min.js"></script>
<style>
{CSS}
</style>
</head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{TOTAL}" data-width="1920" data-height="1080">
{chr(10).join(scenes_html)}
<div id="brandbar" class="clip" data-start="{footer_start}" data-duration="{round(footer_end - footer_start + XFADE, 3)}" data-track-index="2"><span>Flood International</span><span>Flood OS · Curriculum</span></div>
<div id="fade" class="clip" data-start="0" data-duration="{TOTAL}" data-track-index="3"></div>
{chr(10).join(audio_html)}
</div>
<script>
window.__timelines = window.__timelines || {{}};
const tl = gsap.timeline({{ paused: true }});
{chr(10).join(motion)}
window.__timelines["main"] = tl;
tl.seek(0);
</script>
</body>
</html>
"""
open(os.path.join(HERE, "index.html"), "w").write(doc)
print(f"index.html written · {len(timing)} scenes · {TOTAL}s")
for tm in timing:
    print(f"  {tm['id']:<14} start {tm['start']:>7.2f}  dur {tm['dur']:>5.2f}  vo {tm['vo_len']:>5.2f}")
