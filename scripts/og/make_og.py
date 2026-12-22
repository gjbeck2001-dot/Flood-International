#!/usr/bin/env python3
"""Builds the 1200x630 share images (assets/og-*.png) with headless Chrome. No prices, ever.
Run from flood-site/: python3 scripts/og/make_og.py"""
import html, subprocess, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
CARDS = {
    "og-home":    ("AI front desk for service shops", "Missed the call?", "Keep the job.", "A text back that books the job or brings it to you"),
    "og-systems": ("Follow-up systems", "Stop doing the follow\u2011up", "by hand.", "Built inside the platform you already pay for"),
    "og-ai":      ("AI for your team", "Put AI to work on the jobs", "your team repeats.", "A three-week sprint in the tools you already use"),
    "og-content": ("Monthly content", "We film your business.", "Every month.", "Short videos and photos from one shoot a month"),
}
TPL = """<!DOCTYPE html><html><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Playfair+Display:ital,wght@0,400;1,400&family=DM+Sans:wght@400;500&display=block" rel="stylesheet">
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:1200px;height:630px;overflow:hidden}}
body{{background:#1A1410;color:#F5F0E8;font-family:"DM Sans",sans-serif;padding:72px 84px;position:relative}}
body::before{{content:"";position:absolute;inset:0;background:radial-gradient(ellipse 70% 60% at 85% 15%,rgba(196,146,42,.22),transparent 70%)}}
.in{{position:relative;height:100%;display:flex;flex-direction:column}}
.mark{{font-family:"Playfair Display",serif;font-size:30px}} .mark i{{color:#C4922A}}
.eb{{margin-top:56px;font-size:20px;letter-spacing:.18em;text-transform:uppercase;color:#A38B6B}}
h1{{font-family:"Playfair Display",serif;font-weight:400;font-size:74px;line-height:1.05;letter-spacing:-.015em;margin-top:18px;max-width:17ch}}
h1 em{{color:#C4922A;white-space:nowrap}}
.sub{{margin-top:auto;display:flex;justify-content:space-between;align-items:center;font-size:24px;color:rgba(245,240,232,.8);border-top:1px solid rgba(245,240,232,.2);padding-top:26px}}
.cta{{color:#1A1410;background:#C4922A;padding:14px 22px;font-weight:500;font-size:22px}}
</style></head><body><div class="in">
<div class="mark">Flood <i>International</i></div>
<div class="eb">{eb}</div>
<h1>{h1} <em>{em}</em></h1>
<div class="sub"><span>{sub}</span><span class="cta">Book a 15-minute call</span></div>
</div></body></html>"""
for name, (eb, h1, em, sub) in CARDS.items():
    with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False) as f:
        f.write(TPL.format(eb=html.escape(eb), h1=html.escape(h1), em=html.escape(em), sub=html.escape(sub)))
    out = ROOT / "assets" / f"{name}.png"
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=1",
                    "--window-size=1200,630", "--virtual-time-budget=4000", f"--screenshot={out}", f"file://{f.name}"],
                   check=True, capture_output=True)
    print(out.name, out.stat().st_size)
