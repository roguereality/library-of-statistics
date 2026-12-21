import { Suspense } from "react";
import Link from "next/link";
import type { Metadata } from "next";
import { api, ApiError, type DatasetList } from "@/lib/api";
import { DatasetFilters } from "@/components/datasets/DatasetFilters";
import { DatasetRow } from "@/components/datasets/DatasetRow";
import { EmptyState, Notice } from "@/components/ui/bits";
import { ButtonLink, buttonClass } from "@/components/ui/Button";
import { formatNumber } from "@/lib/utils";

export const metadata: Metadata = { title: "Datasets" };
export const dynamic = "force-dynamic";

const PAGE = 12;

export default async function DatasetsPage({ searchParams }: { searchParams: Promise<Record<string, string | undefined>> }) {
  const sp = await searchParams;
  const page = Math.max(1, Number(sp.page) || 1);
  const qs = new URLSearchParams({ limit: String(PAGE), offset: String((page - 1) * PAGE) });
  for (const k of ["q", "subject", "dataset_type", "license", "min_rows", "max_rows", "sort"]) if (sp[k]) qs.set(k, sp[k]!);

  let data: DatasetList | null = null;
  let error: string | null = null;
  try {
    data = await api<DatasetList>(`/datasets?${qs}`, { cache: "no-store" });
  } catch (e) {
    error = e instanceof ApiError ? e.message : "Something went wrong loading datasets.";
  }

  const link = (p: number) => {
    const n = new URLSearchParams(Object.entries(sp).filter(([, v]) => v) as [string, string][]);
    n.set("page", String(p));
    return `/datasets?${n}`;
  };
  const pages = data ? Math.ceil(data.total / PAGE) : 0;

  return (
    <div className="mx-auto max-w-6xl px-5 py-14 md:px-8">
      <div className="flex flex-wrap items-end justify-between gap-5">
        <div>
          <h1 className="text-5xl">Datasets</h1>
          <p className="mt-3 max-w-xl text-lg text-muted">Open data with its source, license and full version history attached.</p>
        </div>
        <ButtonLink href="/datasets/new">Add a dataset</ButtonLink>
      </div>

      <div className="mt-12 grid gap-12 lg:grid-cols-[260px_1fr]">
        <aside aria-label="Filters" className="lg:sticky lg:top-8 lg:self-start">
          <Suspense><DatasetFilters /></Suspense>
        </aside>

        <section aria-live="polite">
          {error && <Notice tone="error">{error}</Notice>}
          {data && (
            <>
              <p className="border-b border-hairline pb-4 text-sm text-muted">
                <span className="font-semibold tabular-nums text-ink">{formatNumber(data.total)}</span> {data.total === 1 ? "dataset" : "datasets"}
              </p>
              {data.items.length > 0 ? (
                <ul className="divide-y divide-hairline">{data.items.map((d) => <DatasetRow key={d.id} d={d} />)}</ul>
              ) : (
                <div className="mt-8">
                  <EmptyState title="Nothing matches yet" action={<ButtonLink href="/datasets" variant="secondary">Clear filters</ButtonLink>}>
                    Try fewer filters or a shorter search. Or add the dataset you were hoping to find.
                  </EmptyState>
                </div>
              )}
              {pages > 1 && (
                <nav aria-label="Pages" className="mt-8 flex items-center justify-between">
                  {page > 1 ? <Link href={link(page - 1)} className={buttonClass("secondary", "sm")}>Previous</Link> : <span />}
                  <span className="text-sm tabular-nums text-muted">Page {page} of {pages}</span>
                  {page < pages ? <Link href={link(page + 1)} className={buttonClass("secondary", "sm")}>Next</Link> : <span />}
                </nav>
              )}
            </>
          )}
        </section>
      </div>
    </div>
  );
}
