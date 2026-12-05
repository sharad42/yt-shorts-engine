/**
 * Caperbox Engine v3 — Upper-Zone HUDs & Tier 3 Data/Map Cards bound to Single-Source `shared_math`.
 * Enforces:
 *   - HUD safe zone: top 265-285px, left >= 120px, right >= 200px, font >= 28px, clears ~0.10s before cut
 *   - Single-source-of-truth `shared_math` evaluator (deterministic per-frame state, zero contradictions)
 *   - Custom Tier 3 templates: stock_cutaway, street_map, traffic_grid, judo_marble, judo_banner, comparison_split
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) {
    module.exports = factory();
  } else {
    root.V3DataCards = factory();
  }
})(typeof self !== "undefined" ? self : this, function () {
  function tokenizeExpr(expr) {
    const tokens = [];
    let i = 0;
    const s = String(expr).trim();
    while (i < s.length) {
      const ch = s[i];
      if (/\s/.test(ch)) { i++; continue; }
      if ("+-*/(),".includes(ch)) { tokens.push({ type: "op", val: ch }); i++; continue; }
      if (/[0-9.]/.test(ch)) {
        let j = i;
        while (j < s.length && /[0-9.]/.test(s[j])) j++;
        tokens.push({ type: "num", val: Number(s.slice(i, j)) });
        i = j; continue;
      }
      if (/[a-zA-Z_]/.test(ch)) {
        let j = i;
        while (j < s.length && /[a-zA-Z0-9_]/.test(s[j])) j++;
        tokens.push({ type: "id", val: s.slice(i, j) });
        i = j; continue;
      }
      throw new Error(`Unsupported token in shared_math expression: "${ch}" in "${s}"`);
    }
    return tokens;
  }

  function evalMathExpr(expr, scope) {
    if (typeof expr === "number") return expr;
    const tokens = tokenizeExpr(expr);
    let pos = 0;
    const peek = () => tokens[pos];
    const consume = () => tokens[pos++];

    function parseExpr() {
      let left = parseTerm();
      while (peek() && peek().type === "op" && (peek().val === "+" || peek().val === "-")) {
        const op = consume().val;
        const right = parseTerm();
        left = op === "+" ? left + right : left - right;
      }
      return left;
    }
    function parseTerm() {
      let left = parseFactor();
      while (peek() && peek().type === "op" && (peek().val === "*" || peek().val === "/")) {
        const op = consume().val;
        const right = parseFactor();
        left = op === "*" ? left * right : left / (right === 0 ? 1 : right);
      }
      return left;
    }
    function parseFactor() {
      const tk = peek();
      if (!tk) throw new Error(`Unexpected end of expression: "${expr}"`);
      if (tk.type === "op" && tk.val === "-") { consume(); return -parseFactor(); }
      if (tk.type === "op" && tk.val === "+") { consume(); return parseFactor(); }
      if (tk.type === "op" && tk.val === "(") {
        consume();
        const val = parseExpr();
        if (!peek() || peek().val !== ")") throw new Error(`Missing ')' in "${expr}"`);
        consume();
        return val;
      }
      if (tk.type === "num") { consume(); return tk.val; }
      if (tk.type === "id") {
        consume();
        if (peek() && peek().type === "op" && peek().val === "(") {
          consume();
          const args = [];
          if (!peek() || peek().val !== ")") {
            args.push(parseExpr());
            while (peek() && peek().type === "op" && peek().val === ",") {
              consume();
              args.push(parseExpr());
            }
          }
          if (!peek() || peek().val !== ")") throw new Error(`Missing ')' for call ${tk.val} in "${expr}"`);
          consume();
          const fn = tk.val;
          if (fn === "round") return Math.round(args[0]);
          if (fn === "floor") return Math.floor(args[0]);
          if (fn === "ceil") return Math.ceil(args[0]);
          if (fn === "abs") return Math.abs(args[0]);
          if (fn === "min") return Math.min(...args);
          if (fn === "max") return Math.max(...args);
          throw new Error(`Unknown function "${fn}" in shared_math`);
        }
        if (Object.prototype.hasOwnProperty.call(scope, tk.val)) {
          return Number(scope[tk.val]);
        }
        throw new Error(`Unresolved shared_math identifier "${tk.val}" in "${expr}"`);
      }
      throw new Error(`Unexpected token ${JSON.stringify(tk)} in "${expr}"`);
    }
    return parseExpr();
  }

  function evaluateSharedMath(sharedMath, u) {
    const scope = { u: Math.max(0, Math.min(1, Number(u) || 0)) };
    const spec = sharedMath || {};
    Object.keys(spec).forEach((k) => {
      scope[k] = evalMathExpr(spec[k], scope);
    });
    return scope;
  }

  function formatMetricValue(val, fmt) {
    const num = Math.round(Number(val) || 0);
    if (fmt === "currency") {
      return num < 0 ? `-$${Math.abs(num).toLocaleString("en-US")}` : `$${num.toLocaleString("en-US")}`;
    }
    if (fmt === "plus_int") {
      return `+${num.toLocaleString("en-US")}`;
    }
    if (fmt === "percent") return `${num}%`;
    if (fmt === "x_mult") return `${num}x`;
    return num.toLocaleString("en-US");
  }

  function mountHuds(tl, rootEl, huds, shots, storyDur) {
    if (!rootEl || !Array.isArray(huds)) return;
    huds.forEach((hud, idx) => {
      const start = Math.max(0.02, Number(hud.start || 0));
      let rawEnd = hud.end != null ? Number(hud.end) : start + Number(hud.duration || 2.0);
      (shots || []).forEach((sh, sIdx) => {
        if (sIdx > 0 && sh.cutAt != null) {
          const cut = Number(sh.cutAt);
          if (start < cut && rawEnd > cut - 0.10) rawEnd = cut - 0.10;
        }
      });
      rawEnd = Math.min(rawEnd, storyDur - 0.10);
      if (rawEnd <= start + 0.15) return;

      const topPx = Math.max(280, Math.min(285, Number(hud.top_px || 280)));
      const accent = hud.accent || "#FACC15";

      const zone = document.createElement("div");
      zone.id = hud.id || `v3-hud-${idx}`;
      zone.className = "v3-hud-zone clip";
      zone.setAttribute("data-start", start.toFixed(4));
      zone.setAttribute("data-duration", (rawEnd - start).toFixed(4));
      zone.setAttribute("data-track-index", "1");
      zone.style.top = `${topPx}px`;
      zone.style.visibility = "hidden";

      const card = document.createElement("div");
      card.className = "v3-hud-card";
      card.style.borderColor = accent;
      card.innerHTML =
        (hud.title ? `<div class="v3-hud-kicker" style="color:${accent}">${hud.title}</div>` : "") +
        `<div class="v3-hud-metric">${hud.metric || ""}</div>` +
        (hud.subtitle ? `<div class="v3-hud-sub">${hud.subtitle}</div>` : "");
      zone.appendChild(card);
      rootEl.appendChild(zone);

      tl.set(zone, { visibility: "visible", opacity: 1 }, start);
      tl.fromTo(card, { y: 12, scale: 0.96 }, { y: 0, scale: 1.0, duration: 0.22, ease: "back.out(1.4)" }, start);
      tl.to(card, { y: 8, scale: 0.97, duration: 0.12, ease: "power2.in" }, rawEnd - 0.12);
      tl.set(zone, { visibility: "hidden", opacity: 0 }, rawEnd);
    });
  }

  function _attachBackgroundMotion(tl, wrap, startSec, durSec) {
    const gridEl = wrap.querySelector(".v3-t3-grid");
    const sweepEl = wrap.querySelector(".v3-t3-sweep");
    const panelEl = wrap.querySelector(".v3-t3-panel");
    const sceneImgEl = wrap.querySelector(".v3-scene-bg-img");
    const bannerEl = wrap.querySelector(".v3-judo-banner-wrap");
    const dur = Math.max(1.0, durSec);
    if (sceneImgEl) {
      tl.fromTo(
        sceneImgEl,
        { scale: 1.06, x: -24, y: 18 },
        { scale: Math.min(1.32, 1.18 + 0.03 * dur), x: 24, y: -20, duration: dur, ease: "none" },
        startSec
      );
    }
    if (gridEl) {
      tl.fromTo(
        gridEl,
        { x: 0, y: 0, scale: 1.02, rotation: -0.8 },
        {
          x: -Math.round(92 * dur),
          y: -Math.round(68 * dur),
          scale: Math.min(1.42, 1.10 + 0.055 * dur),
          rotation: 1.6,
          duration: dur,
          ease: "none",
        },
        startSec
      );
    }
    if (sweepEl) {
      tl.fromTo(sweepEl, { x: -540, y: -70 }, { x: 540, y: 90, duration: dur, ease: "none" }, startSec);
    }
    if (panelEl) {
      tl.fromTo(panelEl, { scale: 0.97, y: 14, rotation: -0.35 }, { scale: 1.015, y: -8, rotation: 0.35, duration: dur, ease: "none" }, startSec);
    }
    if (bannerEl) {
      tl.fromTo(bannerEl, { scale: 0.90, y: 22 }, { scale: 1.0, y: 0, duration: Math.min(0.45, dur * 0.35), ease: "back.out(1.4)" }, startSec);
      tl.to(bannerEl, { scale: 1.035, y: -10, duration: Math.max(0.2, dur - Math.min(0.45, dur * 0.35)), ease: "none" }, startSec + Math.min(0.45, dur * 0.35));
    }
  }

  function mountTier3Shot(tl, containerEl, shot, sharedMath, updaters) {
    const startSec = Number(shot.start || 0);
    const durSec = Number(shot.duration || 2.5);
    const cardCfg = shot.tier3_card || {};
    const style = cardCfg.card_style || "metrics";
    const animStart = startSec + Number(cardCfg.animate_delay || 0.12);
    const animEnd = cardCfg.finish_frac != null
      ? startSec + durSec * Number(cardCfg.finish_frac)
      : startSec + durSec - Number(cardCfg.end_hold || 0.22);

    const wrap = document.createElement("div");
    wrap.className = "v3-tier3-stage";

    // Backdrop: split photos (Shot 19), blurred/dimmed (~32% brightness) scene image (02/08/11/18), or teal grid fallback
    let bgHtml =
      '<div class="v3-t3-grid" data-layout-ignore data-layout-allow-overflow></div>' +
      '<div class="v3-t3-sweep" data-layout-ignore data-layout-allow-overflow></div>';

    if (style === "comparison_split") {
      const leftSrc = cardCfg.left_bg || "keyframes_clean/shot_01.png";
      const rightSrc = cardCfg.right_bg || "keyframes_clean/shot_15.png";
      bgHtml =
        `<div class="v3-t3-split-bg" data-layout-ignore style="position:absolute;inset:0;display:flex;overflow:hidden;">` +
        `  <div style="flex:1;position:relative;overflow:hidden;border-right:3px solid #FACC15;"><img class="split-img-l" src="${leftSrc}" style="width:100%;height:100%;object-fit:cover;filter:blur(4px) brightness(0.42);transform:scale(1.08);" alt=""/></div>` +
        `  <div style="flex:1;position:relative;overflow:hidden;"><img class="split-img-r" src="${rightSrc}" style="width:100%;height:100%;object-fit:cover;filter:blur(4px) brightness(0.40);transform:scale(1.08);" alt=""/></div>` +
        `</div>` +
        '<div class="v3-t3-grid" data-layout-ignore data-layout-allow-overflow style="opacity:0.50;"></div>' +
        '<div class="v3-t3-sweep" data-layout-ignore data-layout-allow-overflow></div>';
    } else if (cardCfg.bg_image) {
      const isBanner = Boolean(cardCfg.banner_only || style === "judo_banner");
      const filterStr = isBanner ? "blur(2px) brightness(0.45)" : "blur(7px) brightness(0.32)";
      const gridOpacity = isBanner ? "0.24" : "0.42";
      bgHtml =
        `<div class="v3-t3-scene-bg" data-layout-ignore style="position:absolute;inset:0;overflow:hidden;">` +
        `  <img class="v3-scene-bg-img" src="${cardCfg.bg_image}" style="width:100%;height:100%;object-fit:cover;filter:${filterStr};transform:scale(1.08);" alt=""/>` +
        `</div>` +
        `<div class="v3-t3-grid" data-layout-ignore data-layout-allow-overflow style="opacity:${gridOpacity};"></div>` +
        '<div class="v3-t3-sweep" data-layout-ignore data-layout-allow-overflow></div>';
    }

    if (style === "judo_banner" && cardCfg.banner_only) {
      wrap.innerHTML =
        bgHtml +
        `<div class="v3-judo-banner-wrap"><div class="v3-judo-banner">${cardCfg.header || "JUDO ECONOMICS"}</div></div>`;
      containerEl.appendChild(wrap);
      _attachBackgroundMotion(tl, wrap, startSec, durSec);
      return;
    }

    let extraVisualHtml = "";
    if (style === "stock_cutaway") {
      extraVisualHtml =
        '<div class="v3-t3-shelf" style="display:flex;justify-content:center;gap:16px;margin:18px 0 26px 0;">' +
        [0, 1, 2, 3, 4].map((i) => `<div class="v3-tire-slot" data-idx="${i}" data-layout-ignore style="width:104px;height:104px;border-radius:50%;border:14px solid #FACC15;background:#0F172A;box-shadow:0 8px 18px rgba(0,0,0,0.65);display:flex;align-items:center;justify-content:center;font-weight:900;font-size:32px;color:#FEF08A;">$9</div>`).join("") +
        "</div>";
    } else if (style === "street_map") {
      extraVisualHtml =
        '<svg viewBox="0 0 680 280" style="width:100%;height:310px;margin:10px 0 22px 0;border-radius:18px;background:rgba(7,21,37,0.88);border:2px solid #1E3A5F;">' +
        '<rect x="14" y="80" width="184" height="120" rx="14" fill="#1E293B" stroke="#FACC15" stroke-width="3.5"/>' +
        '<text x="106" y="152" text-anchor="middle" fill="#FEF08A" font-size="36" font-weight="900">TIM (5)</text>' +
        '<rect x="396" y="34" width="270" height="212" rx="18" fill="#3B0D12" stroke="#EF4444" stroke-width="4"/>' +
        '<text x="531" y="128" text-anchor="middle" fill="#FECACA" font-size="34" font-weight="900">MEGA-TIRE</text>' +
        '<text x="531" y="176" text-anchor="middle" fill="#FCA5A5" font-size="34" font-weight="800">WAREHOUSE</text>' +
        '<line id="map-route-line" x1="210" y1="140" x2="378" y2="140" stroke="#4ADE80" stroke-width="9" stroke-dasharray="18 12"/>' +
        '<polygon points="392,140 362,120 362,160" fill="#4ADE80"/>' +
        '<g id="map-dots"></g>' +
        "</svg>";
    } else if (style === "traffic_grid") {
      extraVisualHtml =
        '<svg viewBox="0 0 680 270" style="width:100%;height:295px;margin:10px 0 22px 0;border-radius:18px;background:rgba(9,17,31,0.88);border:2px solid #EF4444;">' +
        '<rect x="0" y="42" width="680" height="48" fill="#1E293B"/><rect x="0" y="114" width="680" height="48" fill="#1E293B"/><rect x="0" y="186" width="680" height="48" fill="#1E293B"/>' +
        '<rect x="140" y="0" width="40" height="270" fill="#1E293B"/><rect x="340" y="0" width="40" height="270" fill="#1E293B"/><rect x="540" y="0" width="40" height="270" fill="#1E293B"/>' +
        '<g class="v3-grid-cars">' +
        [54, 126, 198].map((ry) => [40, 120, 210, 300, 395, 485, 585].map((cx) => `<rect x="${cx}" y="${ry}" width="44" height="24" rx="6" fill="#EF4444" stroke="#FECACA" stroke-width="2"/>`).join("")).join("") +
        "</g></svg>";
    } else if (style === "judo_marble") {
      extraVisualHtml =
        '<svg viewBox="0 0 680 280" style="width:100%;height:260px;margin-bottom:14px;border-radius:16px;background:radial-gradient(circle at 50% 60%, #10324D, #060D1A);border:2px solid #FACC15;">' +
        '<line x1="30" y1="242" x2="650" y2="242" stroke="#38BDF8" stroke-width="4"/>' +
        '<circle id="judo-marble-ball" cx="350" cy="228" r="14" fill="#FACC15" stroke="#FEF08A" stroke-width="4"/>' +
        '<g id="judo-giant-fig" transform="translate(275,24)">' +
        '  <rect x="45" y="16" width="84" height="126" rx="20" fill="#DC2626" stroke="#090D16" stroke-width="6"/>' +
        '  <circle cx="87" cy="22" r="28" fill="#EF4444" stroke="#090D16" stroke-width="6"/>' +
        '  <rect x="50" y="142" width="34" height="62" rx="10" fill="#991B1B" stroke="#090D16" stroke-width="5"/>' +
        '  <rect x="92" y="130" width="34" height="62" rx="10" fill="#991B1B" stroke="#090D16" stroke-width="5" transform="rotate(-14 92 130)"/>' +
        "</g>" +
        '<path d="M 160 120 Q 340 16 510 110" fill="none" stroke="#FACC15" stroke-width="6" stroke-dasharray="14 10"/>' +
        '<polygon points="524,118 494,118 508,92" fill="#FACC15"/>' +
        "</svg>";
    } else if (style === "judo_banner") {
      extraVisualHtml =
        '<svg viewBox="0 0 680 270" style="width:100%;height:250px;margin-bottom:14px;border-radius:16px;background:radial-gradient(circle at 50% 45%, #163C5B, #060D1A);border:3px solid #FACC15;">' +
        '<g id="judo-flip-giant" transform="translate(340,145)">' +
        '  <rect x="-56" y="-82" width="112" height="148" rx="22" fill="#EF4444" stroke="#090D16" stroke-width="6"/>' +
        '  <circle cx="0" cy="-94" r="30" fill="#F87171" stroke="#090D16" stroke-width="6"/>' +
        "</g>" +
        '<circle cx="150" cy="224" r="16" fill="#FACC15" stroke="#FEF08A" stroke-width="4"/>' +
        '<rect x="70" y="18" width="540" height="72" rx="16" fill="rgba(6,12,26,0.92)" stroke="#FACC15" stroke-width="4"/>' +
        '<text x="340" y="64" text-anchor="middle" fill="#FACC15" font-size="38" font-weight="900" letter-spacing="3">JUDO ECONOMICS</text>' +
        "</svg>";
    } else if (style === "comparison_split") {
      extraVisualHtml =
        '<div class="v3-cmp-bars" style="display:flex;align-items:flex-end;justify-content:space-around;height:280px;padding:16px 24px;margin:10px 0 20px 0;border-bottom:3px solid #94A3B8;background:rgba(4,10,20,0.62);border-radius:18px;">' +
        '  <div style="display:flex;flex-direction:column;align-items:center;"><div id="cmp-tim-lbl" style="font-size:34px;font-weight:900;color:#FACC15;margin-bottom:10px;">-$955</div><div id="cmp-tim-bar" style="width:128px;height:20px;background:#FACC15;border:2px solid #FEF08A;border-radius:6px 6px 0 0;"></div></div>' +
        '  <div style="display:flex;flex-direction:column;align-items:center;"><div id="cmp-rex-lbl" style="font-size:34px;font-weight:900;color:#F87171;margin-bottom:10px;">-$286,500</div><div id="cmp-rex-bar" style="width:152px;height:192px;background:linear-gradient(180deg,#EF4444,#991B1B);border:2px solid #FECACA;border-radius:6px 6px 0 0;transform-origin:bottom center;"></div></div>' +
        "</div>";
    }

    wrap.innerHTML =
      bgHtml +
      '<div class="v3-t3-panel">' +
      `  <div class="v3-t3-header">${cardCfg.header || "UNIT ECONOMICS"}</div>` +
      extraVisualHtml +
      '  <div class="v3-t3-cards-row"></div>' +
      '  <div class="v3-t3-bar-wrap"><div class="v3-t3-bar-label"></div><div class="v3-t3-bar-track"><div class="v3-t3-bar-fill"></div></div></div>' +
      "</div>";

    const rowEl = wrap.querySelector(".v3-t3-cards-row");
    const bindings = Array.isArray(cardCfg.bindings) ? cardCfg.bindings : [];
    const valueNodes = [];

    bindings.forEach((b, bIdx) => {
      const box = document.createElement("div");
      box.className = "v3-t3-metric-box";
      box.setAttribute("data-math-ref", b.math_ref);
      const tone = b.tone === "danger" ? "#EF4444" : (b.tone === "teal" ? "#2DD4BF" : (b.tone === "green" ? "#4ADE80" : "#FACC15"));
      box.style.borderColor = tone;
      box.innerHTML =
        `<div class="v3-t3-m-lbl">${b.label || b.math_ref}</div>` +
        `<div class="v3-t3-m-val" id="${shot.id}-m-${bIdx}" style="color:${tone}">--</div>`;
      rowEl.appendChild(box);
      valueNodes.push({ el: box.querySelector(".v3-t3-m-val"), binding: b });
    });

    const barLabel = wrap.querySelector(".v3-t3-bar-label");
    const barFill = wrap.querySelector(".v3-t3-bar-fill");
    const barCfg = cardCfg.progress_bar || null;
    if (!barCfg) {
      wrap.querySelector(".v3-t3-bar-wrap").style.display = "none";
    } else {
      barLabel.setAttribute("data-math-ref", barCfg.math_ref || "u");
    }

    containerEl.appendChild(wrap);
    _attachBackgroundMotion(tl, wrap, startSec, durSec);

    // Extra GSAP kinetics per Tier 3 template
    if (style === "street_map") {
      const routeLine = wrap.querySelector("#map-route-line");
      if (routeLine) {
        tl.fromTo(routeLine, { attr: { "stroke-dashoffset": 0 } }, { attr: { "stroke-dashoffset": -120 }, duration: durSec, ease: "none" }, startSec);
      }
      const dotsG = wrap.querySelector("#map-dots");
      for (let d = 0; d < 8; d++) {
        const c = document.createElementNS("http://www.w3.org/2000/svg", "circle");
        c.setAttribute("cx", String(200 + (d % 4) * 45));
        c.setAttribute("cy", String(104 + Math.floor(d / 4) * 52));
        c.setAttribute("r", "9");
        c.setAttribute("fill", "#FACC15");
        dotsG.appendChild(c);
        tl.fromTo(c, { attr: { cx: 195 } }, { attr: { cx: 392 }, duration: Math.max(0.7, durSec * 0.60), ease: "power1.inOut" }, startSec + (d * 0.025));
      }
    } else if (style === "traffic_grid") {
      const carsG = wrap.querySelector(".v3-grid-cars");
      if (carsG) {
        tl.fromTo(carsG, { x: -34 }, { x: 28, duration: durSec, ease: "sine.inOut" }, startSec);
      }
    } else if (style === "judo_marble") {
      const gFig = wrap.querySelector("#judo-giant-fig");
      if (gFig) {
        tl.fromTo(gFig, { rotation: 0, x: 0, y: 0, transformOrigin: "80px 180px" }, { rotation: 48, x: 48, y: 16, duration: durSec * 0.92, ease: "power2.in" }, startSec + 0.12);
      }
    } else if (style === "judo_banner") {
      const fFig = wrap.querySelector("#judo-flip-giant");
      if (fFig) {
        tl.fromTo(fFig, { rotation: 42, scale: 0.95, x: 0, y: 0 }, { rotation: 215, scale: 0.72, x: 130, y: -35, duration: durSec * 0.92, ease: "power2.out" }, startSec + 0.05);
      }
    } else if (style === "comparison_split") {
      const rexBar = wrap.querySelector("#cmp-rex-bar");
      const imgL = wrap.querySelector(".split-img-l");
      const imgR = wrap.querySelector(".split-img-r");
      if (rexBar) tl.fromTo(rexBar, { scaleY: 0.08 }, { scaleY: 1.0, duration: Math.max(0.5, animEnd - animStart), ease: "power2.out" }, animStart);
      if (imgL) tl.fromTo(imgL, { scale: 1.06, x: -36 }, { scale: 1.32, x: 36, duration: durSec, ease: "none" }, startSec);
      if (imgR) tl.fromTo(imgR, { scale: 1.06, x: 36 }, { scale: 1.32, x: -36, duration: durSec, ease: "none" }, startSec);
    }

    const tireSlots = Array.from(wrap.querySelectorAll(".v3-tire-slot"));
    const cmpTimLbl = wrap.querySelector("#cmp-tim-lbl");
    const cmpRexLbl = wrap.querySelector("#cmp-rex-lbl");

    const updateFn = (globalTime) => {
      const span = Math.max(0.15, animEnd - animStart);
      const rawU = (globalTime - animStart) / span;
      const clampedU = Math.max(0, Math.min(1, rawU));
      const easedU = cardCfg.finish_frac != null ? clampedU : (1 - Math.pow(1 - clampedU, 1.12));
      const state = evaluateSharedMath(sharedMath, easedU);

      valueNodes.forEach(({ el, binding }) => {
        el.textContent = formatMetricValue(state[binding.math_ref], binding.format || "int");
      });

      if (style === "stock_cutaway" && tireSlots.length) {
        const leftCount = Math.max(0, Math.round(Number(state.s02_tires_left || 0)));
        tireSlots.forEach((slot, i) => {
          const isGone = i >= leftCount;
          slot.style.borderColor = isGone ? "#EF4444" : "#FACC15";
          slot.style.opacity = isGone ? "0.35" : "1";
          slot.textContent = isGone ? "X" : "$9";
        });
      }
      if (style === "comparison_split") {
        if (cmpTimLbl) cmpTimLbl.textContent = formatMetricValue(state.s19_tim_loss, "currency");
        if (cmpRexLbl) cmpRexLbl.textContent = formatMetricValue(state.s19_rex_loss, "currency");
      }

      if (barCfg) {
        const pct = Math.max(0, Math.min(100, (Number(state[barCfg.math_ref] || 0) / Math.max(1e-6, Number(barCfg.max_value || 1))) * 100));
        barFill.style.width = `${pct.toFixed(1)}%`;
        barLabel.textContent = `${barCfg.label || ""}: ${Math.round(pct)}%`;
      }
    };

    updateFn(startSec);
    updaters.push(updateFn);
  }

  return { evalMathExpr, evaluateSharedMath, mountHuds, mountTier3Shot };
});
