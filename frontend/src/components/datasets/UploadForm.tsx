"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useRef, useState, type ReactNode } from "react";
import { api, type DatasetDetail } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { Button } from "@/components/ui/Button";
import { Input, Label, Notice, Select, Textarea } from "@/components/ui/bits";
import { FileObject } from "@/components/FileObject";
import { DATASET_TYPES, LICENSES, SUBJECTS, VISIBILITIES } from "@/lib/constants";
import { formatBytes, subjectAccent, titleCase } from "@/lib/utils";

const MAX_BYTES = 25 * 1024 * 1024;

function parseHeader(text: string): string[] {
  const line = text.split(/\r?\n/, 1)[0] ?? "";
  const delim = [",", ";", "\t", "|"].map((d) => [d, line.split(d).length] as const).sort((a, b) => b[1] - a[1])[0][0];
  const out: string[] = [];
  let cur = "", quoted = false;
  for (const ch of line.replace(/^\uFEFF/, "")) {
    if (ch === '"') quoted = !quoted;
    else if (ch === delim && !quoted) { out.push(cur.trim()); cur = ""; }
    else cur += ch;
  }
  out.push(cur.trim());
  return out.filter(Boolean).slice(0, 60);
}

function Group({ title, hint, children }: { title: string; hint?: string; children: ReactNode }) {
  return (
    <fieldset className="border-t border-hairline pt-8">
      <legend className="float-left mb-6 w-full font-display text-2xl">{title}</legend>
      {hint && <p className="clear-both -mt-3 mb-6 max-w-xl text-sm text-muted">{hint}</p>}
      <div className="clear-both space-y-5">{children}</div>
    </fieldset>
  );
}

export function UploadForm() {
  const router = useRouter();
  const { ready, token, configured } = useAuth();
  const input = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [columns, setColumns] = useState<string[]>([]);
  const [descriptions, setDescriptions] = useState<Record<string, string>>({});
  const [subject, setSubject] = useState("other");
  const [dragging, setDragging] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function pick(f: File | undefined | null) {
    if (!f) return;
    setError(null);
    if (f.size > MAX_BYTES) { setError(`That file is ${formatBytes(f.size)}. The limit is 25 MB.`); return; }
    setFile(f);
    setColumns(parseHeader(await f.slice(0, 65536).text()));
  }

  async function submit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!file) { setError("Choose a CSV file first."); return; }
    const fd = new FormData(e.currentTarget);
    fd.set("file", file);
    const filled = Object.fromEntries(Object.entries(descriptions).filter(([, v]) => v.trim()));
    if (Object.keys(filled).length) fd.set("variable_descriptions", JSON.stringify(filled));
    for (const [k, v] of [...fd.entries()]) if (typeof v === "string" && v === "") fd.delete(k);
    setBusy(true);
    setError(null);
    try {
      const d = await api<DatasetDetail>("/datasets", { method: "POST", form: fd, token });
      router.push(`/datasets/${d.id}`);
    } catch (err) {
      setError((err as Error).message);
      setBusy(false);
    }
  }

  if (ready && !token) {
    return (
      <Notice>
        {configured ? <>You need an account to add a dataset. <Link href="/login" className="font-semibold underline">Sign in or create one</Link>.</> : "Sign-in isn't configured on this site yet, so uploads are switched off."}
      </Notice>
    );
  }

  return (
    <form onSubmit={submit} className="space-y-10">
      <div
        onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => { e.preventDefault(); setDragging(false); pick(e.dataTransfer.files[0]); }}
        className={`group/file relative grid place-items-center rounded-panel border-2 border-dashed px-6 py-14 text-center transition-colors duration-300 ${dragging ? "border-violet-deep bg-violet-tint/60" : "border-hairline bg-wash/60 hover:border-muted/50"}`}
      >
        <FileObject accent={subjectAccent(subject)} size={104} active={dragging} label={file ? "CSV" : "CSV"} />
        {file ? (
          <p className="mt-6 text-lg font-medium">{file.name} <span className="font-normal text-muted">({formatBytes(file.size)})</span></p>
        ) : (
          <p className="mt-6 text-lg font-medium">Drop a CSV file here</p>
        )}
        <p className="mt-1 text-sm text-muted">UTF-8 text, a header row, up to 25 MB. Comma, semicolon, tab or pipe separated.</p>
        <Button type="button" variant="secondary" className="mt-6" onClick={() => input.current?.click()}>
          {file ? "Choose a different file" : "Choose a file"}
        </Button>
        <input ref={input} type="file" accept=".csv,.tsv,text/csv,text/plain" className="sr-only" onChange={(e) => pick(e.target.files?.[0])} aria-label="CSV file" />
      </div>

      <Group title="About the dataset">
        <div><Label htmlFor="title">Title</Label><Input id="title" name="title" required maxLength={200} placeholder="Roller coaster speeds, 2000 to 2024" /></div>
        <div><Label htmlFor="description" hint="What is in it and why it might be useful">Description</Label><Textarea id="description" name="description" maxLength={10000} /></div>
        <div className="grid gap-5 sm:grid-cols-2">
          <div>
            <Label htmlFor="subject">Subject</Label>
            <Select id="subject" name="subject" value={subject} onChange={(e) => setSubject(e.target.value)}>
              {SUBJECTS.map((s) => <option key={s} value={s}>{titleCase(s)}</option>)}
            </Select>
          </div>
          <div>
            <Label htmlFor="dataset_type">Kind of dataset</Label>
            <Select id="dataset_type" name="dataset_type" defaultValue="research">
              {DATASET_TYPES.map((s) => <option key={s} value={s}>{titleCase(s)}</option>)}
            </Select>
          </div>
        </div>
      </Group>

      <Group title="Where it came from" hint="Other researchers need this to judge whether they can trust and reuse the data.">
        <div><Label htmlFor="source">Original source</Label><Input id="source" name="source" maxLength={500} placeholder="Agency, paper, survey or website" /></div>
        <div><Label htmlFor="methodology" hint="How the data was gathered">Methodology</Label><Textarea id="methodology" name="methodology" maxLength={10000} /></div>
        <div className="max-w-xs"><Label htmlFor="collection_date">Collection date</Label><Input id="collection_date" name="collection_date" type="date" /></div>
      </Group>

      {columns.length > 0 && (
        <Group title="What each column means" hint="Optional, but descriptions are what make a dataset reusable. You can leave any blank.">
          <div className="space-y-3">
            {columns.map((c) => (
              <div key={c} className="grid items-center gap-2 sm:grid-cols-[minmax(8rem,14rem)_1fr] sm:gap-4">
                <label htmlFor={`col-${c}`} className="truncate text-sm font-medium" title={c}>{c}</label>
                <Input id={`col-${c}`} value={descriptions[c] ?? ""} onChange={(e) => setDescriptions((d) => ({ ...d, [c]: e.target.value }))} placeholder="Units, meaning, or how it was measured" className="h-11" />
              </div>
            ))}
          </div>
        </Group>
      )}

      <Group title="Sharing">
        <div>
          <Label htmlFor="license">License</Label>
          <Select id="license" name="license" defaultValue="CC-BY-4.0">
            {LICENSES.map((l) => <option key={l.value} value={l.value}>{l.label}</option>)}
          </Select>
          <p className="mt-2 text-sm text-muted">Only upload data you have the right to share under this license.</p>
        </div>
        <div>
          <Label htmlFor="visibility">Who can see it</Label>
          <Select id="visibility" name="visibility" defaultValue="public">
            {VISIBILITIES.map((v) => <option key={v.value} value={v.value}>{v.label}</option>)}
          </Select>
        </div>
      </Group>

      {error && <Notice tone="error">{error}</Notice>}
      <div className="flex items-center gap-4">
        <Button type="submit" size="lg" disabled={busy || !file}>{busy ? "Uploading" : "Publish dataset"}</Button>
        <Link href="/datasets" className="text-sm text-muted hover:text-ink">Cancel</Link>
      </div>
    </form>
  );
}
