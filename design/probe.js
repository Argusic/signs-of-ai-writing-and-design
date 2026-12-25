// Measures the design signs of the page it runs in. Read only: it changes nothing on the page.
// By hand: paste this file into the browser console, then run  aiSignsProbe()
// By script: design/scan.py loads it for you.
function aiSignsProbe() {
  "use strict";
  const seen = {}, details = {};
  const all = [...document.querySelectorAll("body *")].filter((e) => !e.closest("svg *, script, style, noscript, template"));
  const css = new Map(), style = (e) => { if (!css.has(e)) css.set(e, getComputedStyle(e)); return css.get(e); };
  const box = new Map(), rect = (e) => { if (!box.has(e)) box.set(e, e.getBoundingClientRect()); return box.get(e); };
  const shown = all.filter((e) => {
    const r = rect(e), s = style(e);
    return r.width > 1 && r.height > 1 && s.visibility !== "hidden" && Number(s.opacity) > 0.05;
  });
  const name = (e) => {
    const cls = typeof e.className === "string" && e.className.trim() ? "." + e.className.trim().split(/\s+/)[0] : "";
    return e.tagName.toLowerCase() + (e.id ? "#" + e.id : "") + cls;
  };
  const text = (e) => (e.innerText || "").trim();
  const own = (e) => [...e.childNodes].filter((n) => n.nodeType === 3).map((n) => n.textContent).join("").trim();
  const quote = (t) => '"' + t.replace(/\s+/g, " ").slice(0, 50) + '"';
  const mark = (id, evidence) => { const list = [].concat(evidence).slice(0, 5); seen[id] = true; details[id] = list; };

  // colors: canvas turns every CSS color form (oklch, color-mix, names) into numbers
  const canvas = document.createElement("canvas"); canvas.width = canvas.height = 1;
  const pen = canvas.getContext("2d", { willReadFrequently: true }), cache = new Map();
  const rgba = (value) => {
    if (!cache.has(value)) {
      pen.clearRect(0, 0, 1, 1); pen.fillStyle = "rgba(0,0,0,0)"; pen.fillStyle = value; pen.fillRect(0, 0, 1, 1);
      const d = pen.getImageData(0, 0, 1, 1).data; cache.set(value, [d[0], d[1], d[2], d[3] / 255]);
    }
    return cache.get(value);
  };
  const hsl = ([r, g, b]) => {
    r /= 255; g /= 255; b /= 255;
    const max = Math.max(r, g, b), min = Math.min(r, g, b), l = (max + min) / 2, d = max - min;
    if (!d) return [0, 0, l];
    const s = d / (1 - Math.abs(2 * l - 1));
    const h = max === r ? ((g - b) / d + 6) % 6 : max === g ? (b - r) / d + 2 : (r - g) / d + 4;
    return [h * 60, s, l];
  };
  const over = (top, under) => [0, 1, 2].map((i) => top[i] * top[3] + under[i] * (1 - top[3])).concat(1);
  const lum = (c) => {
    const f = (v) => { v /= 255; return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; };
    return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2]);
  };
  const ratio = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
  // the solid color behind an element, or null when a picture or gradient is behind it
  const behind = (e) => {
    const layers = [];
    for (let n = e; n; n = n.parentElement) {
      const s = style(n);
      if (s.backgroundImage !== "none") return null;
      const c = rgba(s.backgroundColor);
      if (c[3] > 0) layers.push(c);
      if (c[3] === 1) break;
      if (s.position === "fixed" || s.position === "absolute") { if (!layers.some((x) => x[3] === 1)) return null; }
    }
    return layers.reverse().reduce((under, top) => over(top, under), [255, 255, 255, 1]);
  };

  const body = document.body, page = behind(body) || [255, 255, 255, 1], pageHsl = hsl(page);
  const headings = shown.filter((e) => /^H[1-6]$/.test(e.tagName) && text(e));
  const h1 = headings.find((e) => e.tagName === "H1");
  const buttons = shown.filter((e) => e.matches("button, [role=button], input[type=submit], a[class*=btn], a[class*=button]"));
  const links = shown.filter((e) => e.tagName === "A" && text(e));
  const fields = shown.filter((e) => e.matches("input:not([type=hidden]), select, textarea"));
  const images = shown.filter((e) => e.tagName === "IMG" && rect(e).width > 60);
  const bordered = (e) => {
    const s = style(e);
    return ["Top", "Right", "Bottom", "Left"].every((x) => parseFloat(s["border" + x + "Width"]) > 0 && s["border" + x + "Style"] !== "none" && rgba(s["border" + x + "Color"])[3] > 0.05);
  };
  const cards = shown.filter((e) => /^(DIV|ARTICLE|LI|SECTION|A|ASIDE)$/.test(e.tagName) && rect(e).width > 120 && rect(e).height > 60
    && rect(e).width < innerWidth * 0.95 && (bordered(e) || style(e).boxShadow !== "none"));
  const accents = [...links.map((e) => style(e).color), ...buttons.map((e) => style(e).backgroundColor)]
    .map(rgba).filter((c) => c[3] > 0.5).map(hsl).filter((c) => c[1] > 0.4 && c[2] > 0.2 && c[2] < 0.85);
  const face = (e) => style(e).fontFamily.split(",")[0].replace(/["']/g, "").trim();

  // D1, D2, D8: page colors
  const serif = h1 && /serif/i.test(style(h1).fontFamily) && !/sans-serif/i.test(style(h1).fontFamily);
  if (pageHsl[2] > 0.9 && pageHsl[2] < 0.99 && pageHsl[0] >= 25 && pageHsl[0] <= 60 && page[0] - page[2] >= 6 && serif
    && accents.some((c) => c[0] >= 8 && c[0] <= 28)) mark("D1", "page " + style(body).backgroundColor + ", H1 in " + face(h1));
  const hues = new Set(accents.map((c) => Math.round(c[0] / 30) % 12));
  if (lum(page) < 0.02 && hues.size === 1 && accents.some((c) => c[1] > 0.7)) mark("D2", "page rgb(" + page.slice(0, 3).map(Math.round) + ") with one accent hue");
  const ink = rgba(style(body).color), spread = Math.max(...ink.slice(0, 3)) - Math.min(...ink.slice(0, 3));
  if (lum(ink) < 0.03 && spread >= 8) mark("D8", "body text " + style(body).color);

  // D3, D4: corners, lines and shadows
  const radius = (e) => { const s = style(e), r = rect(e); return Math.min(parseFloat(s.borderTopLeftRadius) || 0, r.height / 2); };
  const corners = [...cards, ...buttons, ...fields].map(radius);
  const rules = shown.filter((e) => {
    const s = style(e), line = (x) => parseFloat(s["border" + x + "Width"]) === 1 && s["border" + x + "Style"] !== "none";
    return rect(e).width > innerWidth * 0.6 && !bordered(e) && (e.tagName === "HR" || line("Top") || line("Bottom"));
  });
  if (rules.length >= 4 && corners.length >= 3 && corners.every((r) => r === 0)) mark("D3", rules.length + " full-width lines, no rounded corner");
  const kinds = [cards, buttons, fields, images].filter((k) => k.length).map((k) => new Set(k.map(radius)));
  const oneRadius = kinds.length >= 3 && new Set(kinds.flatMap((k) => [...k])).size === 1 && ![...kinds[0]].includes(0);
  const shadows = {};
  for (const e of cards) if (style(e).boxShadow !== "none") shadows[style(e).boxShadow] = (shadows[style(e).boxShadow] || 0) + 1;
  const shadow = Object.entries(shadows).sort((a, b) => b[1] - a[1])[0];
  if (oneRadius && shadow && shadow[1] >= 4) mark("D4", [...kinds[0]][0] + "px on every kind of element, one shadow on " + shadow[1] + " boxes");

  // D5, D14: gradients
  const washes = [body, ...shown].filter((e) => /gradient\(/.test(style(e).backgroundImage) && rect(e).width >= 200 && rect(e).height >= 80);
  if (washes.length) mark("D5", washes.map(name));
  const purple = washes.filter((e) => (style(e).backgroundImage.match(/(?:rgba?|hsla?|oklch|oklab|lab|lch|color)\([^()]*\)/g) || [])
    .map(rgba).some((c) => { const [h, s, l] = hsl(c); return c[3] > 0.1 && h >= 245 && h <= 300 && s > 0.35 && l > 0.2 && l < 0.9; }));
  if (purple.length) mark("D14", purple.map(name));

  // D6, D11, D23: headings
  const eyebrows = headings.map((h) => h.previousElementSibling).filter((e) => e && shown.includes(e) && text(e) && text(e).length < 60)
    .filter((e) => { const t = [e, ...e.children].find((x) => text(x) === text(e) && style(x).textTransform === "uppercase") || e;
      const s = style(t); return (s.textTransform === "uppercase" || (/[A-Z]{3}/.test(text(e)) && text(e) === text(e).toUpperCase())) && parseFloat(s.letterSpacing) > 0.3; });
  if (eyebrows.length >= 2) mark("D6", eyebrows.map((e) => quote(text(e))));
  const colored = headings.filter((h) => /^H[12]$/.test(h.tagName)).filter((h) => own(h) && [...h.querySelectorAll("span, em, mark, strong, i, b")]
    .some((x) => text(x) && !x.closest("a") && (style(x).color !== style(h).color || style(x).fontStyle !== style(h).fontStyle || style(x).backgroundImage !== "none")));
  if (colored.length) mark("D11", colored.map((e) => quote(text(e))));
  const words = [...headings, ...buttons].filter((e) => /\b(two|three|four|five|six|seven|eight|nine|ten)\b/i.test(text(e)));
  if (words.length) mark("D23", words.map((e) => quote(text(e))));

  // D7, D9, D10, D12, D17, D25: text details
  const leaves = shown.filter((e) => own(e));
  const dots = leaves.filter((e) => / \u00b7 /.test(e.textContent));
  if (dots.length >= 3) mark("D7", dots.map((e) => quote(text(e))));
  const mono = leaves.filter((e) => /mono|courier|consolas|menlo/i.test(style(e).fontFamily) && !e.closest("pre, code, kbd, samp"));
  if (mono.length >= 3) mark("D9", mono.map((e) => quote(text(e))));
  const arrow = /[\u2190-\u21ff\u27a1\u279c\u279d\u279e\u203a\u00bb]\s*["']?$/;
  const arrows = links.filter((e) => arrow.test(text(e)) || arrow.test(getComputedStyle(e, "::after").content));
  if (arrows.length >= 3 && arrows.length >= links.length / 3) mark("D10", arrows.length + " of " + links.length + " links");
  const numbers = leaves.filter((e) => /^0[1-9][.\/]?$/.test(text(e)));
  if (numbers.length >= 3) mark("D12", numbers.map((e) => quote(text(e))));
  const stars = leaves.filter((e) => /[\u2605\u2b50]/.test(own(e)));
  if (stars.length) mark("D17", stars.map((e) => quote(text(e))));
  const emoji = leaves.filter((e) => e.closest("h1, h2, h3, h4, button, li, [role=button]") && /\p{Emoji_Presentation}/u.test(own(e)) && !/[\u2b50]/.test(own(e)));
  if (emoji.length) mark("D25", emoji.map((e) => quote(text(e))));

  // D13: typeface; D15: centering
  const defaults = [body, h1].filter((e) => e && /^(inter|inter var|inter variable|roboto|open sans|lato)$/i.test(face(e)));
  if (defaults.length) mark("D13", defaults.map((e) => name(e) + " in " + face(e)));
  const prose = shown.filter((e) => /^(P|H1|H2|H3)$/.test(e.tagName) && text(e));
  const centered = prose.filter((e) => style(e).textAlign === "center");
  if (prose.length >= 6 && centered.length > prose.length / 2) mark("D15", centered.length + " of " + prose.length + " headings and paragraphs");

  // D16, D18 to D22: boxes
  const circles = shown.filter((e) => { const r = rect(e), c = rgba(style(e).backgroundColor);
    return r.width >= 24 && r.width <= 96 && Math.abs(r.width - r.height) < 3 && radius(e) >= r.height * 0.45 && c[3] > 0
      && hsl(over(c, page))[2] > 0.8 && ratio(over(c, page), page) > 1.02 && (e.querySelector("svg, img, i") || /\p{Emoji_Presentation}/u.test(text(e))); });
  if (circles.length >= 3) mark("D16", circles.map(name));
  const frames = shown.filter(bordered), nested = cards.filter(bordered).filter((e) => frames.some((x) => x !== e && x.contains(e)));
  if (nested.length >= 3) mark("D18", nested.map(name));
  const edges = shown.filter((e) => { const s = style(e); return rect(e).width > 120 && rect(e).height > 40 && !e.closest("nav, blockquote") && ["Left", "Top"].some((x) => {
    const w = parseFloat(s["border" + x + "Width"]), other = parseFloat(s["border" + (x === "Left" ? "Right" : "Bottom") + "Width"]), c = rgba(s["border" + x + "Color"]);
    return w >= 3 && w > other && s["border" + x + "Style"] !== "none" && c[3] > 0.3 && hsl(c)[1] > 0.3; }); });
  if (edges.length >= 2) mark("D19", edges.map(name));
  const floats = (e) => { for (let n = e; n; n = n.parentElement) if (/fixed|sticky|absolute/.test(style(n).position)) return true; return false; };
  const glass = shown.filter((e) => { const f = style(e).backdropFilter || style(e).webkitBackdropFilter; return f && /blur/.test(f) && !floats(e); });
  if (glass.length) mark("D20", glass.map(name));
  const pills = shown.filter((e) => { const r = rect(e); return !buttons.includes(e) && !fields.includes(e) && !e.closest("nav") && text(e) && text(e).length < 30 && r.height >= 14 && r.height <= 36
    && r.width > r.height * 1.2 && radius(e) >= r.height * 0.45 && (rgba(style(e).backgroundColor)[3] > 0.03 || bordered(e)); });
  if (pills.length >= 6) mark("D21", pills.map((e) => quote(text(e))));
  const glow = (value) => value !== "none" && value.split(/,(?![^(]*\))/).some((part) => {
    const color = (part.match(/(?:rgba?|hsla?|oklch|oklab|lab|lch|color)\([^()]*\)/) || [])[0]; if (!color || /inset/.test(part)) return false;
    const n = part.replace(color, "").match(/-?[\d.]+px/g).map(parseFloat), c = rgba(color);
    return Math.abs(n[0]) < 1 && Math.abs(n[1]) < 1 && n[2] >= 8 && c[3] > 0.1 && hsl(c)[1] > 0.4; });
  const glows = shown.filter((e) => glow(style(e).boxShadow) || glow(style(e).textShadow));
  if (glows.length) mark("D22", glows.map(name));

  // D24: contrast of resting text on a solid color
  let unmeasured = 0;
  const faint = [];
  for (const e of leaves) {
    if (e.closest("[disabled], [aria-hidden=true], option") || !/[\p{L}\p{N}]/u.test(own(e))) continue;
    const ground = behind(e), s = style(e);
    if (!ground || s.webkitTextFillColor !== s.color) { unmeasured++; continue; }
    const size = parseFloat(s.fontSize), large = size >= 24 || (size >= 18.66 && Number(s.fontWeight) >= 700);
    const got = ratio(over(rgba(s.color), ground), ground);
    if (got < (large ? 3 : 4.5)) faint.push([got, quote(own(e)) + " " + got.toFixed(2) + " to 1 (" + name(e) + ")"]);
  }
  if (faint.length) mark("D24", faint.sort((a, b) => a[0] - b[0]).map((x) => x[1]));

  // D26: motion
  let reduced = false, unread = 0;
  const walk = (list) => { for (const r of list) { if (r.media && /prefers-reduced-motion/.test(r.media.mediaText)) reduced = true; if (r.cssRules) walk(r.cssRules); } };
  for (const sheet of document.styleSheets) { try { walk(sheet.cssRules); } catch { unread++; } }
  const moving = shown.filter((e) => style(e).animationName !== "none" && parseFloat(style(e).animationDuration) > 0);
  const endless = moving.filter((e) => /infinite/.test(style(e).animationIterationCount));
  if (endless.length) mark("D26", endless.map((e) => name(e) + " runs without end"));
  else if (moving.length && !reduced && !unread) mark("D26", moving.length + " animated elements, no reduced-motion rule");

  return {
    url: location.href, width: innerWidth, seen: Object.keys(seen).sort((a, b) => a.slice(1) - b.slice(1)), evidence: details,
    contrast_failures: faint.length, contrast_unmeasured: unmeasured, unread_stylesheets: unread,
    sideways_scroll: Math.max(0, document.documentElement.scrollWidth - innerWidth),
  };
}
