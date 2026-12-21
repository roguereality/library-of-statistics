import type { ReactNode } from "react";
import { ACCENTS, cn, type Accent } from "@/lib/utils";

export function Chip({ tone = "mint", children, className }: { tone?: Accent | "plain"; children: ReactNode; className?: string }) {
  const style = tone === "plain" ? "bg-wash text-muted" : ACCENTS[tone].chip;
  return (
    <span className={cn("inline-flex items-center gap-1.5 rounded-pill px-3 py-1 text-[0.8rem] font-medium leading-none", style, className)}>
      {children}
    </span>
  );
}

export function Notice({ tone = "info", children }: { tone?: "info" | "error"; children: ReactNode }) {
  return (
    <div
      role={tone === "error" ? "alert" : "status"}
      className={cn(
        "rounded-control border px-4 py-3 text-sm leading-relaxed",
        tone === "error" ? "border-coral-base bg-coral-tint text-coral-deep" : "border-sky-base bg-sky-tint text-sky-deep",
      )}
    >
      {children}
    </div>
  );
}

export function Skeleton({ className }: { className?: string }) {
  return <div className={cn("animate-pulse rounded-control bg-wash", className)} />;
}

export function EmptyState({ title, children, action }: { title: string; children?: ReactNode; action?: ReactNode }) {
  return (
    <div className="rounded-panel border border-dashed border-hairline bg-wash/60 px-8 py-14 text-center">
      <h3 className="text-2xl text-ink">{title}</h3>
      {children && <p className="mx-auto mt-3 max-w-md text-muted">{children}</p>}
      {action && <div className="mt-6 flex justify-center">{action}</div>}
    </div>
  );
}

const field =
  "w-full rounded-control border border-hairline bg-paper px-4 text-[0.95rem] text-ink placeholder:text-muted/70 transition-colors hover:border-muted/50 focus:border-violet-deep focus:outline-none focus-visible:outline-none focus:ring-4 focus:ring-violet-base/25";

export function Label({ htmlFor, children, hint }: { htmlFor: string; children: ReactNode; hint?: string }) {
  return (
    <label htmlFor={htmlFor} className="mb-1.5 block text-sm font-medium text-ink">
      {children}
      {hint && <span className="ml-2 font-normal text-muted">{hint}</span>}
    </label>
  );
}

export function Input(props: React.InputHTMLAttributes<HTMLInputElement>) {
  return <input {...props} className={cn(field, "h-12", props.className)} />;
}

export function Textarea(props: React.TextareaHTMLAttributes<HTMLTextAreaElement>) {
  return <textarea {...props} className={cn(field, "min-h-28 py-3", props.className)} />;
}

export function Select(props: React.SelectHTMLAttributes<HTMLSelectElement>) {
  return <select {...props} className={cn(field, "h-12 appearance-none bg-[length:1rem] bg-[right_1rem_center] bg-no-repeat pr-10", props.className)}
    style={{ backgroundImage: "url(\"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 20 20' fill='%235a5f80'%3E%3Cpath d='M5.5 7.5 10 12l4.5-4.5' stroke='%235a5f80' stroke-width='1.8' fill='none' stroke-linecap='round' stroke-linejoin='round'/%3E%3C/svg%3E\")" }} />;
}
