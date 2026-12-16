// GUIDE -- apparence de l'extension GUELAGLOU (meme calcul que video-locale/glou_theme.py).
//  - PALETTES : les 10 palettes (5 teintes, de la plus foncee a la plus claire).
//  - Le choix (palette + sombre/clair) est garde dans localStorage["glou-theme"] et partage
//    par popup.html et ia.html. Les couleurs sont posees en variables CSS (--glou-bg, --glou-accent...)
//    utilisees par glou-theme.css.
//  - Si la page contient un element #glou-appearance, le choix de palette y est affiche.
"use strict";
(function () {
  const PALETTES = {
    "Nuit corail": ["#1A1B2E", "#42426F", "#6D5BA6", "#F08A8A", "#FFD6C9"],
    "Forêt": ["#2E4D3D", "#527F5B", "#A3C9A8", "#DCEAD9", "#F7F7F2"],
    "Lagon": ["#0D1B2A", "#1B4965", "#29ADB2", "#A8DADC", "#E6F4F1"],
    "Coucher de soleil": ["#E94F37", "#F9844A", "#F9C74F", "#FDD9B5", "#FFF2E7"],
    "Lavande": ["#5E4B8B", "#7D6CC4", "#B9A7E0", "#E7D6F7", "#F6F2F8"],
    "Or": ["#2B2B2B", "#D4A017", "#F0C94C", "#F7E7B5", "#FFFDF5"],
    "Ardoise": ["#263238", "#455A64", "#80CBC4", "#CFD8DC", "#ECEFF1"],
    "Framboise": ["#6B0F3C", "#9D174D", "#E3356A", "#F7A1B3", "#FFE6EC"],
    "Océan": ["#102A43", "#1E88E5", "#64B5F6", "#BBDEFB", "#E3F2FD"],
    "Graphite": ["#333333", "#757575", "#BDBDBD", "#EEEEEE", "#FAFAFA"],
  };
  const DEFAULT = { palette: "Nuit corail", mode: "sombre" };

  const rgb = (c) => [1, 3, 5].map((i) => parseInt(c.slice(i, i + 2), 16) / 255);
  const hex = (v) => "#" + v.map((x) => Math.max(0, Math.min(255, Math.round(x * 255))).toString(16).padStart(2, "0")).join("").toUpperCase();
  const mix = (a, b, t) => { const x = rgb(a), y = rgb(b); return hex(x.map((v, i) => v + (y[i] - v) * t)); };
  const lum = (c) => { const [r, g, b] = rgb(c).map((v) => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4)); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
  const contrast = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };
  const chroma = (c) => { const v = rgb(c); return Math.max(...v) - Math.min(...v); };
  function readable(color, bg, ratio = 4.5, toward) {
    const target = toward || (lum(bg) < 0.4 ? "#FFFFFF" : "#000000");
    let step = 0, out = color;
    while (contrast(out, bg) < ratio && step < 1) { step += 0.04; out = mix(color, target, step); }
    return contrast(out, bg) < ratio ? readable(out, bg, ratio) : out;
  }
  function atLum(color, target) {
    const other = lum(color) > target ? "#000000" : "#FFFFFF";
    let lo = 0, hi = 1;
    for (let i = 0; i < 30; i++) {
      const m = (lo + hi) / 2;
      if ((lum(mix(color, other, m)) > target) === (other === "#000000")) lo = m; else hi = m;
    }
    return mix(color, other, (lo + hi) / 2);
  }

  function tokens(palette, mode) {
    const tones = PALETTES[palette] || PALETTES[DEFAULT.palette];
    const darkest = tones.reduce((a, b) => (lum(a) < lum(b) ? a : b));
    const lightest = tones.reduce((a, b) => (lum(a) > lum(b) ? a : b));
    const vivid = [...tones].sort((a, b) => chroma(b) - chroma(a));
    let [accent, accent2] = vivid;
    if (chroma(accent) < 0.05) { accent = darkest; accent2 = tones[1]; }
    const hue = darkest;                       // fonds teintes par la couleur la plus foncee de la palette
    const t = {};
    if (mode === "clair") {
      t.surface = "#FFFFFF";
      t.bg = atLum(mix(lightest, hue, 0.08), 0.9);
      t.surface2 = atLum(mix(lightest, hue, 0.12), 0.8);
      t.border = atLum(mix(lightest, hue, 0.3), 0.58);
      t.text = readable(atLum(hue, 0.025), t.surface, 10);
      t.accent = readable(accent, t.surface, 3.4, atLum(accent, 0.02));
      t.accent2 = readable(accent2, t.surface, 3.2, atLum(accent2, 0.02));
    } else {
      t.bg = atLum(hue, 0.008);
      t.surface = atLum(hue, 0.016);
      t.surface2 = atLum(hue, 0.04);
      t.border = atLum(mix(hue, tones[1], 0.5), 0.07);
      t.text = atLum(mix(lightest, "#FFFFFF", 0.5), 0.86);
      t.accent = readable(accent, t.surface, 3.4);
      t.accent2 = readable(accent2, t.surface, 3.2);
    }
    t.muted = readable(mix(t.text, t.surface, 0.45), t.surface, 4.6);
    t.accentText = contrast("#FFFFFF", t.accent) >= contrast("#111111", t.accent) ? "#FFFFFF" : "#111111";
    if (contrast(t.accentText, t.accent) < 4.5) t.accent = readable(t.accent, t.accentText, 4.5, t.accentText === "#FFFFFF" ? "#000000" : "#FFFFFF");
    t.danger = readable("#EF4444", t.surface, 4.5);
    t.success = readable("#10B981", t.surface, 4.5);
    return t;
  }

  function load() {
    try {
      const data = JSON.parse(localStorage.getItem("glou-theme") || "{}");
      if (PALETTES[data.palette] && (data.mode === "sombre" || data.mode === "clair")) return data;
    } catch (error) { /* reglage illisible : valeurs par defaut */ }
    return { ...DEFAULT };
  }

  function apply(choice) {
    const t = tokens(choice.palette, choice.mode);
    const root = document.documentElement.style;
    const names = { bg: "bg", surface: "surface", surface2: "surface2", border: "border", text: "text", muted: "muted",
                    accent: "accent", accent2: "accent2", accentText: "accent-text", danger: "danger", success: "success" };
    for (const [key, name] of Object.entries(names)) root.setProperty(`--glou-${name}`, t[key]);
    document.documentElement.style.colorScheme = choice.mode === "clair" ? "light" : "dark";
    document.documentElement.dataset.glouMode = choice.mode;
    renderPicker(choice);
  }

  function save(choice) {
    try { localStorage.setItem("glou-theme", JSON.stringify(choice)); } catch (error) { /* ignore */ }
    apply(choice);
  }

  // Choix de l'apparence (dans <div id="glou-appearance"> si la page en a un).
  function renderPicker(choice) {
    const box = document.getElementById("glou-appearance");
    if (!box) return;
    box.textContent = "";
    const modes = document.createElement("div");
    modes.className = "glou-modes";
    for (const [mode, label] of [["sombre", "🌙 Sombre"], ["clair", "☀ Clair"]]) {
      const b = document.createElement("button");
      b.type = "button";
      b.textContent = label;
      b.className = "glou-mode" + (choice.mode === mode ? " on" : "");
      b.setAttribute("aria-pressed", String(choice.mode === mode));
      b.addEventListener("click", () => save({ ...choice, mode }));
      modes.appendChild(b);
    }
    box.appendChild(modes);
    const grid = document.createElement("div");
    grid.className = "glou-palettes";
    for (const [name, tones] of Object.entries(PALETTES)) {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "glou-palette" + (choice.palette === name ? " on" : "");
      b.title = name;
      b.setAttribute("aria-label", "Palette " + name);
      b.setAttribute("aria-pressed", String(choice.palette === name));
      const strip = document.createElement("span");
      strip.className = "glou-strip";
      for (const tone of tones) {
        const dot = document.createElement("i");
        dot.style.background = tone;
        strip.appendChild(dot);
      }
      const label = document.createElement("span");
      label.textContent = name;
      b.append(strip, label);
      b.addEventListener("click", () => save({ ...choice, palette: name }));
      grid.appendChild(b);
    }
    box.appendChild(grid);
  }

  apply(load());
  document.addEventListener("DOMContentLoaded", () => renderPicker(load()));
  // Un autre onglet de l'extension a change le theme : on suit.
  window.addEventListener("storage", (event) => { if (event.key === "glou-theme") apply(load()); });
})();
