import { ACCENTS, accentAt, cn, formatNumber, type Accent } from "@/lib/utils";

const nice = (n: number) => String(Number(n.toPrecision(3)));

/* -------- histogram: rounded soft bars, a few readable ticks, native tooltips -------- */
export function Histogram({ edges, counts, accent = "violet", height = 200 }: {
  edges: number[]; counts: number[]; accent?: Accent; height?: number;
}) {
  const W = 640, H = height, padL = 8, padR = 8, padT = 22, padB = 28;
  const max = Math.max(...counts, 1);
  const bw = (W - padL - padR) / counts.length;
  const fill = { mint: "var(--color-mint-base)", violet: "var(--color-violet-base)", coral: "var(--color-coral-base)", sky: "var(--color-sky-base)", lemon: "var(--color-lemon-base)" }[accent];
  const tickCount = Math.min(5, edges.length);
  const ticks = Array.from({ length: tickCount }, (_, i) => Math.round((i * (edges.length - 1)) / (tickCount - 1 || 1)));

  return (
    <svg viewBox={`0 0 ${W} ${H}`} role="img" className="w-full" aria-label={`Histogram of ${counts.reduce((a, b) => a + b, 0)} values`}>
      <text x={padL} y={12} fontSize="12" fill="var(--color-muted)">Most in one bin: {formatNumber(max)}</text>
      {counts.map((c, i) => {
        const h = (c / max) * (H - padT - padB);
        return (
          <g key={i}>
            <title>{`${nice(edges[i])} to ${nice(edges[i + 1])}: ${formatNumber(c)}`}</title>
            <rect x={padL + i * bw + 1.5} y={H - padB - h} width={Math.max(bw - 3, 1)} height={Math.max(h, c > 0 ? 2 : 0)} rx={Math.min(6, bw / 3)} fill={fill} />
          </g>
        );
      })}
      <line x1={padL} x2={W - padR} y1={H - padB} y2={H - padB} stroke="var(--color-hairline)" />
      {ticks.map((t) => (
        <text key={t} x={padL + (t / (edges.length - 1)) * (W - padL - padR)} y={H - 8} fontSize="12" fill="var(--color-muted)"
          textAnchor={t === 0 ? "start" : t === edges.length - 1 ? "end" : "middle"}>{nice(edges[t])}</text>
      ))}
    </svg>
  );
}

/* -------- horizontal bars: used for frequencies and missing values -------- */
export function HBars({ rows, suffix = "%" }: {
  rows: { label: string; value: number; note?: string }[]; suffix?: string;
}) {
  const max = Math.max(...rows.map((r) => r.value), 1e-9);
  return (
    <ul className="space-y-2.5">
      {rows.map((r, i) => {
        const a = ACCENTS[accentAt(i)];
        return (
          <li key={r.label + i} className="grid grid-cols-[minmax(6rem,12rem)_1fr_auto] items-center gap-3 text-sm">
            <span className="truncate text-ink" title={r.label}>{r.label}</span>
            <span className="h-3.5 overflow-hidden rounded-pill bg-wash">
              <span className={cn("block h-full origin-left rounded-pill", a.fill)} style={{ width: `${(r.value / max) * 100}%` }} />
            </span>
            <span className="min-w-16 text-right tabular-nums text-muted">{r.note ?? `${formatNumber(r.value, 1)}${suffix}`}</span>
          </li>
        );
      })}
    </ul>
  );
}

/* -------- vertical columns for a rating scale -------- */
export function RatingColumns({ data, mine }: { data: { value: number; count: number }[]; mine?: number | null }) {
  const total = data.reduce((a, d) => a + d.count, 0);
  const max = Math.max(...data.map((d) => d.count), 1);
  return (
    <div className="flex items-end justify-between gap-2" style={{ height: 180 }}>
      {data.map((d, i) => {
        const a = ACCENTS[accentAt(i)];
        return (
          <div key={d.value} className="flex h-full flex-1 flex-col items-center justify-end gap-2">
            <span className="text-xs tabular-nums text-muted">{total ? `${Math.round((d.count / total) * 100)}%` : ""}</span>
            <div className="flex w-full flex-1 items-end">
              <div
                className={cn("w-full rounded-t-[14px] rounded-b-[6px] transition-[height] duration-700 ease-out", a.fill, mine === d.value && "outline outline-2 outline-offset-2 outline-ink")}
                style={{ height: `${Math.max((d.count / max) * 100, d.count ? 4 : 1)}%` }}
                title={`${d.value}: ${d.count}`}
              />
            </div>
            <span className={cn("text-sm font-medium tabular-nums", mine === d.value ? "text-ink" : "text-muted")}>{d.value}</span>
          </div>
        );
      })}
    </div>
  );
}

/* -------- correlation heatmap: coral for negative, violet for positive -------- */
export function Heatmap({ columns, r, p, n }: { columns: string[]; r: (number | null)[][]; p: (number | null)[][]; n: number[][] }) {
  const k = columns.length;
  return (
    <div className="overflow-x-auto pb-2">
      <div className="grid w-max min-w-full gap-1" style={{ gridTemplateColumns: `minmax(7rem,auto) repeat(${k}, minmax(3.25rem, 1fr))` }}>
        <div />
        {columns.map((c) => (
          <div key={c} className="truncate px-1 pb-1 text-center text-xs text-muted" title={c}>{c}</div>
        ))}
        {columns.map((rowName, i) => (
          <div key={rowName} className="contents">
            <div className="truncate pr-3 text-right text-xs leading-[2.75rem] text-muted" title={rowName}>{rowName}</div>
            {columns.map((colName, j) => {
              const v = r[i][j];
              const strong = v === null ? 0 : Math.abs(v);
              const hue = v !== null && v < 0 ? "var(--color-coral-base)" : "var(--color-violet-base)";
              return (
                <div
                  key={colName}
                  className={cn("grid h-11 place-items-center rounded-[10px] text-xs font-medium tabular-nums", v === null && "bg-wash text-muted", i === j && "opacity-50")}
                  style={v === null ? undefined : { background: `color-mix(in oklab, ${hue} ${Math.round(strong * 100)}%, white)` }}
                  title={v === null ? "Not defined (too few pairs or a constant column)" : `r = ${v.toFixed(3)}, p = ${p[i][j] === null ? "n/a" : p[i][j]! < 0.001 ? "<0.001" : p[i][j]!.toFixed(3)}, n = ${n[i][j]}`}
                >
                  {v === null ? "n/a" : v.toFixed(2)}
                </div>
              );
            })}
          </div>
        ))}
      </div>
    </div>
  );
}

/* -------- decorative bell curve with the middle 68% shaded -------- */
export function BellCurve({ className }: { className?: string }) {
  const W = 560, H = 260, base = 220;
  const x = (s: number) => W / 2 + s * 78;
  const y = (s: number) => base - Math.exp(-(s * s) / 2) * 170;
  const pts = (from: number, to: number) => {
    const out: string[] = [];
    for (let s = from; s <= to + 1e-9; s += 0.05) out.push(`${x(s).toFixed(1)},${y(s).toFixed(1)}`);
    return out;
  };
  const curve = `M${pts(-3.4, 3.4).join(" L")}`;
  const middle = `M${x(-1)},${base} L${pts(-1, 1).join(" L")} L${x(1)},${base} Z`;
  return (
    <svg viewBox={`0 0 ${W} ${H}`} aria-hidden="true" className={className}>
      <path d={middle} fill="var(--color-mint-base)" fillOpacity="0.35" />
      <path d={curve} fill="none" stroke="var(--color-ink)" strokeWidth="2.5" strokeLinecap="round" />
      <line x1={x(-3.6)} x2={x(3.6)} y1={base} y2={base} stroke="var(--color-ink)" strokeWidth="1.5" />
      {[-2, -1, 0, 1, 2].map((s) => (
        <g key={s}>
          <line x1={x(s)} x2={x(s)} y1={base} y2={base + 7} stroke="var(--color-ink)" strokeWidth="1.5" />
          <text x={x(s)} y={base + 26} textAnchor="middle" fontSize="15" fill="var(--color-muted)" fontStyle="italic" fontFamily="var(--font-display)">
            {s === 0 ? "μ" : `${s > 0 ? "+" : "−"}${Math.abs(s)}σ`}
          </text>
        </g>
      ))}
      <line x1={x(0)} x2={x(0)} y1={y(0)} y2={base} stroke="var(--color-ink)" strokeWidth="1.5" strokeDasharray="4 5" />
    </svg>
  );
}

/* -------- tiny glyphs for the home page -------- */
export function GlyphScatter() {
  const dots = [[8, 34], [16, 30], [22, 26], [30, 24], [38, 18], [46, 20], [54, 12], [60, 8], [26, 32], [42, 26]];
  return (
    <svg viewBox="0 0 68 44" className="h-11 w-[68px]" aria-hidden="true">
      <line x1="4" y1="38" x2="64" y2="6" stroke="var(--color-violet-base)" strokeWidth="2" strokeLinecap="round" strokeDasharray="1 5" />
      {dots.map(([cx, cy], i) => <circle key={i} cx={cx} cy={cy} r="3.4" fill={i % 3 === 0 ? "var(--color-coral-base)" : "var(--color-violet-base)"} />)}
    </svg>
  );
}
export function GlyphBars() {
  const hs = [14, 26, 34, 22, 10];
  return (
    <svg viewBox="0 0 68 44" className="h-11 w-[68px]" aria-hidden="true">
      {hs.map((h, i) => <rect key={i} x={4 + i * 13} y={40 - h} width="9" height={h} rx="4" fill={["var(--color-mint-base)", "var(--color-sky-base)", "var(--color-violet-base)", "var(--color-coral-base)", "var(--color-lemon-base)"][i]} />)}
    </svg>
  );
}
export function GlyphShelf() {
  return (
    <svg viewBox="0 0 68 44" className="h-11 w-[68px]" aria-hidden="true">
      <rect x="6" y="12" width="10" height="28" rx="4" fill="var(--color-sky-base)" />
      <rect x="19" y="6" width="10" height="34" rx="4" fill="var(--color-mint-base)" />
      <rect x="32" y="14" width="10" height="26" rx="4" fill="var(--color-lemon-base)" />
      <rect x="45" y="8" width="10" height="32" rx="4" fill="var(--color-coral-base)" transform="rotate(8 50 24)" />
      <line x1="2" y1="41" x2="64" y2="41" stroke="var(--color-ink)" strokeWidth="2" strokeLinecap="round" />
    </svg>
  );
}
