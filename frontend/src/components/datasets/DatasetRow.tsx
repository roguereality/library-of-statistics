import Link from "next/link";
import type { Dataset } from "@/lib/api";
import { FileObject } from "@/components/FileObject";
import { Chip } from "@/components/ui/bits";
import { formatNumber, subjectAccent, titleCase } from "@/lib/utils";

export function DatasetRow({ d }: { d: Dataset }) {
  const accent = subjectAccent(d.subject);
  return (
    <li>
      <Link
        href={`/datasets/${d.id}`}
        className="group/file -mx-4 grid grid-cols-[72px_1fr] items-center gap-x-5 gap-y-3 rounded-panel px-4 py-5 transition-colors duration-300 hover:bg-wash md:grid-cols-[72px_1fr_auto]"
      >
        <div className="grid h-[92px] place-items-center">
          <FileObject accent={accent} stack={d.current_version} size={56} label={d.dataset_type === "synthetic" ? "SIM" : "CSV"} />
        </div>
        <div className="min-w-0">
          <h3 className="line-clamp-2 text-[1.35rem] leading-snug">{d.title}</h3>
          {d.description && <p className="mt-1 line-clamp-2 max-w-2xl text-[0.95rem] leading-relaxed text-muted">{d.description}</p>}
          <div className="mt-3 flex flex-wrap gap-2">
            <Chip tone={accent}>{titleCase(d.subject)}</Chip>
            <Chip tone="plain">{titleCase(d.dataset_type)}</Chip>
            <Chip tone="plain">{d.license}</Chip>
          </div>
        </div>
        <dl className="col-span-2 flex gap-6 text-sm text-muted md:col-span-1 md:block md:text-right">
          <div><dt className="sr-only">Rows</dt><dd><span className="font-semibold tabular-nums text-ink">{formatNumber(d.n_rows)}</span> rows</dd></div>
          <div className="md:mt-1"><dt className="sr-only">Columns</dt><dd><span className="font-semibold tabular-nums text-ink">{d.n_columns}</span> columns</dd></div>
          <div className="md:mt-1"><dt className="sr-only">Versions</dt><dd>{d.current_version === 1 ? "1 version" : `${d.current_version} versions`}</dd></div>
        </dl>
      </Link>
    </li>
  );
}
