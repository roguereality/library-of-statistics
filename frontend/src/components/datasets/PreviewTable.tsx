"use client";

import { useEffect, useState } from "react";
import { api, type Preview } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { Button } from "@/components/ui/Button";
import { Notice, Skeleton } from "@/components/ui/bits";
import { formatNumber } from "@/lib/utils";

export function PreviewTable({ datasetId, version }: { datasetId: string; version: number }) {
  const { ready, token } = useAuth();
  const [rows, setRows] = useState(10);
  const [data, setData] = useState<Preview | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!ready) return;
    setError(null);
    api<Preview>(`/datasets/${datasetId}/versions/${version}/preview?rows=${rows}`, { token, cache: "no-store" })
      .then(setData)
      .catch((e: Error) => setError(e.message));
  }, [ready, token, datasetId, version, rows]);

  if (error) return <Notice tone="error">{error}</Notice>;
  if (!data) return <Skeleton className="h-64" />;

  return (
    <div>
      <div className="max-h-[28rem] overflow-auto rounded-control border border-hairline">
        <table className="w-full text-left text-sm">
          <thead className="sticky top-0 bg-wash text-muted">
            <tr>{data.columns.map((c, j) => <th key={c} className={"whitespace-nowrap px-4 py-3 font-medium " + (typeof data.rows.find((r) => r[j] !== null)?.[j] === "number" ? "text-right" : "")}>{c}</th>)}</tr>
          </thead>
          <tbody className="divide-y divide-hairline">
            {data.rows.map((r, i) => (
              <tr key={i} className="hover:bg-wash/60">
                {r.map((cell, j) => (
                  <td key={j} className={"whitespace-nowrap px-4 py-2.5 tabular-nums " + (cell === null ? "text-muted/50" : typeof cell === "number" ? "text-right" : "")}>
                    {cell === null ? "missing" : String(cell)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="mt-4 flex items-center justify-between text-sm text-muted">
        <span>Showing {formatNumber(data.shown_rows)} of {formatNumber(data.total_rows)} rows</span>
        {data.shown_rows < data.total_rows && rows < 100 && (
          <Button variant="quiet" size="sm" onClick={() => setRows(100)}>Show 100 rows</Button>
        )}
      </div>
    </div>
  );
}
