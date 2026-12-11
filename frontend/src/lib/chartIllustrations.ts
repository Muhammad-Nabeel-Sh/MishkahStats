// One small static SVG drawing per catalog chart. Output is trusted markup built
// from constants and a colour string only, never user data. Rendered with {@html}.
const AX = `<path d="M12 62H110M12 62V8" stroke="#4a4f5e" stroke-width="1.2" fill="none"/>`;
const VIOLET = "#a78bfa";
const CORAL = "#ff7a59";
const GRID = "#3a3e4b";

type Draw = (c: string) => string;

const pts = (a: number[][]) => a.map(([x, y]) => `${x} ${y}`).join(" L");
const stroke = (c: string, w = 2) =>
  `stroke="${c}" stroke-width="${w}" fill="none" stroke-linecap="round" stroke-linejoin="round"`;
const dash = (c: string, d = "4 3", w = 1.4) => `stroke="${c}" stroke-width="${w}" stroke-dasharray="${d}" fill="none"`;
const line = (d: string, c: string, w = 2) => `<path d="${d}" ${stroke(c, w)}/>`;
const dots = (a: number[][], c: string, r = 2.6, o = 1) =>
  a.map(([x, y]) => `<circle cx="${x}" cy="${y}" r="${r}" fill="${c}" fill-opacity="${o}"/>`).join("");
const hline = (y: number, c: string, d = "4 3") => `<path d="M12 ${y}H110" ${dash(c, d)}/>`;

// Pseudo-random but deterministic scatter.
const scatter = (n: number, slope: number, noise: number): number[][] =>
  Array.from({ length: n }, (_, i) => {
    const x = 18 + (i * 84) / (n - 1);
    const y = 56 - slope * (x - 18) + (((i * 37) % 11) - 5) * noise;
    return [x, Math.max(10, Math.min(60, y))];
  });

const polar = (cx: number, cy: number, r: number, deg: number) => {
  const a = ((deg - 90) * Math.PI) / 180;
  return [cx + r * Math.cos(a), cy + r * Math.sin(a)].map((v) => v.toFixed(1)).join(" ");
};
const wedge = (cx: number, cy: number, r0: number, r1: number, a0: number, a1: number) => {
  const large = a1 - a0 > 180 ? 1 : 0;
  const o = `M${polar(cx, cy, r1, a0)}A${r1} ${r1} 0 ${large} 1 ${polar(cx, cy, r1, a1)}`;
  return r0 > 0
    ? `${o}L${polar(cx, cy, r0, a1)}A${r0} ${r0} 0 ${large} 0 ${polar(cx, cy, r0, a0)}Z`
    : `${o}L${cx} ${cy}Z`;
};

// Two stacked control-chart panels helper: run line + centre + dashed limits.
const panel = (top: number, h: number, ys: number[], c: string, pointsOnly = false) => {
  const mid = top + h / 2;
  const x = (i: number) => 18 + (i * 90) / (ys.length - 1);
  const p = ys.map((y, i) => [x(i), mid + y * (h / 2 - 3)]);
  return (
    `<path d="M12 ${top + 2}H110M12 ${top + h - 2}H110" ${dash(CORAL, "4 3", 1.2)}/>` +
    `<path d="M12 ${mid}H110" stroke="#6c7080" stroke-width="1"/>` +
    (pointsOnly ? "" : line(`M${pts(p)}`, c, 1.6)) +
    dots(p, c, 2)
  );
};

const bars = (hs: number[], x0: number, step: number, w: number, c: string, o = 0.8) =>
  hs.map((h, i) => `<rect x="${x0 + i * step}" y="${61 - h}" width="${w}" height="${h}" rx="1.5" fill="${c}" fill-opacity="${o}"/>`).join("");

const DRAWINGS: Record<string, Draw | [Draw, false]> = {
  // ---------- Distribution ----------
  Histogram: (c) =>
    [10, 20, 34, 48, 52, 40, 26, 14, 7]
      .map((h, i) => `<rect x="${15 + i * 10.5}" y="${61 - h}" width="9.5" height="${h}" rx="1" fill="${c}" fill-opacity="${0.55 + (i % 2) * 0.2}"/>`)
      .join(""),
  "Box Plot": (c) =>
    [[40, 8, 20, 28, 38, 52], [80, 14, 28, 36, 46, 58]]
      .map(([x, lo, q1, md, q3, hi]) =>
        `<path d="M${x} ${72 - hi - 6}V${72 - q3 - 6}M${x} ${72 - q1 - 6}V${72 - lo - 6}" ${stroke(c)}/><rect x="${x - 12}" y="${72 - q3 - 6}" width="24" height="${q3 - q1}" rx="2" fill="${c}" fill-opacity=".25" stroke="${c}" stroke-width="2"/><path d="M${x - 12} ${72 - md - 6}H${x + 12}" ${stroke(c)}/>`)
      .join(""),
  "Violin Plot": (c) =>
    `<path d="M40 10C30 24 26 34 34 44C38 50 36 56 40 60C44 56 42 50 46 44C54 34 50 24 40 10Z" fill="${c}" fill-opacity=".25" stroke="${c}" stroke-width="2"/><path d="M82 16C70 30 70 40 76 48C79 53 79 57 82 60C85 57 85 53 88 48C94 40 94 30 82 16Z" fill="${c}" fill-opacity=".25" stroke="${c}" stroke-width="2"/>`,
  "Density Plot": (c) =>
    `<path d="M14 61C30 60 36 20 56 16C76 12 82 52 108 60Z" fill="${c}" fill-opacity=".25"/>${line("M14 61C30 60 36 20 56 16C76 12 82 52 108 60", c)}`,
  "Density (KDE) Plot": (c) =>
    `${line("M14 61C28 60 30 22 46 22C62 22 60 58 108 60", c)}${line("M14 61C40 60 54 30 70 28C86 26 92 58 108 60", VIOLET)}`,
  "ECDF Plot": (c) => line("M14 60H26V56H36V48H44V38H54V28H64V20H76V15H90V12H108", c),
  "Q-Q Plot": (c) =>
    `<path d="M16 60L106 12" stroke="#6c7080" stroke-width="1.5" stroke-dasharray="4 3"/>` +
    dots([[20, 59], [30, 52], [40, 47], [50, 41], [60, 36], [70, 31], [80, 25], [90, 18], [100, 10]], c, 3),
  "Ridgeline Plot": [
    (c) =>
      [0, 1, 2]
        .map((k) => {
          const y = 58 - k * 16;
          const t = y - 18 + k * 3;
          return `<path d="M14 ${y}C30 ${y} 36 ${t} ${52 + k * 10} ${t}C${70 + k * 8} ${t} 76 ${y} 108 ${y}Z" fill="${c}" fill-opacity="${0.2 + k * 0.15}" stroke="${c}" stroke-width="1.6"/>`;
        })
        .join(""),
    false,
  ],
  "Individual Value Plot": (c) =>
    [34, 62, 90]
      .map((x, g) => dots([0, 1, 2, 3, 4, 5, 6].map((i) => [x + ((i * 7) % 11) - 5, 50 - g * 6 - i * 4 + (i % 2) * 3]), c, 2.6, 0.85))
      .join(""),
  "Raincloud Plot": [
    (c) =>
      `<path d="M16 30C30 30 34 10 56 10C78 10 84 30 108 30Z" fill="${c}" fill-opacity=".25" stroke="${c}" stroke-width="1.6"/><rect x="40" y="35" width="34" height="8" rx="2" fill="none" stroke="${c}" stroke-width="1.8"/><path d="M24 39H40M74 39H96M56 35V43" ${stroke(c)}/>` +
      dots([20, 28, 36, 44, 50, 56, 62, 68, 76, 86, 96].map((x, i) => [x, 52 + (i % 3) * 4]), c, 2.2, 0.8),
    false,
  ],

  // ---------- Comparison ----------
  "Bar Chart": (c) => bars([34, 48, 26, 40, 18], 20, 18, 13, c),
  "Stacked Bar Chart": (c) =>
    [[20, 14], [28, 18], [16, 22], [24, 12], [30, 16]]
      .map(([a, b], i) => `<rect x="${20 + i * 18}" y="${61 - a}" width="13" height="${a}" fill="${c}" fill-opacity=".85"/><rect x="${20 + i * 18}" y="${61 - a - b}" width="13" height="${b}" fill="${VIOLET}" fill-opacity=".8"/>`)
      .join(""),
  "Dot Plot": [
    (c) => [62, 84, 48, 74, 36].map((x, i) => `<path d="M14 ${14 + i * 10}H108" stroke="${GRID}" stroke-width="1"/><circle cx="${x}" cy="${14 + i * 10}" r="3.6" fill="${c}"/>`).join(""),
    false,
  ],
  "Funnel Chart": [
    (c) => [90, 72, 54, 38, 24].map((w, i) => `<rect x="${60 - w / 2}" y="${8 + i * 12}" width="${w}" height="10" rx="2" fill="${c}" fill-opacity="${0.9 - i * 0.12}"/>`).join(""),
    false,
  ],
  "Radar / Spider Chart": [
    (c) => {
      const P = (r: number, k: number) => [60 + r * Math.sin(k * 1.2566), 37 - r * Math.cos(k * 1.2566)].map((v) => v.toFixed(1)).join(" ");
      const ks = [0, 1, 2, 3, 4];
      return (
        ks.map((k) => `<path d="M60 37L${P(30, k)}" stroke="${GRID}"/>`).join("") +
        `<path d="M${ks.map((k) => P(30, k)).join(" L")}Z" stroke="${GRID}" fill="none"/>` +
        `<path d="M${[26, 18, 28, 14, 22].map((r, k) => P(r, k)).join(" L")}Z" fill="${c}" fill-opacity=".25" stroke="${c}" stroke-width="2"/>`
      );
    },
    false,
  ],
  "Pareto Chart": (c) => bars([46, 32, 20, 12, 7, 4], 18, 15, 11, c, 0.75) + `<path d="M23 34L38 22L53 15L68 11L83 9L98 8" stroke="${CORAL}" stroke-width="2" fill="none"/>`,
  "Interval Plot": (c) =>
    [[34, 36, 14], [60, 26, 10], [86, 42, 16]]
      .map(([x, y, e]) => `<path d="M${x} ${y - e}V${y + e}M${x - 5} ${y - e}H${x + 5}M${x - 5} ${y + e}H${x + 5}" ${stroke(c)}/><circle cx="${x}" cy="${y}" r="3.5" fill="${c}"/>`)
      .join(""),
  "Means Plot (CI)": (c) =>
    `<path d="M30 40L60 26L90 34" stroke="${c}" stroke-width="1.5" stroke-dasharray="3 3" fill="none"/>` +
    [[30, 40, 9], [60, 26, 8], [90, 34, 11]]
      .map(([x, y, e]) => `<path d="M${x} ${y - e}V${y + e}M${x - 4} ${y - e}H${x + 4}M${x - 4} ${y + e}H${x + 4}" ${stroke(c)}/><rect x="${x - 3.5}" y="${y - 3.5}" width="7" height="7" fill="${c}"/>`)
      .join(""),
  "Lollipop Chart": (c) => [30, 44, 22, 38, 16].map((h, i) => `<path d="M${26 + i * 18} 61V${61 - h}" stroke="${c}" stroke-width="2"/><circle cx="${26 + i * 18}" cy="${61 - h}" r="4.5" fill="${c}"/>`).join(""),
  "Dumbbell Plot": [
    (c) => [[30, 72], [44, 94], [24, 60], [50, 84]].map(([a, b], i) => `<path d="M${a} ${16 + i * 12}H${b}" stroke="#6c7080" stroke-width="2.5"/><circle cx="${a}" cy="${16 + i * 12}" r="4" fill="${VIOLET}"/><circle cx="${b}" cy="${16 + i * 12}" r="4" fill="${c}"/>`).join(""),
    false,
  ],
  "Paired (Before-After) Plot": (c) =>
    [[48, 30], [40, 24], [52, 44], [34, 20], [44, 36]]
      .map(([a, b]) => `<path d="M36 ${a}L84 ${b}" stroke="${c}" stroke-opacity=".55" stroke-width="1.6"/><circle cx="36" cy="${a}" r="3" fill="${VIOLET}"/><circle cx="84" cy="${b}" r="3" fill="${c}"/>`)
      .join(""),
  "Population Pyramid": [
    (c) =>
      `<path d="M60 6V66" stroke="#4a4f5e"/>` +
      [16, 24, 32, 36, 30, 20].map((w, i) => `<rect x="${60 - w}" y="${8 + i * 9.5}" width="${w}" height="8" fill="${VIOLET}" fill-opacity=".8"/><rect x="60" y="${8 + i * 9.5}" width="${w * (0.8 + (i % 3) * 0.1)}" height="8" fill="${c}" fill-opacity=".8"/>`).join(""),
    false,
  ],

  // ---------- Relationship ----------
  "Scatter Plot": (c) => dots(scatter(14, 0.4, 2.2), c, 2.8, 0.85),
  "Line Plot": (c) => line("M16 52L32 40L46 46L62 28L78 34L94 16L108 22", c) + dots([[16, 52], [32, 40], [46, 46], [62, 28], [78, 34], [94, 16], [108, 22]], c, 2.4),
  "Bubble Plot": (c) =>
    [[28, 48, 5], [44, 36, 9], [60, 50, 4], [72, 28, 12], [90, 40, 7], [100, 18, 5]]
      .map(([x, y, r]) => `<circle cx="${x}" cy="${y}" r="${r}" fill="${c}" fill-opacity=".4" stroke="${c}" stroke-width="1.4"/>`)
      .join(""),
  "Scatterplot Matrix (SPLOM)": [
    (c) => {
      const cell = (i: number, j: number) => {
        const x0 = 14 + i * 32, y0 = 6 + j * 22;
        const body = i === j
          ? `<rect x="${x0 + 4}" y="${y0 + 10}" width="5" height="8" fill="${c}" fill-opacity=".7"/><rect x="${x0 + 10}" y="${y0 + 4}" width="5" height="14" fill="${c}" fill-opacity=".7"/><rect x="${x0 + 16}" y="${y0 + 8}" width="5" height="10" fill="${c}" fill-opacity=".7"/>`
          : dots([[4, 16], [9, 12], [13, 13], [18, 7], [23, 4]].map(([x, y]) => [x0 + (i < j ? x : 27 - x), y0 + y]), c, 1.7);
        return `<rect x="${x0}" y="${y0}" width="28" height="20" rx="2" fill="none" stroke="${GRID}"/>${body}`;
      };
      return [0, 1, 2].flatMap((j) => [0, 1, 2].map((i) => cell(i, j))).join("");
    },
    false,
  ],
  "Contour Plot": (c) =>
    [[44, 26, 0.18], [32, 19, 0.3], [20, 12, 0.5], [9, 6, 0.8]]
      .map(([rx, ry, o]) => `<ellipse cx="62" cy="36" rx="${rx}" ry="${ry}" transform="rotate(-18 62 36)" fill="${c}" fill-opacity="${o * 0.5}" stroke="${c}" stroke-width="1.5"/>`)
      .join(""),
  "3D Scatter Plot": [
    (c) =>
      `<path d="M20 58L20 12M20 58L66 66M20 58L104 44" stroke="#4a4f5e" stroke-width="1.2" fill="none"/>` +
      dots([[34, 48], [44, 40], [52, 50], [62, 34], [72, 40], [80, 26], [92, 30], [58, 24], [40, 28]], c, 3, 0.85) +
      dots([[50, 56], [76, 50]], VIOLET, 2.6),
    false,
  ],
  "Hexbin Plot": [
    (c) => {
      const hex = (cx: number, cy: number, o: number) => {
        const p = Array.from({ length: 6 }, (_, k) => polar(cx, cy, 8, k * 60 + 30)).join(" L");
        return `<path d="M${p}Z" fill="${c}" fill-opacity="${o}" stroke="#1b1c23" stroke-width="1"/>`;
      };
      const cells: [number, number, number][] = [
        [30, 44, 0.25], [44, 52, 0.4], [44, 36, 0.5], [58, 44, 0.9], [58, 28, 0.55], [72, 36, 0.7], [72, 52, 0.3], [86, 28, 0.4], [86, 44, 0.25], [58, 60, 0.2],
      ];
      return cells.map(([x, y, o]) => hex(x, y, o)).join("");
    },
    false,
  ],
  "Marginal Plot": [
    (c) =>
      `<path d="M12 64H84M12 64V22" stroke="#4a4f5e" stroke-width="1.2" fill="none"/>` +
      dots(scatter(10, 0.28, 1.8).map(([x, y]) => [x * 0.72 + 8, y * 0.7 + 16]), c, 2.4, 0.85) +
      [4, 9, 14, 8, 3].map((h, i) => `<rect x="${16 + i * 13}" y="${18 - h}" width="11" height="${h}" fill="${VIOLET}" fill-opacity=".75"/>`).join("") +
      [8, 14, 10, 5].map((w, i) => `<rect x="90" y="${24 + i * 10}" width="${w}" height="8" fill="${VIOLET}" fill-opacity=".75"/>`).join(""),
    false,
  ],
  "Dual Y-axis Combo": (c) =>
    `<path d="M110 62V8" stroke="#4a4f5e" stroke-width="1.2"/>` + bars([22, 30, 26, 38, 32], 20, 17, 12, c, 0.75) + line("M26 44L43 32L60 36L77 18L94 22", CORAL) + dots([[26, 44], [43, 32], [60, 36], [77, 18], [94, 22]], CORAL, 2.4),

  // ---------- Composition ----------
  "Pie Chart": [
    (c) => `<path d="${wedge(60, 37, 0, 28, 0, 130)}" fill="${c}" fill-opacity=".9"/><path d="${wedge(60, 37, 0, 28, 130, 230)}" fill="${VIOLET}" fill-opacity=".8"/><path d="${wedge(60, 37, 0, 28, 230, 360)}" fill="${c}" fill-opacity=".45"/>`,
    false,
  ],
  "Area Chart": (c) =>
    `<path d="M14 61L14 44L34 36L54 42L74 22L94 28L108 18V61Z" fill="${c}" fill-opacity=".35"/><path d="M14 61L14 54L34 50L54 52L74 40L94 44L108 38V61Z" fill="${VIOLET}" fill-opacity=".45"/>${line("M14 44L34 36L54 42L74 22L94 28L108 18", c)}`,
  Sunburst: [
    (c) =>
      [[0, 90, 0.9], [90, 200, 0.6], [200, 360, 0.35]].map(([a, b, o]) => `<path d="${wedge(60, 37, 9, 20, a, b)}" fill="${c}" fill-opacity="${o}" stroke="#1b1c23" stroke-width="1"/>`).join("") +
      [[0, 50], [50, 90], [90, 150], [150, 200], [200, 290], [290, 360]].map(([a, b], i) => `<path d="${wedge(60, 37, 21, 31, a, b)}" fill="${i % 2 ? VIOLET : c}" fill-opacity="${0.4 + (i % 3) * 0.15}" stroke="#1b1c23" stroke-width="1"/>`).join(""),
    false,
  ],
  Treemap: [
    (c) =>
      [[10, 8, 54, 56, 0.85], [66, 8, 44, 30, 0.6], [66, 40, 24, 24, 0.4], [92, 40, 18, 11, 0.3], [92, 53, 18, 11, 0.5]]
        .map(([x, y, w, h, o]) => `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="2" fill="${c}" fill-opacity="${o}" stroke="#1b1c23" stroke-width="1.5"/>`)
        .join(""),
    false,
  ],
  "Waterfall Chart": (c) => {
    // [start, end] levels in px above the baseline; the last bar is the total.
    const steps: [number, number][] = [[0, 20], [20, 41], [41, 30], [30, 48], [48, 36]];
    return (
      steps.map(([from, to], i) => `<rect x="${16 + i * 17}" y="${62 - Math.max(from, to)}" width="13" height="${Math.abs(to - from)}" rx="1.5" fill="${to < from ? CORAL : c}" fill-opacity=".8"/>`).join("") +
      `<rect x="${16 + 5 * 17}" y="${62 - 36}" width="13" height="36" rx="1.5" fill="${c}"/>` +
      steps.map(([, to], i) => `<path d="M${29 + i * 17} ${62 - to}H${33 + i * 17}" stroke="#6c7080" stroke-width="1"/>`).join("")
    );
  },
  "100% Stacked Bar": (c) =>
    [[24, 18, 10], [30, 14, 8], [18, 22, 12], [34, 10, 8], [26, 16, 10]]
      .map(([a, b, d], i) => {
        const t = a + b + d, h = 52, x = 20 + i * 18;
        const ha = (h * a) / t, hb = (h * b) / t, hd = (h * d) / t;
        return `<rect x="${x}" y="${62 - ha}" width="13" height="${ha}" fill="${c}" fill-opacity=".85"/><rect x="${x}" y="${62 - ha - hb}" width="13" height="${hb}" fill="${VIOLET}" fill-opacity=".8"/><rect x="${x}" y="${62 - ha - hb - hd}" width="13" height="${hd}" fill="${CORAL}" fill-opacity=".7"/>`;
      })
      .join(""),
  "Mosaic Plot": [
    (c) =>
      [[10, 8, 40, 30, 0.85], [10, 40, 40, 22, 0.4], [52, 8, 26, 14, 0.5], [52, 24, 26, 38, 0.8], [80, 8, 30, 38, 0.35], [80, 48, 30, 14, 0.65]]
        .map(([x, y, w, h, o], i) => `<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="${i % 3 === 1 ? VIOLET : c}" fill-opacity="${o}" stroke="#1b1c23" stroke-width="1.5"/>`)
        .join(""),
    false,
  ],

  // ---------- Multivariate ----------
  Heatmap: [
    (c) => Array.from({ length: 24 }, (_, n) => { const i = n % 6, j = Math.floor(n / 6); return `<rect x="${16 + i * 16}" y="${8 + j * 14}" width="14" height="12" rx="1.5" fill="${c}" fill-opacity="${(0.12 + (((i * 5 + j * 3 + i * j) % 7) / 7) * 0.8).toFixed(2)}"/>`; }).join(""),
    false,
  ],
  "Correlation Heatmap": [
    (c) =>
      Array.from({ length: 25 }, (_, n) => {
        const i = n % 5, j = Math.floor(n / 5);
        const v = i === j ? 1 : [0.8, -0.6, 0.35, -0.2][(i + j) % 4] * (1 - Math.abs(i - j) * 0.15);
        return `<rect x="${24 + i * 14.5}" y="${6 + j * 12.5}" width="13" height="11.5" rx="1.5" fill="${v < 0 ? CORAL : c}" fill-opacity="${(0.15 + Math.abs(v) * 0.8).toFixed(2)}"/>`;
      }).join(""),
    false,
  ],
  "Parallel Coordinates": [
    (c) => {
      const xs = [18, 42, 66, 90, 108];
      const rows = [[40, 20, 44, 14, 30], [22, 46, 18, 40, 24], [34, 30, 36, 28, 40], [50, 14, 30, 48, 12]];
      return (
        xs.map((x) => `<path d="M${x} 10V62" stroke="#4a4f5e" stroke-width="1.2"/>`).join("") +
        rows.map((r, k) => line(`M${pts(r.map((y, i) => [xs[i], y + 6]))}`, k === 1 ? VIOLET : c, 1.6)).join("")
      );
    },
    false,
  ],
  "Parallel Categories": [
    (c) => {
      const col = (x: number, segs: [number, number][], col2: string) => segs.map(([y, h]) => `<rect x="${x}" y="${y}" width="6" height="${h}" fill="${col2}"/>`).join("");
      const rib = (x0: number, y0: number, y1: number, x1: number, y2: number, y3: number, fill: string, o: number) =>
        `<path d="M${x0} ${y0}C${(x0 + x1) / 2} ${y0} ${(x0 + x1) / 2} ${y2} ${x1} ${y2}V${y3}C${(x0 + x1) / 2} ${y3} ${(x0 + x1) / 2} ${y1} ${x0} ${y1}Z" fill="${fill}" fill-opacity="${o}"/>`;
      return (
        rib(24, 10, 34, 57, 8, 28, c, 0.5) + rib(24, 34, 52, 57, 36, 58, VIOLET, 0.5) +
        rib(63, 8, 28, 96, 12, 32, c, 0.5) + rib(63, 36, 58, 96, 38, 58, VIOLET, 0.45) +
        col(18, [[10, 24], [38, 14]], c) + col(57, [[8, 20], [36, 22]], c) + col(96, [[12, 20], [38, 20]], c)
      );
    },
    false,
  ],
  Correlogram: [
    (c) =>
      Array.from({ length: 16 }, (_, n) => {
        const i = n % 4, j = Math.floor(n / 4);
        const r = i === j ? 7.5 : [6, 3.5, 5, 2][(i * 3 + j) % 4];
        return `<circle cx="${28 + i * 22}" cy="${14 + j * 15}" r="${r}" fill="${(i + j) % 3 === 1 ? VIOLET : c}" fill-opacity=".75"/>`;
      }).join(""),
    false,
  ],

  // ---------- Time series ----------
  "Time Series Plot": (c) =>
    line("M14 46L24 40L34 44L44 30L54 34L64 22L74 30L84 18L94 26L108 14", c, 1.8) + line("M14 54L108 28", CORAL, 1.4).replace("fill=\"none\"", "fill=\"none\" stroke-dasharray=\"4 3\""),
  "Run Chart": (c) => {
    const p = [[18, 40], [30, 28], [42, 46], [54, 24], [66, 38], [78, 20], [90, 34], [102, 26]];
    return hline(34, "#6c7080") + line(`M${pts(p)}`, c, 1.6) + dots(p, c, 2.6);
  },
  "Calendar Heatmap": [
    (c) =>
      Array.from({ length: 7 * 12 }, (_, n) => {
        const w = Math.floor(n / 7), d = n % 7;
        return `<rect x="${14 + w * 8.2}" y="${8 + d * 8}" width="6.6" height="6.6" rx="1.2" fill="${c}" fill-opacity="${(0.1 + (((w * 7 + d * 3 + w * d) % 9) / 9) * 0.85).toFixed(2)}"/>`;
      }).join(""),
    false,
  ],
  "ACF / PACF Plot": (c) =>
    `<path d="M12 35H110" stroke="#4a4f5e"/>` + hline(24, VIOLET) + hline(46, VIOLET) +
    [30, 20, -12, 8, -5, 14, -3, 6, -9, 4]
      .map((v, i) => `<path d="M${20 + i * 9} 35V${35 - v}" stroke="${c}" stroke-width="2"/><circle cx="${20 + i * 9}" cy="${35 - v}" r="2.4" fill="${c}"/>`)
      .join(""),

  // ---------- Clinical / diagnostic ----------
  "Kaplan-Meier Plot": (c) => {
    const a = "M14 14H28V20H40V28H52V32H66V40H80V44H108";
    const b = "M14 14H22V24H34V34H46V42H58V48H74V54H96V58H108";
    const ticks = (pairs: number[][], col: string) => pairs.map(([x, y]) => `<path d="M${x} ${y - 3}V${y + 3}" stroke="${col}" stroke-width="1.5"/>`).join("");
    return line(a, c) + line(b, VIOLET) + ticks([[46, 28], [72, 40], [94, 44]], c) + ticks([[40, 34], [66, 48], [86, 54]], VIOLET);
  },
  "Forest Plot": [
    (c) => {
      const rows: [number, number, number][] = [[58, 40, 78], [46, 30, 62], [66, 50, 84], [52, 38, 66]];
      return (
        `<path d="M62 6V66" stroke="#6c7080" stroke-width="1.2" stroke-dasharray="3 3"/>` +
        rows.map(([x, lo, hi], i) => `<path d="M${lo} ${12 + i * 11}H${hi}" ${stroke(c, 1.8)}/><rect x="${x - 3}" y="${9 + i * 11}" width="6" height="6" fill="${c}"/>`).join("") +
        `<path d="M48 62L62 57L76 62L62 67Z" fill="${CORAL}" fill-opacity=".9"/>`
      );
    },
    false,
  ],
  "Bland-Altman Plot": (c) =>
    hline(35, "#6c7080", "") + hline(14, CORAL) + hline(56, CORAL) +
    dots([[22, 30], [30, 40], [38, 26], [46, 38], [54, 33], [62, 44], [70, 28], [78, 36], [86, 31], [94, 42], [102, 34], [48, 22], [76, 48]], c, 2.6, 0.85),
  "ROC Curve": (c) =>
    `<path d="M12 62L110 8" stroke="#6c7080" stroke-width="1.2" stroke-dasharray="4 3"/>` +
    `<path d="M12 62C16 28 28 14 52 11C74 9 96 8 110 8V62Z" fill="${c}" fill-opacity=".18"/>` + line("M12 62C16 28 28 14 52 11C74 9 96 8 110 8", c),

  // ---------- Quality / SPC ----------
  "I-MR Chart": [
    (c) => panel(6, 32, [-0.2, 0.3, -0.4, 0.1, 0.5, -0.3, 0.2, -0.1, 0.6, -0.5], c) + panel(40, 26, [0.2, -0.4, 0.5, -0.1, 0.3, -0.5, 0.4, -0.2, 0.6, -0.3], c),
    false,
  ],
  "Xbar-R Chart": [
    (c) => panel(6, 32, [0.1, -0.3, 0.4, -0.2, 0.3, 0.6, -0.4, 0.2, -0.1, 0.3], c, false) + panel(40, 26, [-0.5, 0.3, -0.2, 0.5, -0.6, 0.1, 0.4, -0.4, 0.2, -0.1].map((v) => v * 0.8), VIOLET),
    false,
  ],
  "P Chart": (c) => {
    const ys = [40, 34, 44, 30, 38, 26, 36, 42, 32, 28];
    const x = (i: number) => 18 + i * 10;
    const p = ys.map((y, i) => [x(i), y]);
    return (
      `<path d="M12 18H34V14H62V20H90V16H110M12 54H34V58H62V52H90V56H110" ${dash(CORAL, "4 3", 1.4)}/>` +
      `<path d="M12 36H110" stroke="#6c7080" stroke-width="1"/>` + line(`M${pts(p)}`, c, 1.6) + dots(p, c, 2.4)
    );
  },
  "U Chart": (c) => {
    const ys = [30, 42, 34, 24, 40, 32, 46, 28, 36, 22];
    const p = ys.map((y, i) => [18 + i * 10, y]);
    return (
      `<path d="M12 12H30V16H50V12H70V19H90V15H110" ${dash(CORAL, "4 3", 1.4)}/>` +
      `<path d="M12 62H110" stroke="#4a4f5e"/><path d="M12 40H110" stroke="#6c7080" stroke-width="1"/>` +
      line(`M${pts(p)}`, c, 1.6) + p.map(([x, y]) => `<rect x="${x - 2}" y="${y - 2}" width="4" height="4" fill="${c}"/>`).join("") +
      `<circle cx="${p[3][0]}" cy="${p[3][1]}" r="4" fill="none" stroke="${CORAL}" stroke-width="1.4"/>`
    );
  },
  "Capability Histogram": [
    (c) =>
      [6, 14, 26, 38, 44, 36, 24, 12, 5].map((h, i) => `<rect x="${24 + i * 8.4}" y="${60 - h}" width="7.6" height="${h}" rx="1" fill="${c}" fill-opacity=".6"/>`).join("") +
      `<path d="M14 61C30 60 40 18 64 16C86 14 92 58 108 60" ${stroke(CORAL, 1.8)}/>` +
      `<path d="M26 8V62M100 8V62" stroke="${VIOLET}" stroke-width="1.6" stroke-dasharray="4 3"/><path d="M12 62H110" stroke="#4a4f5e" stroke-width="1.2"/>`,
    false,
  ],

  // ---------- Added charts (ADDITIONS_BACKLOG) ----------
  "Confusion Matrix": [
    (c) =>
      [[0.9, 0.2], [0.25, 0.8]].map((row, i) => row.map((v, j) =>
        `<rect x="${30 + j * 32}" y="${8 + i * 30}" width="30" height="28" rx="2" fill="${c}" fill-opacity="${v}"/>`).join("")).join("") +
      `<path d="M26 8V66M26 66H96" stroke="#4a4f5e" stroke-width="1.2"/>`,
    false,
  ],
  "Precision-Recall Curve": (c) =>
    `<path d="M12 40H110" ${dash("#6c7080")}/>` + line("M12 10H34V14H52V20H70V28H88V38H110", c),
  "Sensitivity-Specificity Plot": (c) =>
    line("M12 10C40 12 60 30 76 52C88 60 100 61 110 61", c) + line("M12 60C30 58 48 40 62 22C76 12 94 10 110 10", VIOLET) +
    `<path d="M64 8V62" ${dash(CORAL)}/>`,
  "Calibration Plot": (c) =>
    `<path d="M12 62L110 8" ${dash("#6c7080")}/>` + line(`M${pts([[20, 58], [34, 50], [48, 44], [62, 32], [76, 26], [90, 14], [104, 10]])}`, c, 1.6) +
    dots([[20, 58], [34, 50], [48, 44], [62, 32], [76, 26], [90, 14], [104, 10]], c, 2.6),
  "Fagan Nomogram": [
    (c) =>
      `<path d="M20 6V66M60 6V66M100 6V66" stroke="#6c7080" stroke-width="1.4"/>` +
      line("M20 48L100 14", c) + line("M20 48L100 60", VIOLET),
    false,
  ],
  "Nelson-Aalen Plot": (c) =>
    line("M12 62H24V58H36V52H48V48H60V40H72V34H84V24H96V18H110", c) + line("M12 62H30V60H50V56H70V52H90V46H110", VIOLET),
  "RMST Plot": (c) =>
    `<path d="M12 10H30V16H46V24H62V30H78V38H86V62H12Z" fill="${c}" fill-opacity=".25"/>` +
    line("M12 10H30V16H46V24H62V30H78V38H94V46H110", c) + `<path d="M86 8V62" ${dash(CORAL)}/>`,
  "Volcano Plot": (c) =>
    dots([[60, 58], [56, 54], [64, 55], [52, 50], [68, 49], [58, 46], [62, 44], [48, 40], [72, 42]], "#6c7080", 2.2) +
    dots([[30, 22], [36, 30], [26, 14]], c, 2.6) + dots([[88, 18], [94, 26], [84, 32]], CORAL, 2.6) +
    `<path d="M12 36H110" ${dash("#6c7080")}/>`,
  "Leave-One-Out Forest Plot": [
    (c) =>
      [0, 1, 2, 3, 4].map((i) => `<path d="M${42 + (i % 3) * 3} ${10 + i * 10}H${78 - (i % 2) * 4}" ${stroke(c, 1.6)}/><rect x="${58 + (i % 3)}" y="${7 + i * 10}" width="6" height="6" fill="${c}"/>`).join("") +
      `<path d="M50 62L62 57L74 62L62 67Z" fill="${CORAL}" fill-opacity=".9"/><path d="M62 4V68" ${dash("#6c7080")}/>`,
    false,
  ],
  "Mountain Plot": (c) =>
    line("M14 62C30 60 44 40 56 12C68 40 82 60 106 62", c) + `<path d="M56 8V62" ${dash(CORAL)}/>`,
  "Xbar-S Chart": [
    (c) => panel(6, 32, [0.2, -0.3, 0.1, 0.4, -0.2, 0.3, -0.4, 0.1, 0.2, -0.1], c) + panel(40, 26, [0.3, -0.2, 0.4, -0.4, 0.1, -0.3, 0.2, 0.5, -0.1, 0.2], VIOLET),
    false,
  ],
  "Tolerance Interval Plot": (c) =>
    bars([6, 14, 26, 38, 44, 36, 24, 12, 5], 28, 7.6, 6.8, c, 0.55) +
    `<path d="M18 8V62M100 8V62" stroke="${CORAL}" stroke-width="1.6" stroke-dasharray="4 3"/>`,
  "Waffle Chart": [
    (c) =>
      Array.from({ length: 50 }, (_, i) => {
        const col = i < 23 ? c : i < 37 ? VIOLET : CORAL;
        return `<rect x="${22 + (i % 10) * 8}" y="${10 + Math.floor(i / 10) * 11}" width="6.5" height="9" rx="1" fill="${col}"/>`;
      }).join(""),
    false,
  ],
  "Bullet Chart": [
    (c) =>
      [0, 1, 2].map((i) =>
        `<rect x="14" y="${10 + i * 20}" width="94" height="14" fill="#4a4f5e" fill-opacity=".35"/>` +
        `<rect x="14" y="${14 + i * 20}" width="${[62, 80, 48][i]}" height="6" fill="${c}"/>` +
        `<path d="M${[72, 74, 70][i]} ${9 + i * 20}V${25 + i * 20}" stroke="${CORAL}" stroke-width="2.2"/>`).join(""),
    false,
  ],
  "Slope Chart": [
    (c) =>
      `<path d="M28 8V64M92 8V64" stroke="#4a4f5e" stroke-width="1.2"/>` +
      line("M28 50L92 18", c) + line("M28 22L92 30", VIOLET) + line("M28 36L92 56", CORAL) +
      dots([[28, 50], [92, 18], [28, 22], [92, 30], [28, 36], [92, 56]], "#9aa0ae", 2.4),
    false,
  ],
  Sparklines: [
    (c) =>
      [0, 1, 2].map((i) => line(`M14 ${18 + i * 20}L26 ${14 + i * 20}L38 ${20 + i * 20}L50 ${12 + i * 20}L62 ${17 + i * 20}L74 ${11 + i * 20}L86 ${16 + i * 20}L98 ${9 + i * 20}`, c, 1.4) +
        `<circle cx="98" cy="${9 + i * 20}" r="2.4" fill="${CORAL}"/>`).join(""),
    false,
  ],
};

const PLACEHOLDER = `<rect x="14" y="8" width="92" height="56" rx="8" fill="none" stroke="#4a4f5e" stroke-width="1.4"/><rect x="34" y="38" width="12" height="16" rx="2" fill="#4a4f5e" fill-opacity=".6"/><rect x="54" y="26" width="12" height="28" rx="2" fill="#4a4f5e" fill-opacity=".6"/><rect x="74" y="32" width="12" height="22" rx="2" fill="#4a4f5e" fill-opacity=".6"/>`;

const svg = (inner: string) => `<svg viewBox="0 0 120 72" xmlns="http://www.w3.org/2000/svg">${inner}</svg>`;

export function hasIllustration(name: string): boolean {
  return Object.prototype.hasOwnProperty.call(DRAWINGS, name);
}

/** Static SVG markup for a chart type, drawn in `color`. Unknown names get a neutral placeholder. */
export function chartIllustration(name: string, color: string): string {
  if (!hasIllustration(name)) return svg(PLACEHOLDER);
  const d = DRAWINGS[name];
  const [draw, axis] = Array.isArray(d) ? [d[0], d[1]] : [d, true];
  return svg((axis ? AX : "") + draw(color));
}
