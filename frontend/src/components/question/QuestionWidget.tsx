"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import { api, ApiError, type MyAnswer, type Question, type Results } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { getParticipantToken } from "@/lib/participant";
import { ACCENTS, accentAt, cn, formatNumber } from "@/lib/utils";
import { Button } from "@/components/ui/Button";
import { Notice } from "@/components/ui/bits";
import { Histogram, RatingColumns } from "@/components/charts/charts";

const POLL_MS = 6000;

export function QuestionWidget({ question }: { question: Question }) {
  const { ready, token, configured } = useAuth();
  const [mine, setMine] = useState<MyAnswer | null>(null);
  const [results, setResults] = useState<Results | null>(null);
  const [picked, setPicked] = useState<string[]>([]);
  const [value, setValue] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const open = question.state === "open";
  const closed = question.state === "closed";
  const answered = !!mine?.answered;
  const isChoice = question.question_type === "single_choice" || question.question_type === "multi_choice";

  const who = useCallback(() => ({ token, participantToken: getParticipantToken() }), [token]);

  const loadMine = useCallback(async () => {
    try {
      setMine(await api<MyAnswer>(`/daily-questions/${question.id}/responses/mine`, { ...who(), cache: "no-store" }));
    } catch { /* a failed lookup just means we show the unanswered state */ }
  }, [question.id, who]);

  const loadResults = useCallback(async () => {
    try {
      setResults(await api<Results>(`/daily-questions/${question.id}/results`, { ...who(), cache: "no-store" }));
    } catch (e) {
      if (!(e instanceof ApiError && (e.status === 403 || e.status === 409))) setError((e as Error).message);
    }
  }, [question.id, who]);

  useEffect(() => { if (ready) loadMine(); }, [ready, loadMine]);

  const canSeeResults = closed || answered || question.results_visibility === "always";
  useEffect(() => {
    if (!ready || !canSeeResults) return;
    loadResults();
    if (!open) return;
    const id = setInterval(loadResults, POLL_MS);
    return () => clearInterval(id);
  }, [ready, canSeeResults, open, loadResults]);

  async function submit() {
    setBusy(true);
    setError(null);
    try {
      const body = isChoice ? { option_ids: picked } : { value: Number(value) };
      await api(`/daily-questions/${question.id}/responses`, { method: "POST", json: body, ...who() });
      await loadMine();
      await loadResults();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  const pickable = open && (!answered || question.allow_revision);
  const ready_to_submit = isChoice ? picked.length > 0 : value.trim() !== "" && Number.isFinite(Number(value));
  const n = results?.n_responses ?? 0;

  const pct = useMemo(() => {
    const m = new Map<string, { pct: number; count: number }>();
    results?.options?.forEach((o) => m.set(o.option_id, { pct: o.percent ?? 0, count: o.count }));
    return m;
  }, [results]);

  function toggle(id: string) {
    if (!pickable) return;
    if (question.question_type === "single_choice") setPicked([id]);
    else setPicked((p) => (p.includes(id) ? p.filter((x) => x !== id) : [...p, id]));
  }

  // When someone has already answered, show their answer as selected.
  const chosen = answered && mine?.option_ids ? mine.option_ids : picked;

  return (
    <div>
      {question.state === "upcoming" && (
        <Notice>This question opens {new Date(question.opens_at).toLocaleString("en-US", { dateStyle: "medium", timeStyle: "short" })}.</Notice>
      )}

      {isChoice && (
        <ul className="space-y-3" role={question.question_type === "single_choice" ? "radiogroup" : "group"} aria-label={question.prompt}>
          {question.options.map((o, i) => {
            const a = ACCENTS[accentAt(i)];
            const r = pct.get(o.id);
            const selected = chosen.includes(o.id);
            const showBar = !!r && canSeeResults;
            return (
              <li key={o.id}>
                <button
                  type="button"
                  role={question.question_type === "single_choice" ? "radio" : "checkbox"}
                  aria-checked={selected}
                  disabled={!pickable}
                  onClick={() => toggle(o.id)}
                  className={cn(
                    "group relative flex min-h-14 w-full items-center gap-4 overflow-hidden rounded-pill border bg-paper px-6 text-left transition-[border-color,background-color,box-shadow] duration-200",
                    selected ? `${a.ring} shadow-lift` : "border-hairline",
                    pickable && !selected && "hover:border-muted/60",
                    !pickable && "cursor-default",
                  )}
                >
                  <span
                    aria-hidden="true"
                    className={cn("absolute inset-y-0 left-0 w-full origin-left transition-transform duration-700 ease-out", a.fill)}
                    style={{ transform: `scaleX(${showBar ? Math.max((r?.pct ?? 0) / 100, 0.005) : selected ? 0 : 0})` }}
                  />
                  {pickable && !showBar && selected && <span aria-hidden="true" className={cn("absolute inset-0", a.chip.split(" ")[0])} />}
                  <span className={cn("relative size-3.5 shrink-0 rounded-pill transition-transform", a.dot, selected && "scale-125")} />
                  <span className="relative flex-1 text-[1.05rem] font-medium text-ink">{o.label}</span>
                  {selected && answered && <span className="relative text-sm font-medium text-ink">Your answer</span>}
                  {showBar && (
                    <span className="relative min-w-14 text-right text-[1.05rem] font-semibold tabular-nums text-ink">
                      {formatNumber(r!.pct, 0)}%
                    </span>
                  )}
                </button>
              </li>
            );
          })}
        </ul>
      )}

      {question.question_type === "rating" && (
        <div>
          {(!canSeeResults || !results?.distribution) && (
            <div className="flex flex-wrap gap-3" role="radiogroup" aria-label={question.prompt}>
              {Array.from({ length: (question.numeric_max ?? 5) - (question.numeric_min ?? 1) + 1 }, (_, i) => (question.numeric_min ?? 1) + i).map((v, i) => {
                const a = ACCENTS[accentAt(i)];
                const on = value === String(v);
                return (
                  <button key={v} type="button" role="radio" aria-checked={on} disabled={!pickable} onClick={() => setValue(String(v))}
                    className={cn("grid size-14 place-items-center rounded-pill border text-lg font-semibold tabular-nums transition-colors",
                      on ? `${a.ring} ${a.chip}` : "border-hairline bg-paper text-ink hover:border-muted/60")}>
                    {v}
                  </button>
                );
              })}
            </div>
          )}
          {canSeeResults && results?.distribution && (
            <RatingColumns data={results.distribution} mine={mine?.value ?? null} />
          )}
        </div>
      )}

      {question.question_type === "numeric" && (
        <div>
          {pickable && (
            <div className="flex max-w-md items-center gap-3">
              <input
                type="number" inputMode="decimal" value={value} onChange={(e) => setValue(e.target.value)}
                step={question.integer_only ? 1 : "any"} min={question.numeric_min ?? undefined} max={question.numeric_max ?? undefined}
                aria-label="Your answer" placeholder="Type a number"
                className="h-14 flex-1 rounded-pill border border-hairline bg-paper px-6 text-lg tabular-nums focus:border-violet-deep focus:outline-none focus:ring-4 focus:ring-violet-base/25"
              />
              {(question.numeric_min !== null || question.numeric_max !== null) && (
                <span className="text-sm text-muted">{question.numeric_min ?? "any"} to {question.numeric_max ?? "any"}</span>
              )}
            </div>
          )}
          {answered && mine?.value !== null && <p className="mt-3 text-sm text-muted">Your answer: <span className="font-semibold text-ink tabular-nums">{mine?.value}</span></p>}
          {canSeeResults && results?.histogram && (
            <div className="mt-6 rounded-panel bg-wash p-6">
              <Histogram edges={results.histogram.bin_edges} counts={results.histogram.counts} accent="violet" />
              {results.numeric && (
                <dl className="mt-4 grid grid-cols-3 gap-4 text-sm">
                  {[["Mean", results.numeric.mean], ["Median", results.numeric.median], ["Middle half", null]].map(([k, v]) => (
                    <div key={k as string}>
                      <dt className="text-muted">{k}</dt>
                      <dd className="mt-0.5 text-lg font-semibold tabular-nums">
                        {k === "Middle half"
                          ? `${formatNumber(results.numeric?.q1, 1)} to ${formatNumber(results.numeric?.q3, 1)}`
                          : formatNumber(v as number, 1)}
                      </dd>
                    </div>
                  ))}
                </dl>
              )}
            </div>
          )}
        </div>
      )}

      {error && <div className="mt-4"><Notice tone="error">{error}</Notice></div>}

      {pickable && (
        <div className="mt-6 flex flex-wrap items-center gap-4">
          <Button size="lg" onClick={submit} disabled={!ready_to_submit || busy}>
            {busy ? "Sending" : answered ? "Update my answer" : "Submit answer"}
          </Button>
          {!token && configured && (
            <p className="text-sm text-muted">
              Answering as a guest. <Link href="/login" className="font-medium text-ink underline decoration-mint-base decoration-2 underline-offset-4">Sign in</Link> to count as a verified participant.
            </p>
          )}
        </div>
      )}

      {open && !answered && !canSeeResults && (
        <p className="mt-5 text-sm text-muted">Live results appear once you answer. That keeps early votes from steering later ones.</p>
      )}
      {closed && !results && !error && <p className="mt-5 text-sm text-muted">This question has closed.</p>}

      {canSeeResults && results && (
        <div className="mt-8 text-sm text-muted">
          <p>
            <span className="font-semibold tabular-nums text-ink">{formatNumber(n)}</span> {n === 1 ? "answer" : "answers"}
            {results.by_participant_type.account > 0 && (
              <> including <span className="tabular-nums">{formatNumber(results.by_participant_type.account)}</span> from signed-in participants</>
            )}
            {open ? ", updating live." : ". Final results."}
          </p>
          <details className="mt-3 max-w-2xl">
            <summary className="cursor-pointer font-medium text-ink">How far can you trust this?</summary>
            <ul className="mt-2 list-disc space-y-1.5 pl-5 leading-relaxed">
              {results.limitations.map((l) => <li key={l}>{l}</li>)}
              {results.notes?.map((l) => <li key={l}>{l}</li>)}
            </ul>
          </details>
        </div>
      )}
    </div>
  );
}
