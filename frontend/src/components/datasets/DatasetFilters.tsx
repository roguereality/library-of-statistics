"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { Input, Select, Label } from "@/components/ui/bits";
import { Button } from "@/components/ui/Button";
import { DATASET_TYPES, LICENSES, SORTS, SUBJECTS } from "@/lib/constants";
import { titleCase } from "@/lib/utils";

export function DatasetFilters() {
  const router = useRouter();
  const params = useSearchParams();
  const [q, setQ] = useState(params.get("q") ?? "");
  const first = useRef(true);

  function update(next: Record<string, string>) {
    const p = new URLSearchParams(params.toString());
    Object.entries(next).forEach(([k, v]) => (v ? p.set(k, v) : p.delete(k)));
    p.delete("page");
    router.replace(`/datasets?${p.toString()}`, { scroll: false });
  }

  useEffect(() => {
    if (first.current) { first.current = false; return; }
    const t = setTimeout(() => update({ q }), 350);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [q]);

  const active = ["q", "subject", "dataset_type", "license", "min_rows", "max_rows"].some((k) => params.get(k));

  return (
    <div className="space-y-5">
      <div>
        <Label htmlFor="q">Search</Label>
        <Input id="q" type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Title or description" />
      </div>
      <div>
        <Label htmlFor="subject">Subject</Label>
        <Select id="subject" value={params.get("subject") ?? ""} onChange={(e) => update({ subject: e.target.value })}>
          <option value="">All subjects</option>
          {SUBJECTS.map((s) => <option key={s} value={s}>{titleCase(s)}</option>)}
        </Select>
      </div>
      <div>
        <Label htmlFor="dataset_type">Kind of dataset</Label>
        <Select id="dataset_type" value={params.get("dataset_type") ?? ""} onChange={(e) => update({ dataset_type: e.target.value })}>
          <option value="">All kinds</option>
          {DATASET_TYPES.map((s) => <option key={s} value={s}>{titleCase(s)}</option>)}
        </Select>
      </div>
      <div>
        <Label htmlFor="license">License</Label>
        <Select id="license" value={params.get("license") ?? ""} onChange={(e) => update({ license: e.target.value })}>
          <option value="">Any license</option>
          {LICENSES.map((l) => <option key={l.value} value={l.value}>{l.value}</option>)}
        </Select>
      </div>
      <div className="grid grid-cols-2 gap-3">
        <div>
          <Label htmlFor="min_rows">Min rows</Label>
          <Input id="min_rows" type="number" min={0} defaultValue={params.get("min_rows") ?? ""} onBlur={(e) => update({ min_rows: e.target.value })} />
        </div>
        <div>
          <Label htmlFor="max_rows">Max rows</Label>
          <Input id="max_rows" type="number" min={0} defaultValue={params.get("max_rows") ?? ""} onBlur={(e) => update({ max_rows: e.target.value })} />
        </div>
      </div>
      <div>
        <Label htmlFor="sort">Sort by</Label>
        <Select id="sort" value={params.get("sort") ?? "newest"} onChange={(e) => update({ sort: e.target.value })}>
          {SORTS.map((s) => <option key={s.value} value={s.value}>{s.label}</option>)}
        </Select>
      </div>
      {active && (
        <Button variant="quiet" size="sm" onClick={() => { setQ(""); router.replace("/datasets", { scroll: false }); }}>
          Clear filters
        </Button>
      )}
    </div>
  );
}
