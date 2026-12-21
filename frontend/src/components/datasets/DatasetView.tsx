import type { ReactNode } from "react";
import type { DatasetDetail, VersionSummary } from "@/lib/api";
import { FileObject } from "@/components/FileObject";
import { Chip } from "@/components/ui/bits";
import { ButtonLink } from "@/components/ui/Button";
import { DownloadButton } from "./DownloadButton";
import { PreviewTable } from "./PreviewTable";
import { ACCENTS, cn, formatBytes, formatDate, formatNumber, subjectAccent, titleCase } from "@/lib/utils";

const DTYPE_TONE = { integer: "sky", float: "violet", boolean: "lemon", text: "mint" } as const;

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="mt-16">
      <h2 className="border-b border-hairline pb-3 text-3xl">{title}</h2>
      <div className="mt-6">{children}</div>
    </section>
  );
}

export function DatasetView({ d, versions = [] }: { d: DatasetDetail; versions?: VersionSummary[] }) {
  const accent = subjectAccent(d.subject);
  const v = d.latest_version;
  const facts: [string, string][] = [
    ["Rows", formatNumber(d.n_rows)],
    ["Columns", String(d.n_columns)],
    ["Versions", String(d.current_version)],
    ["File size", v ? formatBytes(v.size_bytes) : "n/a"],
  ];

  return (
    <div className="mx-auto max-w-6xl px-5 py-14 md:px-8">
      <div className="group/file grid gap-10 md:grid-cols-[auto_1fr_auto] md:items-center">
        <div className="grid place-items-center rounded-panel bg-wash px-12 py-10">
          <FileObject accent={accent} stack={d.current_version} size={112} label={d.dataset_type === "synthetic" ? "SIM" : "CSV"} />
        </div>
        <div className="min-w-0">
          <div className="flex flex-wrap gap-2">
            <Chip tone={accent}>{titleCase(d.subject)}</Chip>
            <Chip tone="plain">{titleCase(d.dataset_type)}</Chip>
            <Chip tone="plain">{d.license}</Chip>
            {d.visibility !== "public" && <Chip tone="lemon">{titleCase(d.visibility)}</Chip>}
          </div>
          <h1 className="mt-4 text-4xl leading-tight md:text-5xl">{d.title}</h1>
          {d.description && <p className="mt-4 max-w-2xl text-lg leading-relaxed text-muted">{d.description}</p>}
        </div>
        <div className="flex flex-col gap-3 md:items-stretch">
          <ButtonLink href={`/datasets/${d.id}/analyze`} size="lg">Analyze this dataset</ButtonLink>
          {v && <DownloadButton datasetId={d.id} version={v.version_number} />}
        </div>
      </div>

      <dl className="mt-12 grid grid-cols-2 divide-hairline rounded-panel border border-hairline md:grid-cols-4 md:divide-x">
        {facts.map(([k, val]) => (
          <div key={k} className="px-6 py-5">
            <dt className="text-sm text-muted">{k}</dt>
            <dd className="mt-1 font-display text-3xl tabular-nums">{val}</dd>
          </div>
        ))}
      </dl>

      <div className="grid gap-x-16 lg:grid-cols-[1fr_320px]">
        <div className="min-w-0">
          {v && (
            <Section title="Variables">
              <div className="overflow-x-auto rounded-control border border-hairline">
                <table className="w-full min-w-[32rem] text-left text-sm">
                  <thead className="bg-wash text-muted">
                    <tr><th className="px-4 py-3 font-medium">Column</th><th className="px-4 py-3 font-medium">Type</th><th className="px-4 py-3 font-medium">What it means</th></tr>
                  </thead>
                  <tbody className="divide-y divide-hairline">
                    {v.variables.map((x) => (
                      <tr key={x.name}>
                        <td className="px-4 py-3 font-medium">{x.name}</td>
                        <td className="px-4 py-3"><Chip tone={DTYPE_TONE[x.dtype]}>{x.dtype}</Chip></td>
                        <td className="px-4 py-3 text-muted">{x.description || <span className="text-muted/60">No description yet</span>}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Section>
          )}

          {v && <Section title="Preview"><PreviewTable datasetId={d.id} version={v.version_number} /></Section>}
        </div>

        <aside className="min-w-0">
          <Section title="About the data">
            <dl className="space-y-5 text-[0.95rem] leading-relaxed">
              {[["Source", d.source], ["How it was collected", d.methodology], ["Collected", formatDate(d.collection_date)], ["License", d.license]].map(([k, val]) =>
                val ? (
                  <div key={k}>
                    <dt className="font-medium">{k}</dt>
                    <dd className="mt-1 text-muted">{val}</dd>
                  </div>
                ) : null,
              )}
            </dl>
          </Section>
        </aside>
      </div>

      {v && d.current_version > 0 && (
        <Section title="Version history">
          <p className="mb-6 max-w-2xl text-muted">Analyses always record which version they used, so results stay reproducible even after the data changes.</p>
          <ol className="relative space-y-7 border-l-2 border-hairline pl-8">
            {(versions.length ? versions : [v]).map((x, i) => (
              <li key={x.id} className="relative">
                <span className={cn("absolute -left-[41px] top-1 size-4 rounded-pill border-4 border-paper", i === 0 ? ACCENTS.mint.dot : "bg-hairline")} />
                <p className="font-medium">Version {x.version_number}{i === 0 && <span className="ml-2 text-sm font-normal text-mint-deep">current</span>}</p>
                <p className="mt-1 text-sm leading-relaxed text-muted">{x.change_note}</p>
                <p className="mt-1 text-xs tabular-nums text-muted">
                  {formatNumber(x.n_rows)} rows, {x.n_columns} columns, {formatBytes(x.size_bytes)}. Added {formatDate(x.created_at)}. Fingerprint {x.sha256.slice(0, 12)}.
                </p>
              </li>
            ))}
          </ol>
        </Section>
      )}
    </div>
  );
}
