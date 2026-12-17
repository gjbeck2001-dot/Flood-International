// Layout audit for the live site (rows D1, D2). Paste into the console of any
// www.floodinternational.com page (same origin), or run via the Chrome extension:
//   await window.__audit('/systems', 390)
// Renders the page in a same-origin iframe at the given width (the CSP blocks
// framing the real URL) and reports horizontal overflow, the sticky bar, and
// links/buttons under 44px. Links inside a sentence (parent is p/li/span text
// with other text around them) are reported separately: WCAG 2.5.5 exempts them.
window.__audit = async function (path, w) {
  const html = await fetch(path).then((r) => r.text());
  const f = document.createElement('iframe');
  f.style.cssText = `position:fixed;left:0;top:0;width:${w}px;height:844px;border:0;z-index:99999;background:#fff`;
  f.srcdoc = html.replace('<head>', '<head><base href="https://www.floodinternational.com/">');
  document.body.appendChild(f);
  await new Promise((r) => (f.onload = r));
  await new Promise((r) => setTimeout(r, 1500));
  const d = f.contentDocument, de = d.documentElement;
  const inline = (e) => {
    const p = e.parentElement;
    return p && /^(P|LI|SPAN)$/.test(p.tagName) && p.closest('footer') === null && p.textContent.trim().length > e.textContent.trim().length + 3;
  };
  const small = [], inlineSmall = [];
  for (const e of d.querySelectorAll('a,button')) {
    const r = e.getBoundingClientRect();
    if (!r.width || !r.height || e.closest('.hp,.skip')) continue;
    if (r.height < 44) (inline(e) ? inlineSmall : small).push(`${(e.textContent.trim() || e.className).slice(0, 28)} ${Math.round(r.width)}x${Math.round(r.height)}`);
  }
  const st = d.querySelector('.sticky');
  const wide = [...d.querySelectorAll('body *')].filter((e) => e.getBoundingClientRect().right > w + 1 && getComputedStyle(e).position !== 'fixed');
  const out = { path, w, scrollW: de.scrollWidth, overflow: wide.length, sticky: st ? getComputedStyle(st).display : 'none', small, inlineExempt: inlineSmall.length };
  f.remove();
  return out;
};
