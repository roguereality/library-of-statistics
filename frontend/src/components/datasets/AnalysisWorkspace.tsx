"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import { api, type AnalysisRecord, type DatasetDetail } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { Button } from "@/components/ui/Button";
import { Chip, Label, Notice, Select, Skeleton } from "@/components/ui/bits";
import { Heatmap, HBars, Histogram } from "@/components/charts/charts";
import { cn, formatNumber } from "@/lib/utils";

type Tab = "summary" | "distribution" | "relationships" | "missing";
const TABS: { id: Tab; label: string }[] = [
  { id: "summary", label: "Summary" },
  { id: "distribution", label: "Distribution" },
  { id: "relationships", label: "Relationships" },
  { id: "missing", label: "Missing data" },
];

type Rec = AnalysisRecord<any>; // eslint-disable-line @typescript-eslint/no-explicit-any

export function AnalysisWorkspace({ datasetId }: { datasetId: string }) {
  const { ready, token } = useAuth();
  const [ds, setDs] = useState<DatasetDetail | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [version, setVersion] = useState<number | null>(null);
  const [tab, setTab] = useState<Tab>("summary");
  const [column, setColumn] = useState("");
  const [method, setMethod] = useState("pearson");
  const [rec, setRec] = useState<Rec | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState<string | null>(null);

  useEffect(() => {
    if (!ready) return;
    api<DatasetDetail>(`/datasets/${datasetId}`, { token, cache: "no-store" })
      .then((d) => {
        setDs(d);
        setVersion(d.current_version);
        setColumn(d.latest_version?.variables[0]?.name ?? "");
      })
      .catch((e: Error) => setLoadError(e.message));
  }, [ready, token, datasetId]);

  const vars = ds?.latest_version?.variables ?? [];
  const selected = vars.find((v) => v.name === column);
  const numericCols = vars.filter((v) => v.dtype === "integer" || v.dtype === "float");

  const request = useMemo(() => {
    const base = { dataset_id: datasetId, version };
    switch (tab) {
      case "summary": return { path: "describe", body: base };
      case "missing": return { path: "missing", body: base };
      case "relationships": return { path: "correlation", body: { ...base, method } };
      case "distribution":
        if (!selected) return null;
        return selected.dtype === "integer" || selected.dtype === "float"
          ? { path: "histogram", body: { ...base, column } }
          : { path: "frequency", body: { ...base, column, top_n: 15 } };
    }
  }, [tab, datasetId, version, method, column, selected]);

  const run = useCallback(async (save = false) => {
    if (!request || version === null) return;
    setBusy(true);
    setError(null);
    try {
      const r = await api<Rec>(`/analytics/${request.path}`, { method: "POST", json: { ...request.body, save }, token });
      setRec(r);
      setSaved(save ? r.analysis_id : null);
    } catch (e) {
      setRec(null);
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }, [request, version, token]);

  useEffect(() => { if (ds) run(false); }, [ds, run]);

  if (loadError) return <Notice tone="error">{loadError}</Notice>;
  if (!ds) return <Skeleton className="h-96" />;

  return (
    <div>
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div role="tablist" aria-label="Kind of analysis" className="inline-flex flex-wrap gap-1 rounded-pill bg-wash p-1">
          {TABS.map((t) => (
            <button key={t.id} role="tab" aria-selected={tab === t.id} onClick={() => { setTab(t.id); setRec(null); }}
              className={cn("rounded-pill px-5 py-2.5 text-sm font-medium transition-colors", tab === t.id ? "bg-paper text-ink shadow-lift" : "text-muted hover:text-ink")}>
              {t.label}
            </button>
          ))}
        </div>
        {ds.current_version > 1 && (
          <div className="w-52">
            <Label htmlFor="version">Dataset version</Label>
            <Select id="version" value={version ?? ""} onChange={(e) => { setVersion(Number(e.target.value)); setRec(null); }}>
              {Array.from({ length: ds.current_version }, (_, i) => ds.current_version - i).map((n) => (
                <option key={n} value={n}>Version {n}{n === ds.current_version ? " (current)" : ""}</option>
              ))}
            </Select>
          </div>
        )}
      </div>

      <div className="mt-8 flex flex-wrap items-end gap-4">
        {tab === "distribution" && (
          <div className="w-72">
            <Label htmlFor="column">Column</Label>
            <Select id="column" value={column} onChange={(e) => { setColumn(e.target.value); setRec(null); }}>
              {vars.map((v) => <option key={v.name} value={v.name}>{v.name}</option>)}
            </Select>
          </div>
        )}
        {tab === "relationships" && (
          <div className="w-full max-w-sm">
            <Label htmlFor="method">Method</Label>
            <Select id="method" value={method} onChange={(e) => { setMethod(e.target.value); setRec(null); }}>
              <option value="pearson">Pearson (straight-line relationships)</option>
              <option value="spearman">Spearman (rank-based)</option>
              <option value="kendall">Kendall (rank-based, small samples)</option>
            </Select>
          </div>
        )}
      </div>

      <div className="mt-8 min-h-72 rounded-panel border border-hairline p-6 md:p-8" aria-live="polite">
        {error && <Notice tone="error">{error}</Notice>}
        {busy && !rec && <Skeleton className="h-60" />}
        {rec && tab === "summary" && <Summary rec={rec} />}
        {rec && tab === "distribution" && <Distribution rec={rec} />}
        {rec && tab === "relationships" && <Relationships rec={rec} numericCount={numericCols.length} />}
        {rec && tab === "missing" && <Missing rec={rec} />}
      </div>

      {rec && (
        <section className="mt-6 rounded-panel bg-wash p-6 text-sm text-muted">
          <h2 className="font-display text-xl text-ink">How to reproduce this</h2>
          <p className="mt-2 leading-relaxed">
            Method <strong className="text-ink">{rec.method}</strong> on version <strong className="tabular-nums text-ink">{rec.dataset.version}</strong> of this dataset
            (fingerprint <span className="tabular-nums">{rec.dataset.sha256.slice(0, 12)}</span>), using pandas {rec.environment.pandas}, NumPy {rec.environment.numpy} and SciPy {rec.environment.scipy}.
          </p>
          <div className="mt-4 flex flex-wrap items-center gap-3">
            {token ? (
              saved ? <Chip tone="mint">Saved to your account</Chip> : <Button variant="secondary" size="sm" onClick={() => run(true)} disabled={busy}>Save this analysis</Button>
            ) : (
              <span><Link href="/login" className="font-medium text-ink underline decoration-mint-base decoration-2 underline-offset-4">Sign in</Link> to save analyses.</span>
            )}
          </div>
        </section>
      )}
    </div>
  );
}

/* ------------------------------------------------------------------ */

function Summary({ rec }: { rec: Rec }) {
  const cols = Object.entries(rec.result.columns as Record<string, any>); // eslint-disable-line @typescript-eslint/no-explicit-any
  const numeric = cols.filter(([, c]) => c.kind === "numeric" && c.count > 0);
  const other = cols.filter(([, c]) => c.kind !== "numeric" || c.count === 0);
  const th = "whitespace-nowrap px-4 py-3 font-medium text-right first:text-left";
  const td = "whitespace-nowrap px-4 py-3 text-right tabular-nums first:text-left";
  return (
    <div className="space-y-10">
      {numeric.length > 0 && (
        <div>
          <h2 className="text-2xl">Numeric columns</h2>
          <div className="mt-4 overflow-x-auto rounded-control border border-hairline">
            <table className="w-full text-sm">
              <thead className="bg-wash text-muted"><tr>
                {["Column", "Count", "Missing", "Mean", "Median", "Std dev", "Min", "Q1", "Q3", "Max"].map((h) => <th key={h} className={th}>{h}</th>)}
              </tr></thead>
              <tbody className="divide-y divide-hairline">
                {numeric.map(([name, c]) => (
                  <tr key={name}>
                    <td className={cn(td, "font-medium")}>{name}</td>
                    <td className={td}>{formatNumber(c.count)}</td><td className={td}>{formatNumber(c.missing)}</td>
                    <td className={td}>{formatNumber(c.mean, 2)}</td><td className={td}>{formatNumber(c.median, 2)}</td>
                    <td className={td}>{formatNumber(c.std, 2)}</td><td className={td}>{formatNumber(c.min, 2)}</td>
                    <td className={td}>{formatNumber(c.q1, 2)}</td><td className={td}>{formatNumber(c.q3, 2)}</td><td className={td}>{formatNumber(c.max, 2)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
      {other.length > 0 && (
        <div>
          <h2 className="text-2xl">Categories and text</h2>
          <div className="mt-4 overflow-x-auto rounded-control border border-hairline">
            <table className="w-full text-sm">
              <thead className="bg-wash text-muted"><tr>{["Column", "Count", "Missing", "Distinct values", "Most common", "Times seen"].map((h) => <th key={h} className={th}>{h}</th>)}</tr></thead>
              <tbody className="divide-y divide-hairline">
                {other.map(([name, c]) => (
                  <tr key={name}>
                    <td className={cn(td, "font-medium")}>{name}</td><td className={td}>{formatNumber(c.count)}</td><td className={td}>{formatNumber(c.missing)}</td>
                    <td className={td}>{formatNumber(c.unique)}</td><td className={td}>{c.top ?? "n/a"}</td><td className={td}>{formatNumber(c.top_frequency)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
      <ul className="list-disc space-y-1 pl-5 text-sm text-muted">{(rec.result.notes as string[]).map((n) => <li key={n}>{n}</li>)}</ul>
    </div>
  );
}

function Distribution({ rec }: { rec: Rec }) {
  const r = rec.result;
  if (rec.method === "histogram") {
    return (
      <div>
        <h2 className="text-2xl">{r.column}</h2>
        <p className="mt-1 text-muted">{formatNumber(r.n)} values in {r.counts.length} bins. Hover a bar for its range and count.</p>
        <div className="mt-6"><Histogram edges={r.bin_edges} counts={r.counts} accent="violet" height={260} /></div>
      </div>
    );
  }
  return (
    <div>
      <h2 className="text-2xl">{r.column}</h2>
      <p className="mt-1 text-muted">{formatNumber(r.unique)} distinct values across {formatNumber(r.total)} rows. Showing the {r.shown} most common.</p>
      <div className="mt-6">
        <HBars rows={r.values.map((v: any) => ({ label: v.value === null ? "(missing)" : String(v.value), value: v.proportion * 100, note: `${formatNumber(v.count)} (${formatNumber(v.proportion * 100, 1)}%)` }))} /> {/* eslint-disable-line @typescript-eslint/no-explicit-any */}
      </div>
      {r.other_count > 0 && <p className="mt-4 text-sm text-muted">Another {formatNumber(r.other_count)} rows have less common values.</p>}
    </div>
  );
}

function Relationships({ rec, numericCount }: { rec: Rec; numericCount: number }) {
  const r = rec.result;
  return (
    <div>
      <h2 className="text-2xl">How {numericCount} numeric columns move together</h2>
      <p className="mt-1 max-w-2xl text-muted">Violet means the columns rise together, coral means one rises as the other falls. Hover a square for the exact value, p-value and number of rows used.</p>
      <div className="mt-6"><Heatmap columns={r.columns} r={r.r} p={r.p_values} n={r.n_pairs} /></div>
      <ul className="mt-6 list-disc space-y-1 pl-5 text-sm text-muted">{(r.notes as string[]).map((n) => <li key={n}>{n}</li>)}</ul>
    </div>
  );
}

function Missing({ rec }: { rec: Rec }) {
  const r = rec.result;
  const rows = (Object.entries(r.columns) as [string, { missing: number; percent: number }][])
    .sort((a, b) => b[1].percent - a[1].percent)
    .map(([name, c]) => ({ label: name, value: c.percent, note: `${formatNumber(c.missing)} (${formatNumber(c.percent, 1)}%)` }));
  return (
    <div>
      <h2 className="text-2xl">Missing values</h2>
      <p className="mt-1 text-muted">
        <span className="font-semibold tabular-nums text-ink">{formatNumber(r.complete_rows)}</span> of {formatNumber(r.n_rows)} rows are complete.
        {" "}{formatNumber(r.rows_with_any_missing)} have at least one gap.
      </p>
      <div className="mt-6"><HBars rows={rows} /></div>
    </div>
  );
}
