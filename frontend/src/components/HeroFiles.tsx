"use client";

import { useRef } from "react";
import { FileObject } from "./FileObject";
import type { Accent } from "@/lib/utils";

const FILES: { name: string; accent: Accent; stack: number; size: number; left: string; top: string; r: string; depth: number; delay: string; dur: string }[] = [
  { name: "exoplanets", accent: "sky", stack: 3, size: 150, left: "4%", top: "2%", r: "-9deg", depth: 22, delay: "0s", dur: "8s" },
  { name: "squirrels", accent: "violet", stack: 2, size: 132, left: "50%", top: "0%", r: "7deg", depth: 34, delay: "0.15s", dur: "7s" },
  { name: "coffee", accent: "coral", stack: 1, size: 118, left: "12%", top: "57%", r: "5deg", depth: 46, delay: "0.3s", dur: "9s" },
  { name: "rainfall", accent: "mint", stack: 4, size: 140, left: "54%", top: "50%", r: "-6deg", depth: 28, delay: "0.45s", dur: "7.5s" },
];

/** A cluster of drifting file objects that lean toward the pointer. */
export function HeroFiles() {
  const ref = useRef<HTMLDivElement>(null);

  function move(e: React.PointerEvent) {
    const el = ref.current;
    if (!el) return;
    const b = el.getBoundingClientRect();
    el.style.setProperty("--mx", String(((e.clientX - b.left) / b.width - 0.5) * 2));
    el.style.setProperty("--my", String(((e.clientY - b.top) / b.height - 0.5) * 2));
  }
  function leave() {
    ref.current?.style.setProperty("--mx", "0");
    ref.current?.style.setProperty("--my", "0");
  }

  return (
    <div
      ref={ref}
      onPointerMove={move}
      onPointerLeave={leave}
      className="relative mx-auto hidden aspect-[4/4.2] w-full max-w-[520px] lg:block"
      style={{ ["--mx" as string]: 0, ["--my" as string]: 0 }}
      aria-hidden="true"
    >
      {FILES.map((f) => (
        <div
          key={f.name}
          className="group/file absolute transition-transform duration-500 ease-out will-change-transform"
          style={{
            left: f.left, top: f.top,
            transform: `translate(calc(var(--mx) * ${f.depth}px), calc(var(--my) * ${f.depth}px))`,
          }}
        >
          <div className="animate-fly-in" style={{ ["--r" as string]: f.r, ["--delay" as string]: f.delay }}>
            <div className="animate-drift" style={{ ["--r" as string]: f.r, ["--dur" as string]: f.dur, ["--delay" as string]: f.delay }}>
              <FileObject accent={f.accent} stack={f.stack} size={f.size} />
              <p className="mt-3 text-center text-sm font-medium text-muted">{f.name}.csv</p>
            </div>
          </div>
        </div>
      ))}
    </div>
  );
}
