import type { Metadata } from "next";
import Link from "next/link";
import { AnalysisWorkspace } from "@/components/datasets/AnalysisWorkspace";

export const metadata: Metadata = { title: "Analyze" };

export default async function AnalyzePage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return (
    <div className="mx-auto max-w-6xl px-5 py-14 md:px-8">
      <Link href={`/datasets/${id}`} className="text-sm font-medium text-muted hover:text-ink">Back to the dataset</Link>
      <h1 className="mt-4 text-5xl">Analyze</h1>
      <p className="mt-3 mb-10 max-w-xl text-lg text-muted">Every result records the dataset version and the method, so you can cite it and anyone can check it.</p>
      <AnalysisWorkspace datasetId={id} />
    </div>
  );
}
