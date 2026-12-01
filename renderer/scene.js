// Timeline + per-frame renderer. window.setup(spec); window.renderAt(t)
(function () {
  const W = 1080, H = 1920, FEET = 1560;
  const SLOTS = {
    back_left: [220, 1310, 0.85], back_center: [540, 1310, 0.85], back_right: [860, 1310, 0.85],
    front_left: [200, FEET, 1.25], front_right: [880, FEET, 1.25], center: [540, FEET, 1.45],
    sky_left: [230, 880, 1.1], sky_center: [540, 780, 1.15], sky_right: [850, 880, 1.1],
  };
  const CHAR_POS = { center: [540, 1], left: [330, 1], right: [750, 1], corner: [860, 0.62], corner_left: [220, 0.62], hidden: null };
  const YELLOW = "#FFCD3C";
  let spec, words = [], chunks = [], curScene = -1;
  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const clamp = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x));
  const easeOutBack = (x) => { const c1 = 1.70158, c3 = c1 + 1; return 1 + c3 * Math.pow(x - 1, 3) + c1 * Math.pow(x - 1, 2); };
  const easeOut = (x) => 1 - Math.pow(1 - x, 3);
  function hash(str) { let h = 2166136261; for (const ch of String(str)) h = Math.imul(h ^ ch.charCodeAt(0), 16777619); return h >>> 0; }

  function buildChunks() {
    chunks = [];
    let cur = [];
    const flush = () => { if (cur.length) chunks.push(cur); cur = []; };
    words.forEach((w, i) => {
      cur.push(i);
      const txt = cur.map((j) => words[j].word).join(" ");
      if (cur.length >= 3 || txt.length > 15 || /[.,!?;:]$/.test(w.word)) flush();
    });
    flush();
  }

  function isHighlight(word, scene) {
    const clean = word.toLowerCase().replace(/[^a-z0-9%,.]/g, "").replace(/[.,]+$/, "");
    if (/\d/.test(clean)) return true;
    return (scene?.highlight || []).some((h) => String(h).toLowerCase().split(/\s+/).includes(clean));
  }

  const visKey = (sc) => JSON.stringify([sc.background, sc.mood, sc.label, sc.card, sc.props, sc.effect]);
  let runStart = [];
  function computeRuns() {
    runStart = spec.scenes.map(() => 0);
    for (let i = 1; i < spec.scenes.length; i++)
      runStart[i] = visKey(spec.scenes[i]) === visKey(spec.scenes[i - 1]) ? runStart[i - 1] : i;
  }

  function sceneAt(t) {
    const sc = spec.scenes;
    for (let i = 0; i < sc.length; i++) if (t < sc[i].end || i === sc.length - 1) return i;
    return sc.length - 1;
  }

  function fitText(el, maxW, maxH, start, min) {
    el.style.display = "inline-block";
    el.style.maxWidth = maxW + "px";
    let size = start;
    el.style.fontSize = size + "px";
    const over = () => el.scrollWidth > el.clientWidth + 1 || el.offsetHeight > maxH;
    while (size > min && over()) { size -= 3; el.style.fontSize = size + "px"; }
  }

  function buildCard(s) {
    const card = $("card");
    const c = s.card || {};
    card.className = "";
    card.innerHTML = "";
    $("label").style.display = s.label ? "block" : "none";
    $("label").textContent = (s.label || "").toUpperCase();
    const type = c.type || (c.title ? "headline" : "none");
    card.dataset.type = type;
    if (type === "headline") {
      card.className = "headline";
      card.innerHTML = `<div class="title">${esc(c.title)}</div>${c.subtitle ? `<div class="sub">${esc(c.subtitle)}</div>` : ""}`;
      const tt = card.querySelector(".title");
      fitText(tt, 900, CINE_ON ? 170 : 120, CINE_ON ? 140 : 92, 56);
      if (tt.scrollWidth > tt.clientWidth + 1) { tt.classList.add("wrap"); fitText(tt, 880, 200, 80, 44); }
    } else if (type === "stat") {
      card.className = "stat";
      card.innerHTML = (c.title ? `<div class="stitle">${esc(c.title)}</div>` : "") +
        (c.items || []).slice(0, 3).map((it) => `<div class="item"><div class="ilabel">${esc(it.label)}</div><div class="ivalue" style="color:${it.color === "orange" ? "#FF8A3D" : it.color === "red" ? "#FF5A4E" : YELLOW}">${esc(it.value)}</div></div>`).join("");
      card.querySelectorAll(".ivalue").forEach((e) => fitText(e, 640, 170, 150, 60));
    } else if (type === "quote") {
      card.className = "quote";
      card.innerHTML = `<div class="qmark">“</div><div class="qtext">${esc(c.text || c.title)}</div>${c.author ? `<div class="qauthor">— ${esc(c.author)}</div>` : ""}`;
      fitText(card.querySelector(".qtext"), 720, 420, 62, 34);
    } else if (type === "big_text") {
      card.className = "bigtext";
      card.innerHTML = `<div class="btitle">${esc(c.title)}</div>` + (c.lines || []).slice(0, 4).map((l) => `<div class="bline">${esc(l)}</div>`).join("");
      fitText(card.querySelector(".btitle"), 940, 220, 104, 50);
    } else if (type === "gauge") {
      card.className = "infocard gauge";
      const v = Math.max(0, Math.min(100, parseFloat(c.value) || 0)), a0 = Math.PI * 0.8, a1 = Math.PI * 2.2, a = a0 + (a1 - a0) * v / 100;
      const pt = (ang, r) => `${(260 + r * Math.cos(ang)).toFixed(1)},${(260 + r * Math.sin(ang)).toFixed(1)}`;
      card.innerHTML = `<svg width="520" height="440" viewBox="0 0 520 440"><path d="M${pt(a0, 220)} A220,220 0 1,1 ${pt(a1, 220)}" stroke="#2A3360" stroke-width="22" fill="none" stroke-linecap="round"/>` +
        `<path d="M${pt(a0, 220)} A220,220 0 ${v > 62.5 ? 1 : 0},1 ${pt(a, 220)}" stroke="#F6C96B" stroke-width="22" fill="none" stroke-linecap="round" filter="drop-shadow(0 0 12px #F6C96B)"/>` +
        `<line x1="260" y1="260" x2="${pt(a, 170).split(",")[0]}" y2="${pt(a, 170).split(",")[1]}" stroke="#F2EEE3" stroke-width="8" stroke-linecap="round"/><circle cx="260" cy="260" r="14" fill="#F2EEE3"/>` +
        `<text x="260" y="330" text-anchor="middle" font-family="Inter" font-weight="800" font-size="30" letter-spacing="4" fill="#CFE0FF">${esc((c.label || "").toUpperCase())}</text></svg>` +
        `<div class="glowbig">${esc(c.display || v + "%")}</div>`;
    } else if (type === "clock") {
      card.className = "infocard clockcard";
      card.innerHTML = `<svg width="440" height="440" viewBox="-220 -220 440 440"><circle r="200" fill="#F2EEE3" stroke="#1E2547" stroke-width="22"/>` +
        Array.from({ length: 12 }, (_, i) => `<line x1="0" y1="-170" x2="0" y2="-150" stroke="#0B0D16" stroke-width="8" transform="rotate(${i * 30})"/>`).join("") +
        `<line id="hh" x1="0" y1="0" x2="0" y2="-95" stroke="#0B0D16" stroke-width="12" stroke-linecap="round"/><line id="mh" x1="0" y1="0" x2="0" y2="-150" stroke="#0B0D16" stroke-width="8" stroke-linecap="round"/><line id="sh" x1="0" y1="20" x2="0" y2="-165" stroke="#E0483C" stroke-width="4"/><circle r="10" fill="#0B0D16"/></svg>` +
        (c.title ? `<div class="glowmid">${esc(c.title)}</div>` : "");
    } else if (type === "thermometer") {
      card.className = "infocard thermo";
      const v = Math.max(0, Math.min(100, parseFloat(c.value) || 0));
      card.innerHTML = `<svg width="200" height="760" viewBox="0 0 200 760"><rect x="70" y="20" width="60" height="620" rx="30" fill="#1E2547" stroke="#9EC8FF" stroke-width="4"/>` +
        Array.from({ length: 10 }, (_, i) => `<line x1="136" y1="${60 + i * 56}" x2="160" y2="${60 + i * 56}" stroke="#9EC8FF" stroke-width="3"/>`).join("") +
        `<rect id="tfill" x="84" y="${620 - 560 * v / 100}" width="32" height="${560 * v / 100 + 40}" rx="16" fill="#E8483C"/><circle cx="100" cy="680" r="62" fill="#E8483C" filter="drop-shadow(0 0 16px #E8483C)"/></svg>` +
        (c.title ? `<div class="glowmid">${esc(c.title)}</div>` : "");
    } else if (type === "equation") {
      card.className = "infocard equation";
      const pic = (n) => `<svg class="eqpic" viewBox="-190 -270 380 290" width="380" height="290">${drawProp(n)}</svg>`;
      card.innerHTML = (c.title ? `<div class="itag">${esc(c.title)}</div>` : "") +
        `<div class="eqrow"><div class="eqcell">${pic(c.left)}<div class="eqlab">${esc(c.left_label || "")}</div></div>` +
        `<div class="eqop">${esc(c.op || "=")}</div>` +
        `<div class="eqcell">${pic(c.right)}<div class="eqlab">${esc(c.right_label || "")}</div></div></div>`;
    } else if (type === "pie") {
      card.className = "infocard";
      const v = Math.max(0.5, Math.min(100, parseFloat(c.value) || 1));
      const a = (v / 100) * Math.PI * 2, x = 160 + 150 * Math.sin(a), y = 160 - 150 * Math.cos(a);
      card.innerHTML = `<svg width="320" height="320" viewBox="0 0 320 320"><circle cx="160" cy="160" r="150" fill="#5BB55A" stroke="#1E1B1A" stroke-width="8"/>` +
        `<path d="M160,160 L160,10 A150,150 0 ${v > 50 ? 1 : 0},1 ${x.toFixed(1)},${y.toFixed(1)} Z" fill="#E5463B" stroke="#1E1B1A" stroke-width="6"/></svg>` +
        `<div class="ibig">${esc(c.title || v + "%")}</div>${c.subtitle ? `<div class="isub">${esc(c.subtitle)}</div>` : ""}`;
    } else if (type === "calendar") {
      card.className = "infocard";
      card.innerHTML = (c.title ? `<div class="itag">${esc(c.title)}</div>` : "") +
        `<div class="cal"><div class="calhead"><i></i><i></i></div><div class="calval">${esc(c.value)}</div><div class="calunit">${esc(c.unit || "")}</div></div>`;
      fitText(card.querySelector(".calval"), 360, 170, 150, 50);
    } else if (type === "timeline") {
      card.className = "infocard timeline";
      const items = (c.items || []).slice(0, 5);
      card.innerHTML = (c.title ? `<div class="itag">${esc(c.title)}</div>` : "") + `<div class="tl">` +
        items.map((it) => `<div class="tli"><div class="tly">${esc(it.year)}</div><div class="tld"></div><div class="tll">${esc(it.label)}</div></div>`).join("") + `</div>`;
    } else if (type === "bars") {
      card.className = "infocard bars";
      const items = (c.items || []).slice(0, 4);
      const max = Math.max(...items.map((it) => parseFloat(String(it.value).replace(/[^0-9.]/g, "")) || 0), 1);
      card.innerHTML = (c.title ? `<div class="itag">${esc(c.title)}</div>` : "") + items.map((it, i) => {
        const n = parseFloat(String(it.value).replace(/[^0-9.]/g, "")) || 0;
        return `<div class="bar"><div class="blab">${esc(it.label)}</div><div class="btrack"><div class="bfill" style="width:${Math.max(4, (n / max) * 100).toFixed(1)}%;background:${["#FFCD3C", "#FF8A3D", "#5BB5E8", "#7BD389"][i % 4]}"></div></div><div class="bval">${esc(it.display || it.value)}</div></div>`;
      }).join("");
    } else if (type === "icon_grid") {
      card.className = "infocard";
      const total = Math.max(4, Math.min(100, parseInt(c.total) || 10)), hi = Math.max(0, Math.min(total, parseInt(c.highlight) || 1));
      const iconSvg = `<svg viewBox="-130 -400 260 410" width="72" height="112">${(CINE_ON && CINE.personProp(c.icon || "person", 0)) || drawProp(c.icon || "person")}</svg>`;
      const cols = total > 50 ? 10 : total > 20 ? 8 : 5;
      card.innerHTML = (c.title ? `<div class="itag">${esc(c.title)}</div>` : "") +
        `<div class="grid" style="grid-template-columns:repeat(${cols},1fr)">` +
        Array.from({ length: total }, (_, i) => `<span class="${i < hi ? "on" : ""}">${iconSvg}</span>`).join("") + `</div>` +
        (c.subtitle ? `<div class="isub">${esc(c.subtitle)}</div>` : "");
    } else if (type === "pair") {
      card.className = "pair";
      card.innerHTML = `<div class="ptitle">${esc(c.title || "")}</div><div class="prow"><div class="pcell">${esc(c.left)}</div><div class="pvs">VS</div><div class="pcell">${esc(c.right)}</div></div>`;
      card.querySelectorAll(".pcell").forEach((e) => fitText(e, 360, 200, 60, 28));
      if (!c.title) card.querySelector(".ptitle").remove();
    }
  }

  function enterScene(i) {
    const s = spec.scenes[i];
    if (curScene >= 0 && runStart[i] === runStart[curScene]) { curScene = i; return; }
    $("bg").innerHTML = CINE_ON ? CINE.background(s.background, hash(s.background + i) + 3)
                                : drawBackground(s.background, s.mood, hash(s.background + i) + 3);
    buildCard(s);
    curScene = i;
  }

  function propSvg(p, i, local, sceneDur, charX) {
    let [x, y, sc] = SLOTS[p.slot] || SLOTS.back_right;
    if (charX == null) {  // host off screen: give the visual the whole frame
      if (String(p.slot).startsWith("back")) { sc *= 1.5; y = 1340; x = 540 + (x - 540) * 0.8; }
      else if (String(p.slot).startsWith("front") || p.slot === "center") { sc *= 1.2; }
      else if (String(p.slot).startsWith("sky")) { sc *= 1.15; }
    }
    const bigBuilding = p.label && p.name === "building";
    sc *= (p.scale || 1) * (bigBuilding ? 2.0 : 1);
    if (bigBuilding && charX != null && Math.abs(x - charX) < 300) x = charX <= 540 ? Math.max(x, charX + 330) : Math.min(x, charX - 330);
    // keep front props from sitting on top of the character
    if ((p.slot === "front_left" || p.slot === "front_right") && charX != null && Math.abs(x - charX) < 260) x = charX < 540 ? x + 120 : x - 120;
    if (p.slot === "center" && charX != null) { x = charX <= 540 ? 860 : 220; sc *= 0.8; }  // never cover the host
    if ((p.size || 1) > 1.6) x += (540 - x) * Math.min(0.7, ((p.size || 1) - 1) / 2.5);  // big things move toward the centre so they stay in frame
    const count = Math.max(1, Math.min(14, p.count || 1));
    const anim = p.anim || "pop";
    const delay = (p.delay ?? 0.15 + i * 0.25);
    const lt = local - delay;
    if (lt < 0 && anim !== "none" && anim !== "float") return "";
    let out = "";
    const spread = count > 1 ? Math.min(230, 860 / count) * Math.min(1.4, sc / 0.85) : 0;
    if (count > 3) sc *= Math.max(0.55, 3.5 / count);
    for (let k = 0; k < count; k++) {
      let px = x + (k - (count - 1) / 2) * spread, py = y, s = sc * (count > 1 ? 0.85 + ((k * 37) % 10) / 40 : 1), rot = 0, op = 1;
      const kt = lt - k * 0.05;
      let walking = false;
      if (p.size && anim !== "grow_big") s *= p.size;
      switch (anim) {
        case "pop": s *= kt < 0 ? 0 : kt < 0.4 ? easeOutBack(kt / 0.4) : 1; break;
        case "rise": py += kt < 0 ? 500 : (1 - easeOut(clamp(kt / 0.7))) * 500; break;
        case "fall": py -= kt < 0 ? 1400 : (1 - easeOut(clamp(kt / 0.6))) * 1400; break;
        case "float": py += Math.sin(local * 2 + k) * 18; break;
        case "shake": px += Math.sin(local * 40 + k) * 8; rot = Math.sin(local * 30) * 3; break;
        case "spin": rot = local * 90; break;
        case "grow": s *= 0.25 + 0.75 * clamp(lt / Math.max(0.5, sceneDur - delay)); break;
        case "pulse": s *= 1 + Math.sin(local * 6) * 0.06; break;
        case "march": px += -260 + (local / Math.max(1, sceneDur)) * 520; py += Math.abs(Math.sin(local * 8 + k)) * -10; break;
        case "flash": op = Math.sin(local * 12) > 0 ? 1 : 0.25; break;
        case "fly_in": { const q = easeOut(clamp(kt / 1.2)); px += (1 - q) * -700; py += (1 - q) * -900; if (kt < 0) s = 0; break; }
        case "orbit": { const a = local * 1.4 + k * 2; px += Math.cos(a) * 230; py += Math.sin(a) * 120; break; }
        case "zoom_in": s *= 0.4 + 0.6 * easeOut(clamp(kt / 1.0)); break;
        case "jump_onto": {  // leaps in from the left and lands on its spot (e.g. a cat onto the couch)
          const q = clamp(kt / 0.9); if (kt < 0) { s = 0; break; }
          px += (1 - q) * -360; py += -Math.sin(Math.PI * q) * 300 - (p.perch || 0) * q * sc;
          if (q >= 1) s *= 1 + Math.max(0, 0.08 - (kt - 0.9) * 0.3) * Math.sin((kt - 0.9) * 30); break;
        }
        case "walk_in": { const q = clamp(kt / 1.6); if (kt < 0) { s = 0; break; } px += (1 - q) * -620; walking = q < 1; break; }
        case "hop": py -= Math.abs(Math.sin(local * 4 + k)) * 60; break;
        case "grow_big": s *= 1 + ((p.size || 3) - 1) * easeOut(clamp(lt / Math.max(0.8, (sceneDur - delay) * 0.8))); break;
      }
      if (s <= 0.01) continue;
      let sign = "";
      if (p.label && k === 0) {
        const L = esc(String(p.label).toUpperCase().slice(0, 26)), w = Math.max(160, L.length * 24 + 50);
        sign = `<g transform="translate(0,${p.label_y ?? (p.name === "building" ? -330 : -250)})"><rect x="${-w / 2}" y="-34" width="${w}" height="56" rx="8" fill="#2B2420" opacity=".92"/><text x="0" y="5" text-anchor="middle" font-family="Inter" font-weight="800" font-size="34" fill="#FFCD3C">${L}</text></g>`;
      }
      out += `<g transform="translate(${px.toFixed(1)},${py.toFixed(1)}) rotate(${rot.toFixed(1)}) scale(${s.toFixed(3)})" opacity="${op}">${(CINE_ON && CINE.personProp(p.name, local + k, { action: walking ? "walk" : p.action, state: p.state, hold: p.hold, st: local - delay, expr: p.expression, expression: p.expression, cover: p.cover })) || drawProp(p.name)}${sign}</g>`;
    }
    return out;
  }

  // Related icons that fill empty space (e.g. ⚙️ 📐 🔬 around "physics and engineering")
  function symbolsSvg(s, local, charX) {
    const sym = (s.symbols || []).slice(0, 5);
    if (!sym.length || CINE_ON) return "";
    const busyCard = ["stat", "quote", "big_text", "pie", "calendar", "timeline", "bars", "icon_grid", "equation", "gauge", "clock", "thermometer"].includes(s.card?.type);
    if (busyCard) return "";
    const n = sym.length, hidden = charX == null;
    const y0 = hidden ? 760 : 620, size = hidden ? 1.25 : 1.0;
    let out = "";
    sym.forEach((name, i) => {
      const lt = local - 0.25 - i * 0.18;
      if (lt < 0) return;
      let x = 140 + (800 * (i + 0.5)) / n;
      if (!hidden && Math.abs(x - charX) < 150 && n > 1) x += x < charX ? -60 : 60;
      const y = y0 + (i % 2 ? 70 : -20) + Math.sin(local * 2 + i) * 12;
      const sc = size * (lt < 0.35 ? easeOutBack(lt / 0.35) : 1);
      out += `<g transform="translate(${x.toFixed(1)},${y.toFixed(1)}) scale(${(sc * 0.85).toFixed(3)})">${drawProp(name)}</g>`;
    });
    return out;
  }

  function effects(s, local, dur, front) {
    const e = s.effect;
    if (!e) return "";
    const type = typeof e === "string" ? e : e.type;
    const color = (typeof e === "object" && e.color) || "#5B3A1E";
    let out = "";
    if (!front) return "";
    switch (type) {
      case "flood": {
        const level = 1920 - easeOut(clamp(local / Math.max(1, dur * 0.7))) * 560;
        const wave = Array.from({ length: 13 }, (_, i) => `${i * 90},${(level + Math.sin(local * 3 + i) * 14).toFixed(1)}`).join(" L");
        out += `<path d="M0,1920 L${wave} L1080,1920 Z" fill="${color}" opacity=".95"/>`;
        out += `<path d="M0,${level} ${Array.from({ length: 13 }, (_, i) => `L${i * 90},${(level + Math.sin(local * 3 + i) * 14).toFixed(1)}`).join(" ")}" stroke="#F3E3C0" stroke-width="10" fill="none" opacity=".7"/>`;
        break;
      }
      case "rain":
        {  // rain in any colour (soup, lava, candy...): a coloured effect gets thick, fast drops
          const rc = (typeof e === "object" && e.color) || "#BFE3F5", thick = rc !== "#BFE3F5";
          for (let i = 0; i < (thick ? 90 : 70); i++) { const x = (i * 137) % 1080, y = ((i * 263 + local * 1400) % 2000) - 80;
            out += thick ? `<ellipse cx="${x}" cy="${y}" rx="7" ry="20" fill="${rc}" opacity=".9"/>`
                         : `<line x1="${x}" y1="${y}" x2="${x - 10}" y2="${y + 50}" stroke="${rc}" stroke-width="4" opacity=".6"/>`; }
        }
        break;
      case "snow":
        for (let i = 0; i < 60; i++) { const x = ((i * 151) % 1080) + Math.sin(local + i) * 20, y = ((i * 211 + local * 160) % 1980) - 40; out += `<circle cx="${x}" cy="${y}" r="${4 + (i % 4)}" fill="#fff" opacity=".9"/>`; }
        break;
      case "explosion": {
        const f = clamp(1 - local / 0.5);
        out += `<rect width="1080" height="1920" fill="#FFF3C4" opacity="${(f * 0.85).toFixed(2)}"/>`;
        break;
      }
      case "fire_glow":
        out += `<rect width="1080" height="1920" fill="#FF6A2B" opacity="${(0.12 + Math.sin(local * 8) * 0.05).toFixed(2)}"/>`;
        break;
      case "spotlight":
        out += `<defs><radialGradient id="spot" cx=".5" cy=".62" r=".6"><stop offset=".35" stop-color="#000" stop-opacity="0"/><stop offset="1" stop-color="#000" stop-opacity=".75"/></radialGradient></defs><rect width="1080" height="1920" fill="url(#spot)"/>`;
        break;
      case "shockwave": {
        for (let r = 0; r < 4; r++) {
          const ph = ((local * 0.9 + r * 0.25) % 1);
          out += `<circle cx="540" cy="760" r="${(60 + ph * 700).toFixed(0)}" fill="none" stroke="#fff" stroke-width="${(14 * (1 - ph)).toFixed(1)}" opacity="${(0.85 * (1 - ph)).toFixed(2)}"/>`;
        }
        break;
      }
      case "impact": {
        const f = clamp(1 - local / 0.7);
        out += `<circle cx="540" cy="760" r="${(120 + (1 - f) * 900).toFixed(0)}" fill="#FFF3C4" opacity="${(f * 0.9).toFixed(2)}"/>`;
        break;
      }
      case "sparkles":
        for (let i = 0; i < 18; i++) { const x = (i * 197) % 1000 + 40, y = (i * 313) % 1100 + 300, k = (Math.sin(local * 5 + i) + 1) / 2; out += `<path d="M${x},${y - 18 * k} L${x + 6 * k},${y} L${x},${y + 18 * k} L${x - 6 * k},${y} Z" fill="#FFF3B0"/>`; }
        break;
    }
    return out;
  }

  function talkAt(t) {
    for (const w of words) if (t >= w.start && t <= w.end) {
      const ph = (t - w.start) / Math.max(0.05, w.end - w.start);
      return 0.35 + 0.65 * Math.abs(Math.sin(ph * Math.PI * Math.max(1, Math.round(w.word.length / 3))));
    }
    return 0;
  }

  let CINE_ON = false;
  window.setup = function (s) {
    spec = s;
    CINE_ON = s.style === "cinematic" && !!window.CINE;
    if (window.CINE) CINE.setCast(s.cast || {});
    window.CUSTOM_OBJ = s.objects || {};
    document.body.classList.toggle("cine", CINE_ON);
    // per-video look: colour grade + accent colour (headline glow, subtitles)
    const LOOKS = { classic: ["#F6C96B", "transparent"], neon: ["#5BE7FF", "#7A2BFF"], sunset: ["#FF9A5A", "#FF4E7A"],
      toxic: ["#9BFF6A", "#1FAF5A"], noir: ["#CFE0FF", "#3A5A9A"], candy: ["#FF8AD8", "#B04BFF"], ember: ["#FFB347", "#C0392B"] };
    const lk = LOOKS[s.look] || LOOKS.classic;
    document.documentElement.style.setProperty("--accent", lk[0]);
    const gr = document.getElementById("grade");
    if (gr) { gr.style.background = lk[1] === "transparent" ? "none" : `linear-gradient(160deg, ${lk[1]} 0%, transparent 60%)`; gr.style.opacity = lk[1] === "transparent" ? 0 : 0.35; }
    // brand wordmark at the end: shrink long names so they always fit the width
    const wmEl = document.getElementById("wordmark");
    if (wmEl && s.brand) {
      wmEl.textContent = String(s.brand).toUpperCase();
      const n = wmEl.textContent.length;
      const fs = Math.min(96, Math.floor(900 / (n * 0.9)));
      wmEl.style.fontSize = fs + "px";
      wmEl.style.letterSpacing = Math.max(2, Math.round(fs * 0.19)) + "px";
    }
    words = s.words || [];
    buildChunks();
    computeRuns();
    curScene = -1;
    document.fonts && document.fonts.load('900 40px Inter');
  };

  window.renderAt = function (t) {
    const i = sceneAt(t);
    if (i !== curScene) enterScene(i);
    const s = spec.scenes[i];
    const r0 = spec.scenes[runStart[i]];
    window.__blink = ((t + (runStart[i] * 0.37)) % 4.1) < 0.13;
    let rEnd = i; while (rEnd + 1 < spec.scenes.length && runStart[rEnd + 1] === runStart[i]) rEnd++;
    const local = t - r0.start, dur = spec.scenes[rEnd].end - r0.start;   // visual run time
    const lineLocal = t - s.start;                                        // this line's time
    const ch = s.character || {};
    let cpos = ch.position || "center";
    if (["stat", "quote", "big_text", "pie", "calendar", "timeline", "bars", "icon_grid", "equation", "gauge", "clock", "thermometer"].includes(s.card?.type) && cpos !== "hidden" && !cpos.startsWith("corner")) cpos = cpos === "left" ? "corner_left" : "corner";
    const pos = cpos === "hidden" ? null : (CHAR_POS[cpos] || CHAR_POS.center);
    const charX = pos ? pos[0] : null;

    // camera: slow push-in per scene (stronger on close-ups), gentle sideways drift on wide shots, optional shake
    // + a new framing on every spoken line (a quick "cut"), so the picture never sits still for long
    const prog = clamp(local / Math.max(1, dur));
    const lineProg = clamp(lineLocal / Math.max(1, s.end - s.start));
    const FRAMES = [[1.0, 0, 0], [1.1, -70, -50], [1.06, 80, -20], [1.13, 10, -70]];
    // a new framing every ~2.2 s (several per line), so the picture never holds still for 2+ seconds
    const SEG = 2.2, seg = Math.floor(lineLocal / SEG), li = i - runStart[i];
    const idx = li * 3 + seg + runStart[i];
    const fr = FRAMES[idx % FRAMES.length];
    const pf = li > 0 || seg > 0 ? FRAMES[(idx - 1 + FRAMES.length) % FRAMES.length] : [1, 0, 0];
    const k = CINE_ON ? easeOut(clamp((lineLocal - seg * SEG) / 0.45)) : 1;
    const base = [0, 1, 2].map((j) => pf[j] + (fr[j] - pf[j]) * k);
    let cam = (CINE_ON ? base[0] : 1) + (CINE_ON && s.shot === "closeup" ? 0.09 : 0.05) * (CINE_ON ? lineProg : prog);
    let sx = CINE_ON ? (s.shot !== "closeup" ? base[1] + (runStart[i] % 2 ? 1 : -1) * (lineProg - 0.5) * 50
                                         : Math.sin(lineLocal * 1.3) * 18) : 0;  // close-ups sway gently
    let sy = CINE_ON && s.shot !== "closeup" ? base[2] : 0;
    // camera angles
    const shot = s.shot || "wide", dir = runStart[i] % 2 ? 1 : -1;
    let rot = 0;
    if (CINE_ON) {
      if (shot === "low_angle") cam += 0.14;                       // pivot is near the ground: things tower over us
      if (shot === "high_angle") { cam += 0.08; sy = -1300 * (cam - 1) * 0.85; }  // look down at the ground
      if (shot === "dutch") { cam += 0.26; rot = dir * 6; }          // tilted, tense (zoomed so corners stay filled)
      if (shot === "tracking") { cam += 0.12; sx = dir * (lineProg - 0.5) * 2 * 540 * (cam - 1.01); }
      if (shot === "crash_zoom") cam += 0.32 * easeOut(clamp(local / 0.35));
    }
    if (CINE_ON) {  // never move further than the zoom allows, so the background's edge never shows
      const room = 540 * (cam - 1) - 4;
      sx = Math.max(-room, Math.min(room, sx));
      sy = Math.max(-1300 * (cam - 1), Math.min(0, sy));
    }
    // transitions into a new visual (a pro editor varies them)
    const TR = ["whip", "zoom", "cut", "flash", "slide", "whip", "dip"];
    const tr = i === 0 || runStart[i] !== i ? "none" : (s.transition || TR[runStart[i] % TR.length]);
    const tq = easeOut(clamp(local / 0.32));
    let blur = 0;
    if (CINE_ON && local < 0.32 && tr !== "none") {
      if (tr === "whip") { sx += (1 - tq) * 900 * dir; blur = (1 - tq) * 16; }
      if (tr === "zoom") { cam *= 1 + 0.45 * (1 - tq); blur = (1 - tq) * 8; }
      if (tr === "slide") sy += (1 - tq) * 700;
    }
    $("world").style.filter = blur > 0.3 ? `blur(${blur.toFixed(1)}px)` : "";
    window.__tr = tr;
    if (s.effect === "shake" || s.effect?.type === "shake" || s.effect === "explosion") { const k = clamp(1 - local / 0.8); sx = Math.sin(local * 60) * 14 * k; sy = Math.cos(local * 50) * 10 * k; }
    $("world").setAttribute("transform", `translate(${540 + sx},${1300 + sy}) rotate(${rot}) scale(${cam.toFixed(4)}) translate(-540,-1300)`);

    const props = s.props || [];
    let back = "", front = "";
    // an animal that jumps onto something in the same spot (cat onto couch / cow) lands ON TOP of it
    const L = window.ANIMALS_LIB, FH = { couch: 150, bed: 110, chair: 110, table: 150, fridge: 380, tv: 260, bathtub: 120 };
    const topOf = (q) => { const a = L && L.ANIMALS[q.name]; const h = a ? (a.leg + a.bh) * (a.scale || 1) : FH[q.name] || 0; return h * (q.size || 1); };
    props.forEach((p, k) => {
      const base = props.slice(0, k).find((q) => q.slot === p.slot && q.name !== p.name);
      if (p.anim === "jump_onto" && base) p = { ...p, perch: topOf(base) * 0.92 };
      const svg = propSvg(p, k, local, dur, charX);
      if (String(p.slot || "").startsWith("front") || p.slot === "center") front += svg; else back += svg;
    });
    $("propsBack").innerHTML = symbolsSvg(s, local, charX) + back;
    $("propsFront").innerHTML = front;
    const effType = typeof s.effect === "string" ? s.effect : s.effect?.type;
    $("fxFront").innerHTML = effects(s, local, dur, true) + (CINE_ON ? CINE.effects(effType, local) + CINE.vignette : "");

    let walk = 0, cx = charX;
    if (pos && i === 0 && t < 1.0) { const k = easeOut(clamp(t / 1.0)); cx = -160 + (charX + 160) * k; walk = (1 - k) > 0.02 ? Math.sin(t * 16) * 11 : 0; }
    if (pos) {
      const blink = ((t + 0.7) % 3.7) < 0.12 ? 1 : 0;
      const enter = clamp(lineLocal / 0.25);
      const hop = i > 0 && (spec.scenes[i - 1].character?.position || "center") !== (ch.position || "center") ? (1 - easeOut(enter)) * 40 : 0;
      if (CINE_ON) {
        $("char").innerHTML = `<g transform="translate(${cx},${FEET - hop}) scale(${(pos[1] * 1.15).toFixed(3)})">${CINE.synaptic({ pose: ch.pose || "idle", expr: ch.expression || "neutral", t, walk, action: ch.action, state: ch.state, hold: ch.hold, liquid: (s.effect && s.effect.color) || undefined, st: lineLocal, talk: talkAt(t) })}</g>`;
      } else {
        $("char").innerHTML = `<g transform="translate(${cx},${FEET - hop}) scale(${pos[1]})">${drawSynaptic({ pose: walk ? "idle" : (ch.pose || "idle"), expr: ch.expression || "neutral", costume: spec.costume, talk: talkAt(t), blink, t, walk })}</g>`;
      }
    } else $("char").innerHTML = "";

    if (s.card?.type === "clock") {
      const spd = parseFloat(s.card.speed) || 1;
      const sec = local * 6 * spd, min = local * 0.6 * spd * 20, hr = min / 12;
      const set = (id, a) => { const e = document.getElementById(id); if (e) e.setAttribute("transform", `rotate(${a.toFixed(1)})`); };
      set("sh", sec * 6); set("mh", min * 6 + 30); set("hh", hr * 6 + 300);
    }

    // cinematic close-up reaction shot
    if (CINE_ON && s.shot === "closeup") {
      $("bg").setAttribute("filter", "url(#cublur)");
      $("propsBack").innerHTML = ""; $("propsFront").innerHTML = "";
      const act = { expr: ch.expression || "neutral", t, action: ch.action, state: ch.state, hold: ch.hold, liquid: (s.effect && s.effect.color) || undefined, st: lineLocal, talk: talkAt(t) };
      $("char").innerHTML = ch.who && ch.who !== "synaptic" ? CINE.closeupOf(ch.who, act) : CINE.synapticCloseup(act);
    } else $("bg").removeAttribute("filter");

    // overlays
    const cardIn = easeOutBack(clamp(local / 0.35));
    const card = $("card");
    // data cards (charts, stats, pairs) sit bigger and lower in the cinematic style, and breathe slowly,
    // so data shots fill the frame instead of leaving a big empty area
    const dataCard = CINE_ON && /infocard|stat|pair/.test(card.className);
    const fitW = dataCard ? Math.min(1.32, 1000 / Math.max(1, card.offsetWidth)) : 1;  // never wider than the screen
    const big = dataCard ? Math.max(1, fitW) * (1 + 0.012 * Math.sin(t * 1.6)) : 1, drop = dataCard ? 230 : 0;
    card.style.transform = `translateX(-50%) translateY(${drop}px) scale(${((0.6 + 0.4 * cardIn) * big).toFixed(3)})`;
    card.style.opacity = clamp(local / 0.2).toFixed(2);
    $("label").style.opacity = clamp(local / 0.2).toFixed(2);

    const pop = $("popup");
    if (s.popup && s.popup.text && lineLocal > (s.popup.delay ?? 0.5)) {
      const pl = lineLocal - (s.popup.delay ?? 0.5);
      pop.style.display = "block";
      pop.textContent = s.popup.text.toUpperCase();
      pop.className = CINE_ON ? "popup cineglow" : "popup " + (s.popup.color || "red");
      const side = s.popup.position || (charX != null && charX > 540 ? "left" : charX != null && charX < 540 ? "right" : "center");
      pop.style.left = side === "left" ? "30%" : side === "right" ? "70%" : "50%";
      pop.style.top = (CINE_ON && s.shot === "closeup" ? 560 : side === "center" ? 640 : 1020) + "px";
      const pw = pop.offsetWidth || 400, want = side === "left" ? 324 : side === "right" ? 756 : 540;
      pop.style.left = Math.max(pw / 2 + 24, Math.min(1080 - pw / 2 - 24, want)) + "px";
      pop.style.transform = `translate(-50%,-50%) rotate(${CINE_ON ? 0 : (s.popup.rotate ?? -7)}deg) scale(${(pl < 0.3 ? easeOutBack(pl / 0.3) * 1.1 : 1).toFixed(3)})`;
    } else pop.style.display = "none";

    // captions
    let ci = -1;
    for (let k = 0; k < chunks.length; k++) {
      const st = words[chunks[k][0]].start;
      const en = k + 1 < chunks.length ? words[chunks[k + 1][0]].start : words[chunks[k].at(-1)].end + 0.5;
      if (t >= st - 0.02 && t < en) { ci = k; break; }
    }
    const cap = $("caption");
    if (CINE_ON && spec.captions !== true) ci = -1;
    if (ci >= 0) {
      cap.innerHTML = chunks[ci].map((j) => {
        const w = words[j], now = t >= w.start && t <= w.end + 0.05;
        return `<span class="${now ? "now" : isHighlight(w.word, s) ? "hl" : ""}">${esc(w.word)}</span>`;
      }).join(" ");
      const ct = t - words[chunks[ci][0]].start;
      cap.style.transform = `translateX(-50%) scale(${(ct < 0.12 ? 0.9 + ct / 1.2 : 1).toFixed(3)})`;
    } else cap.innerHTML = "";

    $("progress").style.width = (clamp(t / spec.duration) * 100).toFixed(2) + "%";

    // soft dip between visuals (cinematic), and the brand wordmark at the very end
    if (CINE_ON) {
      const runEnd = spec.scenes[rEnd].end, last = rEnd === spec.scenes.length - 1;
      const trn = window.__tr || "dip";
      const dIn = trn === "dip" || trn === "flash" ? 1 - clamp(local / 0.22) : 0;
      const dOut = last || !(trn === "dip") ? 0 : clamp((t - (runEnd - 0.12)) / 0.12);
      $("dip").style.background = trn === "flash" ? "#FFF6E0" : "#03040B";
      $("dip").style.opacity = (i === 0 ? 0 : Math.max(dIn, dOut) * (trn === "flash" ? 0.9 : 0.85)).toFixed(2);
      const wm = clamp((t - (spec.duration - 1.6)) / 0.5);
      $("wordmark").style.opacity = wm.toFixed(2);
      const cpe = document.getElementById("catch"); if (cpe) cpe.style.opacity = (wm * 0.9).toFixed(2);
      if (wm > 0) { card.style.opacity = (parseFloat(card.style.opacity || 1) * (1 - wm)).toFixed(2); $("label").style.opacity = (1 - wm).toFixed(2); }
      const tt = document.querySelector("#card.headline .title");
      if (tt) tt.style.textShadow = `0 0 ${(22 + 8 * Math.sin(t * 2.4)).toFixed(1)}px rgba(246,201,107,.85), 0 0 60px rgba(246,201,107,.4)`;
    }
  };
  // Layout audit (used by the preview check): finds text that is cut off, off-screen, overlapping or broken.
  window.audit = function () {
    const issues = [], W = 1080, H = 1920, M = 6;
    const visible = (el) => {
      if (!el || !el.textContent.trim()) return false;
      for (let e = el; e && e !== document.body; e = e.parentElement) {
        const cs = getComputedStyle(e);
        if (cs.display === "none" || cs.visibility === "hidden" || parseFloat(cs.opacity) < 0.05) return false;
      }
      return true;
    };
    const boxes = {};
    for (const name of ["label", "card", "popup", "caption"]) {
      const el = $(name);
      if (!visible(el)) continue;
      const txt = el.textContent;
      if (/\bundefined\b|\bNaN\b|\[object|\{\{|\bnull\b/i.test(txt)) issues.push(`${name} shows broken text "${txt.trim().slice(0, 40)}"`);
      const r = el.getBoundingClientRect();
      boxes[name] = r;
      const leaves = [el, ...el.querySelectorAll("*")].filter((e) => visible(e) && [...e.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim()));
      for (const e of leaves) {
        const b = e.getBoundingClientRect(), t = e.textContent.trim().slice(0, 30);
        if (b.left < M || b.right > W - M || b.top < M || b.bottom > H - M) issues.push(`${name} text "${t}" goes off the screen edge`);
        else if (e.scrollWidth > e.clientWidth + 2 && getComputedStyle(e).overflow !== "visible") issues.push(`${name} text "${t}" is cut off (too long)`);
      }
    }
    const ov = (a, b) => Math.max(0, Math.min(a.right, b.right) - Math.max(a.left, b.left)) * Math.max(0, Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top));
    const names = Object.keys(boxes);
    for (let i = 0; i < names.length; i++) for (let j = i + 1; j < names.length; j++) {
      const a = boxes[names[i]], b = boxes[names[j]];
      const small = Math.min(a.width * a.height, b.width * b.height);
      if (small > 0 && ov(a, b) / small > 0.15) issues.push(`${names[i]} and ${names[j]} text overlap`);
    }
    return [...new Set(issues)];
  };
})();
