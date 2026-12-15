// Client-side charts with Observable Plot. Colors come from the page's CSS variables
// (global.css), so light and dark mode each use their own validated steps; charts
// redraw when the color scheme or the container width changes.
import * as Plot from '@observablehq/plot';

interface ChartTeam {
  id: number;
  name: string;
  wins: number;
  losses: number;
  ties: number;
  expected: number;
  luck: number;
  label: string;
  standing: number;
}

interface ChartWeek {
  id: number;
  week: number;
  playoffs: boolean;
  points: number;
  result: 'W' | 'L' | 'T' | null;
  rank: number;
  n: number;
  beat: number;
  opp: string | null;
  oppPoints: number | null;
}

interface ChartSwap {
  id: number;
  of: number;
  w: number;
  l: number;
  t: number;
}

export interface ChartData {
  teams: ChartTeam[];
  weeks: ChartWeek[];
  swap: ChartSwap[];
}

type Palette = Record<
  'ink' | 'ink2' | 'surface' | 'axis' | 'hairline' | 'lucky' | 'unlucky' | 'neutral' | 'seqLow' | 'seqHigh',
  string
> & { dark: boolean };

function palette(): Palette {
  const css = getComputedStyle(document.documentElement);
  const v = (name: string) => css.getPropertyValue(name).trim();
  return {
    ink: v('--ink'),
    ink2: v('--ink-2'),
    surface: v('--surface'),
    axis: v('--axis'),
    hairline: v('--hairline'),
    lucky: v('--lucky'),
    unlucky: v('--unlucky'),
    neutral: v('--neutral'),
    seqLow: v('--seq-low'),
    seqHigh: v('--seq-high'),
    dark: matchMedia('(prefers-color-scheme: dark)').matches,
  };
}

const MINUS = '−';
const signed = (n: number, digits = 1) => {
  const s = Math.abs(n).toFixed(digits);
  return Number(s) === 0 ? s : `${n > 0 ? '+' : MINUS}${s}`;
};
const record = (w: number, l: number, t = 0) => (t ? `${w}–${l}–${t}` : `${w}–${l}`);
const ordinal = (n: number) => {
  const r = n % 100;
  if (r >= 11 && r <= 13) return `${n}th`;
  return `${n}${({ 1: 'st', 2: 'nd', 3: 'rd' } as Record<number, string>)[n % 10] ?? 'th'}`;
};
const short = (name: string, max = 22) => (name.length > max ? `${name.slice(0, max - 1)}…` : name);

/** Left margin wide enough for team names, but never more than ~40% of the chart. */
function labelMargin(names: string[], width: number, max = 22) {
  const longest = Math.max(...names.map((n) => short(n, max).length));
  return Math.min(Math.round(longest * 6.6) + 12, Math.round(width * 0.42));
}

function baseStyle(p: Palette) {
  return {
    background: 'transparent',
    color: p.ink2,
    fontFamily: "system-ui, -apple-system, 'Segoe UI', sans-serif",
    fontSize: '12px',
    overflow: 'visible',
  };
}

function luckColor(p: Palette, luck: number) {
  if (Math.abs(luck) < 0.5) return p.ink2; // "fair": the neutral, but visible on the surface
  return luck > 0 ? p.lucky : p.unlucky;
}

function ledger(data: ChartData, width: number, p: Palette) {
  const teams = [...data.teams].sort((a, b) => b.luck - a.luck);
  const extent = Math.max(1, ...teams.map((t) => Math.abs(t.luck)));
  // Room past the longest bar for its value label; ticks on whole wins only.
  const edge = Math.ceil(extent + 0.6);
  const domain = [-edge, edge];
  const step = width - labelMargin(teams.map((t) => t.name), width) < 320 ? 2 : 1;
  const ticks = Array.from({ length: edge * 2 + 1 }, (_, i) => i - edge).filter((d) => d % step === 0);
  const marginLeft = labelMargin(
    teams.map((t) => t.name),
    width,
  );
  const extremes = [teams[0], teams.at(-1)!];
  return Plot.plot({
    width,
    height: teams.length * 28 + 44,
    marginLeft,
    marginRight: 36,
    style: baseStyle(p),
    x: { domain, ticks, label: 'Wins over expected →', tickFormat: (d: number) => signed(d, 0) },
    y: { domain: teams.map((t) => t.name), label: null, tickSize: 0, tickFormat: (d: string) => short(d) },
    marks: [
      Plot.gridX(ticks, { stroke: p.hairline, strokeOpacity: 1 }),
      Plot.barX(teams, {
        x: 'luck',
        y: 'name',
        fill: (d: ChartTeam) => (d.luck >= 0 ? p.lucky : p.unlucky),
        insetTop: 6,
        insetBottom: 6,
        rx2: 4,
      }),
      Plot.ruleX([0], { stroke: p.axis }),
      // Direct labels on the two extremes only; the table and tooltips carry the rest.
      Plot.text(
        extremes.filter((d) => d.luck >= 0),
        { x: 'luck', y: 'name', text: (d: ChartTeam) => signed(d.luck), dx: 6, textAnchor: 'start', fill: p.ink, fontWeight: 600 },
      ),
      Plot.text(
        extremes.filter((d) => d.luck < 0),
        { x: 'luck', y: 'name', text: (d: ChartTeam) => signed(d.luck), dx: -6, textAnchor: 'end', fill: p.ink, fontWeight: 600 },
      ),
      Plot.tip(
        teams,
        Plot.pointerY({
          x: 'luck',
          y: 'name',
          title: (d: ChartTeam) =>
            `${d.name}\n${signed(d.luck)} wins (${d.label})\n` +
            `${record(d.wins, d.losses, d.ties)} actual · ${d.expected.toFixed(1)} expected`,
        }),
      ),
    ],
  });
}

function deserved(data: ChartData, width: number, p: Palette) {
  const teams = data.teams.map((t) => ({ ...t, actual: t.wins + 0.5 * t.ties }));
  const max = Math.ceil(Math.max(...teams.map((t) => Math.max(t.actual, t.expected))) + 0.5);
  const byLuck = [...teams].sort((a, b) => b.luck - a.luck);
  // Label the extremes: lucky teams above their dot, unlucky below, so they don't collide.
  const perSide = width < 480 ? 1 : 2;
  const luckyLabels = byLuck.slice(0, perSide).filter((t) => t.luck > 0);
  const unluckyLabels = byLuck.slice(-perSide).filter((t) => t.luck < 0);
  const size = Math.min(width, 520);
  return Plot.plot({
    width: size,
    height: size,
    marginLeft: 44,
    marginBottom: 44,
    marginRight: 24,
    style: baseStyle(p),
    x: { domain: [0, max], label: 'Expected wins →', grid: true },
    y: { domain: [0, max], label: '↑ Actual wins', grid: true },
    marks: [
      Plot.gridX({ stroke: p.hairline, strokeOpacity: 1 }),
      Plot.gridY({ stroke: p.hairline, strokeOpacity: 1 }),
      Plot.line(
        [
          [0, 0],
          [max, max],
        ],
        { stroke: p.axis, strokeWidth: 1.5 },
      ),
      Plot.text([{ x: max * 0.04, y: max * 0.96 }], {
        x: 'x',
        y: 'y',
        text: () => 'Lucky',
        textAnchor: 'start',
        fill: p.ink2,
      }),
      Plot.text([{ x: max * 0.96, y: max * 0.04 }], {
        x: 'x',
        y: 'y',
        text: () => 'Unlucky',
        textAnchor: 'end',
        fill: p.ink2,
      }),
      Plot.dot(teams, {
        x: 'expected',
        y: 'actual',
        r: 6,
        fill: (d: ChartTeam) => luckColor(p, d.luck),
        stroke: p.surface,
        strokeWidth: 2,
      }),
      ...[
        { rows: luckyLabels, dy: -13 },
        { rows: unluckyLabels, dy: 15 },
      ].map(({ rows, dy }) =>
        Plot.text(rows, {
          x: 'expected',
          y: 'actual',
          text: (d: ChartTeam) => short(d.name, 18),
          dy,
          fill: p.ink,
          stroke: p.surface,
          strokeWidth: 3,
          paintOrder: 'stroke',
        }),
      ),
      Plot.tip(
        teams,
        Plot.pointer({
          x: 'expected',
          y: 'actual',
          title: (d: ChartTeam) =>
            `${d.name}\n${record(d.wins, d.losses, d.ties)} actual · ${d.expected.toFixed(1)} expected\n` +
            `${signed(d.luck)} wins (${d.label})`,
        }),
      ),
    ],
  });
}

function heatmap(data: ChartData, width: number, p: Palette) {
  const order = [...data.teams].sort((a, b) => a.standing - b.standing);
  const name = new Map(order.map((t) => [t.id, t.name]));
  type HeatRow = ChartWeek & { team: string; share: number };
  const rows: HeatRow[] = data.weeks.map((w) => ({
    ...w,
    team: name.get(w.id) ?? String(w.id),
    share: w.n > 1 ? w.beat / (w.n - 1) : 0,
  }));
  const isExtreme = (d: HeatRow) =>
    (d.result === 'L' && d.rank <= 3) || (d.result === 'W' && d.rank > d.n - 3);
  const weeks = [...new Set(rows.map((r) => r.week))].sort((a, b) => a - b);
  const marginLeft = labelMargin(
    order.map((t) => t.name),
    Math.max(width, 600),
  );
  const cell = 30;
  const plotWidth = Math.max(width, marginLeft + weeks.length * cell + 16);
  const highText = p.dark ? '#0b0b0b' : '#ffffff';
  const firstPlayoff = rows.find((r) => r.playoffs)?.week;
  return Plot.plot({
    width: plotWidth,
    height: order.length * cell + 56,
    marginLeft,
    marginTop: 36,
    marginRight: 16,
    marginBottom: 20,
    style: baseStyle(p),
    x: {
      type: 'band',
      domain: weeks,
      axis: 'top',
      label: firstPlayoff ? `Week (playoffs from ${firstPlayoff})` : 'Week',
      labelAnchor: 'left',
      tickSize: 0,
      padding: 0,
    },
    y: { domain: order.map((t) => t.name), label: null, tickSize: 0, padding: 0, tickFormat: (d: string) => short(d) },
    color: { type: 'linear', domain: [0, 1], range: [p.seqLow, p.seqHigh] },
    marks: [
      Plot.cell(rows, { x: 'week', y: 'team', fill: 'share', inset: 1, rx: 4 }),
      // Bold letters flag the extremes: a loss with a top-3 score, a win with a bottom-3 score.
      ...[false, true].map((bold) =>
        Plot.text(
          rows.filter((d) => isExtreme(d) === bold),
          {
            x: 'week',
            y: 'team',
            text: (d: HeatRow) => d.result ?? '',
            fill: (d: HeatRow) => (d.share > 0.55 ? highText : p.ink),
            fontWeight: bold ? 700 : 400,
          },
        ),
      ),
      Plot.tip(
        rows,
        Plot.pointer({
          x: 'week',
          y: 'team',
          title: (d: HeatRow) =>
            `${d.team} · week ${d.week}${d.playoffs ? ' (playoffs)' : ''}\n` +
            `${d.points.toFixed(2)} pts, ${ordinal(d.rank)} of ${d.n}\n` +
            (d.opp
              ? `${d.result === 'W' ? 'Beat' : d.result === 'L' ? 'Lost to' : 'Tied'} ${d.opp} (${d.oppPoints?.toFixed(2)})`
              : 'No game (bye)'),
        }),
      ),
    ],
  });
}

function swapMatrix(data: ChartData, width: number, p: Palette) {
  const order = [...data.teams].sort((a, b) => a.standing - b.standing);
  const name = new Map(order.map((t) => [t.id, t.name]));
  const actual = new Map(data.swap.filter((s) => s.id === s.of).map((s) => [s.id, s.w + 0.5 * s.t]));
  type SwapCell = ChartSwap & { team: string; schedule: string; delta: number };
  const rows: SwapCell[] = data.swap.map((s) => ({
    ...s,
    team: name.get(s.id) ?? String(s.id),
    schedule: name.get(s.of) ?? String(s.of),
    delta: s.w + 0.5 * s.t - (actual.get(s.id) ?? 0),
  }));
  const extent = Math.max(1, ...rows.map((r) => Math.abs(r.delta)));
  const marginLeft = labelMargin(
    order.map((t) => t.name),
    Math.max(width, 600),
  );
  const cell = 34;
  const plotWidth = Math.max(width, marginLeft + order.length * cell + 16);
  return Plot.plot({
    width: Math.min(plotWidth, marginLeft + order.length * 56 + 16),
    height: order.length * cell + 110,
    marginLeft,
    marginTop: 104,
    marginRight: 16,
    marginBottom: 8,
    style: baseStyle(p),
    x: {
      domain: order.map((t) => t.name),
      axis: 'top',
      label: "With this team's schedule →",
      labelAnchor: 'left',
      tickRotate: -40,
      tickSize: 0,
      padding: 0,
      tickFormat: (d: string) => short(d, 14),
    },
    y: { domain: order.map((t) => t.name), label: null, tickSize: 0, padding: 0, tickFormat: (d: string) => short(d) },
    color: { type: 'linear', domain: [-extent, 0, extent], range: [p.unlucky, p.neutral, p.lucky] },
    marks: [
      Plot.cell(rows, { x: 'schedule', y: 'team', fill: 'delta', inset: 1, rx: 4 }),
      Plot.cell(
        rows.filter((r) => r.id === r.of),
        { x: 'schedule', y: 'team', fill: 'none', stroke: p.ink, strokeWidth: 2, inset: 2, rx: 4 },
      ),
      ...[false, true].map((diagonal) =>
        Plot.text(
          rows.filter((d) => (d.id === d.of) === diagonal),
          {
            x: 'schedule',
            y: 'team',
            text: (d: SwapCell) => String(d.w + (d.t ? 0.5 * d.t : 0)),
            fill: (d: SwapCell) => (Math.abs(d.delta) / extent > 0.5 ? '#ffffff' : p.ink),
            fontWeight: diagonal ? 700 : 400,
          },
        ),
      ),
      Plot.tip(
        rows,
        Plot.pointer({
          x: 'schedule',
          y: 'team',
          title: (d: SwapCell) =>
            d.id === d.of
              ? `${d.team}: actual record ${record(d.w, d.l, d.t)}`
              : `${d.team} with ${d.schedule}'s schedule\n${record(d.w, d.l, d.t)} (${signed(d.delta, d.delta % 1 ? 1 : 0)} vs actual)`,
        }),
      ),
    ],
  });
}

const CHARTS: Record<string, (data: ChartData, width: number, p: Palette) => Element> = {
  ledger,
  deserved,
  heatmap,
  swap: swapMatrix,
};

export function renderCharts(data: ChartData) {
  const targets = [...document.querySelectorAll<HTMLElement>('[data-chart]')];
  const draw = () => {
    const p = palette();
    for (const target of targets) {
      const render = CHARTS[target.dataset.chart ?? ''];
      if (!render) continue;
      // The chart div is a block inside the card's padding, so its width is the space we have.
      const width = Math.max(280, Math.floor(target.clientWidth));
      try {
        target.replaceChildren(render(data, width, p));
      } catch (error) {
        console.error(`chart ${target.dataset.chart} failed`, error);
      }
    }
  };
  draw();

  let lastWidth = window.innerWidth;
  let timer: number | undefined;
  window.addEventListener('resize', () => {
    if (window.innerWidth === lastWidth) return; // ignore mobile URL-bar height changes
    lastWidth = window.innerWidth;
    clearTimeout(timer);
    timer = window.setTimeout(draw, 150);
  });
  matchMedia('(prefers-color-scheme: dark)').addEventListener('change', draw);
}
