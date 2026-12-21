import Link from "next/link";
import { api, type DatasetList } from "@/lib/api";
import { fetchToday, TodayQuestion } from "@/components/question/TodayHero";
import { HeroFiles } from "@/components/HeroFiles";
import { DatasetRow } from "@/components/datasets/DatasetRow";
import { GlyphBars, GlyphScatter, GlyphShelf } from "@/components/charts/charts";
import { EmptyState } from "@/components/ui/bits";
import { ButtonLink } from "@/components/ui/Button";
import { formatNumber } from "@/lib/utils";

export const dynamic = "force-dynamic";

async function latestDatasets(): Promise<DatasetList | null> {
  try {
    return await api<DatasetList>("/datasets?limit=5&sort=newest", { cache: "no-store" });
  } catch {
    return null;
  }
}

export default async function Home() {
  const [today, datasets] = await Promise.all([fetchToday(), latestDatasets()]);

  return (
    <>
      <section className="relative overflow-hidden">
        <div className="graph-paper pointer-events-none absolute inset-0" aria-hidden="true" />
        <div className="relative mx-auto grid max-w-6xl items-center gap-14 px-5 py-14 md:px-8 lg:grid-cols-[minmax(0,1fr)_minmax(0,480px)] lg:py-24">
          <TodayQuestion question={today.question} error={today.error} />
          <HeroFiles />
        </div>
      </section>

      <section className="mx-auto mt-10 max-w-6xl px-5 md:px-8">
        <div className="flex flex-wrap items-end justify-between gap-4 border-b border-hairline pb-5">
          <div>
            <h2 className="text-4xl">Fresh in the library</h2>
            <p className="mt-2 text-muted">Each file shows its subject by color, and stacks one sheet per version.</p>
          </div>
          <Link href="/datasets" className="font-medium text-ink underline decoration-mint-base decoration-2 underline-offset-4">
            {datasets ? `Browse all ${formatNumber(datasets.total)} datasets` : "Browse datasets"}
          </Link>
        </div>
        {datasets && datasets.items.length > 0 ? (
          <ul className="divide-y divide-hairline">{datasets.items.map((d) => <DatasetRow key={d.id} d={d} />)}</ul>
        ) : (
          <div className="mt-8">
            <EmptyState
              title={datasets ? "The shelves are empty" : "Can't load datasets"}
              action={datasets ? <ButtonLink href="/datasets/new">Add the first dataset</ButtonLink> : undefined}
            >
              {datasets ? "Be the first to share a dataset. Every upload keeps its source, license and version history." : "The data service isn't answering. Start the backend and refresh."}
            </EmptyState>
          </div>
        )}
      </section>

      <section className="mx-auto mt-28 grid max-w-6xl gap-x-14 gap-y-12 px-5 md:grid-cols-3 md:px-8">
        {[
          { glyph: <GlyphShelf />, title: "Find data you can trust", body: "Search by subject, size and license. Every dataset keeps its source, its methodology and every version it has ever had." },
          { glyph: <GlyphScatter />, title: "Analyze it in your browser", body: "Summaries, distributions and correlations, with the dataset version and method recorded so anyone can reproduce your result." },
          { glyph: <GlyphBars />, title: "Help build the next dataset", body: "Answer today's question, watch the chart fill in, and come back tomorrow to analyze what everyone said." },
        ].map((b) => (
          <div key={b.title} className="border-t-2 border-ink pt-6">
            {b.glyph}
            <h3 className="mt-5 text-2xl">{b.title}</h3>
            <p className="mt-3 leading-relaxed text-muted">{b.body}</p>
          </div>
        ))}
      </section>
    </>
  );
}
