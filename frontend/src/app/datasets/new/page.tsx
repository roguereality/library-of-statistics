import type { Metadata } from "next";
import { UploadForm } from "@/components/datasets/UploadForm";

export const metadata: Metadata = { title: "Add a dataset" };

export default function NewDatasetPage() {
  return (
    <div className="mx-auto max-w-3xl px-5 py-14 md:px-8">
      <h1 className="text-5xl">Add a dataset</h1>
      <p className="mt-3 mb-12 max-w-xl text-lg text-muted">Share a CSV with its source and license. Later updates become new versions, and the old ones stay available.</p>
      <UploadForm />
    </div>
  );
}
