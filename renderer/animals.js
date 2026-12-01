// Animated animals + everyday furniture for the cinematic style. Side view facing right, feet at (0,0).
// animal({kind, t, st, action, expression, color}) -> SVG string.
(function () {
  const INK = "#151827";
  const ANIMALS = {
    cat: { c: "#E8963A", bw: 170, bh: 76, leg: 58, lw: 15, hr: 42, ears: "tri", tail: "up", stripes: "#B96A24" },
    kitten: { c: "#E8963A", bw: 110, bh: 52, leg: 36, lw: 11, hr: 34, ears: "tri", tail: "up", stripes: "#B96A24" },
    dog: { c: "#B9824E", bw: 190, bh: 84, leg: 78, lw: 18, hr: 44, ears: "flop", tail: "wag", snout: "dog" },
    puppy: { c: "#C9925E", bw: 120, bh: 58, leg: 44, lw: 13, hr: 36, ears: "flop", tail: "wag", snout: "dog" },
    elephant: { c: "#8C939C", bw: 330, bh: 190, leg: 120, lw: 48, hr: 84, ears: "big", trunk: true, tail: "thin", scale: 1.35 },
    cow: { c: "#F2EEE6", bw: 300, bh: 140, leg: 110, lw: 28, hr: 56, spots: "#2B2B2B", horns: true, tail: "thin", snout: "cow" },
    horse: { c: "#8A5A34", bw: 280, bh: 118, leg: 150, lw: 24, hr: 44, mane: "#3A2414", neck: 90, tail: "long", snout: "horse" },
    pig: { c: "#F2A7B5", bw: 200, bh: 110, leg: 48, lw: 20, hr: 50, ears: "tri", snout: "pig", tail: "curl" },
    lion: { c: "#D9A24A", bw: 250, bh: 110, leg: 90, lw: 26, hr: 50, mane: "#8A4B1E", tail: "long" },
    tiger: { c: "#E8862A", bw: 260, bh: 110, leg: 90, lw: 26, hr: 50, ears: "round", stripes: "#2B1A10", tail: "long" },
    bear: { c: "#6B4A2E", bw: 260, bh: 150, leg: 80, lw: 36, hr: 60, ears: "round", tail: "none" },
    mouse: { c: "#9AA0A8", bw: 90, bh: 44, leg: 16, lw: 8, hr: 26, ears: "round", tail: "long" },
    rabbit: { c: "#E8E2DA", bw: 120, bh: 70, leg: 30, lw: 14, hr: 34, ears: "long", tail: "puff" },
    sheep: { c: "#F4F1EA", bw: 200, bh: 110, leg: 70, lw: 16, hr: 38, wool: true, head: "#2B2B2B", tail: "puff" },
    giraffe: { c: "#E8B04A", bw: 220, bh: 100, leg: 200, lw: 18, hr: 34, neck: 260, spots: "#9A5A1E", horns: true, tail: "thin" },
    gorilla: { c: "#3B3B40", bw: 220, bh: 160, leg: 70, lw: 40, hr: 58, ears: "round", tail: "none" },
    chicken: { c: "#F5F2EA", bw: 100, bh: 80, leg: 44, lw: 6, hr: 30, beak: true, comb: true, tail: "fan", twoLegs: true },
    penguin: { c: "#1E2230", bw: 90, bh: 150, leg: 14, lw: 10, hr: 38, belly: "#F2F2F2", beak: true, upright: true, tail: "none" },
    duck: { c: "#F2D04A", bw: 110, bh: 70, leg: 30, lw: 6, hr: 30, beak: true, tail: "fan", twoLegs: true },
  };
  const ANIMAL_NAMES = Object.keys(ANIMALS);
  const shade = (hex, k) => { const n = parseInt(hex.slice(1), 16); const f = (v) => Math.max(0, Math.min(255, Math.round(v * k)));
    return "#" + [f(n >> 16), f((n >> 8) & 255), f(n & 255)].map((v) => v.toString(16).padStart(2, "0")).join(""); };

  function animal(o) {
    const a = { ...ANIMALS[o.kind || "cat"], ...(o.color ? { c: o.color } : {}) };
    const t = o.t || 0, st = o.st != null ? o.st : t, act = o.action || "idle";
    const moving = act === "walk" || act === "run";
    const speed = act === "run" ? 12 : 7, amp = act === "run" ? 34 : act === "walk" ? 22 : 0;
    let lift = 0, rot = 0, legHide = false, sx = 1, sy = 1;
    if (act === "jump") lift = -Math.abs(Math.sin(t * 4)) * (a.bh + 80);
    if (moving) lift = -Math.abs(Math.sin(t * speed)) * (act === "run" ? 16 : 6);
    if (act === "sit") rot = -16;
    if (act === "sleep" || act === "fall") legHide = act === "sleep";
    if (act === "fall") rot = 90 * Math.min(1, st / 0.8) * (st > 0 ? 1 : 0);
    if (act === "scared") { sx = 1 + Math.sin(t * 50) * 0.02; }
    const breathe = 1 + Math.sin(t * 2.4) * 0.025;
    const bodyY = legHide ? -a.bh / 2 : -(a.leg + a.bh / 2);
    const c = a.c, dark = shade(c, 0.72);
    let s = "";
    // legs (back pair darker, behind the body)
    const legs = (front) => {
      if (legHide || a.upright) return "";
      const xs = a.twoLegs ? [a.bw * 0.06] : front ? [a.bw * 0.30, -a.bw * 0.26] : [a.bw * 0.20, -a.bw * 0.36];
      return xs.map((x, k) => {
        const sw = Math.sin(t * speed + (front ? 0 : Math.PI) + k * Math.PI) * amp;
        const top = bodyY + a.bh * 0.25;
        return `<g transform="rotate(${sw.toFixed(1)},${x.toFixed(1)},${top.toFixed(1)})"><rect x="${(x - a.lw / 2).toFixed(1)}" y="${top.toFixed(1)}" width="${a.lw}" height="${(-top).toFixed(1)}" rx="${(a.lw / 2).toFixed(1)}" fill="${front ? c : dark}"/>` +
          (a.twoLegs ? `<path d="M${x - 14},0 L${x + 16},0" stroke="#E89A2A" stroke-width="6" stroke-linecap="round"/>` : "") + `</g>`;
      }).join("");
    };
    s += legs(false);
    // tail
    const tx = -a.bw / 2 + 6, ty = bodyY - a.bh * 0.1, wag = Math.sin(t * (a.tail === "wag" ? 12 : 3)) * (a.tail === "wag" ? 22 : 12);
    if (a.tail === "up") s += `<path d="M${tx},${ty} q-40,-20 -30,-90 q4,-20 ${10 + wag / 2},-24" stroke="${c}" stroke-width="${a.lw}" fill="none" stroke-linecap="round"/>`;
    if (a.tail === "wag") s += `<path d="M${tx},${ty} q-30,-10 ${-40 + wag},-60" stroke="${c}" stroke-width="${a.lw * 0.8}" fill="none" stroke-linecap="round"/>`;
    if (a.tail === "thin" || a.tail === "long") s += `<path d="M${tx},${ty} q-30,${30 + wag} -20,${a.tail === "long" ? 90 : 60}" stroke="${dark}" stroke-width="7" fill="none" stroke-linecap="round"/>`;
    if (a.tail === "curl") s += `<path d="M${tx},${ty} q-26,-6 -22,-26 q6,-14 16,-4" stroke="${dark}" stroke-width="6" fill="none"/>`;
    if (a.tail === "puff") s += `<circle cx="${tx - 6}" cy="${ty}" r="${a.hr * 0.4}" fill="#FFFFFF"/>`;
    if (a.tail === "fan") s += `<path d="M${tx},${ty} l-36,-40 l10,44 l-34,-10 Z" fill="${dark}"/>`;
    // body
    if (a.upright) {
      s += `<ellipse cx="0" cy="${-a.bh / 2 - a.leg}" rx="${a.bw / 2}" ry="${a.bh / 2}" fill="${c}"/>`;
      if (a.belly) s += `<ellipse cx="${a.bw * 0.1}" cy="${-a.bh / 2 - a.leg + 10}" rx="${a.bw * 0.32}" ry="${a.bh * 0.38}" fill="${a.belly}"/>`;
    } else {
      s += `<ellipse cx="0" cy="${bodyY}" rx="${(a.bw / 2) * breathe}" ry="${(a.bh / 2) * breathe}" fill="${a.wool ? "#FFFFFF" : c}"/>`;
      if (a.wool) for (let i = 0; i < 9; i++) s += `<circle cx="${((i % 5) - 2) * a.bw * 0.2}" cy="${bodyY - a.bh * 0.3 + Math.floor(i / 5) * a.bh * 0.45}" r="${a.bh * 0.26}" fill="#F7F4EC"/>`;
      if (a.spots) for (let i = 0; i < 5; i++) s += `<ellipse cx="${((i * 53) % a.bw) - a.bw / 2 + 24}" cy="${bodyY + ((i * 29) % a.bh) - a.bh / 2 + 18}" rx="${a.bw * 0.08}" ry="${a.bh * 0.12}" fill="${a.spots}" opacity=".9"/>`;
      if (a.stripes) for (let i = 0; i < 5; i++) { const x = -a.bw * 0.3 + i * a.bw * 0.14; s += `<path d="M${x},${bodyY - a.bh / 2 + 4} q8,${a.bh * 0.3} -4,${a.bh * 0.5}" stroke="${a.stripes}" stroke-width="7" fill="none" stroke-linecap="round"/>`; }
    }
    s += legs(true);
    // neck + head
    const hx = a.upright ? 0 : a.bw / 2 + a.hr * 0.45 + (a.neck ? a.neck * 0.35 : 0);
    const hy = a.upright ? -a.bh - a.leg - a.hr * 0.6 : bodyY - a.bh * 0.35 - (a.neck || 0) + Math.sin(t * 2) * 2;
    if (a.neck) s += `<path d="M${a.bw * 0.38},${bodyY - a.bh * 0.2} L${hx - a.hr * 0.3},${hy + a.hr * 0.4}" stroke="${c}" stroke-width="${a.hr * 0.9}" stroke-linecap="round"/>` +
      (a.mane ? `<path d="M${a.bw * 0.34},${bodyY - a.bh * 0.45} L${hx - a.hr * 0.6},${hy}" stroke="${a.mane}" stroke-width="12" stroke-linecap="round"/>` : "");
    if (a.mane && !a.neck) s += `<circle cx="${hx - 6}" cy="${hy}" r="${a.hr * 1.45}" fill="${a.mane}"/>`;
    // ears behind head
    if (a.ears === "big") s += `<ellipse cx="${hx - a.hr * 0.7}" cy="${hy + a.hr * 0.1}" rx="${a.hr * 0.75}" ry="${a.hr * 1.0}" fill="${dark}" transform="rotate(${Math.sin(t * 3) * 6},${hx - a.hr * 0.4},${hy})"/>`;
    if (a.ears === "tri") s += `<path d="M${hx - a.hr * 0.7},${hy - a.hr * 0.5} l${a.hr * 0.25},${-a.hr * 0.75} l${a.hr * 0.4},${a.hr * 0.55} Z M${hx + a.hr * 0.05},${hy - a.hr * 0.7} l${a.hr * 0.35},${-a.hr * 0.6} l${a.hr * 0.25},${a.hr * 0.7} Z" fill="${c}"/>`;
    if (a.ears === "round") s += `<circle cx="${hx - a.hr * 0.6}" cy="${hy - a.hr * 0.75}" r="${a.hr * 0.35}" fill="${dark}"/><circle cx="${hx + a.hr * 0.4}" cy="${hy - a.hr * 0.8}" r="${a.hr * 0.35}" fill="${dark}"/>`;
    if (a.ears === "long") s += `<ellipse cx="${hx - a.hr * 0.3}" cy="${hy - a.hr * 1.5}" rx="${a.hr * 0.22}" ry="${a.hr * 0.8}" fill="${c}" transform="rotate(${-10 + Math.sin(t * 3) * 6},${hx},${hy})"/><ellipse cx="${hx + a.hr * 0.2}" cy="${hy - a.hr * 1.5}" rx="${a.hr * 0.22}" ry="${a.hr * 0.8}" fill="${c}"/>`;
    s += `<circle cx="${hx}" cy="${hy}" r="${a.hr}" fill="${a.head || c}"/>`;
    if (a.ears === "flop") s += `<ellipse cx="${hx - a.hr * 0.55}" cy="${hy + a.hr * 0.1}" rx="${a.hr * 0.3}" ry="${a.hr * 0.6}" fill="${dark}" transform="rotate(${15 + Math.sin(t * 6) * 8},${hx - a.hr * 0.55},${hy - a.hr * 0.4})"/>`;
    if (a.horns) s += `<path d="M${hx - a.hr * 0.4},${hy - a.hr * 0.8} l-6,-${a.hr * 0.5} M${hx + a.hr * 0.3},${hy - a.hr * 0.85} l6,-${a.hr * 0.5}" stroke="#E8DCC0" stroke-width="9" stroke-linecap="round"/>`;
    if (a.comb) s += `<path d="M${hx - 12},${hy - a.hr} q6,-22 12,-4 q6,-22 12,0" fill="#E5463B"/>`;
    // face
    const big = o.expression === "shocked" || o.expression === "scared" ? 1.5 : 1;
    const ex = hx + a.hr * 0.35, ey = hy - a.hr * 0.12, er = Math.max(4, a.hr * 0.16) * big;
    s += act === "sleep" ? `<path d="M${ex - er},${ey} q${er},${er} ${er * 2},0" stroke="${INK}" stroke-width="4" fill="none"/>`
      : `<circle cx="${ex}" cy="${ey}" r="${er}" fill="#FFFFFF"/><circle cx="${ex + er * 0.25}" cy="${ey}" r="${er * 0.6}" fill="${INK}"/>`;
    if (a.snout === "pig") s += `<ellipse cx="${hx + a.hr * 0.9}" cy="${hy + a.hr * 0.25}" rx="${a.hr * 0.3}" ry="${a.hr * 0.24}" fill="${shade(c, 0.85)}"/>`;
    else if (a.snout) s += `<ellipse cx="${hx + a.hr * 0.75}" cy="${hy + a.hr * 0.35}" rx="${a.hr * 0.45}" ry="${a.hr * 0.32}" fill="${shade(c, a.snout === "cow" ? 0.92 : 0.85)}"/><circle cx="${hx + a.hr * 1.05}" cy="${hy + a.hr * 0.25}" r="${a.hr * 0.09}" fill="${INK}"/>`;
    else if (!a.beak && !a.trunk) s += `<circle cx="${hx + a.hr * 0.88}" cy="${hy + a.hr * 0.22}" r="${a.hr * 0.12}" fill="${a.c === "#E8963A" ? "#F28C9A" : INK}"/>` +
      (a.kind !== "mouse" && (o.kind === "cat" || o.kind === "kitten" || o.kind === "tiger" || o.kind === "lion") ? `<path d="M${hx + a.hr * 0.7},${hy + a.hr * 0.35} l${a.hr * 0.6},-4 M${hx + a.hr * 0.7},${hy + a.hr * 0.45} l${a.hr * 0.6},6" stroke="#FFFFFF" stroke-width="2" opacity=".8"/>` : "");
    if (a.beak) s += `<path d="M${hx + a.hr * 0.85},${hy} l${a.hr * 0.55},${a.hr * 0.12} l${-a.hr * 0.55},${a.hr * 0.14} Z" fill="#F0A030"/>`;
    if (a.trunk) { const sw = Math.sin(t * 2.2) * 18; s += `<path d="M${hx + a.hr * 0.7},${hy + a.hr * 0.2} q${a.hr * 0.6},${a.hr * 0.6} ${a.hr * 0.3 + sw},${a.hr * 1.6}" stroke="${c}" stroke-width="${a.hr * 0.36}" fill="none" stroke-linecap="round"/>`; }
    if (act === "sleep") s += `<text x="${hx + 20}" y="${hy - a.hr - 20 - ((t * 20) % 30)}" font-family="Inter" font-weight="900" font-size="34" fill="#CFE0FF" opacity=".8">z</text>`;
    const sc = a.scale || 1;
    return `<g transform="scale(${sc})"><ellipse cx="0" cy="2" rx="${a.bw * 0.55}" ry="10" fill="#000" opacity=".3"/>` +
      `<g transform="translate(0,${lift.toFixed(1)}) rotate(${rot},${-a.bw * 0.3},0) scale(${sx},${sy})">${s}</g></g>`;
  }

  // everyday furniture / home objects (simple, readable silhouettes), feet at (0,0)
  const FURNITURE = {
    couch: () => `<rect x="-200" y="-150" width="400" height="80" rx="30" fill="#7A4E8C"/><rect x="-210" y="-90" width="420" height="70" rx="22" fill="#8C5CA0"/><rect x="-230" y="-130" width="50" height="110" rx="20" fill="#6A3F7A"/><rect x="180" y="-130" width="50" height="110" rx="20" fill="#6A3F7A"/><rect x="-190" y="-20" width="14" height="20" fill="#3A2A2A"/><rect x="176" y="-20" width="14" height="20" fill="#3A2A2A"/>`,
    bed: () => `<rect x="-220" y="-110" width="440" height="70" rx="14" fill="#E8ECF4"/><rect x="-220" y="-60" width="440" height="40" rx="8" fill="#6A7FA8"/><rect x="-240" y="-190" width="30" height="190" rx="8" fill="#7A5A3A"/><rect x="-200" y="-140" width="90" height="40" rx="16" fill="#FFFFFF"/><rect x="-220" y="-20" width="12" height="20" fill="#5A3A2A"/><rect x="208" y="-20" width="12" height="20" fill="#5A3A2A"/>`,
    chair: () => `<rect x="-60" y="-110" width="120" height="22" rx="6" fill="#A0724A"/><rect x="40" y="-260" width="20" height="170" rx="6" fill="#8A5E3A"/><rect x="-55" y="-90" width="14" height="90" fill="#7A4E2E"/><rect x="40" y="-90" width="14" height="90" fill="#7A4E2E"/>`,
    table: () => `<rect x="-170" y="-150" width="340" height="24" rx="8" fill="#A0724A"/><rect x="-150" y="-126" width="18" height="126" fill="#7A4E2E"/><rect x="132" y="-126" width="18" height="126" fill="#7A4E2E"/>`,
    fridge: () => `<rect x="-90" y="-380" width="180" height="380" rx="18" fill="#DDE3EC"/><path d="M-90,-250 L90,-250" stroke="#AAB4C4" stroke-width="5"/><rect x="58" y="-350" width="10" height="70" rx="5" fill="#8A94A6"/><rect x="58" y="-220" width="10" height="90" rx="5" fill="#8A94A6"/>`,
    tv: () => `<rect x="-160" y="-260" width="320" height="190" rx="12" fill="#14161F" stroke="#3A3F52" stroke-width="8"/><rect x="-140" y="-240" width="280" height="150" fill="#2A4A8A" opacity=".8"/><rect x="-20" y="-70" width="40" height="40" fill="#2A2D3A"/><rect x="-80" y="-34" width="160" height="34" rx="8" fill="#2A2D3A"/>`,
    bathtub: () => `<path d="M-200,-120 L200,-120 L180,-20 Q170,0 140,0 L-140,0 Q-170,0 -180,-20 Z" fill="#F2F4F8"/><rect x="-210" y="-130" width="420" height="16" rx="8" fill="#DDE3EC"/>`,
  };
  const FURNITURE_NAMES = Object.keys(FURNITURE);

  window.ANIMALS_LIB = { animal, ANIMALS, ANIMAL_NAMES, FURNITURE, FURNITURE_NAMES };
})();
