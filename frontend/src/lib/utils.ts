export function cn(...parts: (string | false | null | undefined)[]): string {
  return parts.filter(Boolean).join(" ");
}

export function formatNumber(n: number | null | undefined, digits = 0): string {
  if (n === null || n === undefined || Number.isNaN(n)) return "n/a";
  return n.toLocaleString("en-US", { maximumFractionDigits: digits, minimumFractionDigits: digits });
}

/** Compact, readable: 1.2k, 3.4M. */
export function formatCompact(n: number): string {
  return Intl.NumberFormat("en-US", { notation: "compact", maximumFractionDigits: 1 }).format(n);
}

export function formatBytes(n: number): string {
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
  return `${(n / 1024 / 1024).toFixed(1)} MB`;
}

export function formatDate(iso: string | null | undefined): string {
  if (!iso) return "";
  return new Date(iso).toLocaleDateString("en-US", { year: "numeric", month: "short", day: "numeric" });
}

export function timeLeft(closesAt: string, now = Date.now()): string {
  const ms = new Date(closesAt).getTime() - now;
  if (ms <= 0) return "closing now";
  const mins = Math.floor(ms / 60000);
  const d = Math.floor(mins / 1440);
  const h = Math.floor((mins % 1440) / 60);
  const m = mins % 60;
  if (d > 0) return `${d}d ${h}h left`;
  if (h > 0) return `${h}h ${m}m left`;
  return `${Math.max(m, 1)}m left`;
}

/* ---- accents --------------------------------------------------------
   Class names are written out in full so Tailwind can see them. */
export type Accent = "mint" | "violet" | "coral" | "sky" | "lemon";

export const ACCENTS: Record<Accent, { chip: string; dot: string; fill: string; ring: string; text: string }> = {
  mint: { chip: "bg-mint-tint text-mint-deep", dot: "bg-mint-base", fill: "bg-mint-base/45", ring: "border-mint-deep", text: "text-mint-deep" },
  violet: { chip: "bg-violet-tint text-violet-deep", dot: "bg-violet-base", fill: "bg-violet-base/40", ring: "border-violet-deep", text: "text-violet-deep" },
  coral: { chip: "bg-coral-tint text-coral-deep", dot: "bg-coral-base", fill: "bg-coral-base/40", ring: "border-coral-deep", text: "text-coral-deep" },
  sky: { chip: "bg-sky-tint text-sky-deep", dot: "bg-sky-base", fill: "bg-sky-base/45", ring: "border-sky-deep", text: "text-sky-deep" },
  lemon: { chip: "bg-lemon-tint text-lemon-deep", dot: "bg-lemon-base", fill: "bg-lemon-base/60", ring: "border-lemon-deep", text: "text-lemon-deep" },
};

export const ACCENT_ORDER: Accent[] = ["mint", "violet", "coral", "sky", "lemon"];

export function accentAt(i: number): Accent {
  return ACCENT_ORDER[i % ACCENT_ORDER.length];
}

const SUBJECT_ACCENT: Record<string, Accent> = {
  biology: "mint",
  medicine: "coral",
  neuroscience: "violet",
  chemistry: "lemon",
  physics: "sky",
  mathematics: "violet",
  economics: "lemon",
  psychology: "coral",
  environmental_science: "mint",
  astronomy: "sky",
  sports: "coral",
  entertainment: "violet",
  social_sciences: "sky",
  other: "mint",
};

export function subjectAccent(subject: string): Accent {
  return SUBJECT_ACCENT[subject] ?? "mint";
}

export function titleCase(slug: string): string {
  const s = slug.replace(/_/g, " ");
  return s.charAt(0).toUpperCase() + s.slice(1);
}
