/**
 * Balsa 3D Global Curved Cubic-Bezier Editorial SVG Vector Map Kit.
 * Provides smooth cubic-Bezier coastlines across North America, South America,
 * UK/Ireland, unified Eurasia (Europe + Asia with natural curved Arctic & Pacific coasts),
 * Africa, and Australia (zero straight cutoffs, zero blocky polygons), plus continuous
 * pan/zoom motion, pulsing city pins, and gliding Bezier shipping/money routes.
 */
export const WORLD_CONTINENT_PATHS = {
  northAmerica:
    // Full curved Alaska -> British Columbia -> California -> Baja -> Gulf -> Florida -> Maine -> Hudson Bay -> Yukon
    "M -190 485 C -175 445, -135 405, -80 398 C -25 392, 30 412, 85 408 " +
    "C 138 404, 178 426, 212 456 C 238 476, 258 456, 286 476 C 314 494, 308 524, 276 534 " +
    "C 250 542, 256 560, 284 562 C 318 564, 344 554, 358 568 " +
    "C 368 580, 342 596, 320 586 C 296 576, 290 600, 298 612 C 306 624, 282 624, 266 636 " +
    "C 250 648, 250 662, 256 678 C 262 694, 240 716, 226 744 C 218 762, 232 796, 216 816 " +
    "C 202 822, 198 786, 192 760 C 184 738, 148 744, 118 752 C 86 762, 82 796, 92 826 " +
    "C 102 858, 128 880, 152 896 C 122 906, 78 888, 42 870 C -6 846, -54 818, -88 776 " +
    "C -122 732, -138 672, -158 614 C -174 568, -202 522, -190 485 Z",
  southAmerica:
    "M 176 904 C 206 888, 254 892, 284 912 C 322 936, 360 976, 356 1018 C 352 1064, 314 1110, 294 1168 " +
    "C 278 1214, 276 1266, 252 1286 C 234 1296, 224 1254, 226 1204 C 228 1144, 192 1096, 168 1036 " +
    "C 150 990, 152 924, 176 904 Z",
  newfoundland:
    "M 326 518 C 344 504, 368 514, 372 532 C 374 548, 346 554, 328 542 C 320 534, 318 524, 326 518 Z",
  cuba:
    "M 206 838 C 234 830, 266 838, 290 852 C 272 864, 238 860, 212 852 C 204 848, 200 840, 206 838 Z",
  greatLakes:
    "M 102 588 C 126 570, 152 574, 168 584 C 154 600, 126 606, 102 588 Z " +
    "M 152 608 C 166 610, 168 638, 164 654 C 152 658, 146 632, 152 608 Z " +
    "M 172 606 C 190 606, 200 622, 196 638 C 184 648, 170 630, 172 606 Z " +
    "M 188 648 C 208 644, 222 636, 228 632 C 224 648, 204 658, 188 648 Z",
  uk:
    "M 546 504 C 562 512, 578 528, 576 544 C 574 556, 566 560, 582 574 C 594 584, 586 594, 598 606 " +
    "C 604 614, 590 626, 566 632 C 542 638, 524 646, 520 638 C 524 628, 540 620, 534 608 " +
    "C 526 596, 548 592, 542 574 C 534 552, 522 536, 524 514 C 526 504, 538 500, 546 504 Z",
  ireland:
    "M 484 576 C 502 568, 518 576, 518 594 C 518 612, 508 626, 488 628 C 474 626, 470 590, 484 576 Z",
  eurasia:
    // Unified Europe + Asia silhouette with organic Arctic fjords, Mediterranean, Arabia, India, Indochina, East Asia
    "M 702 426 C 684 456, 666 490, 656 528 C 652 550, 664 566, 692 566 C 712 566, 720 584, 708 602 " +
    "C 700 612, 722 618, 738 612 C 748 606, 730 590, 730 578 C 730 564, 756 548, 766 516 " +
    "C 776 488, 804 486, 822 518 C 836 544, 824 578, 796 592 C 770 604, 736 608, 708 614 " +
    "C 684 618, 658 624, 634 640 C 612 652, 598 656, 610 670 C 624 684, 628 706, 608 712 " +
    "C 586 716, 558 712, 548 724 C 538 742, 542 778, 556 792 C 572 802, 602 790, 620 770 " +
    "C 638 748, 656 732, 686 724 C 708 718, 722 746, 742 778 C 756 802, 764 824, 778 810 " +
    "C 790 798, 774 764, 756 736 C 746 720, 764 726, 778 750 C 792 776, 796 814, 814 812 " +
    "C 832 810, 846 786, 874 776 C 858 812, 874 868, 906 882 " +
    "C 938 894, 950 862, 944 832 C 962 834, 978 868, 998 908 C 1014 940, 1038 914, 1046 872 " +
    "C 1058 854, 1086 892, 1108 916 C 1134 918, 1152 868, 1172 812 C 1196 746, 1252 706, 1278 646 " +
    "C 1304 584, 1312 508, 1288 456 C 1264 408, 1198 378, 1118 372 C 1046 368, 978 394, 914 388 " +
    "C 844 382, 744 388, 702 426 Z",
  italyIslands:
    "M 738 824 C 752 818, 766 822, 762 834 C 756 842, 736 838, 738 824 Z " +
    "M 692 752 C 702 748, 706 766, 702 782 C 696 790, 688 776, 692 752 Z",
  africa:
    "M 544 828 C 588 816, 650 822, 696 830 C 736 838, 758 858, 810 864 C 838 868, 842 894, 864 934 " +
    "C 886 972, 916 978, 906 1018 C 892 1068, 856 1122, 824 1184 C 798 1236, 760 1244, 744 1188 " +
    "C 726 1134, 718 1064, 678 1032 C 632 998, 558 1002, 524 958 C 498 924, 510 848, 544 828 Z",
  australia:
    "M 1112 1024 C 1152 1004, 1222 1014, 1252 1052 C 1276 1082, 1268 1134, 1224 1148 " +
    "C 1178 1164, 1118 1136, 1102 1094 C 1092 1068, 1094 1036, 1112 1024 Z",
};

export const MAP_REGION_PRESETS = {
  atlantic: { startScale: 1.24, endScale: 1.56, startCenter: [360, 690], endCenter: [625, 675] },
  global: { startScale: 1.04, endScale: 1.36, startCenter: [455, 760], endCenter: [655, 835] },
  americas: { startScale: 1.18, endScale: 1.48, startCenter: [185, 760], endCenter: [265, 985] },
  europe_africa: { startScale: 1.28, endScale: 1.60, startCenter: [715, 700], endCenter: [735, 875] },
  indo_pacific: { startScale: 1.14, endScale: 1.44, startCenter: [985, 795], endCenter: [1115, 900] },
};

/**
 * Render smooth curved editorial continents, nautical grid, live route transit, and continuous camera motion.
 */
export function drawBezierWorldMap(ctx, options) {
  const {
    width = 1080,
    height = 1920,
    t = 0,
    duration = 3.0,
    region = "global",
    routes = [],
    pins = [],
    theme = "parchment",
  } = options || {};

  const p = Math.max(0, Math.min(1, t / Math.max(0.05, duration)));
  const easeOut = 1 - Math.pow(1 - p, 1.8);
  // Keep strong continuous velocity across 0 -> 1 so late shot frames stay >1.2 MAD
  const easeSmooth = 0.55 * p + 0.45 * easeOut;
  const preset = MAP_REGION_PRESETS[region] || MAP_REGION_PRESETS.global;

  const camScale = preset.startScale + (preset.endScale - preset.startScale) * easeSmooth;
  const camFx = preset.startCenter[0] + (preset.endCenter[0] - preset.startCenter[0]) * easeSmooth;
  const camFy = preset.startCenter[1] + (preset.endCenter[1] - preset.startCenter[1]) * easeSmooth;
  const camRot = Math.sin(p * Math.PI * 1.15) * 0.032 - 0.015;

  const seaA = theme === "teal" ? "#E8DEC5" : "#F3E5C8";
  const seaB = theme === "teal" ? "#C7DAD6" : "#DFC89D";
  const seaC = theme === "teal" ? "#89A5A8" : "#B3915F";
  const bg = ctx.createRadialGradient(width * 0.5, height * 0.45, 90, width * 0.5, height * 0.5, 1220);
  bg.addColorStop(0, seaA);
  bg.addColorStop(0.6, seaB);
  bg.addColorStop(1, seaC);
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, width, height);

  ctx.save();
  ctx.translate(width * 0.5, height * 0.46);
  ctx.rotate(camRot);
  ctx.scale(camScale, camScale);
  ctx.translate(-camFx, -camFy);

  ctx.fillStyle = bg;
  ctx.fillRect(-550, -450, width + 1350, height + 1000);

  // Dynamic subtle nautical longitude/latitude lines
  ctx.strokeStyle = "rgba(30, 58, 138, 0.22)";
  ctx.lineWidth = 1.8;
  for (let x = -300; x <= 1450; x += 90) {
    ctx.beginPath();
    ctx.moveTo(x, 120);
    ctx.lineTo(x, 1520);
    ctx.stroke();
  }
  for (let y = 160; y <= 1480; y += 90) {
    ctx.beginPath();
    ctx.moveTo(-300, y);
    ctx.lineTo(1450, y);
    ctx.stroke();
  }

  const drawContinent = (svgStr, fill, stroke, lw = 3.2) => {
    const path = new Path2D(svgStr);
    ctx.strokeStyle = "rgba(74, 46, 20, 0.14)";
    ctx.lineWidth = lw + 9;
    ctx.lineJoin = "round";
    ctx.stroke(path);

    ctx.fillStyle = fill;
    ctx.fill(path);
    ctx.strokeStyle = stroke;
    ctx.lineWidth = lw;
    ctx.stroke(path);
  };

  const ink = "#4A2E14";
  drawContinent(WORLD_CONTINENT_PATHS.northAmerica, "#D4BE8F", ink, 3.2);
  drawContinent(WORLD_CONTINENT_PATHS.southAmerica, "#CEB482", ink, 3.2);
  drawContinent(WORLD_CONTINENT_PATHS.newfoundland, "#D4BE8F", ink, 2.6);
  drawContinent(WORLD_CONTINENT_PATHS.cuba, "#D4BE8F", ink, 2.4);
  drawContinent(WORLD_CONTINENT_PATHS.africa, "#C7AC7C", ink, 3.2);
  drawContinent(WORLD_CONTINENT_PATHS.eurasia, "#CFA97A", ink, 3.2);
  drawContinent(WORLD_CONTINENT_PATHS.australia, "#D4BE8F", ink, 2.8);
  drawContinent(WORLD_CONTINENT_PATHS.italyIslands, "#CFA97A", ink, 2.5);
  drawContinent(WORLD_CONTINENT_PATHS.uk, "#CFA97A", ink, 3.0);
  drawContinent(WORLD_CONTINENT_PATHS.ireland, "#CFA97A", ink, 2.8);

  const lakes = new Path2D(WORLD_CONTINENT_PATHS.greatLakes);
  ctx.fillStyle = "#8BB8C4";
  ctx.fill(lakes);
  ctx.strokeStyle = ink;
  ctx.lineWidth = 2.0;
  ctx.stroke(lakes);

  // Subtle dashed Ural regional divider without hard polygon seam
  ctx.save();
  ctx.setLineDash([7, 7]);
  ctx.strokeStyle = "rgba(74, 46, 20, 0.35)";
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.moveTo(874, 405);
  ctx.bezierCurveTo(885, 505, 892, 625, 874, 770);
  ctx.stroke();
  ctx.restore();

  // Animated glowing curved Bezier routes + active moving cargo marker dot
  routes.forEach((rt, rIdx) => {
    const prog = Math.max(0, Math.min(1, (p - (rt.startP ?? 0)) / Math.max(0.05, (rt.endP ?? 0.94) - (rt.startP ?? 0))));
    const [x0, y0] = rt.from;
    const [x2, y2] = rt.to;
    const cx = rt.ctrl ? rt.ctrl[0] : (x0 + x2) * 0.5;
    const cy = rt.ctrl ? rt.ctrl[1] : Math.min(y0, y2) - 110;
    const qPt = (u) => {
      const m = 1 - u;
      return [m * m * x0 + 2 * m * u * cx + u * u * x2, m * m * y0 + 2 * m * u * cy + u * u * y2];
    };

    if (prog > 0) {
      ctx.save();
      ctx.strokeStyle = rt.glow || "rgba(250, 204, 21, 0.35)";
      ctx.lineWidth = 14;
      ctx.lineCap = "round";
      ctx.beginPath();
      ctx.moveTo(x0, y0);
      for (let s = 1; s <= 32; s++) {
        const [qx, qy] = qPt((s / 32) * prog);
        ctx.lineTo(qx, qy);
      }
      ctx.stroke();

      ctx.strokeStyle = rt.color || "#FACC15";
      ctx.lineWidth = 6.5;
      ctx.setLineDash(rt.dashed ? [14, 10] : [20, 8]);
      ctx.lineDashOffset = -t * 110;
      ctx.stroke();
      ctx.restore();

      // Continuous glowing cargo packet sliding along grown portion of Bezier curve
      const packetU = prog * ((t * 0.65 + rIdx * 0.35) % 1);
      const [px, py] = qPt(packetU);
      ctx.save();
      ctx.fillStyle = "#FFFFFF";
      ctx.strokeStyle = rt.color || "#FACC15";
      ctx.lineWidth = 4;
      ctx.beginPath();
      ctx.arc(px, py, 8.5, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
      ctx.restore();
    }
  });

  // Expanding radar sonar wave + animated map city pins
  pins.forEach((pin, idx) => {
    const [px, py] = pin.pos;
    const pulse = 1 + Math.sin(t * 9.0 + idx) * 0.22;
    const waveR = 16 + ((t * 48 + idx * 14) % 44);
    const waveAlpha = Math.max(0, 1 - (waveR - 16) / 44) * 0.55;
    ctx.strokeStyle = `rgba(250, 204, 21, ${waveAlpha.toFixed(2)})`;
    ctx.lineWidth = 2.8;
    ctx.beginPath();
    ctx.arc(px, py, waveR, 0, Math.PI * 2);
    ctx.stroke();

    ctx.strokeStyle = pin.halo || "rgba(250, 204, 21, 0.62)";
    ctx.lineWidth = 3.5;
    ctx.beginPath();
    ctx.arc(px, py, 18 * pulse, 0, Math.PI * 2);
    ctx.stroke();

    ctx.fillStyle = pin.fill || "#1E3A8A";
    ctx.strokeStyle = "#F8FAFC";
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.arc(px, py, 10, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
    if (pin.label) {
      ctx.fillStyle = "#0F172A";
      ctx.font = '700 22px "Montserrat", sans-serif';
      ctx.textAlign = "center";
      ctx.fillText(pin.label, px, py + 38);
    }
  });

  ctx.restore();

  // Warm archival frame border + corner vignette
  ctx.strokeStyle = "#4A2E14";
  ctx.lineWidth = 6;
  ctx.strokeRect(24, 32, width - 48, height - 64);
  const vig = ctx.createRadialGradient(width * 0.5, height * 0.45, 360, width * 0.5, height * 0.5, 1160);
  vig.addColorStop(0, "rgba(0,0,0,0)");
  vig.addColorStop(1, "rgba(15, 23, 42, 0.42)");
  ctx.fillStyle = vig;
  ctx.fillRect(0, 0, width, height);
}
