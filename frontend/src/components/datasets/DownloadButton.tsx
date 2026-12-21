"use client";

import { useState } from "react";
import { API_URL } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { Button } from "@/components/ui/Button";

/** Fetches with the login token so owners can download restricted data too. */
export function DownloadButton({ datasetId, version }: { datasetId: string; version: number }) {
  const { token } = useAuth();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function download() {
    setBusy(true);
    setError(null);
    try {
      const res = await fetch(`${API_URL}/datasets/${datasetId}/versions/${version}/download`, {
        headers: token ? { Authorization: `Bearer ${token}` } : undefined,
      });
      if (!res.ok) throw new Error("The download failed.");
      const name = /filename="([^"]+)"/.exec(res.headers.get("content-disposition") ?? "")?.[1] ?? "dataset.csv";
      const url = URL.createObjectURL(await res.blob());
      const a = Object.assign(document.createElement("a"), { href: url, download: name });
      a.click();
      URL.revokeObjectURL(url);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div>
      <Button variant="secondary" size="lg" className="w-full" onClick={download} disabled={busy}>
        {busy ? "Preparing file" : "Download CSV"}
      </Button>
      {error && <p role="alert" className="mt-2 text-sm text-coral-deep">{error}</p>}
    </div>
  );
}
