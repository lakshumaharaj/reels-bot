// Synaptic: the channel's host. Flat 2D, yellow hoodie, glasses, name tag.
// drawSynaptic(opts) returns an SVG <g> string with feet at (0,0), ~760px tall.
(function () {
  const C = {
    skin: "#8B5A3C", skinDark: "#6E4430", hair: "#1E1B1A",
    hoodie: "#F4B731", hoodieDark: "#D8971B", hoodieLight: "#FFD25E",
    jeans: "#2F4C80", jeansDark: "#233A63", shoe: "#FFFFFF", shoeAccent: "#E0483C",
    glasses: "#1C1C1C", white: "#FFFFFF", mouth: "#5A2318", tongue: "#E46A6A",
  };
  const SH = { L: [-92, -548], R: [92, -548] };
  const UPPER = 150, FORE = 140;

  // Hand targets (feet-origin coords). elbow: "out" | "down"
  const POSES = {
    idle:      { L: [-34, -378], R: [34, -378], elbow: "out" },
    hips:      { L: [-118, -350], R: [118, -350], elbow: "out", fist: true },
    point:     { L: [-34, -378], R: [400, -660], elbow: "out", pointR: true },
    point_left:{ L: [-400, -660], R: [34, -378], elbow: "out", pointL: true },
    point_up:  { L: [-34, -378], R: [150, -930], elbow: "out", pointR: true },
    facepalm:  { L: [-40, -390], R: [22, -688], elbow: "out" },
    arms_up:   { L: [-215, -880], R: [215, -880], elbow: "out" },
    shrug:     { L: [-215, -520], R: [215, -520], elbow: "down", palmsUp: true },
    notepad:   { L: [-44, -468], R: [46, -480], elbow: "down", prop: "notepad" },
    think:     { L: [-34, -378], R: [30, -606], elbow: "out" },
    wave:      { L: [-34, -378], R: [235, -830], elbow: "down", wave: true },
    cheer:     { L: [-34, -378], R: [150, -900], elbow: "out", fist: true },
    scared:    { L: [-104, -636], R: [104, -636], elbow: "down" },
    present:   { L: [-270, -560], R: [270, -560], elbow: "down", palmsUp: true },
    hold_up:   { L: [-34, -378], R: [170, -760], elbow: "down", prop: "card" },
  };

  const rad = (d) => (d * Math.PI) / 180;

  function ik(S, T, a, b, prefer, side) {
    let dx = T[0] - S[0], dy = T[1] - S[1];
    let d = Math.hypot(dx, dy);
    const maxd = a + b - 0.5;
    if (d > maxd) { dx *= maxd / d; dy *= maxd / d; d = maxd; T = [S[0] + dx, S[1] + dy]; }
    const base = Math.atan2(dy, dx);
    const cosA = Math.min(1, Math.max(-1, (a * a + d * d - b * b) / (2 * a * d)));
    const A = Math.acos(cosA);
    const e1 = [S[0] + a * Math.cos(base + A), S[1] + a * Math.sin(base + A)];
    const e2 = [S[0] + a * Math.cos(base - A), S[1] + a * Math.sin(base - A)];
    let pick;
    if (prefer === "out") pick = side * e1[0] > side * e2[0] ? e1 : e2;
    else pick = e1[1] > e2[1] ? e1 : e2;
    return { E: pick, H: T };
  }

  function arm(side, target, prefer, opts, sleeve) {
    const S = side < 0 ? SH.L : SH.R;
    const { E, H } = ik(S, target, UPPER, FORE, prefer, side);
    const p = `M${S[0]},${S[1]} L${E[0].toFixed(1)},${E[1].toFixed(1)} L${H[0].toFixed(1)},${H[1].toFixed(1)}`;
    // cuff point slightly before the hand
    const fx = H[0] - E[0], fy = H[1] - E[1], fl = Math.hypot(fx, fy) || 1;
    const cuff = [H[0] - (fx / fl) * 18, H[1] - (fy / fl) * 18];
    const ang = (Math.atan2(fy, fx) * 180) / Math.PI;
    let hand = `<circle cx="${H[0].toFixed(1)}" cy="${H[1].toFixed(1)}" r="22" fill="${C.skin}"/>`;
    if (opts.point) {
      hand += `<rect x="${H[0].toFixed(1)}" y="${(H[1] - 7).toFixed(1)}" width="40" height="14" rx="7" fill="${C.skin}" transform="rotate(${ang.toFixed(1)} ${H[0].toFixed(1)} ${H[1].toFixed(1)})"/>`;
    }
    if (opts.palmUp) {
      hand += `<ellipse cx="${H[0].toFixed(1)}" cy="${(H[1] - 6).toFixed(1)}" rx="26" ry="11" fill="${C.skinDark}" opacity=".35"/>`;
    }
    return `
      <path d="${p}" stroke="${sleeve}" stroke-width="48" fill="none" stroke-linecap="round" stroke-linejoin="round"/>
      <circle cx="${cuff[0].toFixed(1)}" cy="${cuff[1].toFixed(1)}" r="22" fill="${C.hoodieDark}"/>
      ${hand}`;
  }

  function eyes(expr, blink, look) {
    const lx = look[0], ly = look[1];
    const eye = (cx) => {
      if (blink > 0.5 || expr === "laugh") {
        const curve = expr === "laugh" ? `M${cx - 14},-686 Q${cx},-700 ${cx + 14},-686` : `M${cx - 14},-688 L${cx + 14},-688`;
        return `<path d="${curve}" stroke="${C.hair}" stroke-width="5" fill="none" stroke-linecap="round"/>`;
      }
      let ry = 14, pr = 7.5;
      if (expr === "shocked" || expr === "scared") { ry = 16; pr = 5.5; }
      if (expr === "smug" || expr === "bored") ry = 8;
      let s = `<ellipse cx="${cx}" cy="-688" rx="15" ry="${ry}" fill="${C.white}"/>
               <circle cx="${cx + lx}" cy="${-688 + ly}" r="${pr}" fill="${C.hair}"/>
               <circle cx="${cx + lx + 2.5}" cy="${-690 + ly}" r="2" fill="#fff"/>`;
      if (expr === "smug" || expr === "bored")
        s += `<rect x="${cx - 17}" y="-704" width="34" height="12" fill="${C.skin}"/>`;
      return s;
    };
    return eye(-36) + eye(36);
  }

  function brows(expr) {
    const b = (cx, side) => {
      let y1 = -734, y2 = -734, d = "";
      switch (expr) {
        case "shocked": case "scared": y1 = y2 = -748; break;
        case "sad": case "worried": y1 = side < 0 ? -730 : -742; y2 = side < 0 ? -742 : -730; break;
        case "angry": y1 = side < 0 ? -744 : -726; y2 = side < 0 ? -726 : -744; break;
        case "thinking": case "confused": if (side > 0) { y1 = y2 = -752; } break;
        case "smug": if (side < 0) { y1 = y2 = -742; } break;
        case "happy": case "laugh": y1 = y2 = -740; break;
      }
      d = `M${cx - 20},${y1} L${cx + 20},${y2}`;
      return `<path d="${d}" stroke="${C.hair}" stroke-width="9" stroke-linecap="round" fill="none"/>`;
    };
    return b(-36, -1) + b(36, 1);
  }

  function mouth(expr, talk) {
    const y = -630;
    const open = Math.max(0, Math.min(1, talk));
    switch (expr) {
      case "shocked": case "scared": {
        const r = 13 + open * 5;
        return `<ellipse cx="0" cy="${y + 2}" rx="${r * 0.8}" ry="${r}" fill="${C.mouth}"/>` +
          (expr === "scared" ? "" : "");
      }
      case "laugh":
        return `<path d="M-30,${y - 6} Q0,${y + 38 + open * 6} 30,${y - 6} Z" fill="${C.mouth}"/>
                <path d="M-14,${y + 14 + open * 4} Q0,${y + 30 + open * 6} 14,${y + 14 + open * 4} Z" fill="${C.tongue}"/>
                <rect x="-22" y="${y - 6}" width="44" height="7" rx="3" fill="#fff"/>`;
      case "sad": case "worried":
        if (open > 0.15) return `<ellipse cx="0" cy="${y + 4}" rx="16" ry="${5 + open * 9}" fill="${C.mouth}"/>`;
        return `<path d="M-20,${y + 10} Q0,${y - 6} 20,${y + 10}" stroke="${C.mouth}" stroke-width="6" fill="none" stroke-linecap="round"/>`;
      case "angry":
        return `<path d="M-22,${y + 6} Q0,${y - 4 - open * 4} 22,${y + 6} Q0,${y + 6 + open * 16} -22,${y + 6} Z" fill="${C.mouth}"/>`;
      case "smug":
        return `<path d="M-18,${y + 2} Q8,${y + 14} 24,${y - 8}" stroke="${C.mouth}" stroke-width="6" fill="none" stroke-linecap="round"/>`;
      case "thinking": case "confused":
        return open > 0.15
          ? `<ellipse cx="8" cy="${y + 2}" rx="13" ry="${4 + open * 8}" fill="${C.mouth}"/>`
          : `<path d="M-14,${y + 4} Q0,${y - 2} 8,${y + 4} T24,${y + 2}" stroke="${C.mouth}" stroke-width="6" fill="none" stroke-linecap="round"/>`;
      default: { // neutral, happy, excited
        const w = expr === "happy" || expr === "excited" ? 28 : 22;
        if (open > 0.12)
          return `<path d="M-${w},${y - 4} Q0,${y + 10 + open * 26} ${w},${y - 4} Q0,${y + 4} -${w},${y - 4} Z" fill="${C.mouth}"/>
                  <path d="M-${w - 6},${y - 2} Q0,${y + 3} ${w - 6},${y - 2}" stroke="#fff" stroke-width="5" fill="none"/>`;
        return `<path d="M-${w},${y - 4} Q0,${y + (expr === "neutral" ? 10 : 22)} ${w},${y - 4}" stroke="${C.mouth}" stroke-width="6" fill="${expr === "neutral" ? "none" : C.mouth}" stroke-linecap="round"/>`;
      }
    }
  }

  function hat(costume) {
    switch (costume) {
      case "bush_hat": return `
        <ellipse cx="0" cy="-752" rx="128" ry="22" fill="#7A5434"/>
        <path d="M-74,-752 Q-70,-842 0,-846 Q70,-842 74,-752 Z" fill="#8E6440"/>
        <rect x="-74" y="-776" width="148" height="18" fill="#3E2A1C"/>
        <path d="M44,-778 l10,-26 l8,26 z" fill="#3E2A1C"/>`;
      case "lab_coat": return "";
      case "astronaut": return `
        <circle cx="0" cy="-690" r="138" fill="#DFF3FF" fill-opacity=".14" stroke="#E8F2FA" stroke-width="12"/>
        <path d="M-80,-780 Q-40,-820 10,-818" stroke="#fff" stroke-width="12" fill="none" stroke-linecap="round" opacity=".8"/>
        <rect x="-90" y="-566" width="180" height="26" rx="12" fill="#D9DEE5"/>`;
      case "chef_hat": return `
        <rect x="-62" y="-800" width="124" height="44" fill="#fff" stroke="#E2E2E2" stroke-width="3"/>
        <circle cx="-44" cy="-830" r="40" fill="#fff"/><circle cx="0" cy="-850" r="46" fill="#fff"/><circle cx="44" cy="-830" r="40" fill="#fff"/>`;
      case "hard_hat": return `
        <path d="M-88,-748 Q-84,-842 0,-846 Q84,-842 88,-748 Z" fill="#F57C22"/>
        <rect x="-108" y="-758" width="216" height="18" rx="9" fill="#E06A12"/>
        <rect x="-10" y="-846" width="20" height="90" fill="#FF9A44"/>`;
      case "detective": return `
        <path d="M-86,-744 Q-84,-842 0,-846 Q84,-842 86,-744 Z" fill="#8B7355"/>
        <path d="M-86,-748 L-120,-728 L-80,-736 Z M86,-748 L120,-728 L80,-736 Z" fill="#6F5A42"/>
        <path d="M-60,-800 L60,-800 M-74,-776 L74,-776" stroke="#6F5A42" stroke-width="6"/>`;
      case "pirate": return `
        <path d="M-140,-746 Q0,-700 140,-746 Q100,-860 0,-850 Q-100,-860 -140,-746 Z" fill="#1F1F24"/>
        <circle cx="0" cy="-790" r="16" fill="#fff"/><path d="M-12,-768 L12,-768" stroke="#fff" stroke-width="5"/>`;
      case "top_hat": return `
        <ellipse cx="0" cy="-752" rx="112" ry="18" fill="#1F1F24"/>
        <rect x="-70" y="-900" width="140" height="150" rx="10" fill="#26262C"/>
        <rect x="-70" y="-790" width="140" height="22" fill="#B23A3A"/>`;
      case "crown": return `
        <path d="M-74,-756 L-80,-840 L-40,-800 L0,-856 L40,-800 L80,-840 L74,-756 Z" fill="#FFCD3C" stroke="#D9A21E" stroke-width="5"/>
        <circle cx="0" cy="-790" r="10" fill="#D8463C"/><circle cx="-44" cy="-782" r="7" fill="#3C7FD8"/><circle cx="44" cy="-782" r="7" fill="#3C7FD8"/>`;
      case "viking": return `
        <path d="M-84,-744 Q-84,-840 0,-846 Q84,-840 84,-744 Z" fill="#9AA3AD"/>
        <rect x="-86" y="-760" width="172" height="18" fill="#7A838D"/>
        <path d="M-80,-790 Q-150,-810 -140,-900 Q-120,-830 -76,-820 Z M80,-790 Q150,-810 140,-900 Q120,-830 76,-820 Z" fill="#F3EBD8"/>`;
      case "cowboy": return `
        <path d="M-150,-748 Q-130,-720 0,-728 Q130,-720 150,-748 Q120,-760 80,-756 Q76,-850 0,-852 Q-76,-850 -80,-756 Q-120,-760 -150,-748 Z" fill="#A9743F"/>
        <rect x="-80" y="-776" width="160" height="14" fill="#5B3A1E"/>`;
      case "graduation": return `
        <path d="M-130,-800 L0,-850 L130,-800 L0,-752 Z" fill="#1F1F24"/>
        <rect x="-70" y="-790" width="140" height="40" fill="#26262C"/>
        <path d="M110,-806 L118,-730" stroke="#FFCD3C" stroke-width="5"/><circle cx="118" cy="-726" r="9" fill="#FFCD3C"/>`;
      case "safari": return `
        <ellipse cx="0" cy="-752" rx="120" ry="20" fill="#D9C08E"/>
        <path d="M-80,-752 Q-80,-860 0,-862 Q80,-860 80,-752 Z" fill="#E6CF9E"/>
        <rect x="-80" y="-776" width="160" height="14" fill="#9C7E48"/>`;
      case "scuba": return `
        <rect x="-70" y="-722" width="140" height="70" rx="26" fill="#9AD8F5" opacity=".55" stroke="#1D3B57" stroke-width="10"/>
        <path d="M84,-660 L104,-660 L104,-820 L124,-820" stroke="#F57C22" stroke-width="14" fill="none" stroke-linecap="round"/>`;
      case "headphones": return `
        <path d="M-92,-680 Q-96,-800 0,-806 Q96,-800 92,-680" stroke="#2A2A30" stroke-width="16" fill="none"/>
        <rect x="-108" y="-700" width="34" height="56" rx="14" fill="#E0483C"/><rect x="74" y="-700" width="34" height="56" rx="14" fill="#E0483C"/>`;
      case "winter": return `
        <path d="M-84,-740 Q-84,-842 0,-846 Q84,-842 84,-740 Z" fill="#D8463C"/>
        <rect x="-88" y="-758" width="176" height="24" rx="10" fill="#F3F3F3"/><circle cx="0" cy="-852" r="20" fill="#F3F3F3"/>`;
      default: return "";
    }
  }

  function labCoat() {
    return `
      <path d="M-100,-552 Q-110,-450 -108,-300 L-30,-300 L-6,-540 Z" fill="#F7F7F7" stroke="#DADADA" stroke-width="3"/>
      <path d="M100,-552 Q110,-450 108,-300 L30,-300 L6,-540 Z" fill="#F7F7F7" stroke="#DADADA" stroke-width="3"/>
      <rect x="54" y="-470" width="34" height="8" fill="#3C7FD8"/>`;
  }

  function prop(kind) {
    if (kind === "notepad") return `
      <g transform="rotate(-6 0 -470)">
        <rect x="-56" y="-540" width="112" height="140" rx="8" fill="#fff" stroke="#DADADA" stroke-width="3"/>
        <rect x="-26" y="-552" width="52" height="20" rx="6" fill="#8E8E96"/>
        <path d="M-36,-500 H36 M-36,-478 H36 M-36,-456 H20" stroke="#B9B9C2" stroke-width="6" stroke-linecap="round"/>
      </g>`;
    if (kind === "card") return `
      <g transform="translate(176,-790) rotate(8)">
        <rect x="-60" y="-80" width="120" height="90" rx="10" fill="#fff" stroke="#DADADA" stroke-width="3"/>
        <text x="0" y="-22" text-anchor="middle" font-family="Inter" font-weight="900" font-size="44" fill="#F4B731">!</text>
      </g>`;
    return "";
  }

  window.SYNAPTIC_POSES = Object.keys(POSES);
  window.SYNAPTIC_EXPRESSIONS = ["neutral", "happy", "laugh", "excited", "shocked", "scared", "sad", "worried", "angry", "thinking", "confused", "smug", "bored"];
  window.SYNAPTIC_COSTUMES = ["none", "bush_hat", "lab_coat", "astronaut", "chef_hat", "hard_hat", "detective", "pirate", "top_hat", "crown", "viking", "cowboy", "graduation", "safari", "scuba", "headphones", "winter"];

  // opts: {pose, expr, costume, talk(0..1), blink(0..1), t(seconds), look:[x,y]}
  window.drawSynaptic = function (o) {
    const pose = POSES[o.pose] || POSES.idle;
    const expr = o.expr || "neutral";
    const t = o.t || 0;
    const sleeve = o.costume === "lab_coat" ? "#F7F7F7" : C.hoodie;
    let R = pose.R.slice(), L = pose.L.slice();
    if (pose.wave) R = [R[0] + Math.sin(t * 9) * 40, R[1] + Math.cos(t * 9) * 10];
    if (o.pose === "arms_up" || expr === "excited") { const j = Math.sin(t * 14) * 8; L[1] += j; R[1] -= j; }
    const look = o.look || (expr === "thinking" ? [5, -5] : [0, 0]);

    const legs = `
      <path d="M-58,-330 L-56,-30 L-6,-30 L-4,-330 Z" fill="${C.jeans}"/>
      <path d="M4,-330 L6,-30 L56,-30 L58,-330 Z" fill="${C.jeans}"/>
      <path d="M-30,-300 L-30,-40" stroke="${C.jeansDark}" stroke-width="4" opacity=".6"/>
      <path d="M30,-300 L30,-40" stroke="${C.jeansDark}" stroke-width="4" opacity=".6"/>
      <path d="M-72,-34 Q-72,-4 -40,-2 L-2,-2 Q4,-18 -6,-34 Z" fill="${C.shoe}"/>
      <path d="M72,-34 Q72,-4 40,-2 L2,-2 Q-4,-18 6,-34 Z" fill="${C.shoe}"/>
      <path d="M-70,-10 L-4,-10 M70,-10 L4,-10" stroke="${C.shoeAccent}" stroke-width="6"/>`;
    const torso = `
      <path d="M-104,-500 Q-104,-562 -60,-568 L60,-568 Q104,-562 104,-500 L112,-336 Q112,-310 86,-308 L-86,-308 Q-112,-310 -112,-336 Z" fill="${C.hoodie}"/>
      <rect x="-112" y="-340" width="224" height="32" rx="14" fill="${C.hoodieDark}"/>
      <path d="M-62,-440 L62,-440 L74,-350 L-74,-350 Z" fill="${C.hoodieDark}" opacity=".55"/>
      <path d="M-70,-574 Q0,-520 70,-574 Q60,-606 0,-604 Q-60,-606 -70,-574 Z" fill="${C.hoodieDark}"/>
      <path d="M-22,-560 L-26,-488 M22,-560 L26,-488" stroke="#fff" stroke-width="6" stroke-linecap="round"/>
      <circle cx="-26" cy="-484" r="6" fill="#fff"/><circle cx="26" cy="-484" r="6" fill="#fff"/>
      <rect x="30" y="-530" width="76" height="28" rx="5" fill="#fff"/>
      <text x="68" y="-511" text-anchor="middle" font-family="Inter" font-weight="900" font-size="12" fill="#1E1B1A">SYNAPTIC</text>
      ${o.costume === "lab_coat" ? labCoat() : ""}`;
    const head = `
      <rect x="-24" y="-600" width="48" height="40" fill="${C.skinDark}"/>
      <circle cx="-80" cy="-676" r="17" fill="${C.skin}"/><circle cx="80" cy="-676" r="17" fill="${C.skin}"/>
      <ellipse cx="0" cy="-678" rx="80" ry="94" fill="${C.skin}"/>
      <path d="M-82,-700 Q-92,-790 -30,-800 Q-10,-830 30,-806 Q90,-806 84,-712 Q70,-746 40,-748 Q20,-726 -10,-752 Q-40,-736 -62,-752 Q-76,-732 -82,-700 Z" fill="${C.hair}"/>
      <path d="M-30,-800 Q-60,-830 -44,-790 M10,-812 Q20,-846 34,-806" stroke="${C.hair}" stroke-width="14" fill="none" stroke-linecap="round"/>
      ${eyes(expr, o.blink || 0, look)}
      <circle cx="-36" cy="-688" r="31" fill="none" stroke="${C.glasses}" stroke-width="7"/>
      <circle cx="36" cy="-688" r="31" fill="none" stroke="${C.glasses}" stroke-width="7"/>
      <path d="M-6,-692 Q0,-698 6,-692 M-67,-690 L-80,-694 M67,-690 L80,-694" stroke="${C.glasses}" stroke-width="6" fill="none"/>
      ${brows(expr)}
      <path d="M-4,-668 Q4,-650 -6,-646" stroke="${C.skinDark}" stroke-width="5" fill="none" stroke-linecap="round"/>
      ${mouth(expr, o.talk || 0)}
      ${expr === "scared" || expr === "worried" ? `<path d="M74,-740 q10,18 0,28 q-10,-10 0,-28z" fill="#8FD3FF"/>` : ""}
      ${expr === "angry" ? `<path d="M-70,-650 l14,8 M70,-650 l-14,8" stroke="#C0392B" stroke-width="4" opacity=".6"/>` : ""}
      ${hat(o.costume)}`;
    const shadow = `<ellipse cx="0" cy="0" rx="110" ry="16" fill="#000" opacity=".18"/>`;
    const bob = Math.sin(t * 2.2) * 4;
    const armsSvg = arm(-1, L, pose.elbow, { point: pose.pointL, palmUp: pose.palmsUp }, sleeve) +
                    arm(1, R, pose.elbow, { point: pose.pointR, palmUp: pose.palmsUp }, sleeve);
    const legsSvg = o.walk
      ? legs.replace(/(<path d="M-58[^>]*>)/, `<g transform="rotate(${o.walk} -30 -330)">$1</g>`).replace(/(<path d="M4,-330[^>]*>)/, `<g transform="rotate(${-o.walk} 30 -330)">$1</g>`)
      : legs;
    return `<g>${shadow}${legsSvg}<g transform="translate(0,${bob.toFixed(1)})">${torso}${head}${armsSvg}${prop(pose.prop)}</g></g>`;
  };
})();
