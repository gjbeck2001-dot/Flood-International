#!/usr/bin/env python3
"""Flood International site audit: one check per row of the 2026-12-17 audit.

Run:   python3 scripts/site_audit.py          (local files)
       python3 scripts/site_audit.py --live   (also fetches www.floodinternational.com)
Status: PASS / FAIL / NICK (only Nick can close it). Exit 1 if any FAIL.

PREDICTIONS on main a038d2c + the form branch, before any fix (Karpathy: predict first):
  A2 systems-vs-SOW     FAIL  ("optional monthly support", "About 6 weeks from", short exclusions, no pilot)
  A3 ai-exclusions      FAIL  (only "savings or revenue")
  A5 no-promises        FAIL  (content.html "within a minute", "More booked jobs", ROI line; form "one business day")
  A6 no-prices-lead     PASS  (text has no $) -- share-image part is D5
  A7 old-pages          FAIL  (no redirects, sitemap lists /business /creative /apply)
  B3 inquiry-form       PASS  (branch merged: form + api present)
  B5 no-25-minute       FAIL  (content, start, 404, api/apply.js, api/gap-audit.js; business/creative/apply are redirected so ignored)
  C4 form-api           FAIL  (await Promise.all over channels; no waitUntil)
  D2 tap-targets-css    FAIL  (footer a has no min-height)
  D3 contrast           FAIL  (taupe 4.07:1 / 3.95:1; input border 2.14:1)
  D5 share-images       FAIL  (all pages use og-home.png = old $1,500 image)
  D5b legal-meta        FAIL  (privacy/terms/cookies lack description + canonical)
  D6 legal-accuracy     FAIL  (search box, Legal/Finance Assistant, booking links open, ownership clause)
  E2/E3 lead-handling   FAIL  (no "Reply by", no FIELD OS line in api/inquiry.js)
  NICK rows: vercel plan, attorney review (G-LEGAL), LLC standing
"""
import hashlib, html, json, re, subprocess, sys, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIVE = "https://www.floodinternational.com"
LEAD = ["index.html", "systems.html", "ai.html"]
SERVED = LEAD + ["content.html", "start.html", "404.html", "privacy.html", "terms.html", "cookies.html"]
OLD_PAGES = ["business", "creative", "apply"]
OLD_OG_SHA_PREFIX = "47bf9d03"
results = []


def rd(name):
    return (ROOT / name).read_text(encoding="utf-8")


def text(s):
    s = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", s, flags=re.S | re.I)
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s)))


def where(name, needle, flags=re.I):
    for i, line in enumerate(rd(name).split("\n"), 1):
        if re.search(needle, line, flags):
            return f"{name}:{i}"
    return None


def row(rid, name, status, evidence):
    results.append((rid, name, status, evidence))


# ---------- A: offer match ----------
def a2_systems():
    t = text(rd("systems.html"))
    need = {
        "support after 30 days of fixes": r"starts after the 30 days of fixes",
        "6 weeks stated as duration": r"build runs about 6 weeks",
        "SOW exclusion: custom software/data migration": r"custom software",
        "SOW exclusion: 5th workflow": r"5th workflow",
        "SOW exclusion: personal or customer data": r"customer data",
        "SOW exclusion: productivity": r"productivity",
        "free pilot line (CURRENT PLAN L25)": r"free 3-week pilot",
    }
    bad = {"'optional monthly support'": r"optional monthly support", "'About 6 weeks from'": r"About 6 weeks from"}
    miss = [k for k, p in need.items() if not re.search(p, t, re.I)]
    hit = [k for k, p in bad.items() if re.search(p, t, re.I)]
    row("A2", "/systems matches SOW", "FAIL" if miss or hit else "PASS",
        ("missing: " + "; ".join(miss) if miss else "") + (" present: " + "; ".join(hit) if hit else "") or "all SOW phrases present")


def a3_ai():
    t = text(rd("ai.html"))
    need = {"5x guarantee": r"5x", "one workflow": r"one workflow in the sprint", "20 hours cap": r"past 20 sprint hours",
            "integrations": r"new integrations", "custom software": r"custom software",
            "subscription fees": r"subscription fees", "personal/regulated data": r"regulated"}
    miss = [k for k, p in need.items() if not re.search(p, t, re.I)]
    row("A3", "/ai has the 7 one-pager exclusions", "FAIL" if miss else "PASS",
        "missing: " + "; ".join(miss) if miss else "7/7 present")


PROMISES = [r"within a minute", r"inside a minute", r"more booked jobs", r"one business day", r"within 1 business day",
            r"can return at", r"\b5x\b(?! guarantee)"]


def a5_promises():
    hits = []
    for f in SERVED + ["assets/inquiry.js"]:
        for p in PROMISES[:-1]:
            w = where(f, p)
            if w:
                hits.append(f"{w} '{p}'")
    row("A5", "no result or response-time promises", "FAIL" if hits else "PASS",
        "; ".join(hits) if hits else f"none in {len(SERVED)+1} served files")


def a6_prices():
    hits = [f"{f}: {m}" for f in LEAD for m in re.findall(r"\$\s?\d[\d,]*", text(rd(f)) + rd(f))]
    row("A6", "no prices on /, /systems, /ai (text + JSON-LD)", "FAIL" if hits else "PASS",
        "; ".join(sorted(set(hits))) if hits else "no $ amounts")


def a7_old_pages():
    vj = json.loads(rd("vercel.json"))
    reds = {r.get("source"): r for r in vj.get("redirects", [])}
    sm = rd("sitemap.xml")
    probs = []
    for p in OLD_PAGES:
        r = reds.get("/" + p)
        if not r or r.get("destination") != "/content" or not r.get("permanent"):
            probs.append(f"no permanent redirect /{p} -> /content")
        if re.search(rf"floodinternational\.com/{p}<", sm):
            probs.append(f"sitemap lists /{p}")
    row("A7", "old pages redirect to /content, out of sitemap", "FAIL" if probs else "PASS",
        "; ".join(probs) if probs else "3 redirects, sitemap clean")


# ---------- B: booking and inquiry ----------
def b3_form():
    probs = []
    for f in LEAD:
        s = rd(f)
        if 'action="/api/inquiry"' not in s:
            probs.append(f"{f}: no form")
        if 'class="hp"' not in s:
            probs.append(f"{f}: no honeypot")
        if "/assets/inquiry.js" not in s:
            probs.append(f"{f}: no script")
    for f in ["api/inquiry.js", "assets/inquiry.js"]:
        if not (ROOT / f).exists():
            probs.append(f"{f} missing")
    row("B3", "inquiry form on /, /systems, /ai", "FAIL" if probs else "PASS", "; ".join(probs) or "form, honeypot, script, api present")


def b5_25min():
    hits = []
    for f in SERVED + ["api/apply.js", "api/gap-audit.js", "api/inquiry.js", "assets/inquiry.js"]:
        for i, line in enumerate(rd(f).split("\n"), 1):
            if re.search(r"25-minute|25 minute|25 min\b", line, re.I):
                hits.append(f"{f}:{i}")
    row("B5", "no links or wording for the retired 25-minute call", "FAIL" if hits else "PASS",
        ", ".join(hits) if hits else "0 references")


def b4_buttons():
    probs = []
    for f in LEAD + ["content.html", "start.html", "404.html"]:
        for u in re.findall(r"https://calendly\.com/[^\"'?& ]+", rd(f)):
            if u != "https://calendly.com/king-floodinternational/15-minute-fit-call":
                probs.append(f"{f}: {u}")
    row("B4", "every Calendly link is the 15-minute fit call", "FAIL" if probs else "PASS",
        "; ".join(probs) if probs else "all booking links -> 15-minute-fit-call")


# ---------- C: capture ----------
def c4_api():
    s = rd("api/inquiry.js")
    probs = []
    if "waitUntil" not in s:
        probs.append("does not answer on first success (no waitUntil)")
    if re.search(r"await\s+Promise\.all", s):
        probs.append("awaits every channel (Promise.all)")
    if "website_url_confirm" not in s:
        probs.append("server ignores honeypot")
    row("C4", "inquiry API answers fast, keeps honeypot", "FAIL" if probs else "PASS", "; ".join(probs) or "first-success + waitUntil + honeypot")


# ---------- D: readiness ----------
def d2_tap_css():
    css = rd("assets/lead.css")
    probs = []
    for sel in [r"footer a\{[^}]*min-height:44px", r"\.mark\{[^}]*min-height:44px", r"\.door \.more\{[^}]*min-height:44px",
                r"\.alt a\{[^}]*min-height:44px"]:
        if not re.search(sel, css):
            probs.append(sel.split("\\{")[0].replace("\\", ""))
    row("D2", "standalone links sized >=44px (CSS; layout_audit.js measures)", "FAIL" if probs else "PASS",
        "no 44px rule: " + ", ".join(probs) if probs else "footer, logo, door links, email link >=44px")


def _rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _lum(c):
    def ch(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (ch(x) for x in c)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def ratio(a, b):
    la, lb = sorted([_lum(a), _lum(b)], reverse=True)
    return (la + 0.05) / (lb + 0.05)


def blend(fg, alpha, bg):
    return tuple(round(f * alpha + b * (1 - alpha)) for f, b in zip(fg, bg))


def d3_contrast():
    css = rd("assets/lead.css")
    var = dict(re.findall(r"--([\w-]+):\s*(#[0-9A-Fa-f]{6})", css.split("}")[0]))
    dark_override = re.search(r"--taupe:\s*(#[0-9A-Fa-f]{6})", css.split("}", 1)[1])
    light_taupe = _rgb(var["taupe"])
    dark_taupe = _rgb(dark_override.group(1)) if dark_override else light_taupe
    pairs = [("taupe on cream", light_taupe, _rgb(var["cream"]), 4.5), ("taupe on paper", light_taupe, _rgb(var["paper"]), 4.5),
             ("dark taupe on black", dark_taupe, _rgb(var["black"]), 4.5), ("dark taupe on brown", dark_taupe, _rgb(var["brown"]), 4.5)]
    m = re.search(r"\.fgrid input[^{]*\{[^}]*border:1px solid rgba\(245,240,232,([\d.]+)\)", css)
    if m:
        brown = _rgb(var["brown"])
        field_bg = blend(_rgb(var["cream"]), 0.06, brown)
        pairs.append(("input border vs field", blend(_rgb(var["cream"]), float(m.group(1)), brown), field_bg, 3.0))
    # Accent (italic heading words, step numbers): dark gold on light grounds, amber on dark (found by Lighthouse 12-17).
    acc = re.search(r"--accent:\s*(#[0-9A-Fa-f]{6})", css)
    accent_light = _rgb(acc.group(1)) if acc else _rgb(var["amber"])
    if not re.search(r"h2 em\{[^}]*var\(--accent\)", css) or not re.search(r"\.three \.n\{[^}]*var\(--accent\)", css):
        accent_light = _rgb(var["amber"])
    pairs += [("accent on cream", accent_light, _rgb(var["cream"]), 4.5), ("accent on paper", accent_light, _rgb(var["paper"]), 4.5),
              ("amber on black", _rgb(var["amber"]), _rgb(var["black"]), 4.5), ("amber on brown", _rgb(var["amber"]), _rgb(var["brown"]), 4.5)]
    fails = [f"{n} {ratio(a, b):.2f}:1 < {t}" for n, a, b, t in pairs if ratio(a, b) < t]
    if re.search(r"\.msg small\{[^}]*opacity", css):
        fails.append(".msg small fades text below 4.5:1 (opacity)")
    for f in LEAD:
        if re.search(r'class="msg[^"]*" style="[^"]*opacity', rd(f)):
            fails.append(f"{f}: faded example bubble (inline opacity)")
    row("D3", "WCAG contrast on lead pages", "FAIL" if fails else "PASS",
        "; ".join(fails) if fails else ", ".join(f"{n} {ratio(a, b):.2f}" for n, a, b, t in pairs))


def d5_share():
    probs, seen = [], {}
    for f in LEAD + ["content.html"]:
        s = rd(f)
        og = re.search(r'property="og:image" content="https://www\.floodinternational\.com/([^"?]+)(?:\?v=\d+)?"', s)
        tw = re.search(r'name="twitter:image" content="https://www\.floodinternational\.com/([^"?]+)(?:\?v=\d+)?"', s)
        if not og:
            probs.append(f"{f}: no og:image"); continue
        if not tw or tw.group(1) != og.group(1):
            probs.append(f"{f}: twitter:image differs")
        p = ROOT / og.group(1)
        if not p.exists():
            probs.append(f"{f}: {og.group(1)} missing"); continue
        h = hashlib.sha256(p.read_bytes()).hexdigest()
        if h.startswith(OLD_OG_SHA_PREFIX):
            probs.append(f"{f}: uses old $1,500 image")
        if og.group(1) in seen:
            probs.append(f"{f}: same image as {seen[og.group(1)]}")
        seen[og.group(1)] = f
    row("D5", "share image per page, not the old priced one", "FAIL" if probs else "PASS",
        "; ".join(probs) if probs else ", ".join(seen))


def d5b_legal_meta():
    probs = []
    for f in ["privacy.html", "terms.html", "cookies.html"]:
        s = rd(f)
        if 'name="description"' not in s:
            probs.append(f"{f}: no description")
        if 'rel="canonical"' not in s:
            probs.append(f"{f}: no canonical")
    row("D5b", "legal pages have description + canonical", "FAIL" if probs else "PASS", "; ".join(probs) or "3/3")


def d6_legal():
    stale = [("privacy.html", r"search box"), ("terms.html", r"Legal Assistant|Finance Assistant"),
             ("terms.html", r"salary data"), ("cookies.html", r"booking links open"),
             ("terms.html", r"license to use our systems for the term")]
    probs = [f"{where(f, p)} '{p}'" for f, p in stale if where(f, p)]
    if not re.search(r"yours", text(rd("terms.html")), re.I):
        probs.append("terms.html: no handoff ownership line")
    for f in LEAD:
        if 'href="/cookies"' not in rd(f):
            probs.append(f"{f}: footer lacks /cookies")
    row("D6", "legal pages accurate (not attorney review)", "FAIL" if probs else "PASS", "; ".join(probs) or "no stale lines; ownership at handoff; cookies linked")


def d6c_mailboxes():
    # Ruled 2026-12-17: Nick says cancel@ does not exist. Every address a page tells a reader to email
    # must be one that is read. Known-good: king@floodinternational.com.
    ok = {"king@floodinternational.com"}
    probs = []
    for f in sorted(p.name for p in ROOT.glob("*.html")):
        for addr in sorted(set(re.findall(r"[\w.+-]+@floodinternational\.com", rd(f), re.I))):
            if addr.lower() not in ok:
                probs.append(f"{where(f, re.escape(addr))} {addr}")
    row("D6c", "every email address on the site is a read inbox", "FAIL" if probs else "PASS", "; ".join(probs) or "only king@")


def d9_vercelignore():
    vi = ROOT / ".vercelignore"
    ok = vi.exists() and "scripts" in vi.read_text()
    row("D9", "audit scripts never served", "PASS" if ok else "FAIL", ".vercelignore lists scripts/" if ok else "scripts/ would be public")


def d4_csp_hashes():
    import base64
    csp = [h for x in json.loads(rd("vercel.json"))["headers"] for h in x["headers"] if h["key"] == "Content-Security-Policy"][0]["value"]
    allowed = set(re.findall(r"'(sha256-[^']+)'", csp))
    probs, n = [], 0
    for f in SERVED:
        for m in re.finditer(r"<script(?![^>]*\bsrc=)([^>]*)>(.*?)</script>", rd(f), re.S):
            if "ld+json" in m.group(1):
                continue
            n += 1
            h = "sha256-" + base64.b64encode(hashlib.sha256(m.group(2).encode()).digest()).decode()
            if h not in allowed:
                probs.append(f"{f}: inline script {h[:20]}... not in CSP (would be blocked)")
    if "frame-src https://calendly.com" not in csp:
        probs.append("CSP does not allow the Calendly frame")
    row("D4", "CSP allows every inline script + Calendly frame", "FAIL" if probs else "PASS", "; ".join(probs) or f"{n} inline scripts hash-allowed")


# ---------- E: operations ----------
def e2_e3():
    s = rd("api/inquiry.js")
    probs = []
    if "Reply by" not in s:
        probs.append("no reply-by date in the alert")
    if "FIELD OS" not in s:
        probs.append("no log instruction in the alert")
    row("E2/E3", "lead alert carries reply-by date + where to log", "FAIL" if probs else "PASS", "; ".join(probs) or "Reply by + FIELD OS line")


# ---------- live ----------
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def fetch(url, follow=True):
    op = urllib.request.build_opener() if follow else urllib.request.build_opener(NoRedirect)
    req = urllib.request.Request(url, headers={"User-Agent": "flood-site-audit"})
    try:
        with op.open(req, timeout=20) as r:
            return r.status, dict(r.headers), r.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read()


def live():
    probs = []
    for f in SERVED + ["assets/lead.css", "assets/inquiry.js", "sitemap.xml", "robots.txt"]:
        path = "/" if f == "index.html" else "/" + f.replace(".html", "") if f.endswith(".html") and f != "404.html" else "/" + f
        if f == "404.html":
            continue
        st, h, body = fetch(LIVE + path)
        if st != 200 or hashlib.sha256(body).digest() != hashlib.sha256((ROOT / f).read_bytes()).digest():
            probs.append(f"{path} {st} differs")
    row("D11", "live = repo (hash per file)", "FAIL" if probs else "PASS", "; ".join(probs) or "all served files match")
    probs = []
    for p in OLD_PAGES:
        st, h, _ = fetch(LIVE + "/" + p, follow=False)
        loc = h.get("Location") or h.get("location") or ""
        if st not in (301, 308) or not loc.rstrip("/").endswith("/content"):
            probs.append(f"/{p} {st} -> {loc or 'none'}")
    row("A7-live", "old pages 308 to /content", "FAIL" if probs else "PASS", "; ".join(probs) or "3/3")
    st, h, _ = fetch(LIVE + "/")
    csp = h.get("Content-Security-Policy") or h.get("content-security-policy") or ""
    ok = "frame-src https://calendly.com" in csp and "connect-src 'self'" in csp
    row("D4-live", "CSP allows Calendly frame + same-origin form post", "PASS" if ok else "FAIL", "CSP ok" if ok else csp[:160])
    st, _, _ = fetch(LIVE + "/api/inquiry")
    row("B3-live", "/api/inquiry deployed", "PASS" if st == 405 else "FAIL", f"GET -> {st} (405 = deployed, POST only)")


NICK = [("D10", "Vercel plan allows commercial use", "Ruled 12-17: Nick keeps Hobby (its terms are non-commercial; Pro is $20/mo)"),
        ("D6b", "attorney review of Terms/Privacy", "Nick: G-LEGAL is on HOLD; attorney review before first signature"),
        ("D7", "LLC in good standing (charter L96)", "Ruled 12-17: Nick says in good standing (no filing record captured)")]


def main():
    for fn in [a2_systems, a3_ai, a5_promises, a6_prices, a7_old_pages, b3_form, b4_buttons, b5_25min, c4_api,
               d2_tap_css, d3_contrast, d4_csp_hashes, d5_share, d5b_legal_meta, d6_legal, d6c_mailboxes, d9_vercelignore, e2_e3]:
        fn()
    if "--live" in sys.argv:
        live()
    for rid, name, ev in NICK:
        row(rid, name, "NICK", ev)
    w = max(len(r[1]) for r in results)
    for rid, name, st, ev in results:
        print(f"{st:4}  {rid:7} {name:<{w}}  {ev}")
    fails = sum(r[2] == "FAIL" for r in results)
    print(f"\n{sum(r[2]=='PASS' for r in results)} PASS · {fails} FAIL · {sum(r[2]=='NICK' for r in results)} NICK")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
