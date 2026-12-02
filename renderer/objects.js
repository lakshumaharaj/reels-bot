// 80+ ready-made objects in the house 2D style: sky & space, buildings, vehicles, nature, food, everyday things.
// Each is f(o) -> SVG with feet at (0,0) (floating things are drawn above 0). o = {t, cover, state}.
// "cover": a colour that slowly coats the object (e.g. Earth being covered in red soup), with drips.
(function () {
  const R = (x, y, w, h, f, rx = 0, ex = "") => `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${rx}" fill="${f}" ${ex}/>`;
  const C = (x, y, r, f, ex = "") => `<circle cx="${x}" cy="${y}" r="${r}" fill="${f}" ${ex}/>`;
  const E = (x, y, rx, ry, f, ex = "") => `<ellipse cx="${x}" cy="${y}" rx="${rx}" ry="${ry}" fill="${f}" ${ex}/>`;
  const P = (d, f, ex = "") => `<path d="${d}" fill="${f}" ${ex}/>`;
  const wins = (x, y, cols, rows, w, h, gx, gy, t, seed = 1) => {
    let s = "";
    for (let r = 0; r < rows; r++) for (let c = 0; c < cols; c++) {
      const on = ((r * 7 + c * 13 + seed * 5) % 5) > 1;
      const flick = on && ((r * 3 + c + seed) % 11 === 0) ? 0.5 + 0.5 * Math.sin(t * 3 + r + c) : 1;
      s += R(x + c * gx, y + r * gy, w, h, on ? "#FFD98A" : "#2A3350", 2, `opacity="${on ? (0.85 * flick).toFixed(2) : 1}"`);
    }
    return s;
  };
  const wheel = (x, y, r, t) => C(x, y, r, "#1B1E2B") + C(x, y, r * 0.45, "#8A94A6") + `<path d="M${x - r * 0.4},${y} L${x + r * 0.4},${y}" stroke="#1B1E2B" stroke-width="4" transform="rotate(${(t * 360) % 360},${x},${y})"/>`;
  const sphere = (cy, r, base, extra, o, ring) => {
    const id = "s" + Math.round(r * 7 + cy);
    let s = `<defs><clipPath id="${id}"><circle cx="0" cy="${cy}" r="${r}"/></clipPath></defs>` + (ring || "") + C(0, cy, r, base) + `<g clip-path="url(#${id})">${extra}`;
    if (o.cover) {  // a coat that pours over the sphere from the top, with drips
      const k = Math.min(1, (o.st != null ? o.st : o.t) / 2.5), top = cy - r, lvl = top + k * r * 2.2;
      let d = `M${-r - 10},${top - 10} L${r + 10},${top - 10} L${r + 10},${lvl}`;
      for (let x = r; x >= -r; x -= r / 5) d += ` L${x},${lvl + Math.sin(x * 0.08 + o.t * 2) * 10 + ((Math.abs(x * 7) % 3) * 12)}`;
      s += P(d + ` L${-r - 10},${lvl} Z`, o.cover, 'opacity=".93"') + E(-r * 0.35, top + k * r * 0.5, r * 0.3, r * 0.08, "#FFFFFF", 'opacity=".25"');
    }
    // surface texture (fine speckles) and real shading: lit from the top-left, a soft terminator on the bottom-right
    let tex = "";
    for (let i = 0; i < 40; i++) { const a = i * 2.39996, d = r * Math.sqrt((i + 0.5) / 40); tex += C((Math.cos(a) * d).toFixed(1), (cy + Math.sin(a) * d).toFixed(1), (r * (0.015 + (i % 4) * 0.008)).toFixed(1), i % 2 ? "#000000" : "#FFFFFF", `opacity="${i % 2 ? 0.08 : 0.06}"`); }
    s += tex + C(0, cy, r, "url(#sphshade)") + E(-r * 0.4, cy - r * 0.45, r * 0.35, r * 0.18, "#FFFFFF", `opacity=".18" transform="rotate(-30,${-r * 0.4},${cy - r * 0.45})"`) + `</g>`;
    return s + C(0, cy, r, "none", `stroke="#FFFFFF" stroke-opacity=".12" stroke-width="4"`);
  };
  const coat = (o, w, h) => o.cover ? P(`M${-w / 2},${-h} L${w / 2},${-h} L${w / 2},${-h + 30} ` + Array.from({ length: 8 }, (_, i) => `L${w / 2 - (i + 1) * w / 8},${-h + 30 + ((i * 37) % 3) * 22}`).join(" ") + " Z", o.cover, 'opacity=".9"') : "";

  const O = {
    // ---------------- sky & space ----------------
    // the sun: a glowing, textured ball of plasma (bright core, darker orange limb, boiling granules, a pulsing corona)
    sun: (o) => {
      const t = o.t || 0, q = 0.85 + 0.15 * Math.sin(t * 2.4);
      let gr = "";
      for (let i = 0; i < 150; i++) { const a = i * 2.39996 + t * 0.12, d = 116 * Math.sqrt((i + 0.5) / 150), b = (Math.sin(t * 3 + i * 1.7) + 1) / 2;
        gr += C((Math.cos(a) * d).toFixed(1), (-200 + Math.sin(a) * d).toFixed(1), (1.6 + (i % 3) * 1.3).toFixed(1), b > 0.5 ? "#FFF1B0" : "#B8400E", `opacity="${(0.12 + 0.16 * b).toFixed(2)}"`); }
      return C(0, -200, 190 * q, "url(#corona)") + C(0, -200, 120, "url(#sunbody)") +
        `<defs><clipPath id="sunclip"><circle cx="0" cy="-200" r="120"/></clipPath></defs><g clip-path="url(#sunclip)">${gr}</g>` +
        C(0, -200, 120, "none", `stroke="#FFE7A0" stroke-opacity="${(0.35 * q).toFixed(2)}" stroke-width="5"`);
    },
    moon: (o) => sphere(-200, 95, "#E9E4CC", C(-30, -220, 16, "#CFC8A8") + C(30, -170, 22, "#CFC8A8") + C(40, -240, 10, "#CFC8A8"), o),
    crescent_moon: () => C(0, -200, 95, "#F2E9C4") + C(40, -220, 85, "#0E1534"),
    earth: (o) => sphere(-200, 160, "#2F7FD0", P("M-120,-260 q30,-60 90,-40 q20,30 -10,60 q-40,10 -50,50 q-40,-10 -30,-70z M30,-320 q60,-10 90,40 q-30,20 -60,0 q-30,10 -30,-40z M10,-160 q50,-20 90,20 q10,50 -40,70 q-40,-10 -50,-90z M-90,-120 q30,0 40,30 q-20,20 -45,0z", "#4FAE58") + E(0, -350, 120, 30, "#FFFFFF", 'opacity=".7"'), o),
    mars: (o) => sphere(-200, 120, "#C9562F", E(-30, -230, 40, 12, "#A6431F") + E(40, -170, 50, 14, "#A6431F") + E(0, -310, 40, 12, "#F1E7E0"), o),
    jupiter: (o) => sphere(-210, 170, "#D9A86C", [-70, -30, 10, 50].map((y, i) => R(-180, -210 + y, 360, 18, i % 2 ? "#B9824E" : "#E8C79A")).join("") + E(60, -160, 34, 20, "#C0563A"), o),
    saturn: (o) => sphere(-200, 110, "#E3C27D", R(-120, -230, 240, 14, "#CFA85E") + R(-120, -190, 240, 10, "#CFA85E"), o, E(0, -200, 210, 42, "none", 'stroke="#E9D6A0" stroke-width="16" transform="rotate(-14,0,-200)"')),
    star: (o) => P("M0,-320 L28,-240 L112,-238 L45,-188 L70,-108 L0,-155 L-70,-108 L-45,-188 L-112,-238 L-28,-240 Z", "#FFD23F", `transform="rotate(${Math.sin(o.t * 2) * 6},0,-210)"`),
    comet: (o) => P("M60,-260 L-220,-140 L-200,-180 L-230,-170 Z", "#9FD3FF", 'opacity=".6"') + C(60, -260, 36, "#E8F4FF"),
    galaxy: (o) => `<g transform="rotate(${o.t * 20},0,-220)">` + [0, 120, 240].map((a) => E(0, -220, 200, 50, "#B48CFF", `opacity=".35" transform="rotate(${a},0,-220)"`)).join("") + C(0, -220, 40, "#FFF3D6") + `</g>`,
    black_hole: (o) => E(0, -220, 230, 60, "#FF9A3C", `opacity=".8" transform="rotate(${-12 + Math.sin(o.t) * 2},0,-220)"`) + C(0, -220, 110, "#000000") + C(0, -220, 116, "none", 'stroke="#FFC47A" stroke-width="6"'),
    ufo: (o) => `<g transform="translate(0,${Math.sin(o.t * 2) * 12})">` + P("M-60,-120 L60,-120 L140,-40 L-140,-40 Z", "#7FE0FF", 'opacity=".25"') + E(0, -250, 70, 55, "#9FE6FF", 'opacity=".8"') + E(0, -215, 170, 40, "#8A94A6") + [-120, -60, 0, 60, 120].map((x, i) => C(x, -205, 9, (Math.floor(o.t * 6) + i) % 2 ? "#FFE066" : "#FF6B6B")).join("") + `</g>`,
    satellite_dish: () => P("M-110,-260 Q0,-120 110,-260 Z", "#DDE3EC") + R(-8, -200, 16, 200, "#8A94A6") + R(-60, -16, 120, 16, "#5A6378"),
    space_station: (o) => `<g transform="translate(0,-220) rotate(${o.t * 6})">` + R(-200, -30, 140, 60, "#3B6FB6") + R(60, -30, 140, 60, "#3B6FB6") + R(-70, -22, 140, 44, "#DDE3EC", 12) + C(0, 0, 30, "#B8C2D4") + `</g>`,
    cloud: (o) => `<g transform="translate(${Math.sin(o.t * 0.6) * 14},0)">` + C(-70, -230, 55, "#E8EEF8") + C(0, -260, 75, "#F2F6FC") + C(80, -230, 55, "#E8EEF8") + R(-120, -230, 250, 55, "#EEF2FA", 28) + `</g>`,
    rain_cloud: (o) => C(-70, -260, 55, "#7A8496") + C(0, -290, 75, "#8A94A6") + C(80, -260, 55, "#7A8496") + R(-120, -260, 250, 55, "#808A9C", 28) + Array.from({ length: 6 }, (_, i) => R(-90 + i * 36, -190 + ((o.t * 300 + i * 40) % 160), 6, 26, o.cover || "#9FD3FF", 3)).join(""),
    rainbow: () => ["#E5463B", "#F39C2B", "#F7D046", "#59B35C", "#3B8EDB", "#7A55C7"].map((c, i) => P(`M${-260 + i * 22},0 A${260 - i * 22},${260 - i * 22} 0 0 1 ${260 - i * 22},0`, "none", `stroke="${c}" stroke-width="22"`)).join(""),
    lightning_bolt: () => P("M20,-380 L-60,-170 L0,-170 L-40,0 L80,-230 L20,-230 L60,-380 Z", "#FFE066"),
    tornado: (o) => Array.from({ length: 7 }, (_, i) => E(Math.sin(o.t * 4 + i) * 16, -40 - i * 50, 30 + i * 18, 14, "#9AA3B4", `opacity="${0.5 + i * 0.05}"`)).join(""),
    // ---------------- buildings ----------------
    house: (o) => R(-130, -180, 260, 180, "#C98A5A") + P("M-160,-175 L0,-300 L160,-175 Z", "#8C3B2E") + R(-30, -100, 60, 100, "#5A3A2A", 6) + wins(-105, -150, 1, 1, 50, 44, 0, 0, o.t, 2) + wins(55, -150, 1, 1, 50, 44, 0, 0, o.t, 3) + coat(o, 260, 300),
    apartment: (o) => R(-140, -520, 280, 520, "#5B6B8C") + wins(-115, -490, 4, 8, 44, 38, 62, 60, o.t, 4) + R(-30, -70, 60, 70, "#2A3350") + coat(o, 280, 520),
    skyscraper: (o) => R(-110, -820, 220, 820, "#3E4C6E") + R(-20, -900, 40, 80, "#3E4C6E") + R(-3, -980, 6, 90, "#AAB4C4") + C(0, -985, 8, Math.sin(o.t * 4) > 0 ? "#FF5A5A" : "#6A2A2A") + wins(-90, -790, 4, 14, 30, 34, 46, 54, o.t, 7) + coat(o, 220, 900),
    office_tower: (o) => R(-160, -640, 320, 640, "#2F5E8C") + Array.from({ length: 12 }, (_, i) => R(-160, -630 + i * 52, 320, 6, "#9FD3FF", 0, 'opacity=".35"')).join("") + R(-40, -80, 80, 80, "#1B2A44") + coat(o, 320, 640),
    school: (o) => R(-240, -240, 480, 240, "#C9563F") + P("M-260,-235 L0,-320 L260,-235 Z", "#7A2E22") + C(0, -270, 28, "#F2F2F2") + wins(-210, -200, 6, 2, 46, 44, 72, 80, o.t, 1) + R(-35, -90, 70, 90, "#3A2A2A"),
    hospital: (o) => R(-220, -380, 440, 380, "#E8ECF4") + R(-30, -350, 60, 140, "#E5463B") + R(-70, -310, 140, 60, "#E5463B") + wins(-190, -190, 6, 2, 40, 40, 64, 70, o.t, 2) + R(-40, -80, 80, 80, "#6A9AD0"),
    factory: (o) => R(-240, -220, 480, 220, "#6A6F7E") + P("M-240,-220 L-160,-290 L-160,-220 L-80,-290 L-80,-220 L0,-290 L0,-220 Z", "#5A5F6E") + R(120, -460, 50, 260, "#7A3E2E") + Array.from({ length: 4 }, (_, i) => C(145 + Math.sin(o.t + i) * 20, -480 - ((o.t * 60 + i * 50) % 200), 26 + i * 6, "#B8BCC6", 'opacity=".55"')).join("") + wins(-210, -160, 5, 1, 50, 50, 80, 0, o.t, 5),
    shop: (o) => R(-160, -240, 320, 240, "#E8C27A") + Array.from({ length: 6 }, (_, i) => R(-160 + i * 54, -250, 54, 50, i % 2 ? "#E5463B" : "#FFFFFF")).join("") + R(-130, -170, 160, 110, "#9FD3FF", 4, 'opacity=".8"') + R(60, -170, 70, 170, "#6A3A2A"),
    restaurant: (o) => R(-180, -260, 360, 260, "#8C3B2E") + R(-150, -300, 300, 50, "#2A2D3A", 8) + `<text x="0" y="-265" text-anchor="middle" font-family="Inter" font-weight="900" font-size="34" fill="#FFD23F">EAT</text>` + R(-150, -200, 180, 120, "#FFD98A", 4, 'opacity=".85"') + R(60, -190, 80, 190, "#3A2A2A"),
    gas_station: () => R(-220, -300, 440, 30, "#E5463B") + R(-200, -270, 20, 270, "#B8BCC6") + R(180, -270, 20, 270, "#B8BCC6") + R(-60, -170, 50, 170, "#E8ECF4", 8) + R(30, -170, 50, 170, "#E8ECF4", 8),
    stadium: (o) => E(0, -60, 320, 120, "#5A6378") + E(0, -70, 260, 80, "#3FA34D") + E(0, -70, 260, 80, "none", 'stroke="#FFFFFF" stroke-width="4"') + [-260, 260].map((x) => R(x - 8, -360, 16, 300, "#AAB4C4") + R(x - 40, -380, 80, 30, "#FFF6C8", 6, `opacity="${0.7 + 0.3 * Math.sin(o.t * 3)}"`)).join(""),
    bridge: () => R(-420, -150, 840, 24, "#B8483A") + [-280, 280].map((x) => R(x - 18, -420, 36, 420, "#B8483A")).join("") + P("M-420,-150 Q-280,-430 0,-160 Q280,-430 420,-150", "none", 'stroke="#D9614F" stroke-width="10"'),
    lighthouse: (o) => P("M-60,0 L-40,-380 L40,-380 L60,0 Z", "#F2F2F2") + R(-50, -260, 100, 40, "#E5463B") + R(-50, -120, 100, 40, "#E5463B") + R(-50, -440, 100, 60, "#FFE066", 10) + P("M0,-410 L420,-480 L420,-340 Z", "#FFF3B0", `opacity="${0.25 + 0.2 * Math.sin(o.t * 2)}"`),
    barn: () => R(-180, -220, 360, 220, "#B8302A") + P("M-200,-215 L0,-340 L200,-215 Z", "#8C241F") + R(-60, -160, 120, 160, "#7A1F1A") + P("M-60,-160 L60,0 M60,-160 L-60,0", "none", 'stroke="#F2F2F2" stroke-width="8"'),
    windmill: (o) => P("M-60,0 L-40,-300 L40,-300 L60,0 Z", "#E8E2DA") + `<g transform="rotate(${o.t * 60},0,-300)">` + [0, 90, 180, 270].map((a) => R(-14, -520, 28, 220, "#C9A27A", 4, `transform="rotate(${a},0,-300)"`)).join("") + `</g>` + C(0, -300, 18, "#7A5A3A"),
    castle: () => R(-200, -300, 400, 300, "#8A8F9E") + [-200, -110, -20, 70, 160].map((x) => R(x, -340, 40, 40, "#8A8F9E")).join("") + R(-60, -160, 120, 160, "#3A2E2E", 60) + R(-250, -420, 100, 420, "#7A7F8E") + R(150, -420, 100, 420, "#7A7F8E"),
    eiffel_tower: () => P("M-160,0 L-20,-600 L20,-600 L160,0 L100,0 L0,-300 L-100,0 Z", "#6E5A48") + R(-90, -260, 180, 16, "#6E5A48") + R(-50, -440, 100, 12, "#6E5A48") + R(-4, -680, 8, 80, "#6E5A48"),
    igloo: () => P("M-160,0 A160,150 0 0 1 160,0 Z", "#E8F4FF") + P("M-50,0 A50,60 0 0 1 50,0 Z", "#2A3350") + P("M-150,-50 L150,-50 M-120,-100 L120,-100", "none", 'stroke="#BFD8EE" stroke-width="4"'),
    tent: () => P("M-170,0 L0,-260 L170,0 Z", "#E89A2A") + P("M-40,0 L0,-120 L40,0 Z", "#5A3A1A"),
    hut: () => R(-110, -150, 220, 150, "#A0724A") + P("M-150,-140 L0,-280 L150,-140 Z", "#C9A55A") + R(-28, -90, 56, 90, "#4A2E1A"),
    bank: () => R(-220, -60, 440, 60, "#DDD6C4") + [-170, -85, 0, 85, 170].map((x) => R(x - 18, -300, 36, 240, "#E8E2D2")).join("") + P("M-240,-300 L0,-400 L240,-300 Z", "#CFC8B4") + `<text x="0" y="-320" text-anchor="middle" font-family="Inter" font-weight="900" font-size="40" fill="#7A6A4A">$</text>`,
    police_station: (o) => R(-200, -260, 400, 260, "#3A5A8C") + R(-160, -300, 320, 50, "#1E2A44", 8) + `<text x="0" y="-265" text-anchor="middle" font-family="Inter" font-weight="900" font-size="32" fill="#FFFFFF">POLICE</text>` + C(150, -320, 14, Math.sin(o.t * 6) > 0 ? "#3B8EDB" : "#E5463B") + wins(-170, -200, 5, 1, 50, 50, 72, 0, o.t, 6),
    fire_station: () => R(-200, -260, 400, 260, "#B8302A") + R(-150, -180, 120, 180, "#E8E2DA", 6) + R(30, -180, 120, 180, "#E8E2DA", 6) + R(-160, -240, 320, 40, "#7A1F1A"),
    pyramid_big: () => P("M-300,0 L0,-360 L300,0 Z", "#D9B46A") + P("M0,-360 L300,0 L120,0 Z", "#B8934E"),
    // ---------------- vehicles ----------------
    bus: (o) => R(-230, -200, 460, 160, "#F2B33A", 22) + wins(-200, -180, 6, 1, 52, 50, 66, 0, o.t, 2) + wheel(-140, -38, 34, o.t) + wheel(140, -38, 34, o.t),
    school_bus: (o) => R(-230, -200, 460, 160, "#F7C21D", 22) + R(-230, -110, 460, 10, "#1B1E2B") + wins(-200, -180, 6, 1, 52, 50, 66, 0, o.t, 1) + wheel(-140, -38, 34, o.t) + wheel(140, -38, 34, o.t),
    truck: (o) => R(-230, -230, 300, 190, "#DDE3EC", 8) + R(80, -170, 140, 130, "#E5463B", 14) + R(140, -160, 60, 50, "#9FD3FF", 6) + wheel(-160, -38, 34, o.t) + wheel(-60, -38, 34, o.t) + wheel(160, -38, 34, o.t),
    taxi: (o) => R(-170, -120, 340, 80, "#F7C21D", 22) + P("M-100,-120 L-60,-180 L70,-180 L110,-120 Z", "#F7C21D") + R(-20, -200, 40, 20, "#1B1E2B", 4) + wheel(-100, -40, 30, o.t) + wheel(100, -40, 30, o.t),
    police_car: (o) => R(-170, -120, 340, 80, "#F2F2F2", 22) + P("M-100,-120 L-60,-180 L70,-180 L110,-120 Z", "#1B2A44") + R(-30, -200, 30, 20, Math.sin(o.t * 8) > 0 ? "#E5463B" : "#7A2A2A", 4) + R(0, -200, 30, 20, Math.sin(o.t * 8) > 0 ? "#2A3A7A" : "#3B8EDB", 4) + wheel(-100, -40, 30, o.t) + wheel(100, -40, 30, o.t),
    ambulance: (o) => R(-200, -230, 400, 190, "#F2F2F2", 14) + R(-30, -200, 60, 20, "#E5463B") + R(-10, -220, 20, 60, "#E5463B") + R(-60, -250, 40, 20, Math.sin(o.t * 8) > 0 ? "#E5463B" : "#3B8EDB", 4) + wheel(-120, -38, 34, o.t) + wheel(120, -38, 34, o.t),
    fire_truck: (o) => R(-260, -220, 520, 180, "#D62D20", 14) + R(-240, -250, 360, 14, "#AAB4C4") + R(160, -200, 80, 60, "#9FD3FF", 6) + wheel(-170, -38, 34, o.t) + wheel(0, -38, 34, o.t) + wheel(170, -38, 34, o.t),
    bicycle: (o) => wheel(-90, -60, 60, o.t) + wheel(90, -60, 60, o.t) + P("M-90,-60 L-20,-160 L60,-160 L90,-60 M-20,-160 L0,-60 L-90,-60", "none", 'stroke="#E5463B" stroke-width="10" stroke-linejoin="round"'),
    motorbike: (o) => wheel(-110, -50, 50, o.t) + wheel(110, -50, 50, o.t) + P("M-110,-50 L-40,-130 L70,-130 L110,-50 Z", "#2A2D3A") + R(-60, -160, 100, 30, "#E5463B", 12),
    train: (o) => R(-300, -260, 600, 220, "#3B6FB6", 20) + R(-300, -150, 600, 14, "#F7C21D") + wins(-270, -230, 7, 1, 54, 60, 80, 0, o.t, 3) + [-220, -110, 110, 220].map((x) => wheel(x, -38, 30, o.t)).join(""),
    airplane: (o) => `<g transform="translate(0,${Math.sin(o.t * 2) * 8})">` + E(0, -260, 260, 46, "#E8ECF4") + P("M-40,-260 L-160,-380 L-100,-380 L40,-260 Z", "#AAB4C4") + P("M-40,-250 L-120,-160 L-70,-160 L30,-250 Z", "#AAB4C4") + P("M-240,-270 L-280,-350 L-230,-350 L-180,-280 Z", "#E5463B") + wins(-160, -280, 8, 1, 18, 18, 36, 0, o.t, 2) + `</g>`,
    helicopter: (o) => E(0, -220, 120, 70, "#E5463B") + R(80, -235, 220, 26, "#E5463B", 10) + R(-200 + 0 * o.t, -310, 400, 10, "#2A2D3A", 5, `transform="scale(${Math.cos(o.t * 30).toFixed(2)},1)"`) + R(-6, -300, 12, 20, "#2A2D3A") + E(-40, -235, 50, 38, "#9FD3FF") + R(-90, -140, 180, 10, "#2A2D3A"),
    boat: (o) => `<g transform="rotate(${Math.sin(o.t * 2) * 4},0,0)">` + P("M-200,-80 L200,-80 L150,0 L-150,0 Z", "#F2F2F2") + R(-6, -320, 12, 240, "#7A5A3A") + P("M6,-310 L150,-110 L6,-110 Z", "#E5463B") + `</g>`,
    submarine: (o) => E(0, -120, 220, 80, "#F7C21D") + R(-40, -230, 90, 70, "#F7C21D", 14) + R(10, -280, 10, 60, "#8A94A6") + [-90, 0, 90].map((x) => C(x, -120, 20, "#9FD3FF", 'stroke="#C99A12" stroke-width="6"')).join("") + `<g transform="rotate(${o.t * 400},-230,-120)">` + R(-236, -160, 12, 80, "#8A94A6") + `</g>`,
    hot_air_balloon: (o) => `<g transform="translate(0,${Math.sin(o.t) * 14})">` + E(0, -380, 150, 170, "#E5463B") + E(0, -380, 70, 170, "#F7C21D") + P("M-60,-230 L-40,-150 L40,-150 L60,-230", "none", 'stroke="#7A5A3A" stroke-width="4"') + R(-40, -150, 80, 60, "#A0724A", 6) + `</g>`,
    tractor: (o) => R(-140, -170, 200, 110, "#3FA34D", 10) + R(-20, -260, 110, 110, "#3FA34D", 8) + R(0, -245, 70, 60, "#9FD3FF", 4) + wheel(-90, -70, 70, o.t) + wheel(110, -45, 45, o.t),
    scooter: (o) => wheel(-80, -30, 30, o.t) + wheel(80, -30, 30, o.t) + P("M-80,-30 L80,-30 L60,-200", "none", 'stroke="#3B8EDB" stroke-width="12" stroke-linecap="round"') + R(30, -210, 70, 12, "#2A2D3A", 6),
    // ---------------- nature ----------------
    palm_tree: (o) => P("M-14,0 Q10,-200 -10,-380 L10,-380 Q30,-200 14,0 Z", "#8A5A34") + `<g transform="rotate(${Math.sin(o.t * 1.5) * 4},0,-380)">` + [-150, -70, 10, 90, 160].map((a) => E(0, -380, 130, 24, "#3FA34D", `transform="rotate(${a},0,-380) translate(70,0)"`)).join("") + `</g>`,
    pine_tree: () => R(-16, -60, 32, 60, "#6A4A2A") + P("M-120,-60 L0,-220 L120,-60 Z M-100,-150 L0,-300 L100,-150 Z M-80,-240 L0,-380 L80,-240 Z", "#2E7D45"),
    flower: (o) => R(-4, -120, 8, 120, "#3FA34D") + `<g transform="rotate(${Math.sin(o.t * 2) * 8},0,-130)">` + [0, 72, 144, 216, 288].map((a) => E(0, -160, 18, 34, "#F28CB0", `transform="rotate(${a},0,-130)"`)).join("") + C(0, -130, 18, "#FFD23F") + `</g>`,
    bush: () => C(-60, -60, 60, "#2E8A45") + C(20, -90, 80, "#35A04F") + C(90, -55, 55, "#2E8A45"),
    rock: () => P("M-120,0 L-90,-90 L-20,-130 L70,-110 L120,-40 L110,0 Z", "#8A8F9E") + P("M-20,-130 L70,-110 L40,-60 Z", "#A5AAB8"),
    volcano: (o) => P("M-320,0 L-80,-300 L80,-300 L320,0 Z", "#6A4A3A") + P("M-80,-300 L80,-300 L50,-270 L-50,-270 Z", "#FF6A2A") + Array.from({ length: 5 }, (_, i) => C(Math.sin(i * 2 + o.t) * 40, -320 - ((o.t * 120 + i * 60) % 260), 26 + i * 6, "#7A7F8E", 'opacity=".6"')).join(""),
    wave: (o) => P(`M-300,0 Q-150,${-140 + Math.sin(o.t * 2) * 20} 0,-60 Q120,-240 260,-160 Q180,-120 200,-60 Q260,-40 300,0 Z`, "#3B8EDB") + P("M120,-240 Q220,-250 260,-160 Q200,-190 160,-200 Z", "#E8F4FF"),
    iceberg: () => P("M-200,0 L-140,-200 L-40,-260 L60,-180 L160,-220 L220,0 Z", "#E8F4FF") + P("M-40,-260 L60,-180 L20,0 L-60,0 Z", "#C9E2F5"),
    cactus: () => R(-30, -300, 60, 300, "#3FA34D", 30) + R(-110, -220, 40, 120, "#3FA34D", 20) + R(-110, -120, 100, 36, "#3FA34D", 18) + R(70, -260, 40, 110, "#3FA34D", 20) + R(10, -170, 100, 36, "#3FA34D", 18),
    // ---------------- science visuals: show what the words mean ----------------
    air_bubbles: (o) => Array.from({ length: 16 }, (_, k) => {   // trapped air: bubbles that wobble and rise
      const r = 10 + ((k * 37) % 26), x = -150 + ((k * 61) % 300) + Math.sin(o.t * 2 + k) * 10, y = -((o.t * (40 + (k % 4) * 15) + k * 53) % 420) - r;
      return C(x.toFixed(1), y.toFixed(1), r, "#BFE3F5", 'fill-opacity=".18" stroke="#E6F6FF" stroke-width="4"') + C((x - r * 0.35).toFixed(1), (y - r * 0.35).toFixed(1), r * 0.25, "#FFFFFF", 'opacity=".8"');
    }).join(""),
    acoustic_foam: () => R(-175, -390, 350, 390, "#2A2F45", 10) + Array.from({ length: 6 }, (_, r) => Array.from({ length: 5 }, (_, c) => {   // studio foam: wedge pattern
      const x = -160 + c * 66, y = -378 + r * 63;
      return P(`M${x},${y + 58} L${x + 31},${y + 4} L${x + 62},${y + 58} Z`, "#454C68") + P(`M${x + 31},${y + 4} L${x + 62},${y + 58} L${x + 31},${y + 58} Z`, "#363C55");
    }).join("")).join(""),
    snow_layer: (o) => P("M-190,0 L-190,-300 Q-140,-340 -80,-310 Q-20,-345 40,-312 Q110,-348 190,-305 L190,0 Z", "#EAF3FF") +   // fresh snow, cut open: full of air pockets
      Array.from({ length: 34 }, (_, k) => { const x = -170 + ((k * 89) % 340), y = -20 - ((k * 53) % 270), r = 6 + (k % 4) * 3;
        return C(x, y, (r * (1 + 0.15 * Math.sin(o.t * 3 + k))).toFixed(1), "#7FA6D6", 'opacity=".55"'); }).join("") +
      P("M-190,-300 Q-140,-340 -80,-310 Q-20,-345 40,-312 Q110,-348 190,-305", "none", 'stroke="#FFFFFF" stroke-width="8" opacity=".9"'),
    ice_block: () => R(-180, -300, 360, 300, "#9FD3F0", 14, 'opacity=".9"') + P("M-180,-300 L-120,-340 L240,-340 L180,-300 Z", "#CDEBFA") +   // solid ice
      P("M180,-300 L240,-340 L240,-40 L180,0 Z", "#7FB8DC") + P("M-120,-260 L-40,-180 L-70,-110 M60,-250 L20,-170 L90,-90", "none", 'stroke="#FFFFFF" stroke-width="5" opacity=".7"') +
      R(-150, -270, 60, 160, "#FFFFFF", 10, 'opacity=".25"'),
    // a loudspeaker with sound waves pulsing out (sound, noise, music; state "muted" stops the waves, a red X slams on)
    speaker: (o) => R(-110, -330, 120, 160, "#2A2F45", 18) + P("M10,-330 L130,-420 L130,-80 L10,-170 Z", "#3A4160") + C(-50, -250, 34, "#6A7390") + C(-50, -250, 14, "#1B1E2B") +
      ((o.ostate || o.state) === "muted" ? "" : [0, 1, 2].map((k) => { const r = 70 + k * 55 + ((o.t * 60) % 55); return `<path d="M${(160 + r * 0.3).toFixed(1)},${(-250 - r * 0.8).toFixed(1)} A${r.toFixed(1)},${r.toFixed(1)} 0 0,1 ${(160 + r * 0.3).toFixed(1)},${(-250 + r * 0.8).toFixed(1)}" stroke="#FFE08A" stroke-width="12" fill="none" stroke-linecap="round" opacity="${(0.9 - k * 0.25).toFixed(2)}"/>`; }).join("")),
    ear: () => P("M-60,-300 Q40,-380 90,-260 Q120,-170 40,-120 Q10,-100 20,-50 Q0,0 -40,-20 Q-20,-80 -60,-90 Q-120,-180 -60,-300 Z", "#E0A57A") + P("M-20,-260 Q40,-300 60,-240 Q70,-200 20,-180", "none", 'stroke="#B97A52" stroke-width="14" stroke-linecap="round"'),
    // crops (a row of wheat stalks with heavy ears that sway), corn, grass: real farm plants, never trees
    crops: (o) => Array.from({ length: 9 }, (_, i) => { const x = -200 + i * 50, h = 230 + ((i * 37) % 60), sw = Math.sin(o.t * 1.8 + i * 0.7) * 6;
      return `<g transform="rotate(${sw.toFixed(1)},${x},0)">` + P(`M${x - 3},0 Q${x + 6},${-h / 2} ${x},${-h} L${x + 4},${-h} Q${x + 10},${-h / 2} ${x + 3},0 Z`, "#B8A040") +
        E(x + 2, -h - 28, 13, 34, "#E3BE52") + [0, 1, 2, 3].map((k) => E(x + (k % 2 ? 9 : -5), -h - 10 - k * 14, 7, 11, "#D9AE3C")).join("") +
        P(`M${x},${-h * 0.45} q-40,-10 -55,-45`, "none", 'stroke="#9C8A34" stroke-width="5"') + `</g>`; }).join(""),
    corn_plant: (o) => `<g transform="rotate(${(Math.sin(o.t * 1.5) * 3).toFixed(1)},0,0)">` + R(-8, -380, 16, 380, "#5F9A3A", 6) +
      [-90, -170, -250, -320].map((y, k) => P(`M0,${y} q${k % 2 ? 90 : -90},-20 ${k % 2 ? 150 : -150},40`, "none", 'stroke="#6FB04A" stroke-width="16" stroke-linecap="round"')).join("") +
      E(26, -230, 22, 60, "#F2C94C") + P("M10,-280 q-10,-30 10,-50", "none", 'stroke="#D9C27A" stroke-width="5"') + `</g>`,
    grass: (o) => Array.from({ length: 22 }, (_, i) => { const x = -210 + i * 20, h = 50 + ((i * 29) % 40), sw = Math.sin(o.t * 2 + i) * 5;
      return P(`M${x - 5},0 Q${x + sw},${-h / 2} ${x + sw * 1.5},${-h} Q${x + 3},${-h / 2} ${x + 5},0 Z`, i % 3 ? "#5FA046" : "#4E8C3A"); }).join(""),
    // ---------------- food ----------------
    pizza: () => P("M-150,-30 L150,-30 L0,-300 Z", "#F2C14E") + P("M-150,-30 L150,-30 L140,-10 L-140,-10 Z", "#C98A3A") + [[-40, -90], [30, -120], [0, -190], [60, -70], [-80, -60]].map(([x, y]) => C(x, y, 18, "#C0392B")).join(""),
    burger: () => P("M-140,-150 Q0,-290 140,-150 Z", "#D99A4A") + R(-150, -150, 300, 26, "#3FA34D", 10) + R(-140, -124, 280, 40, "#6A3A1A", 14) + R(-150, -84, 300, 16, "#F7C21D", 6) + R(-140, -68, 280, 50, "#D99A4A", 20),
    donut: () => C(0, -140, 130, "#D99A4A") + C(0, -150, 120, "#F28CB0") + C(0, -140, 42, "#0E1534") + Array.from({ length: 10 }, (_, i) => R(-60 + (i * 37) % 120, -230 + (i * 53) % 150, 16, 6, ["#FFD23F", "#9FD3FF", "#FFFFFF"][i % 3], 3, `transform="rotate(${i * 40},0,-140)"`)).join(""),
    ice_cream: (o) => P("M-60,-170 L0,0 L60,-170 Z", "#D99A4A") + C(0, -200, 70, "#F7E7C8") + C(-10, -260, 56, "#F28CB0") + C(0, -310, 40, "#8A5A34") + (o.cover ? "" : E(40, -170, 14, 30, "#F7E7C8")),
    soup_bowl: (o) => P("M-160,-140 Q0,40 160,-140 Z", "#F2F2F2") + E(0, -140, 160, 30, o.cover || "#C0392B") + Array.from({ length: 3 }, (_, i) => P(`M${-50 + i * 50},-170 q-20,-40 0,-80 q20,-40 0,-80`, "none", `stroke="#FFFFFF" stroke-width="6" opacity="${0.3 + 0.2 * Math.sin(o.t * 2 + i)}"`)).join(""),
    coffee_cup: (o) => R(-80, -200, 160, 200, "#F2F2F2", 20) + C(90, -110, 40, "none", 'stroke="#F2F2F2" stroke-width="18"') + E(0, -200, 80, 16, "#6A3A1A") + P(`M-20,-230 q-20,-40 0,-80`, "none", `stroke="#FFFFFF" stroke-width="6" opacity="${0.4 + 0.3 * Math.sin(o.t * 2)}"`),
    banana: () => P("M-160,-60 Q0,-10 160,-200 Q170,-180 160,-160 Q0,40 -170,-40 Z", "#F7D046") + R(150, -210, 20, 20, "#6A4A2A", 4),
    apple: () => C(-40, -120, 90, "#E5463B") + C(40, -120, 90, "#E5463B") + R(-6, -240, 12, 50, "#6A4A2A") + E(40, -230, 40, 18, "#3FA34D"),
    watermelon: () => P("M-200,-20 A200,200 0 0 1 200,-20 Z", "#3FA34D") + P("M-180,-20 A180,180 0 0 1 180,-20 Z", "#E5463B") + Array.from({ length: 7 }, (_, i) => E(-120 + i * 40, -80 - (i % 2) * 40, 7, 12, "#1B1E2B")).join(""),
    cake: () => R(-160, -160, 320, 160, "#F28CB0", 16) + R(-160, -100, 320, 20, "#FFFFFF") + [-90, 0, 90].map((x) => R(x - 6, -230, 12, 70, "#9FD3FF") + E(x, -245, 10, 16, "#FFD23F")).join(""),
    // ---------------- everyday things ----------------
    toilet: () => R(-40, -320, 120, 140, "#F2F2F2", 14) + E(0, -160, 120, 40, "#E8ECF4") + P("M-100,-160 Q-90,-40 -40,0 L60,0 Q110,-40 120,-160 Z", "#F2F2F2"),
    umbrella: (o) => P("M-180,-260 Q0,-460 180,-260 Z", "#E5463B") + R(-4, -260, 8, 230, "#2A2D3A") + P("M-4,-30 q0,30 30,30", "none", 'stroke="#2A2D3A" stroke-width="8"'),
    lamp: () => P("M-90,-360 L90,-360 L60,-260 L-60,-260 Z", "#F7D046") + R(-6, -260, 12, 240, "#5A6378") + R(-70, -20, 140, 20, "#5A6378", 8) + P("M-60,-260 L-200,0 L200,0 L60,-260 Z", "#FFF3B0", 'opacity=".15"'),
    laptop: () => R(-150, -260, 300, 190, "#2A2D3A", 12) + R(-130, -240, 260, 150, "#6A9AD0") + P("M-190,-70 L190,-70 L170,-40 L-170,-40 Z", "#AAB4C4"),
    smartphone: () => R(-60, -260, 120, 240, "#1B1E2B", 18) + R(-50, -245, 100, 205, "#6A9AD0", 6),
    ball: (o) => `<g transform="translate(0,${-Math.abs(Math.sin(o.t * 4)) * 60})">` + C(0, -70, 70, "#F2F2F2") + P("M0,-140 L30,-90 L0,-60 L-30,-90 Z", "#1B1E2B") + `</g>`,
    gift_box: () => R(-110, -200, 220, 200, "#E5463B", 8) + R(-14, -200, 28, 200, "#F7D046") + R(-120, -230, 240, 40, "#C0392B", 6) + E(-40, -250, 40, 24, "#F7D046") + E(40, -250, 40, 24, "#F7D046"),
    trophy: () => P("M-90,-300 L90,-300 Q90,-160 0,-140 Q-90,-160 -90,-300 Z", "#F7C21D") + R(-16, -140, 32, 80, "#F7C21D") + R(-70, -60, 140, 40, "#7A5A3A", 6),
    money_bag: () => P("M-60,-300 L60,-300 L40,-260 Q160,-200 120,-40 Q0,20 -120,-40 Q-160,-200 -40,-260 Z", "#C9A55A") + `<text x="0" y="-110" text-anchor="middle" font-family="Inter" font-weight="900" font-size="90" fill="#7A5A2A">$</text>`,
    treasure_chest: () => R(-160, -160, 320, 160, "#8A5A34", 10) + P("M-160,-160 Q0,-300 160,-160 Z", "#A0724A") + R(-20, -180, 40, 50, "#F7C21D", 6) + C(-80, -180, 20, "#F7D046") + C(60, -190, 16, "#F7D046"),
    trash_can: () => R(-90, -240, 180, 240, "#6A7385", 14) + R(-110, -270, 220, 36, "#5A6378", 10) + [-40, 0, 40].map((x) => R(x - 6, -210, 12, 180, "#5A6378", 6)).join(""),
    washing_machine: (o) => R(-130, -300, 260, 300, "#E8ECF4", 16) + C(0, -150, 90, "#AAB4C4") + C(0, -150, 70, "#6A9AD0") + `<g transform="rotate(${o.t * 300},0,-150)">` + R(-50, -160, 100, 20, "#9FD3FF", 8) + `</g>`,
    alarm_clock: (o) => C(0, -150, 120, "#E5463B") + C(0, -150, 95, "#F2F2F2") + R(-4, -230, 8, 80, "#1B1E2B", 4, `transform="rotate(${o.t * 30},0,-150)"`) + R(-4, -200, 8, 55, "#1B1E2B", 4, `transform="rotate(${o.t * 3},0,-150)"`) + C(-90, -260, 30, "#E5463B") + C(90, -260, 30, "#E5463B"),
    traffic_light: (o) => R(-50, -460, 100, 260, "#2A2D3A", 16) + R(-10, -200, 20, 200, "#5A6378") + ["#E5463B", "#F7C21D", "#3FA34D"].map((c, i) => C(0, -420 + i * 80, 30, Math.floor(o.t / 1.5) % 3 === i ? c : "#3A3D4A")).join(""),
    street_lamp: (o) => R(-8, -420, 16, 420, "#3A3D4A") + R(-8, -420, 110, 14, "#3A3D4A") + E(100, -400, 40, 18, "#FFE9A8") + P("M60,-395 L0,0 L200,0 L140,-395 Z", "#FFF3B0", 'opacity=".12"'),
    sign_post: () => R(-8, -300, 16, 300, "#7A5A3A") + R(-120, -300, 240, 90, "#3FA34D", 10),
    fence: () => Array.from({ length: 7 }, (_, i) => R(-210 + i * 64, -150, 36, 150, "#C9A27A", 4)).join("") + R(-220, -110, 440, 20, "#B8916A") + R(-220, -50, 440, 20, "#B8916A"),
    swimming_pool: (o) => R(-260, -60, 520, 60, "#DDE3EC", 8) + R(-240, -50, 480, 40, o.cover || "#4FB3E8", 4) + R(180, -220, 12, 170, "#AAB4C4") + R(220, -220, 12, 170, "#AAB4C4"),
    bathtub_full: (o) => P("M-200,-120 L200,-120 L180,-20 Q170,0 140,0 L-140,0 Q-170,0 -180,-20 Z", "#F2F4F8") + E(0, -120, 200, 18, o.cover || "#9FD3FF"),
  };
  const OBJECT_NAMES = Object.keys(O);
  window.OBJECTS_LIB = { O, OBJECT_NAMES };
})();
