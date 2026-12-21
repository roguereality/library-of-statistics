/** Three books on a shelf that are also three bars in a bar chart. */
export function LogoMark({ size = 30 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" aria-hidden="true">
      <rect x="3" y="11" width="7.5" height="18" rx="3.5" fill="var(--color-mint-base)" />
      <rect x="12.25" y="3" width="7.5" height="26" rx="3.5" fill="var(--color-violet-base)" />
      <rect x="21.5" y="15" width="7.5" height="14" rx="3.5" fill="var(--color-coral-base)" />
    </svg>
  );
}

export function Wordmark() {
  return (
    <span className="flex items-center gap-2.5">
      <LogoMark />
      <span className="font-display text-[1.35rem] leading-none tracking-tight text-ink">
        Library of Statistics
      </span>
    </span>
  );
}
