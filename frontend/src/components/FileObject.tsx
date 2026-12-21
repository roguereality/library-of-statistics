import { cn, type Accent } from "@/lib/utils";

const VARS: Record<Accent, { tint: string; base: string; deep: string }> = {
  mint: { tint: "var(--color-mint-tint)", base: "var(--color-mint-base)", deep: "var(--color-mint-deep)" },
  violet: { tint: "var(--color-violet-tint)", base: "var(--color-violet-base)", deep: "var(--color-violet-deep)" },
  coral: { tint: "var(--color-coral-tint)", base: "var(--color-coral-base)", deep: "var(--color-coral-deep)" },
  sky: { tint: "var(--color-sky-tint)", base: "var(--color-sky-base)", deep: "var(--color-sky-deep)" },
  lemon: { tint: "var(--color-lemon-tint)", base: "var(--color-lemon-base)", deep: "var(--color-lemon-deep)" },
};

const SHEET = "M14 0H66L96 30V106A14 14 0 0 1 82 120H14A14 14 0 0 1 0 106V14A14 14 0 0 1 14 0Z";
const FOLD = "M66 0V24A6 6 0 0 0 72 30H96Z";

function Sheet({ accent, label, front, index, widths }: {
  accent: Accent; label: string; front: boolean; index: number; widths: number[];
}) {
  const c = VARS[accent];
  return (
    <svg viewBox="0 0 96 120" className="file-sheet" style={{ ["--i" as string]: index }} aria-hidden="true">
      <path d={SHEET} fill={front ? c.tint : c.base} fillOpacity={front ? 1 : 0.55} />
      {front && <path d={FOLD} fill={c.base} className="file-fold" />}
      {front && (
        <>
          <g className="file-lines" fill={c.base}>
            {widths.map((w, i) => <rect key={i} x="14" y={44 + i * 13} width={w} height="7" rx="3.5" />)}
          </g>
          <rect x="14" y="94" width="40" height="17" rx="8.5" fill={c.deep} />
          <text x="34" y="106" textAnchor="middle" fontSize="10" fontWeight="700" fill="#fff" fontFamily="var(--font-sans)" letterSpacing="0.4">{label}</text>
        </>
      )}
    </svg>
  );
}

/**
 * A colorful CSV sheet. Give the parent the class `group/file` and the sheets
 * fan out, the folded corner peels, and the data lines shuffle on hover.
 */
export function FileObject({ accent = "mint", label = "CSV", stack = 1, size = 64, className, active = false }: {
  accent?: Accent; label?: string; stack?: number; size?: number; className?: string; active?: boolean;
}) {
  const n = Math.min(Math.max(stack, 1), 4);
  const widths = [58, 40, 50];
  return (
    <span
      className={cn(
        "relative inline-block shrink-0 transition-transform duration-700 ease-[cubic-bezier(0.34,1.56,0.64,1)]",
        "group-hover/file:-translate-y-1.5 group-hover/file:-rotate-3 group-hover/file:[--spread:2.6] group-hover/file:[--fold:1.7]",
        active && "-translate-y-1.5 -rotate-3 [--spread:2.6] [--fold:1.7]",
        className,
      )}
      style={{ width: size, height: size * 1.25 }}
      aria-hidden="true"
    >
      {Array.from({ length: n }, (_, k) => n - 1 - k).map((i) => (
        <Sheet key={i} accent={accent} label={label} front={i === 0} index={i} widths={widths} />
      ))}
    </span>
  );
}
