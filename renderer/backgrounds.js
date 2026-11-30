// Flat 2D backgrounds, 1080x1920. Ground line ~1300; character stands at y=1560.
(function () {
  const W = 1080, H = 1920, G = 1300;
  function rng(seed) { let s = seed >>> 0 || 1; return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296); }
  const rect = (x, y, w, h, f, extra = "") => `<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="${f}" ${extra}/>`;
  const sky = (top, bottom, id) =>
    `<defs><linearGradient id="${id}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${top}"/><stop offset="1" stop-color="${bottom}"/></linearGradient></defs>${rect(0, 0, W, H, `url(#${id})`)}`;
  const ground = (c1, c2, y = G) => rect(0, y, W, H - y, c1) + rect(0, y, W, 14, c2);
  const MOODS = {
    day: null,
    dusk: "#FF8A3D",
    night: "#0B1430",
  };

  function buildings(r, y, n, colors, opts = {}) {
    let s = "", x = -30;
    while (x < W + 30) {
      const w = 130 + r() * 120, h = (opts.min || 260) + r() * (opts.var || 300);
      const c = colors[Math.floor(r() * colors.length)];
      s += rect(x, y - h, w, h + 4, c);
      if (opts.roof) s += rect(x - 6, y - h - 14, w + 12, 18, opts.roof);
      const cols = Math.max(2, Math.floor(w / 46)), rows = Math.floor(h / 70);
      for (let i = 0; i < cols; i++) for (let j = 0; j < rows; j++) {
        const lit = opts.night ? r() < 0.55 : true;
        s += rect(x + 16 + i * ((w - 28) / cols), y - h + 26 + j * 70, 22, 38, lit ? (opts.window || "#3A4F7A") : "#1B2238", opts.night && lit ? 'opacity=".9"' : "");
      }
      x += w + (opts.gap || 0);
    }
    return s;
  }

  function tree(x, y, s = 1, c = "#3F8F4E", trunk = "#6B4A2F") {
    return `<g transform="translate(${x},${y}) scale(${s})">${rect(-12, -90, 24, 90, trunk)}<circle cx="0" cy="-150" r="80" fill="${c}"/><circle cx="-55" cy="-110" r="55" fill="${c}"/><circle cx="55" cy="-110" r="55" fill="${c}"/></g>`;
  }
  function pine(x, y, s = 1, c = "#2F6B48") {
    return `<g transform="translate(${x},${y}) scale(${s})">${rect(-10, -40, 20, 40, "#5A3D26")}<path d="M0,-300 L90,-40 L-90,-40 Z" fill="${c}"/><path d="M0,-360 L70,-170 L-70,-170 Z" fill="${c}"/></g>`;
  }
  function cloud(x, y, s = 1, c = "#fff", o = 0.9) {
    return `<g transform="translate(${x},${y}) scale(${s})" opacity="${o}"><ellipse cx="0" cy="0" rx="90" ry="40" fill="${c}"/><ellipse cx="-60" cy="12" rx="60" ry="30" fill="${c}"/><ellipse cx="60" cy="10" rx="70" ry="32" fill="${c}"/></g>`;
  }
  function stars(r, n, maxY = 1200) {
    let s = "";
    for (let i = 0; i < n; i++) s += `<circle cx="${r() * W}" cy="${r() * maxY}" r="${1 + r() * 3}" fill="#fff" opacity="${0.4 + r() * 0.6}"/>`;
    return s;
  }
  function cobbles(r, y, base, line) {
    let s = rect(0, y, W, H - y, base);
    for (let row = 0; row < 14; row++) for (let i = 0; i < 12; i++) {
      const yy = y + 20 + row * 48, xx = (i * 100 + (row % 2) * 50) - 20;
      s += `<rect x="${xx}" y="${yy}" width="88" height="38" rx="8" fill="none" stroke="${line}" stroke-width="3" opacity=".5"/>`;
    }
    return s;
  }

  const BG = {
    city(r) {
      return sky("#9FC9EA", "#DCEBF5", "gcity") + cloud(200, 300, 1.2) + cloud(820, 420) +
        buildings(r, G, 0, ["#7C8CA6", "#8E9DB5", "#6B7A93"], { min: 420, var: 380 }) +
        buildings(r, G, 0, ["#C9A27E", "#B88E6B", "#D7B590", "#A37C5E"], { min: 220, var: 240, gap: 8 }) +
        ground("#8B8F98", "#6F737C") + rect(0, G + 220, W, 12, "#E6E6E6", 'opacity=".6"');
    },
    old_town(r) {
      return sky("#8FA7C2", "#C9D3DE", "gold") +
        buildings(r, G, 0, ["#9E5B45", "#B06A50", "#8A7563", "#A88A72", "#7E5E4C"], { min: 380, var: 260, window: "#33405C", roof: "#5B4335" }) +
        cobbles(r, G, "#9A9894", "#6E6C69");
    },
    desert(r) {
      return sky("#F5B97F", "#F8D7A6", "gdes") + `<circle cx="820" cy="420" r="110" fill="#FFE7B0" opacity=".8"/>` +
        `<path d="M0,1180 Q180,1080 380,1150 Q560,1060 760,1140 Q920,1090 1080,1150 L1080,1320 L0,1320 Z" fill="#C9875A"/>` +
        `<path d="M600,1180 L660,1020 L820,1020 L880,1180 Z" fill="#B5714A"/>` +
        ground("#E3A970", "#D49660") + Array.from({ length: 40 }, () => `<ellipse cx="${r() * W}" cy="${G + 40 + r() * 600}" rx="${4 + r() * 8}" ry="3" fill="#C98B55" opacity=".7"/>`).join("");
    },
    farm(r) {
      let wheat = "";
      for (let i = 0; i < 140; i++) { const x = r() * W, y = G + 20 + r() * 560; wheat += `<path d="M${x},${y} l${-4 + r() * 8},-34" stroke="#C99B2E" stroke-width="4" stroke-linecap="round"/>`; }
      return sky("#7FB6E6", "#CFE6F7", "gfarm") + cloud(240, 360, 1.1) + cloud(860, 260, .8) +
        `<path d="M0,1230 Q300,1150 600,1220 Q850,1170 1080,1220 L1080,1320 L0,1320Z" fill="#8DBA5C"/>` +
        `<g transform="translate(120,1300)">${rect(0, -170, 220, 170, "#E8DFCF")}<path d="M-20,-170 L110,-260 L240,-170Z" fill="#C0473A"/>${rect(85, -90, 50, 90, "#7A5A3E")}</g>` +
        ground("#E3BE52", "#CFA63E") + wheat;
    },
    beach(r) {
      return sky("#7CC3F0", "#D4EEFB", "gbea") + `<circle cx="850" cy="330" r="90" fill="#FFF1A8"/>` + cloud(260, 380) +
        rect(0, 1080, W, 240, "#2E8BC0") + `<path d="M0,1100 Q90,1085 180,1100 T360,1100 T540,1100 T720,1100 T900,1100 T1080,1100" stroke="#fff" stroke-width="6" fill="none" opacity=".5"/>` +
        ground("#F2D49B", "#E4C07F");
    },
    underwater(r) {
      let s = sky("#1F7FB8", "#0B2F52", "gund");
      for (let i = 0; i < 6; i++) s += `<path d="M${100 + i * 170},0 L${40 + i * 170},1300 L${140 + i * 170},1300 Z" fill="#fff" opacity=".05"/>`;
      for (let i = 0; i < 30; i++) s += `<circle cx="${r() * W}" cy="${r() * 1300}" r="${3 + r() * 10}" fill="none" stroke="#BFE9FF" stroke-width="3" opacity=".5"/>`;
      for (let i = 0; i < 9; i++) { const x = r() * W; s += `<path d="M${x},${G + 10} q-30,-80 0,-160 q30,-80 0,-160" stroke="#2E9E6B" stroke-width="16" fill="none" stroke-linecap="round"/>`; }
      return s + ground("#C9B27A", "#B39A63");
    },
    space(r) {
      return sky("#060A1F", "#1A1446", "gspa") + stars(r, 160, 1900) +
        `<circle cx="820" cy="430" r="150" fill="#E07B4F"/><ellipse cx="820" cy="430" rx="250" ry="40" fill="none" stroke="#F5C08A" stroke-width="12" opacity=".8" transform="rotate(-15 820 430)"/>` +
        `<path d="M0,1340 Q540,1180 1080,1340 L1080,1920 L0,1920 Z" fill="#8C8C9A"/>` +
        Array.from({ length: 10 }, () => `<ellipse cx="${r() * W}" cy="${1400 + r() * 450}" rx="${20 + r() * 50}" ry="${8 + r() * 14}" fill="#6E6E7C"/>`).join("");
    },
    ancient(r) {
      let s = sky("#F2C38A", "#F7E2B8", "ganc") + `<circle cx="830" cy="380" r="100" fill="#FFF1C2" opacity=".85"/>` +
        `<path d="M520,1300 L760,980 L1000,1300Z" fill="#D9A866"/><path d="M760,980 L1000,1300 L840,1300Z" fill="#C08B4C"/>`;
      let x = -20;
      while (x < 1100) {
        const w = 140 + r() * 110, h = 140 + r() * 160, c = ["#D8B583", "#CFA86F", "#E2C291"][Math.floor(r() * 3)];
        s += rect(x, G - h, w, h, c) + rect(x + w * 0.4, G - 80, 44, 80, "#7A5A3E") + rect(x + 18, G - h + 30, 30, 30, "#8A6A48");
        x += w + 10;
      }
      const palm = (px) => `<path d="M${px},${G} q-10,-120 10,-230" stroke="#7A5A3E" stroke-width="16" fill="none"/>` +
        [-60, -20, 20, 60].map((a) => `<ellipse cx="${px + 10}" cy="${G - 236}" rx="80" ry="18" fill="#4E9A4A" transform="rotate(${a} ${px + 10} ${G - 236})"/>`).join("");
      s += palm(120) + palm(960);
      return s + ground("#E3BE84", "#CFA86F");
    },
    deep_space(r) {
      return sky("#050816", "#141A3A", "gdsp") + stars(r, 220, 1920) +
        `<circle cx="180" cy="300" r="3" fill="#fff"/><ellipse cx="760" cy="1500" rx="420" ry="160" fill="#2A2F6B" opacity=".25"/>`;
    },
    lab(r) {
      let s = rect(0, 0, W, G, "#DDE7EC");
      for (let x = 0; x < W; x += 90) for (let y = 0; y < G; y += 90) s += `<rect x="${x}" y="${y}" width="88" height="88" fill="none" stroke="#C5D2D9" stroke-width="2"/>`;
      s += rect(0, 860, W, 22, "#9AA9B3") + rect(0, 560, W, 18, "#9AA9B3");
      const flask = (x, y, c) => `<path d="M${x - 14},${y - 70} h28 v24 l26,46 h-80 l26,-46z" fill="${c}" opacity=".85" stroke="#fff" stroke-width="3"/>`;
      for (let i = 0; i < 7; i++) s += flask(90 + i * 150, 556, ["#5CC7A8", "#F27C6B", "#7FA8F2", "#F2C14E"][i % 4]);
      s += rect(0, 1080, W, 30, "#5D6B78") + rect(0, 1110, W, 190, "#7A8894");
      return s + ground("#B9C3C9", "#A3AEB5");
    },
    body(r) {
      let s = sky("#E8798A", "#B8455D", "gbod");
      for (let i = 0; i < 18; i++) { const x = r() * W, y = r() * 1800, rr = 30 + r() * 50; s += `<ellipse cx="${x}" cy="${y}" rx="${rr}" ry="${rr * 0.6}" fill="#D93B4F" stroke="#A82638" stroke-width="6" opacity=".8"/><ellipse cx="${x}" cy="${y}" rx="${rr * 0.45}" ry="${rr * 0.22}" fill="#A82638" opacity=".6"/>`; }
      s += `<path d="M0,1320 Q270,1260 540,1320 T1080,1320 L1080,1920 L0,1920 Z" fill="#9E3049"/>`;
      return s;
    },
    forest(r) {
      let s = sky("#A8D5E2", "#E2F2E6", "gfor");
      for (let i = 0; i < 9; i++) s += pine(i * 135 - 20, 1200, 1.2, "#5E9C76");
      for (let i = 0; i < 7; i++) s += pine(i * 170 + 40, 1300, 1.5, "#2F6B48");
      return s + ground("#5E8C45", "#4C7737");
    },
    snow(r) {
      let s = sky("#9CC4E4", "#E6F1F8", "gsno") +
        `<path d="M-50,1250 L250,700 L420,1000 L600,620 L900,1150 L1130,800 L1130,1300 L-50,1300Z" fill="#8FA4BC"/>` +
        `<path d="M250,700 L300,790 L210,790Z M600,620 L670,740 L530,740Z" fill="#fff"/>`;
      for (let i = 0; i < 70; i++) s += `<circle cx="${r() * W}" cy="${r() * 1900}" r="${3 + r() * 5}" fill="#fff" opacity=".85"/>`;
      return s + ground("#F4F8FB", "#DCE7EF");
    },
    night(r) {
      return sky("#0B1430", "#28356A", "gnig") + stars(r, 90, 900) + `<circle cx="820" cy="360" r="80" fill="#F5F0D2"/><circle cx="850" cy="340" r="70" fill="#0E1838"/>` +
        buildings(r, G, 0, ["#1A2244", "#222B52", "#151C3A"], { min: 300, var: 420, night: true, window: "#F5D36B" }) +
        ground("#2B3150", "#202640");
    },
    room(r) {
      return rect(0, 0, W, G, "#E9D8C0") + rect(0, 0, W, 60, "#D9C4A8") +
        `<g transform="translate(640,380)">${rect(0, 0, 300, 380, "#9CC9EA")}${rect(0, 0, 300, 380, "none", 'stroke="#fff" stroke-width="20"')}${rect(140, 0, 20, 380, "#fff")}${rect(0, 180, 300, 20, "#fff")}</g>` +
        `<g transform="translate(120,460)">${rect(0, 0, 200, 150, "#F4B731")}${rect(0, 0, 200, 150, "none", 'stroke="#6B4A2F" stroke-width="14"')}</g>` +
        rect(0, 1240, W, 60, "#C9AE8C") + ground("#B98A5E", "#A87A50");
    },
    castle(r) {
      let s = sky("#9DB8D6", "#DCE5EE", "gcas");
      const tower = (x, h) => rect(x, G - h, 150, h, "#9A9488") + Array.from({ length: 4 }, (_, i) => rect(x + i * 40, G - h - 30, 26, 32, "#9A9488")).join("") + rect(x + 55, G - h + 60, 40, 70, "#3D3A35", 'rx="20"');
      s += tower(60, 640) + tower(870, 700) + rect(200, G - 460, 680, 460, "#AAA498") + Array.from({ length: 17 }, (_, i) => rect(200 + i * 40, G - 490, 26, 32, "#AAA498")).join("");
      s += `<path d="M470,${G} v-160 q70,-80 140,0 v160z" fill="#4A3B2C"/>` + `<path d="M135,${G - 670} v-90 l60,25 l-60,25" fill="#C0473A" stroke="#555" stroke-width="5"/>`;
      return s + ground("#7E9C5A", "#6B874B");
    },
    jungle(r) {
      let s = sky("#8BC79E", "#D5EBC9", "gjun");
      for (let i = 0; i < 26; i++) { const x = r() * W, y = 200 + r() * 1000; s += `<ellipse cx="${x}" cy="${y}" rx="${80 + r() * 90}" ry="${40 + r() * 40}" fill="${["#2E7D4F", "#3E9C5E", "#256B43"][i % 3]}" transform="rotate(${-30 + r() * 60} ${x} ${y})"/>`; }
      return s + ground("#4F7A3A", "#3F6830");
    },
    volcano(r) {
      return sky("#3B1A1A", "#C7552C", "gvol") +
        `<path d="M80,1300 L430,560 L650,560 L1000,1300Z" fill="#4A3330"/><path d="M430,560 L650,560 L600,650 L540,610 L480,660Z" fill="#FF6A2B"/>` +
        `<path d="M540,560 Q480,300 600,120 Q640,320 700,240 Q680,420 540,560" fill="#8A8380" opacity=".6"/>` +
        ground("#2E2220", "#1E1614");
    },
    sky(r) {
      return sky("#5FA8E8", "#CFE8FA", "gsky") + cloud(200, 400, 1.6) + cloud(820, 700, 1.3) + cloud(400, 1100, 1.8) + cloud(900, 1500, 1.5) + cloud(150, 1750, 1.4);
    },
    dark(r) {
      return sky("#1C1D2B", "#2A2C40", "gdrk") + rect(0, G, W, H - G, "#23243A");
    },
    paper(r) {
      return sky("#E9D6A8", "#D9BE86", "gpap") + rect(0, G, W, H - G, "#6E4A2E") + rect(0, G, W, 16, "#5A3A22");
    },
    hospital(r) {
      return rect(0, 0, W, G, "#E3F1F2") + rect(0, 700, W, 16, "#9CC9CC") +
        `<g transform="translate(150,330)">${rect(0, 0, 160, 160, "#fff", 'rx="16"')}${rect(60, 25, 40, 110, "#E0483C")}${rect(25, 60, 110, 40, "#E0483C")}</g>` +
        `<g transform="translate(620,380)">${rect(0, 0, 320, 220, "#2B3A4A", 'rx="12"')}<path d="M20,120 h60 l20,-50 l30,100 l25,-70 l20,20 h125" stroke="#5CF2A0" stroke-width="8" fill="none"/></g>` +
        ground("#CDE3E5", "#B5D2D5");
    },
    ocean(r) {
      let s = sky("#7CC3F0", "#D4EEFB", "gocn") + cloud(260, 360) + cloud(860, 520, .8);
      s += rect(0, 1000, W, H - 1000, "#2A7FB5");
      for (let i = 0; i < 14; i++) s += `<path d="M${-60 + (i % 4) * 300},${1060 + i * 60} q75,-30 150,0 t150,0" stroke="#fff" stroke-width="6" fill="none" opacity=".35"/>`;
      return s;
    },
    factory(r) {
      return sky("#A9B3BD", "#D8DDE2", "gfac") +
        `<g fill="#6E6A66">${rect(80, 760, 60, 360, "#6E6A66")}${rect(240, 700, 60, 420, "#6E6A66")}</g>` +
        `<circle cx="110" cy="700" r="50" fill="#9A9690" opacity=".6"/><circle cx="270" cy="640" r="60" fill="#9A9690" opacity=".6"/>` +
        `<path d="M0,1300 V1100 L180,980 V1100 L360,980 V1100 L540,980 V1100 L720,980 V1100 L900,980 V1100 L1080,980 V1300Z" fill="#8A5A44"/>` +
        ground("#6F6F72", "#5A5A5D");
    },
    classroom(r) {
      return rect(0, 0, W, G, "#F1E3C6") + `<g transform="translate(120,360)">${rect(0, 0, 840, 460, "#2F5D46", 'rx="10"')}${rect(0, 0, 840, 460, "none", 'stroke="#8A5A3B" stroke-width="22" rx="10"')}<path d="M80,120 h300 M80,200 h420 M80,280 h220" stroke="#E8F0EA" stroke-width="8" opacity=".7" stroke-linecap="round"/></g>` +
        ground("#B78B5F", "#A47A50");
    },
  };

  window.BACKGROUNDS = Object.keys(BG);
  window.drawBackground = function (name, mood, seed) {
    const r = rng(seed || 7);
    const fn = BG[name] || BG.city;
    let s = fn(r);
    if (mood && MOODS[mood]) s += `<rect x="0" y="0" width="${W}" height="${H}" fill="${MOODS[mood]}" opacity="${mood === "night" ? 0.45 : 0.22}"/>`;
    return s;
  };
  window.GROUND_Y = G;
})();
