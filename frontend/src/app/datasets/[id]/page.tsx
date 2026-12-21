import type { Metadata } from "next";
import { api, ApiError, type DatasetDetail, type VersionSummary } from "@/lib/api";
import { DatasetView } from "@/components/datasets/DatasetView";
import { OwnerFallback } from "@/components/datasets/OwnerFallback";

export const dynamic = "force-dynamic";

async function load(id: string): Promise<DatasetDetail | null> {
  try {
    return await api<DatasetDetail>(`/datasets/${id}`, { cache: "no-store" });
  } catch (e) {
    if (e instanceof ApiError && (e.status === 404 || e.status === 422)) return null;
    throw e;
  }
}

export async function generateMetadata({ params }: { params: Promise<{ id: string }> }): Promise<Metadata> {
  const d = await load((await params).id).catch(() => null);
  return { title: d?.title ?? "Dataset" };
}

export default async function DatasetPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const d = await load(id);
  // Not found for the public could still be a restricted dataset that belongs to the signed-in visitor.
  if (!d) return <OwnerFallback id={id} />;
  const versions = await api<VersionSummary[]>(`/datasets/${id}/versions`, { cache: "no-store" }).catch(() => []);
  return <DatasetView d={d} versions={versions} />;
}
