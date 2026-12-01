// Cinematic style: dark moody scenes, glow, minimal round-head characters, close-up reaction shots.
(function () {
  const W = 1080, H = 1920, G = 1340;
  function rng(seed) { let s = seed >>> 0 || 1; return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296); }
  const rect = (x, y, w, h, f, e = "") => `<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="${f}" ${e}/>`;
  const grad = (id, stops, x2 = 0, y2 = 1) => `<linearGradient id="${id}" x1="0" y1="0" x2="${x2}" y2="${y2}">${stops.map(([o, c]) => `<stop offset="${o}" stop-color="${c}"/>`).join("")}</linearGradient>`;
  const DEFS = `<defs>
    <filter id="glow" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="8" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
    <filter id="softglow" x="-80%" y="-80%" width="260%" height="260%"><feGaussianBlur stdDeviation="22"/></filter>
    <filter id="cublur"><feGaussianBlur stdDeviation="18"/></filter>
    <clipPath id="winclip"><rect x="90" y="280" width="900" height="1000"/></clipPath>
    <radialGradient id="vig" cx=".5" cy=".5" r=".75"><stop offset=".55" stop-color="#000" stop-opacity="0"/><stop offset="1" stop-color="#000" stop-opacity=".75"/></radialGradient>
  </defs>`;

  function stars(r, n, maxY = H, glowEvery = 25) {
    let s = "";
    for (let i = 0; i < n; i++) {
      const x = r() * W, y = r() * maxY, rr = 0.8 + r() * 2.2;
      s += `<circle cx="${x.toFixed(0)}" cy="${y.toFixed(0)}" r="${rr.toFixed(1)}" fill="#fff" opacity="${(0.3 + r() * 0.7).toFixed(2)}"/>`;
      if (i % glowEvery === 0) s += `<circle cx="${x.toFixed(0)}" cy="${y.toFixed(0)}" r="14" fill="#BFD8FF" opacity=".25" filter="url(#softglow)"/>`;
    }
    return s;
  }
  function skyline(r, base, minH, varH, color, litColors, litP, wmin = 90, wvar = 110) {
    let s = "", x = -20;
    while (x < W + 20) {
      const w = wmin + r() * wvar, h = minH + r() * varH;
      s += rect(x, base - h, w, h + 2, color);
      const cols = Math.max(2, Math.floor(w / 26)), rows = Math.floor(h / 34);
      for (let i = 0; i < cols; i++) for (let j = 0; j < rows; j++) if (r() < litP) {
        const c = litColors[Math.floor(r() * litColors.length)];
        s += rect((x + 8 + i * (w - 14) / cols).toFixed(0), (base - h + 12 + j * 34).toFixed(0), 10, 16, c, `opacity="${(0.55 + r() * 0.45).toFixed(2)}"`);
      }
      x += w + 4 + r() * 10;
    }
    return s;
  }
  const street = (c1, c2) => rect(0, G, W, H - G, `url(#st)`) + `<defs>${grad("st", [[0, c1], [1, c2]])}</defs>`;
  const haze = (y, c, o = 0.35) => `<rect x="0" y="${y - 160}" width="${W}" height="320" fill="${c}" opacity="${o}" filter="url(#softglow)"/>`;

  const BG = {
    night_city(r) {
      return `<defs>${grad("sk", [[0, "#070B1E"], [1, "#1C2752"]])}</defs>${rect(0, 0, W, H, "url(#sk)")}${stars(r, 60, 700)}` +
        skyline(r, G, 420, 520, "#141C3D", ["#3D5BA8", "#5F7FD6", "#E8C46A"], 0.25, 110, 140) +
        skyline(r, G, 240, 360, "#0E1430", ["#7FA2FF", "#FFD27A", "#9AE0FF"], 0.35) + haze(G - 40, "#3B57A8", 0.3) +
        street("#121935", "#060914") + Array.from({ length: 18 }, () => `<rect x="${(r() * W).toFixed(0)}" y="${(G + 30 + r() * 500).toFixed(0)}" width="${(4 + r() * 6).toFixed(0)}" height="${(40 + r() * 120).toFixed(0)}" fill="${["#E8C46A", "#7FA2FF"][Math.floor(r() * 2)]}" opacity=".18"/>`).join("");
    },
    rain_city(r) { return BG.night_city(r) + `<rect width="${W}" height="${H}" fill="#2A3A6A" opacity=".18"/>`; },
    space_warp(r) {
      return `<defs><radialGradient id="sw" cx=".5" cy=".45" r=".8"><stop offset="0" stop-color="#2B3A7A"/><stop offset=".5" stop-color="#121A42"/><stop offset="1" stop-color="#05071A"/></radialGradient></defs>${rect(0, 0, W, H, "url(#sw)")}${stars(r, 240)}` +
        `<circle cx="760" cy="300" r="10" fill="#fff"/><circle cx="760" cy="300" r="70" fill="#CFE0FF" opacity=".35" filter="url(#softglow)"/>`;
    },
    planet_view(r) {
      return BG.space_warp(r) + `<circle cx="540" cy="2350" r="1050" fill="#1E3F7A"/><circle cx="540" cy="2350" r="1050" fill="none" stroke="#7FC8FF" stroke-width="26" opacity=".55" filter="url(#glow)"/>` +
        `<path d="M-60,1500 q300,-90 560,-40 q250,60 620,-50 L1200,1920 L-60,1920Z" fill="#2F6B4A" opacity=".55"/>`;
    },
    launch_dusk(r) {
      return `<defs>${grad("ld", [[0, "#1B1636"], [0.55, "#5B3A6E"], [0.8, "#D98A6A"], [1, "#F2B27A"]])}</defs>${rect(0, 0, W, H, "url(#ld)")}${stars(r, 40, 600)}` +
        `<g fill="#1A1426" opacity=".9"><rect x="620" y="620" width="40" height="${G - 620}"/><rect x="720" y="620" width="40" height="${G - 620}"/>${Array.from({ length: 14 }, (_, i) => `<path d="M620,${640 + i * 50} L760,${690 + i * 50} M760,${640 + i * 50} L620,${690 + i * 50}" stroke="#1A1426" stroke-width="8"/>`).join("")}</g>` +
        haze(G - 60, "#F2B27A", 0.45) + street("#2A1F3A", "#0E0A18");
    },
    interior_window(r) {
      let s = `<defs>${grad("iw", [[0, "#0B1028"], [1, "#151B3A"]])}</defs>${rect(0, 0, W, H, "url(#iw)")}`;
      s += `<g clip-path="url(#winclip)"><rect x="90" y="280" width="900" height="1000" fill="#0A0F26"/>` + skyline(r, 1280, 200, 520, "#101838", ["#E8C46A", "#7FA2FF", "#9AE0FF"], 0.35) + `</g>`;
      s += `<rect x="90" y="280" width="900" height="1000" fill="none" stroke="#1E2547" stroke-width="30"/><rect x="525" y="280" width="30" height="1000" fill="#1E2547"/>`;
      s += rect(0, 1300, W, H - 1300, "#0D1124") + `<rect x="120" y="1320" width="840" height="120" fill="#7FA2FF" opacity=".06" filter="url(#softglow)"/>`;
      return s;
    },
    lab_dark(r) {
      let s = `<defs>${grad("lb", [[0, "#07161C"], [1, "#0E2A33"]])}</defs>${rect(0, 0, W, H, "url(#lb)")}`;
      for (let i = 0; i < 3; i++) s += `<rect x="${80 + i * 330}" y="420" width="260" height="380" rx="10" fill="#0F3A45" opacity=".6" stroke="#5FE3E8" stroke-width="3"/>` +
        Array.from({ length: 5 }, (_, j) => `<rect x="${110 + i * 330}" y="${470 + j * 60}" width="${80 + r() * 140}" height="10" fill="#5FE3E8" opacity=".5"/>`).join("");
      return s + haze(G, "#2FA7B0", 0.25) + street("#0A2228", "#03090B");
    },
    alien_lights(r) {
      let s = `<defs>${grad("al", [[0, "#140A2A"], [1, "#3A1E5A"]])}</defs>${rect(0, 0, W, H, "url(#al)")}${stars(r, 80, 900)}`;
      s += `<circle cx="760" cy="380" r="120" fill="#C9A7E8" opacity=".85"/><ellipse cx="760" cy="380" rx="230" ry="36" fill="none" stroke="#E8D4FF" stroke-width="10" opacity=".7" transform="rotate(-12 760 380)"/>`;
      for (let i = 0; i < 9; i++) { const x = 60 + i * 120 + r() * 40, y = 1060 + r() * 160, c = ["#FF7FD0", "#7FD3FF", "#FFE07F"][i % 3]; s += `<line x1="${x}" y1="${y}" x2="${x}" y2="${G}" stroke="#1A0F2A" stroke-width="6"/><circle cx="${x}" cy="${y}" r="20" fill="${c}"/><circle cx="${x}" cy="${y}" r="60" fill="${c}" opacity=".35" filter="url(#softglow)"/>`; }
      return s + street("#24123A", "#0A0514");
    },
    rooftop(r) { return BG.night_city(r).replace(`url(#st)`, "#0A0E22") + rect(0, G - 40, W, 50, "#05070F") + `<rect x="0" y="${G - 60}" width="${W}" height="10" fill="#7FA2FF" opacity=".25"/>`; },
    glow_dark(r) {
      return `<defs><radialGradient id="gd" cx=".5" cy=".4" r=".8"><stop offset="0" stop-color="#1D2650"/><stop offset="1" stop-color="#05071A"/></radialGradient></defs>${rect(0, 0, W, H, "url(#gd)")}${stars(r, 50)}`;
    },
    earth_orbit(r) {
      return BG.space_warp(r) + `<g transform="translate(540,1100)"><circle r="420" fill="#1F5FA8"/><path d="M-300,-150 q80,-140 220,-90 q60,70 -30,150 q-100,30 -130,120 q-100,-30 -60,-180z M80,-300 q160,-30 230,100 q-80,60 -160,0 q-80,30 -70,-100z M30,100 q140,-60 230,60 q30,130 -100,180 q-110,-30 -130,-240z" fill="#3E8A4E"/><circle r="420" fill="none" stroke="#9FD8FF" stroke-width="22" opacity=".6" filter="url(#glow)"/></g>`;
    },
  };
  const MAP_OLD = { city: "night_city", night: "night_city", space: "space_warp", deep_space: "space_warp", lab: "lab_dark", room: "interior_window", classroom: "interior_window", dark: "glow_dark", paper: "glow_dark", sky: "space_warp" };

  // ---------- minimal round-head figures ----------
  const INK = "#0B0D16", FACE = "#F2EEE3";
  function face(R, expr, glasses) {
    const ex = R * 0.32, ey = -R * 0.05, erx = R * 0.13, ery = R * 0.16;
    let eyes = "", brows = "", mouth = "";
    const shock = ["shocked", "scared", "surprised"].includes(expr);
    const sad = ["sad", "worried"].includes(expr);
    const happy = ["happy", "laugh", "excited", "smug"].includes(expr);
    for (const s of [-1, 1]) {
      const cx = s * ex;
      if (expr === "laugh") eyes += `<path d="M${cx - erx},${ey} q${erx},${-ery * 1.4} ${erx * 2},0" stroke="${FACE}" stroke-width="${R * 0.06}" fill="none" stroke-linecap="round"/>`;
      else if (window.__blink) eyes += `<path d="M${cx - erx},${ey} h${erx * 2}" stroke="${FACE}" stroke-width="${R * 0.05}" stroke-linecap="round"/>`;
      else eyes += `<ellipse cx="${cx}" cy="${ey}" rx="${erx * (shock ? 1.1 : 1)}" ry="${ery * (shock ? 1.2 : expr === "smug" || expr === "bored" ? 0.55 : 1)}" fill="${FACE}"/>`;
      if (shock || sad || expr === "angry" || expr === "thinking" || expr === "confused") {
        let y1 = ey - ery * 1.9, y2 = y1;
        if (sad) { y1 = ey - ery * (s < 0 ? 1.5 : 2.1); y2 = ey - ery * (s < 0 ? 2.1 : 1.5); }
        if (expr === "angry") { y1 = ey - ery * (s < 0 ? 2.1 : 1.4); y2 = ey - ery * (s < 0 ? 1.4 : 2.1); }
        if (shock) { y1 = y2 = ey - ery * 2.3; }
        if ((expr === "thinking" || expr === "confused") && s > 0) { y1 = y2 = ey - ery * 2.4; }
        brows += `<path d="M${cx - erx * 1.2},${y1} L${cx + erx * 1.2},${y2}" stroke="${FACE}" stroke-width="${R * 0.06}" stroke-linecap="round"/>`;
      }
    }
    const my = R * 0.42;
    if (shock) mouth = `<ellipse cx="0" cy="${my}" rx="${R * 0.09}" ry="${R * 0.12}" fill="${FACE}"/>`;
    else if (sad) mouth = `<path d="M${-R * 0.16},${my + R * 0.06} q${R * 0.16},${-R * 0.14} ${R * 0.32},0" stroke="${FACE}" stroke-width="${R * 0.055}" fill="none" stroke-linecap="round"/>`;
    else if (expr === "laugh") mouth = `<path d="M${-R * 0.2},${my - R * 0.05} q${R * 0.2},${R * 0.3} ${R * 0.4},0 Z" fill="${FACE}"/>`;
    else if (happy) mouth = `<path d="M${-R * 0.18},${my - R * 0.04} q${R * 0.18},${R * 0.16} ${R * 0.36},0" stroke="${FACE}" stroke-width="${R * 0.055}" fill="none" stroke-linecap="round"/>`;
    else if (expr === "confused" || expr === "worried") mouth = `<path d="M${-R * 0.16},${my} q${R * 0.08},${-R * 0.08} ${R * 0.16},0 t${R * 0.16},0" stroke="${FACE}" stroke-width="${R * 0.05}" fill="none" stroke-linecap="round"/>`;
    else mouth = `<path d="M${-R * 0.12},${my} h${R * 0.24}" stroke="${FACE}" stroke-width="${R * 0.05}" stroke-linecap="round"/>`;
    const gl = glasses ? [-1, 1].map((s) => `<circle cx="${s * ex}" cy="${ey}" r="${R * 0.22}" fill="none" stroke="${FACE}" stroke-width="${R * 0.025}" opacity=".85"/>`).join("") + `<path d="M${-ex + R * 0.22},${ey} h${2 * ex - R * 0.44}" stroke="${FACE}" stroke-width="${R * 0.025}" opacity=".85"/>` : "";
    return eyes + gl + brows + mouth;
  }
  function hair(R, kind) {
    switch (kind) {
      case "tuft": return `<path d="M${-R * 0.35},${-R * 0.88} q${R * 0.2},${-R * 0.35} ${R * 0.45},${-R * 0.1} q${R * 0.15},${-R * 0.3} ${R * 0.35},${R * 0.05} q${-R * 0.3},${R * 0.1} ${-R * 0.8},${R * 0.05}Z" fill="${INK}"/>`;
      case "ponytail": return `<path d="M${-R * 0.9},${-R * 0.3} q${-R * 0.6},${R * 0.2} ${-R * 0.45},${R * 0.9} q${R * 0.2},${-R * 0.5} ${R * 0.35},${-R * 0.55}Z" fill="${INK}"/><rect x="${-R * 0.62}" y="${-R * 0.95}" width="${R * 0.16}" height="${R * 0.42}" rx="${R * 0.08}" fill="#F4C542" transform="rotate(-25 ${-R * 0.54} ${-R * 0.74})"/>`;
      case "curly": return Array.from({ length: 9 }, (_, i) => { const a = Math.PI * (1.05 + i * 0.11); return `<circle cx="${Math.cos(a) * R * 0.95}" cy="${Math.sin(a) * R * 0.95}" r="${R * 0.28}" fill="#E9E6F0"/>`; }).join("");
      case "bun": return `<circle cx="0" cy="${-R * 1.05}" r="${R * 0.32}" fill="${INK}"/>`;
      default: return "";
    }
  }
  // ---------- figure maker: one minimal style, endless characters ----------
  // Every figure = round dark head + white eyes + thin limbs. Parts make the character:
  //   color, legs, hair, glasses, beard, eyes:"glow", glow (eye colour), head:<headwear>, body:<outfit>, hold:<item>, cape:<colour>
  const HEADWEAR = ["crown", "queen_crown", "nemes", "mummy_wrap", "knight_helmet", "roman_helmet", "viking", "astronaut",
    "top_hat", "cowboy", "chef", "cap", "hood", "turban", "laurel", "pirate", "beanie", "graduation", "wizard",
    "headband", "miner", "safari", "hard_hat", "headphones", "veil", "feather"];
  const OUTFITS = ["plain", "bandage", "armor", "robe", "dress", "lab", "suit", "toga", "fur", "spacesuit", "stripes", "apron", "uniform", "vest"];
  const ITEMS = ["staff", "sword", "spear", "torch", "scroll", "book", "flag", "umbrella", "lantern", "shield", "ankh",
    "scepter", "phone", "tablet", "briefcase", "pickaxe", "wand", "bow", "basket", "microphone", "telescope", "cup", "coin", "rock", "food"];

  function headwear(R, kind, col) {
    const k = R / 52, sw = (w) => (w * k).toFixed(1);
    const c = col || "#F4C542";
    switch (kind) {
      case "crown": return `<path d="M${-R * 0.75},${-R * 0.72} L${-R * 0.82},${-R * 1.35} L${-R * 0.4},${-R * 1.0} L0,${-R * 1.45} L${R * 0.4},${-R * 1.0} L${R * 0.82},${-R * 1.35} L${R * 0.75},${-R * 0.72}Z" fill="#F4C542" stroke="#FFE59A" stroke-width="${sw(2)}"/><circle cx="0" cy="${-R * 0.95}" r="${R * 0.1}" fill="#E0483C"/>`;
      case "queen_crown": return `<path d="M${-R * 0.6},${-R * 0.82} Q0,${-R * 1.25} ${R * 0.6},${-R * 0.82} L${R * 0.5},${-R * 1.12} L${R * 0.2},${-R * 0.98} L0,${-R * 1.25} L${-R * 0.2},${-R * 0.98} L${-R * 0.5},${-R * 1.12}Z" fill="#E8E2F2" stroke="#BFD8FF" stroke-width="${sw(2)}"/><circle cy="${-R * 1.05}" r="${R * 0.08}" fill="#7FD3FF"/>`;
      case "nemes": return `<path d="M${-R * 1.05},${R * 0.55} L${-R * 1.1},${-R * 0.55} Q0,${-R * 1.45} ${R * 1.1},${-R * 0.55} L${R * 1.05},${R * 0.55} L${R * 0.72},${R * 0.2} L${R * 0.78},${-R * 0.35} Q0,${-R * 0.9} ${-R * 0.78},${-R * 0.35} L${-R * 0.72},${R * 0.2}Z" fill="#F4C542"/>` +
        [-0.95, -0.65, -0.35].map((y) => `<path d="M${-R * 1.08},${R * (y + 0.5)} L${-R * 0.75},${R * (y + 0.45)} M${R * 1.08},${R * (y + 0.5)} L${R * 0.75},${R * (y + 0.45)}" stroke="#2F5FB8" stroke-width="${sw(7)}"/>`).join("") +
        `<path d="M${-R * 0.78},${-R * 0.6} Q0,${-R * 1.05} ${R * 0.78},${-R * 0.6}" stroke="#2F5FB8" stroke-width="${sw(7)}" fill="none"/><path d="M0,${-R * 0.98} l${-R * 0.08},${-R * 0.18} l${R * 0.16},0z" fill="#E0483C"/>`;
      case "mummy_wrap": return Array.from({ length: 6 }, (_, i) => `<path d="M${-R},${-R * 0.75 + i * R * 0.3} Q0,${-R * 0.9 + i * R * 0.3 + (i % 2 ? 10 * k : -10 * k)} ${R},${-R * 0.6 + i * R * 0.3}" stroke="#E8DFC8" stroke-width="${sw(10)}" fill="none" opacity=".95"/>`).join("");
      case "knight_helmet": return `<path d="M${-R * 1.02},${R * 0.2} L${-R * 1.02},${-R * 0.5} Q0,${-R * 1.4} ${R * 1.02},${-R * 0.5} L${R * 1.02},${R * 0.2}Z" fill="#9AA3AD" opacity=".95"/><rect x="${-R * 0.9}" y="${-R * 0.2}" width="${R * 1.8}" height="${R * 0.14}" fill="#0B0D16"/><path d="M0,${-R * 1.1} q${R * 0.5},${-R * 0.5} ${R * 0.2},${-R * 0.9}" stroke="#E0483C" stroke-width="${sw(10)}" fill="none" stroke-linecap="round"/>`;
      case "roman_helmet": return `<path d="M${-R * 0.95},${-R * 0.2} Q0,${-R * 1.4} ${R * 0.95},${-R * 0.2} L${R * 0.95},${R * 0.3} L${R * 0.75},${R * 0.3} L${R * 0.75},${-R * 0.25} L${-R * 0.75},${-R * 0.25} L${-R * 0.75},${R * 0.3} L${-R * 0.95},${R * 0.3}Z" fill="#C9A24A"/><path d="M${-R * 0.7},${-R * 1.05} Q0,${-R * 1.7} ${R * 0.7},${-R * 1.05}" stroke="#C0392B" stroke-width="${sw(16)}" fill="none"/>`;
      case "viking": return `<path d="M${-R * 0.95},${-R * 0.4} Q0,${-R * 1.4} ${R * 0.95},${-R * 0.4}Z" fill="#9AA3AD"/><path d="M${-R * 0.9},${-R * 0.6} q${-R * 0.5},${-R * 0.2} ${-R * 0.45},${-R * 0.9} q${R * 0.2},${R * 0.5} ${R * 0.55},${R * 0.55}Z M${R * 0.9},${-R * 0.6} q${R * 0.5},${-R * 0.2} ${R * 0.45},${-R * 0.9} q${-R * 0.2},${R * 0.5} ${-R * 0.55},${R * 0.55}Z" fill="#F3EBD8"/>`;
      case "astronaut": return `<circle r="${R * 1.35}" fill="#BFE3FF" fill-opacity=".12" stroke="#E8F2FA" stroke-width="${sw(6)}"/><path d="M${-R * 0.8},${-R * 0.85} Q${-R * 0.3},${-R * 1.25} ${R * 0.3},${-R * 1.2}" stroke="#fff" stroke-width="${sw(6)}" fill="none" opacity=".7" stroke-linecap="round"/>`;
      case "top_hat": return `<rect x="${-R * 0.95}" y="${-R * 0.98}" width="${R * 1.9}" height="${R * 0.16}" rx="${R * 0.08}" fill="#1E1F2A"/><rect x="${-R * 0.6}" y="${-R * 1.9}" width="${R * 1.2}" height="${R * 0.96}" fill="#24252F"/><rect x="${-R * 0.6}" y="${-R * 1.12}" width="${R * 1.2}" height="${R * 0.14}" fill="#C0392B"/>`;
      case "cowboy": return `<path d="M${-R * 1.4},${-R * 0.75} Q0,${-R * 0.5} ${R * 1.4},${-R * 0.75} Q${R * 0.7},${-R * 0.95} ${R * 0.55},${-R * 1.05} Q${R * 0.5},${-R * 1.55} 0,${-R * 1.45} Q${-R * 0.5},${-R * 1.55} ${-R * 0.55},${-R * 1.05} Q${-R * 0.7},${-R * 0.95} ${-R * 1.4},${-R * 0.75}Z" fill="#A9743F"/>`;
      case "chef": return `<rect x="${-R * 0.6}" y="${-R * 1.3}" width="${R * 1.2}" height="${R * 0.45}" fill="#F3F3F3"/><circle cx="${-R * 0.4}" cy="${-R * 1.45}" r="${R * 0.38}" fill="#F3F3F3"/><circle cx="0" cy="${-R * 1.65}" r="${R * 0.45}" fill="#F3F3F3"/><circle cx="${R * 0.4}" cy="${-R * 1.45}" r="${R * 0.38}" fill="#F3F3F3"/>`;
      case "cap": return `<path d="M${-R * 0.9},${-R * 0.55} Q0,${-R * 1.5} ${R * 0.9},${-R * 0.55}Z" fill="${col || "#3C7FD8"}"/><path d="M${R * 0.6},${-R * 0.6} L${R * 1.5},${-R * 0.5} L${R * 0.6},${-R * 0.42}Z" fill="${col || "#3C7FD8"}"/>`;
      case "hood": return `<path d="M${-R * 1.25},${R * 0.9} Q${-R * 1.35},${-R * 1.45} 0,${-R * 1.35} Q${R * 1.35},${-R * 1.45} ${R * 1.25},${R * 0.9} L${R * 0.9},${R * 0.6} Q${R * 0.95},${-R * 0.95} 0,${-R * 1.0} Q${-R * 0.95},${-R * 0.95} ${-R * 0.9},${R * 0.6}Z" fill="${col || "#4A3A6A"}"/>`;
      case "turban": return `<path d="M${-R * 0.95},${-R * 0.45} Q${-R},${-R * 1.45} 0,${-R * 1.4} Q${R},${-R * 1.45} ${R * 0.95},${-R * 0.45} Q0,${-R * 0.75} ${-R * 0.95},${-R * 0.45}Z" fill="${col || "#F2EEE3"}"/><path d="M${-R * 0.8},${-R * 0.7} Q0,${-R * 1.3} ${R * 0.8},${-R * 0.9}" stroke="#D8D2C2" stroke-width="${sw(6)}" fill="none"/><circle cy="${-R * 0.95}" r="${R * 0.1}" fill="#E0483C"/>`;
      case "laurel": return Array.from({ length: 7 }, (_, i) => { const a = Math.PI * (1.15 + i * 0.12); return `<ellipse cx="${Math.cos(a) * R * 0.98}" cy="${Math.sin(a) * R * 0.98}" rx="${R * 0.2}" ry="${R * 0.09}" fill="#7BBF5A" transform="rotate(${(a * 180 / Math.PI + 90).toFixed(0)} ${Math.cos(a) * R * 0.98} ${Math.sin(a) * R * 0.98})"/>`; }).join("");
      case "pirate": return `<path d="M${-R * 1.4},${-R * 0.7} Q0,${-R * 0.35} ${R * 1.4},${-R * 0.7} Q${R},${-R * 1.7} 0,${-R * 1.55} Q${-R},${-R * 1.7} ${-R * 1.4},${-R * 0.7}Z" fill="#1E1F2A"/><circle cy="${-R * 1.15}" r="${R * 0.16}" fill="#F2EEE3"/>`;
      case "beanie": return `<path d="M${-R * 0.95},${-R * 0.45} Q${-R},${-R * 1.4} 0,${-R * 1.38} Q${R},${-R * 1.4} ${R * 0.95},${-R * 0.45}Z" fill="${col || "#D8463C"}"/><rect x="${-R}" y="${-R * 0.6}" width="${R * 2}" height="${R * 0.25}" rx="${R * 0.1}" fill="#F2EEE3"/><circle cy="${-R * 1.45}" r="${R * 0.2}" fill="#F2EEE3"/>`;
      case "graduation": return `<path d="M${-R * 1.4},${-R * 1.1} L0,${-R * 1.55} L${R * 1.4},${-R * 1.1} L0,${-R * 0.7}Z" fill="#1E1F2A"/><path d="M${R * 1.1},${-R * 1.15} l${R * 0.08},${R * 0.7}" stroke="#F4C542" stroke-width="${sw(4)}"/>`;
      case "wizard": return `<path d="M${-R * 1.2},${-R * 0.75} Q0,${-R * 0.5} ${R * 1.2},${-R * 0.75} L${R * 0.15},${-R * 2.6} Z" fill="${col || "#3B3A8A"}"/><circle cx="${-R * 0.2}" cy="${-R * 1.4}" r="${R * 0.09}" fill="#F4C542"/><circle cx="${R * 0.25}" cy="${-R * 1.0}" r="${R * 0.07}" fill="#F4C542"/>`;
      case "headband": return `<rect x="${-R}" y="${-R * 0.62}" width="${R * 2}" height="${R * 0.2}" fill="${col || "#E0483C"}"/>`;
      case "miner": return `<path d="M${-R * 0.95},${-R * 0.45} Q0,${-R * 1.5} ${R * 0.95},${-R * 0.45}Z" fill="#F4C542"/><circle cy="${-R * 0.95}" r="${R * 0.16}" fill="#FFF6C8"/><circle cy="${-R * 0.95}" r="${R * 0.5}" fill="#FFF6C8" opacity=".35" filter="url(#softglow)"/>`;
      case "safari": return `<ellipse cy="${-R * 0.7}" rx="${R * 1.25}" ry="${R * 0.22}" fill="#D9C08E"/><path d="M${-R * 0.85},${-R * 0.7} Q0,${-R * 1.65} ${R * 0.85},${-R * 0.7}Z" fill="#E6CF9E"/>`;
      case "hard_hat": return `<path d="M${-R * 0.95},${-R * 0.5} Q0,${-R * 1.5} ${R * 0.95},${-R * 0.5}Z" fill="#F57C22"/><rect x="${-R * 1.15}" y="${-R * 0.6}" width="${R * 2.3}" height="${R * 0.18}" rx="${R * 0.09}" fill="#E06A12"/>`;
      case "headphones": return `<path d="M${-R * 0.95},${R * 0.05} Q${-R},${-R * 1.25} 0,${-R * 1.25} Q${R},${-R * 1.25} ${R * 0.95},${R * 0.05}" stroke="#2A2A30" stroke-width="${sw(9)}" fill="none"/><rect x="${-R * 1.15}" y="${-R * 0.25}" width="${R * 0.35}" height="${R * 0.55}" rx="${R * 0.12}" fill="#E0483C"/><rect x="${R * 0.8}" y="${-R * 0.25}" width="${R * 0.35}" height="${R * 0.55}" rx="${R * 0.12}" fill="#E0483C"/>`;
      case "veil": return `<path d="M${-R * 1.1},${R * 1.2} Q${-R * 1.3},${-R * 1.3} 0,${-R * 1.2} Q${R * 1.3},${-R * 1.3} ${R * 1.1},${R * 1.2} L${R * 0.85},${R * 0.2} Q${R * 0.9},${-R * 0.95} 0,${-R} Q${-R * 0.9},${-R * 0.95} ${-R * 0.85},${R * 0.2}Z" fill="${col || "#E8E2F2"}" opacity=".9"/>`;
      case "feather": return `<rect x="${-R}" y="${-R * 0.62}" width="${R * 2}" height="${R * 0.18}" fill="#C0392B"/><path d="M${R * 0.4},${-R * 0.7} q${R * 0.3},${-R * 0.7} ${R * 0.1},${-R * 1.3} q${-R * 0.15},${R * 0.6} ${-R * 0.1},${R * 1.3}Z" fill="#F2EEE3"/>`;
      default: return "";
    }
  }
  // torso shape for an outfit; returns [behind-body, body, on-body details]
  function outfit(kind, c, sh) {
    const torso = `M-34,${sh} Q0,${sh - 12} 34,${sh} L38,-170 L-38,-170Z`;
    switch (kind) {
      case "bandage": return ["", `<path d="${torso}" fill="#E8DFC8"/>`, Array.from({ length: 6 }, (_, i) => `<path d="M-38,${sh + 12 + i * 22} L38,${sh + 2 + i * 22}" stroke="#C9BEA2" stroke-width="5"/>`).join("") + `<path d="M-14,-170 L-16,-60 M14,-170 L16,-60" stroke="#E8DFC8" stroke-width="15" stroke-linecap="round"/>`];
      case "armor": return ["", `<path d="${torso}" fill="#9AA3AD"/>`, [0, 1, 2, 3].map((i) => `<path d="M-36,${sh + 30 + i * 30} Q0,${sh + 40 + i * 30} 36,${sh + 30 + i * 30}" stroke="#6E7782" stroke-width="5" fill="none"/>`).join("")];
      case "robe": return ["", `<path d="M-34,${sh} Q0,${sh - 12} 34,${sh} L58,-6 L-58,-6Z" fill="${c}"/>`, `<path d="M0,${sh + 10} L0,-10" stroke="#000" stroke-width="3" opacity=".25"/>`];
      case "dress": return ["", `<path d="M-30,${sh} Q0,${sh - 12} 30,${sh} L62,-70 L-62,-70Z" fill="${c}"/>`, ""];
      case "lab": return ["", `<path d="M-34,${sh} L34,${sh} L44,-130 L-44,-130Z" fill="#EDEDF2"/>`, `<path d="M0,${sh} L0,-130" stroke="#C9C9D2" stroke-width="3"/>`];
      case "suit": return ["", `<path d="${torso}" fill="#22283A"/>`, `<path d="M-14,${sh} L0,${sh + 40} L14,${sh}Z" fill="#F2EEE3"/><path d="M0,${sh + 20} l-7,12 l7,60 l7,-60z" fill="${c}"/>`];
      case "toga": return ["", `<path d="${torso}" fill="#F2EEE3"/>`, `<path d="M-34,${sh + 4} L38,-180" stroke="${c}" stroke-width="16"/>`];
      case "fur": return ["", `<path d="M-36,${sh} Q0,${sh - 10} 36,${sh} L40,-160 l-12,-14 l-10,14 l-12,-14 l-12,14 l-12,-14 l-10,14 Z" fill="#8A5A34"/>`, `<circle cx="-12" cy="${sh + 40}" r="5" fill="#5E3A20"/><circle cx="14" cy="${sh + 80}" r="5" fill="#5E3A20"/>`];
      case "spacesuit": return ["", `<path d="M-40,${sh - 4} Q0,${sh - 18} 40,${sh - 4} L44,-160 L-44,-160Z" fill="#E8ECF2"/>`, `<rect x="-20" y="${sh + 40}" width="40" height="30" rx="4" fill="#3C7FD8"/><circle cx="-8" cy="${sh + 55}" r="4" fill="#E0483C"/><circle cx="8" cy="${sh + 55}" r="4" fill="#5CC7A8"/>`];
      case "stripes": return ["", `<path d="${torso}" fill="${c}"/>`, [0, 1, 2, 3].map((i) => `<path d="M-36,${sh + 25 + i * 30} L36,${sh + 25 + i * 30}" stroke="#F2EEE3" stroke-width="8" opacity=".85"/>`).join("")];
      case "apron": return ["", `<path d="${torso}" fill="${c}"/>`, `<path d="M-22,${sh + 30} L22,${sh + 30} L28,-176 L-28,-176Z" fill="#F2EEE3"/>`];
      case "uniform": return ["", `<path d="${torso}" fill="${c}"/>`, `<rect x="-36" y="-196" width="72" height="12" fill="#1E1F2A"/><circle cx="-14" cy="${sh + 30}" r="5" fill="#F4C542"/><circle cx="-14" cy="${sh + 60}" r="5" fill="#F4C542"/>`];
      case "vest": return ["", `<path d="${torso}" fill="${c}"/>`, `<path d="M-34,${sh} L-12,${sh} L-14,-170 L-38,-170Z M34,${sh} L12,${sh} L14,-170 L38,-170Z" fill="#000" opacity=".3"/>`];
      default: return ["", `<path d="${torso}" fill="${c}"/>`, ""];
    }
  }
  function item(kind, x, y) {
    const T = (svg) => `<g transform="translate(${x.toFixed(1)},${y.toFixed(1)})">${svg}</g>`;
    switch (kind) {
      case "staff": return T(`<path d="M0,-150 L0,190" stroke="#8A5A34" stroke-width="9" stroke-linecap="round"/><circle cy="-160" r="14" fill="#7FD3FF"/><circle cy="-160" r="34" fill="#7FD3FF" opacity=".35" filter="url(#softglow)"/>`);
      case "sword": return T(`<path d="M0,10 L0,-150" stroke="#DCE3EA" stroke-width="10" stroke-linecap="round"/><path d="M-18,10 L18,10" stroke="#C9A24A" stroke-width="8"/>`);
      case "spear": return T(`<path d="M0,170 L0,-170" stroke="#8A5A34" stroke-width="7"/><path d="M0,-200 l-12,34 l24,0z" fill="#DCE3EA"/>`);
      case "torch": return T(`<path d="M0,0 L-6,-90" stroke="#8A5A34" stroke-width="10" stroke-linecap="round"/><path d="M-6,-150 q24,22 6,52 q-20,-10 -16,-28 q-12,14 -6,28 q-22,-22 16,-52z" fill="#FF9A2B"/><circle cx="-6" cy="-115" r="60" fill="#FFB43B" opacity=".35" filter="url(#softglow)"/>`);
      case "scroll": return T(`<rect x="-26" y="-50" width="52" height="64" fill="#F1E3BC"/><rect x="-32" y="-56" width="64" height="12" rx="6" fill="#C9A86A"/><rect x="-32" y="8" width="64" height="12" rx="6" fill="#C9A86A"/>`);
      case "book": return T(`<rect x="-30" y="-40" width="60" height="44" rx="4" fill="#3C7FD8"/><rect x="-26" y="-36" width="52" height="36" fill="#F2EEE3"/>`);
      case "flag": return T(`<path d="M0,40 L0,-180" stroke="#C9C9D2" stroke-width="6"/><path d="M0,-180 L90,-160 L0,-130Z" fill="#E0483C"/>`);
      case "umbrella": return T(`<path d="M0,40 L0,-120" stroke="#1E1F2A" stroke-width="6"/><path d="M-90,-110 Q0,-210 90,-110 Q60,-125 45,-110 Q22,-128 0,-110 Q-22,-128 -45,-110 Q-60,-125 -90,-110Z" fill="#3C7FD8"/>`);
      case "lantern": return T(`<rect x="-18" y="-10" width="36" height="46" rx="6" fill="#FFE07F"/><circle cy="14" r="50" fill="#FFE07F" opacity=".35" filter="url(#softglow)"/><path d="M0,-10 v-16" stroke="#1E1F2A" stroke-width="5"/>`);
      case "shield": return T(`<path d="M-40,-50 L40,-50 L36,20 Q0,60 -36,20Z" fill="#8E2B2B" stroke="#C9A24A" stroke-width="6"/>`);
      case "ankh": return T(`<ellipse cy="-70" rx="16" ry="22" fill="none" stroke="#F4C542" stroke-width="8"/><path d="M0,-48 L0,30 M-24,-40 L24,-40" stroke="#F4C542" stroke-width="8"/>`);
      case "scepter": return T(`<path d="M0,40 L0,-130" stroke="#F4C542" stroke-width="8"/><circle cy="-140" r="16" fill="#E0483C" stroke="#F4C542" stroke-width="5"/>`);
      case "phone": return T(`<rect x="-14" y="-30" width="28" height="48" rx="5" fill="#1E1F2A"/><rect x="-10" y="-26" width="20" height="36" fill="#9AE0FF"/>`);
      case "tablet": return T(`<rect x="-30" y="-40" width="60" height="78" rx="6" fill="#9AE0FF" opacity=".9"/>`);
      case "briefcase": return T(`<rect x="-34" y="10" width="68" height="46" rx="6" fill="#6B4A2F"/><path d="M-12,10 v-10 h24 v10" stroke="#3E2A1C" stroke-width="5" fill="none"/>`);
      case "pickaxe": return T(`<path d="M0,40 L0,-110" stroke="#8A5A34" stroke-width="9"/><path d="M-60,-100 Q0,-150 60,-100 Q0,-125 -60,-100Z" fill="#9AA3AD"/>`);
      case "wand": return T(`<path d="M0,20 L22,-80" stroke="#1E1F2A" stroke-width="6"/><circle cx="24" cy="-88" r="8" fill="#FFF6C8"/><circle cx="24" cy="-88" r="28" fill="#FFF6C8" opacity=".4" filter="url(#softglow)"/>`);
      case "bow": return T(`<path d="M10,-120 Q-50,-30 10,60" stroke="#8A5A34" stroke-width="7" fill="none"/><path d="M10,-120 L10,60" stroke="#F2EEE3" stroke-width="2"/>`);
      case "basket": return T(`<path d="M-36,0 L36,0 L28,40 L-28,40Z" fill="#C9954F"/><circle cx="-12" cy="-4" r="10" fill="#E0483C"/><circle cx="10" cy="-6" r="10" fill="#F4C542"/>`);
      case "microphone": return T(`<rect x="-6" y="-20" width="12" height="40" fill="#1E1F2A"/><circle cy="-32" r="16" fill="#9AA3AD"/>`);
      case "telescope": return T(`<rect x="-10" y="-130" width="22" height="120" rx="6" fill="#C9A24A" transform="rotate(30)"/>`);
      case "cup": return T(`<path d="M-18,-20 L18,-20 L14,16 L-14,16Z" fill="#F2EEE3"/>`);
      case "coin": return T(`<circle r="16" fill="#F4C542" stroke="#C99A2E" stroke-width="4"/><circle r="40" fill="#F4C542" opacity=".25" filter="url(#softglow)"/>`);
      case "food": return T(`<ellipse cx="0" cy="-6" rx="26" ry="16" fill="#D9A05B"/><path d="M-16,-12 q8,-8 16,0" stroke="#B47A3C" stroke-width="4" fill="none"/>`);
      case "rock": return T(`<path d="M-30,10 Q-34,-24 -6,-30 Q30,-34 32,0 Q30,24 0,26 Q-26,26 -30,10Z" fill="#8A7D72"/>`);
      default: return "";
    }
  }

  // figure for wide shots; feet at (0,0), ~430px tall
  const ARMS = {
    idle: [[-30, 70], [-16, 140], [30, 70], [16, 140]], point: [[-30, 70], [-16, 140], [70, -10], [150, -40]],
    point_left: [[-70, -10], [-150, -40], [30, 70], [16, 140]], point_up: [[-30, 70], [-16, 140], [40, -60], [60, -140]],
    arms_up: [[-60, -50], [-80, -130], [60, -50], [80, -130]], wave: [[-30, 70], [-16, 140], [60, -40], [90, -120]],
    think: [[-30, 70], [-16, 140], [55, 40], [10, -40]], facepalm: [[-30, 70], [-16, 140], [50, 20], [8, -70]],
    shrug: [[-70, 40], [-110, -10], [70, 40], [110, -10]], present: [[-80, 30], [-150, 10], [80, 30], [150, 10]],
    scared: [[-50, 20], [-30, -70], [50, 20], [30, -70]], hips: [[-60, 50], [-24, 100], [60, 50], [24, 100]],
    cheer: [[-30, 70], [-16, 140], [50, -50], [70, -140]], notepad: [[-40, 60], [-10, 40], [40, 60], [10, 40]],
    hold_up: [[-30, 70], [-16, 140], [60, -40], [80, -120]], hold: [[-30, 70], [-16, 140], [40, 60], [56, 110]],
    mummy: [[-20, 50], [-40, 0], [20, 50], [40, 0]].map(([x, y]) => [x * 2.5, y]),
    drink: [[-30, 70], [-16, 140], [50, 30], [10, -40]], eat: [[-30, 70], [-16, 140], [50, 30], [8, -36]],
    phone: [[-30, 70], [-16, 140], [48, 10], [30, -58]], read: [[-40, 60], [-10, 40], [40, 60], [10, 40]],
    run: [[-50, 40], [-10, 90], [50, -20], [80, 40]], cough: [[-30, 70], [-16, 140], [44, 26], [-2, -30]],
    carry: [[-50, 60], [-30, 20], [50, 60], [30, 20]],
    push: [[-50, -10], [-130, -30], [50, -10], [130, -30]], lift: [[-60, -60], [-60, -150], [60, -60], [60, -150]],
    fly: [[-80, -20], [-160, -40], [80, -20], [160, -40]], jump: [[-60, -50], [-80, -130], [60, -50], [80, -130]],
    fall: [[-70, -30], [-120, -90], [70, -30], [120, -90]],
  };
  // ---------- actions & body states (animated with o.st = seconds since the line started) ----------
  const ACTIONS = ["drink", "eat", "phone", "read", "run", "sleep", "cough", "point_at", "carry", "swim",
    "walk", "jump", "fall", "push", "lift", "dance", "fly", "wave", "sit"];
  const STATES = ["red_face", "sweat", "tears", "steam", "fire_mouth", "shiver", "sick", "zzz", "dizzy", "glow", "cold", "submerged"];
  function headFill(o) {
    const k = Math.min(1, (o.st || 0) / 1.2);
    if (o.state === "red_face") return mixHex("#0B0D16", "#B3261E", 0.25 + 0.6 * k);
    if (o.state === "sick") return mixHex("#0B0D16", "#3F7A3A", 0.6);
    if (o.state === "cold") return mixHex("#0B0D16", "#3E6FB0", 0.55);
    return INK;
  }
  function mixHex(a, b, k) {
    const p = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
    const A = p(a), B = p(b);
    return "#" + A.map((v, i) => Math.round(v + (B[i] - v) * k).toString(16).padStart(2, "0")).join("");
  }
  function stateFx(R, o) {
    const t = o.st || 0, s = o.state;
    let out = "";
    if (s === "red_face") out += `<circle r="${R * 1.25}" fill="#FF4A2B" opacity="${(0.15 + 0.2 * Math.min(1, t / 1.2)).toFixed(2)}" filter="url(#softglow)"/>`;
    if (s === "steam" || s === "red_face") for (let i = 0; i < 4; i++) {
      const ph = ((t * 0.7 + i * 0.25) % 1), x = (i % 2 ? 1 : -1) * R * (0.35 + 0.25 * i / 3), y = -R * (1.05 + ph * 1.2);
      out += `<circle cx="${(x + Math.sin(t * 3 + i) * R * 0.1).toFixed(1)}" cy="${y.toFixed(1)}" r="${(R * (0.12 + ph * 0.18)).toFixed(1)}" fill="#E8ECF8" opacity="${(0.55 * (1 - ph)).toFixed(2)}"/>`;
    }
    if (s === "sweat" || s === "red_face") for (let i = 0; i < 3; i++) {
      const ph = ((t * 0.8 + i * 0.33) % 1), x = [-0.75, 0.7, 0.85][i] * R, y = -R * 0.35 + ph * R * 1.1;
      out += `<path d="M${x},${y - R * 0.12} q${R * 0.08},${R * 0.12} 0,${R * 0.16} q${-R * 0.08},${-R * 0.04} 0,${-R * 0.16}z" fill="#8FD3FF" opacity="${(1 - ph).toFixed(2)}"/>`;
    }
    if (s === "tears") for (const sx of [-1, 1]) {
      const ph = (t * 0.9) % 1;
      out += `<path d="M${sx * R * 0.32},${R * 0.08} q${sx * R * 0.04},${R * 0.4} 0,${R * (0.3 + ph * 0.5)}" stroke="#8FD3FF" stroke-width="${R * 0.07}" fill="none" stroke-linecap="round" opacity=".9"/>`;
    }
    if (s === "fire_mouth") {
      const f = 1 + Math.sin(t * 18) * 0.12;
      out += `<g transform="translate(${R * 0.25},${R * 0.45}) scale(${f.toFixed(2)})"><path d="M0,0 q${R * 0.6},${-R * 0.3} ${R * 1.3},${-R * 0.1} q${-R * 0.4},${R * 0.2} ${-R * 0.2},${R * 0.4} q${-R * 0.5},${-R * 0.1} ${-R * 1.1},${-R * 0.3}z" fill="#FF7A2B"/><path d="M0,0 q${R * 0.4},${-R * 0.15} ${R * 0.8},${-R * 0.05} q${-R * 0.3},${R * 0.15} ${-R * 0.8},${R * 0.05}z" fill="#FFD23F"/></g>`;
    }
    if (s === "zzz") for (let i = 0; i < 3; i++) {
      const ph = ((t * 0.5 + i / 3) % 1);
      out += `<text x="${(R * (0.6 + ph * 0.6)).toFixed(1)}" y="${(-R * (0.9 + ph * 1.2)).toFixed(1)}" font-family="Inter" font-weight="900" font-size="${(R * (0.35 + ph * 0.3)).toFixed(1)}" fill="#CFE0FF" opacity="${(1 - ph).toFixed(2)}">Z</text>`;
    }
    if (s === "dizzy") for (let i = 0; i < 4; i++) {
      const a = t * 4 + i * Math.PI / 2;
      out += `<circle cx="${(Math.cos(a) * R * 0.7).toFixed(1)}" cy="${(-R * 1.15 + Math.sin(a) * R * 0.18).toFixed(1)}" r="${R * 0.09}" fill="#F6C96B"/>`;
    }
    if (s === "glow") out += `<circle r="${R * 1.4}" fill="#F6C96B" opacity=".25" filter="url(#softglow)"/>`;
    if (s === "cold") for (let i = 0; i < 3; i++) out += `<circle cx="${(R * 0.2 + i * R * 0.25).toFixed(1)}" cy="${(R * 0.55 - i * R * 0.05).toFixed(1)}" r="${(R * (0.1 + i * 0.05)).toFixed(1)}" fill="#E8ECF8" opacity="${(0.5 - i * 0.12).toFixed(2)}"/>`;
    return out;
  }
  // hand-held object for actions (drawn at the hand)
  function actionItem(o) {
    if (o.action === "drink") return o.hold || "cup";
    if (o.action === "eat") return o.hold || "food";
    if (o.action === "phone") return "phone";
    if (o.action === "read") return "book";
    return o.hold;
  }

  const easeIn = (x) => x * x;
  // liquid around the body up to the chest (honey, soup, water...) with a moving surface and ripples
  function liquidFront(color, t, sh) {
    const top = sh + 70, pts = [];
    for (let x = -900; x <= 900; x += 45) pts.push(`${x},${(top + Math.sin(t * 2.4 + x / 60) * 8).toFixed(1)}`);
    const r = 70 + ((t * 40) % 60);
    // a full-width pool surface at chest height that reaches below the screen, so it reads as one pool, not a box
    return `<path d="M-900,900 L${pts.join(" L")} L900,900 Z" fill="${color}" opacity=".95"/>` +
      `<path d="M${pts.join(" L")}" stroke="#FFF1C8" stroke-width="5" fill="none" opacity=".55"/>` +
      `<ellipse cx="0" cy="${top}" rx="${r.toFixed(0)}" ry="${(r / 6).toFixed(1)}" fill="none" stroke="#FFF1C8" stroke-width="3" opacity="${(0.5 - (r - 70) / 140).toFixed(2)}"/>`;
  }
  function figure(o) {
    const R = 52, c = o.color || "#F4B731", t = o.t || 0;
    const sh = -300, hy = -360;
    const pose = (o.action && ARMS[o.action] ? o.action : null) || o.pose || (o.hold ? "hold" : "idle");
    let a = ARMS[pose] || ARMS.idle;
    if (o.action === "dance") {  // arms swing in turn
      const p = Math.sin(t * 5);
      a = [[-50, -20 + p * 40], [-90, -90 + p * 70], [50, -20 - p * 40], [90, -90 - p * 70]];
    }
    if (o.action === "wave") {
      const p = Math.sin(t * 9);
      a = [[-30, 70], [-16, 140], [60, -40], [90 + p * 30, -120]];
    }
    if (o.action === "swim") {  // alternating arm strokes
      const p = Math.sin(t * 3.2);
      a = [[-46, -30 + p * 50], [-40, -110 + p * 90], [46, -30 - p * 50], [40, -110 - p * 90]];
    }
    const armC = o.body === "bandage" ? "#E8DFC8" : o.body === "armor" ? "#9AA3AD" : o.body === "spacesuit" ? "#E8ECF2" : INK;
    const arm = (s, e, h) => `<path d="M${s * 24},${sh + 10} l${e[0]},${e[1]} l${h[0] - e[0]},${h[1] - e[1]}" stroke="${armC}" stroke-width="${armC === INK ? 11 : 16}" fill="none" stroke-linecap="round" stroke-linejoin="round"/>`;
    let bob = Math.sin(t * 2.2) * 3;
    if (o.action === "run") bob = Math.abs(Math.sin(t * 9)) * -14;
    if (o.action === "drink") bob += 0;
    if (o.state === "shiver") bob += Math.sin(t * 60) * 2;
    // jumping / flying lift the WHOLE body (legs too); the shadow stays on the ground
    const lift = o.action === "jump" ? -Math.abs(Math.sin(t * 4)) * 70 : o.action === "fly" ? -110 + Math.sin(t * 2) * 12 : 0;
    const inLiquid = o.state === "submerged" || o.action === "swim";
    if (inLiquid) bob = Math.sin(t * 1.6) * 7;
    const [behind, body, details] = outfit(o.coat === "lab" ? "lab" : o.body, c, sh);
    const legC = o.legs || (o.body === "bandage" ? "#E8DFC8" : o.body === "spacesuit" ? "#E8ECF2" : INK);
    const legW = legC === INK ? 13 : 18;
    const walkAmt = o.walk || (o.action === "run" ? Math.sin(t * 9) * 26 : o.action === "walk" ? Math.sin(t * 6) * 20 : 0);
    o = { ...o, walk: walkAmt };
    const legs = o.walk
      ? `<path d="M-12,-170 L${-14 + o.walk},0 M12,-170 L${14 - o.walk},0" stroke="${legC}" stroke-width="${legW}" stroke-linecap="round"/>`
      : `<path d="M-12,-170 L-16,0 M12,-170 L16,0" stroke="${legC}" stroke-width="${legW}" stroke-linecap="round"/>`;
    const cape = o.cape ? `<path d="M-34,${sh} L34,${sh} L62,-20 L-62,-20Z" fill="${o.cape}" opacity=".95"/>` : "";
    const rim = `<circle cx="0" cy="${hy}" r="${R + 2}" fill="none" stroke="${o.rim || "#9EC8FF"}" stroke-width="3" opacity=".55"/>`;
    const handR = [24 + a[3][0], sh + 10 + a[3][1]];
    const beard = o.beard ? `<path d="M${-R * 0.7},${R * 0.62} Q0,${R * 1.75} ${R * 0.7},${R * 0.62} Q0,${R * 0.95} ${-R * 0.7},${R * 0.62}Z" fill="${o.beard === true ? "#5A4636" : o.beard}"/>` : "";
    const tilt = o.action === "drink" ? -12 : o.action === "sleep" ? 18 : o.action === "cough" ? 10 * Math.max(0, Math.sin((o.st || t) * 8)) : 0;
    const head = `<g transform="rotate(${tilt.toFixed(1)})">${hair(R, o.hair)}<circle r="${R}" fill="${headFill(o)}"/>${eyesFace(R, o.action === "sleep" ? { ...o, expr: "laugh" } : o)}${beard}${headwear(R, o.head, o.head_color)}${stateFx(R, o.action === "sleep" && !o.state ? { ...o, state: "zzz" } : o)}</g>`;
    // whole-body motion: falling over, dancing sway
    const st = o.st != null ? o.st : t;
    const bodyRot = o.action === "fall" ? 80 * easeIn(Math.min(1, st / 0.9)) : o.action === "dance" ? Math.sin(t * 5) * 9 : 0;
    const shadow = `<ellipse cx="0" cy="2" rx="${(60 * (1 + lift / 300)).toFixed(0)}" ry="9" fill="#000" opacity=".35"/>`;
    return `<g transform="rotate(${bodyRot.toFixed(1)})">${shadow}<g transform="translate(0,${lift.toFixed(1)})">${cape}${behind}${legs}<g transform="translate(0,${bob.toFixed(1)})">${body}${details}${arm(-1, a[0], a[1])}${arm(1, a[2], a[3])}` +
      `<g transform="translate(0,${hy})">${head}</g>${item(actionItem(o), handR[0], handR[1])}${rim}` +
      (pose === "notepad" ? `<rect x="-26" y="${sh + 60}" width="52" height="64" rx="6" fill="#9AE0FF" opacity=".9"/>` : "") + `</g>` +
      `</g>` + (inLiquid ? liquidFront(o.liquid || "#D9961E", t, sh) : "") + `</g>`;
  }
  function eyesFace(R, o) {
    if (o.eyes === "glow") {
      const g = o.glow || "#FF5A4E";
      return [-1, 1].map((sx) => `<ellipse cx="${sx * R * 0.32}" cy="${-R * 0.05}" rx="${R * 0.12}" ry="${R * 0.09}" fill="${g}"/><circle cx="${sx * R * 0.32}" cy="${-R * 0.05}" r="${R * 0.3}" fill="${g}" opacity=".35" filter="url(#softglow)"/>`).join("");
    }
    const f = face(R, o.expr || "neutral", o.glasses);
    const k = o.talk || 0;  // lip-sync: the mouth opens with the voice
    if (k < 0.05 || o.action === "drink" || o.action === "eat" || o.action === "sleep") return f;
    return f + `<ellipse cx="0" cy="${R * 0.42}" rx="${R * 0.24}" ry="${R * 0.12}" fill="${INK}"/>` +
      `<ellipse cx="0" cy="${R * 0.42}" rx="${R * (0.12 + 0.08 * k)}" ry="${R * (0.03 + 0.11 * k)}" fill="#3A0F14"/>` +
      `<ellipse cx="0" cy="${R * (0.45 + 0.06 * k)}" rx="${R * 0.07}" ry="${R * 0.03 * k}" fill="#E26A6A"/>`;
  }
  // big close-up reaction shot (head + shoulders), centred
  function closeup(o) {
    const R = 300, c = o.color || "#F4B731", t = o.t || 0;
    const ring = o.ring || "#F6C96B";
    const breathe = Math.sin(t * 1.6) * 6;
    const shoulders = o.body === "bandage" ? "#E8DFC8" : o.body === "armor" ? "#9AA3AD" : o.body === "spacesuit" ? "#E8ECF2" : o.coat === "lab" || o.body === "lab" ? "#EDEDF2" : o.body === "suit" ? "#22283A" : c;
    const wraps = o.body === "bandage" ? [0, 1, 2].map((i) => `<path d="M-420,${330 + i * 70} L420,${290 + i * 70}" stroke="#C9BEA2" stroke-width="16"/>`).join("") : "";
    const beard = o.beard ? `<path d="M${-R * 0.7},${R * 0.62} Q0,${R * 1.75} ${R * 0.7},${R * 0.62} Q0,${R * 0.95} ${-R * 0.7},${R * 0.62}Z" fill="${o.beard === true ? "#5A4636" : o.beard}"/>` : "";
    return `<g transform="translate(540,${1180 + breathe})">${o.cape ? `<path d="M-460,560 Q-460,220 -200,210 L200,210 Q460,220 460,560Z" fill="${o.cape}"/>` : ""}<path d="M-420,560 Q-420,250 -180,230 L180,230 Q420,250 420,560Z" fill="${shoulders}"/>${wraps}` +
      `<g transform="translate(0,-40)">${hair(R, o.hair)}<circle r="${R + 26}" fill="${ring}" opacity=".22" filter="url(#softglow)"/><circle r="${R}" fill="${INK}"/><circle r="${R + 6}" fill="none" stroke="${ring}" stroke-width="7" opacity=".85"/>` +
      `<circle r="${R + 40}" fill="none" stroke="${ring}" stroke-width="2" opacity=".25"/><circle r="${R + 80}" fill="none" stroke="${ring}" stroke-width="1.5" opacity=".15"/>${eyesFace(R, o)}${beard}${headwear(R, o.head, o.head_color)}${stateFx(R, o)}</g>${closeupAction(o)}</g>`;
  }
  function closeupAction(o) {
    const t = o.st || 0;
    if (o.action === "drink") {
      const lift = Math.min(1, t / 0.6), tip = Math.min(1, t / 1.2) * -25;
      return `<g transform="translate(${230 - 40 * lift},${(400 - 230 * lift).toFixed(1)}) rotate(${tip.toFixed(1)})"><path d="M-70,-110 L70,-110 L55,90 L-55,90Z" fill="#CFE6FF" opacity=".55" stroke="#E8F2FF" stroke-width="6"/><path d="M-62,-40 L62,-40 L55,90 L-55,90Z" fill="#7FC8FF" opacity=".6"/></g>` +
        `<circle cx="${270 - 40 * lift}" cy="${(490 - 230 * lift).toFixed(1)}" r="62" fill="#0B0D16"/>`;
    }
    if (o.action === "eat") {
      const lift = Math.min(1, t / 0.6);
      return `<g transform="translate(${160 - 30 * lift},${(330 - 230 * lift).toFixed(1)}) rotate(-30)">${window.drawProp ? `<g transform="scale(.9)">${(window.CUSTOM_OBJ && window.CUSTOM_OBJ[o.hold]) || window.drawProp(o.hold || "bread")}</g>` : ""}</g><circle cx="${200 - 30 * lift}" cy="${(420 - 230 * lift).toFixed(1)}" r="62" fill="#0B0D16"/>`;
    }
    return "";
  }

  const SYNAPTIC = { color: "#F4B731", hair: "tuft", glasses: true };
  // ready-made cast; scripts can also define brand-new characters from the same parts
  const PEOPLE = {
    person: { color: "#E0643C" }, man: { color: "#E0643C" }, woman: { color: "#9B6AD8", hair: "ponytail" },
    child: { color: "#E87AB0", scale: 0.72 }, scientist: { coat: "lab", glasses: true }, elder: { color: "#5FA8E8", hair: "curly" },
    worker: { color: "#C98A4A", head: "headband", hold: "pickaxe" }, soldier: { color: "#6B7A4A", body: "uniform", head: "cap", head_color: "#4E5A34" },
    farmer: { color: "#8A6A3E", head: "safari", hold: "basket" }, king: { color: "#8E2B2B", body: "robe", head: "crown", cape: "#5A1A1A", hold: "scepter", beard: true },
    queen: { color: "#7A3A9A", body: "dress", head: "queen_crown", hair: "bun" }, pharaoh: { color: "#F2EEE3", body: "robe", head: "nemes", hold: "ankh" },
    mummy: { body: "bandage", head: "mummy_wrap", eyes: "glow", pose: "mummy" }, knight: { body: "armor", head: "knight_helmet", hold: "sword", cape: "#2F4C80" },
    roman: { color: "#C0392B", body: "toga", head: "roman_helmet", hold: "spear" }, viking: { color: "#6B4A2F", body: "fur", head: "viking", beard: "#C98A4A", hold: "shield" },
    astronaut: { body: "spacesuit", head: "astronaut" }, pirate: { color: "#C0392B", body: "stripes", head: "pirate", hold: "sword" },
    caveman: { body: "fur", hair: "curly", hold: "rock", beard: "#3A2A20" }, monk: { color: "#C98A4A", body: "robe", head: "hood", head_color: "#8A5A34" },
    wizard: { color: "#3B3A8A", body: "robe", head: "wizard", beard: "#E8E2F2", hold: "staff" }, doctor: { coat: "lab", head: "headband", head_color: "#9AE0FF" },
    chef: { color: "#F2EEE3", body: "apron", head: "chef" }, explorer: { color: "#C9A86A", body: "vest", head: "safari", hold: "lantern" },
    miner: { color: "#4A5A6A", head: "miner", hold: "pickaxe" }, police: { color: "#2F4C80", body: "uniform", head: "cap", head_color: "#1E2A44" },
    businessman: { color: "#3C7FD8", body: "suit", hold: "briefcase" }, samurai: { color: "#5A1A1A", body: "armor", head: "headband", hold: "sword" },
    priest: { color: "#F2EEE3", body: "robe", hold: "book" }, greek: { color: "#3C7FD8", body: "toga", head: "laurel", beard: "#E8E2F2", hold: "scroll" },
    native: { color: "#A9743F", body: "vest", head: "feather", hold: "bow" }, nurse: { color: "#9AE0FF", body: "dress", head: "cap", head_color: "#F2EEE3" },
  };
  let CAST = {};
  window.CINE = {
    DEFS,
    BACKGROUNDS: Object.keys(BG),
    background(name, seed) {
      const r = rng(seed || 7);
      if (BG[name]) return DEFS + BG[name](r);
      if (BG[MAP_OLD[name]]) return DEFS + BG[MAP_OLD[name]](r);
      // any other flat background: darkened, blurred, moody
      return DEFS + `<g filter="url(#bgblur)">${window.drawBackground(name, "night", seed)}</g><rect width="${W}" height="${H}" fill="#0A0F2A" opacity=".55"/>` +
        `<defs><filter id="bgblur"><feGaussianBlur stdDeviation="3"/></filter></defs>`;
    },
    figure, closeup, SYNAPTIC, PEOPLE, HEADWEAR, OUTFITS, ITEMS, ACTIONS, STATES,
    setCast(c) { CAST = c || {}; },
    lookup(name) { return CAST[name] || PEOPLE[name] || null; },
    synaptic(o) { return figure({ ...SYNAPTIC, ...o }); },
    synapticCloseup(o) { return closeup({ ...SYNAPTIC, ...o }); },
    closeupOf(name, o) { const p = this.lookup(name); return p ? closeup({ ...p, ...o }) : closeup({ ...SYNAPTIC, ...o }); },
    personProp(name, t, extra) {
      const L = window.ANIMALS_LIB;
      if (L && L.ANIMALS[name]) {
        const ex = Object.fromEntries(Object.entries(extra || {}).filter(([, v]) => v != null));
        return L.animal({ kind: name, ...ex, t });
      }
      if (L && L.FURNITURE[name]) return L.FURNITURE[name]();
      const OB = window.OBJECTS_LIB;
      if (OB && OB.O[name]) return OB.O[name]({ t, ...(extra || {}) });
      const p = this.lookup(name); if (!p) return null;
      const ex = Object.fromEntries(Object.entries(extra || {}).filter(([, v]) => v != null && !(typeof v === "number" && isNaN(v))));
      const sc = p.scale || 0.8; return `<g transform="scale(${sc})">${figure({ expr: "neutral", ...p, ...ex, t })}</g>`;
    },
    vignette: `<rect width="${W}" height="${H}" fill="url(#vig)"/>`,
    effects(type, local) {
      let out = "";
      if (type === "speed_lines") {
        for (let i = 0; i < 70; i++) { const a = (i * 137.5) % 360 * Math.PI / 180, d = ((i * 53 + local * 900) % 1100) + 80, l = 40 + (i % 5) * 30; out += `<line x1="${540 + Math.cos(a) * d}" y1="${760 + Math.sin(a) * d}" x2="${540 + Math.cos(a) * (d + l)}" y2="${760 + Math.sin(a) * (d + l)}" stroke="#DCE8FF" stroke-width="2.5" opacity="${(0.3 + (i % 3) * 0.2).toFixed(2)}"/>`; }
      } else if (type === "dust") {
        for (let i = 0; i < 40; i++) { const x = (i * 173 + Math.sin(local + i) * 30) % 1080, y = (i * 311 - local * 30 + 4000) % 1920; out += `<circle cx="${x.toFixed(0)}" cy="${y.toFixed(0)}" r="${2 + (i % 3)}" fill="#FFE7B0" opacity=".35"/>`; }
      } else if (type === "light_rays") {
        for (let i = 0; i < 5; i++) out += `<path d="M${380 + i * 80},0 L${180 + i * 170},1920 L${300 + i * 170},1920 Z" fill="#CFE6FF" opacity="${(0.05 + 0.02 * Math.sin(local * 1.5 + i)).toFixed(3)}"/>`;
      } else if (type === "stars") {
        for (let i = 0; i < 40; i++) { const x = (i * 211) % 1080, y = (i * 389) % 1500, k = (Math.sin(local * 3 + i) + 1) / 2; out += `<circle cx="${x}" cy="${y}" r="${(1 + k * 2.5).toFixed(1)}" fill="#fff" opacity="${(0.3 + k * 0.6).toFixed(2)}"/>`; }
      }
      return out;
    },
  };
})();
