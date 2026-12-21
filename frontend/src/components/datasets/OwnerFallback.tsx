"use client";

import { useEffect, useState } from "react";
import { api, type DatasetDetail, type VersionSummary } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { DatasetView } from "./DatasetView";
import { EmptyState, Skeleton } from "@/components/ui/bits";
import { ButtonLink } from "@/components/ui/Button";

export function OwnerFallback({ id }: { id: string }) {
  const { ready, token } = useAuth();
  const [d, setD] = useState<DatasetDetail | null>(null);
  const [versions, setVersions] = useState<VersionSummary[]>([]);
  const [done, setDone] = useState(false);

  useEffect(() => {
    if (!ready) return;
    if (!token) { setDone(true); return; }
    api<DatasetDetail>(`/datasets/${id}`, { token, cache: "no-store" })
      .then(async (x) => { setVersions(await api<VersionSummary[]>(`/datasets/${id}/versions`, { token, cache: "no-store" }).catch(() => [])); setD(x); })
      .catch(() => {}).finally(() => setDone(true));
  }, [ready, token, id]);

  if (d) return <DatasetView d={d} versions={versions} />;
  if (!done) return <div className="mx-auto max-w-6xl px-5 py-14 md:px-8"><Skeleton className="h-72" /></div>;
  return (
    <div className="mx-auto max-w-3xl px-5 py-20">
      <EmptyState title="We can't find that dataset" action={<ButtonLink href="/datasets">Browse datasets</ButtonLink>}>
        It may have been removed, or it may be private. If it's yours, sign in to see it.
      </EmptyState>
    </div>
  );
}
