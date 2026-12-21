export const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/$/, "");

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

type Options = Omit<RequestInit, "body"> & {
  token?: string | null;
  json?: unknown;
  form?: FormData;
  participantToken?: string | null;
  next?: { revalidate?: number | false; tags?: string[] };
};

export async function api<T>(path: string, opts: Options = {}): Promise<T> {
  const { token, json, form, participantToken, headers, ...rest } = opts;
  const h = new Headers(headers);
  if (token) h.set("Authorization", `Bearer ${token}`);
  if (participantToken) h.set("X-Participant-Token", participantToken);
  let body: BodyInit | undefined;
  if (json !== undefined) {
    h.set("Content-Type", "application/json");
    body = JSON.stringify(json);
  } else if (form) {
    body = form;
  }

  let res: Response;
  try {
    res = await fetch(`${API_URL}${path}`, { ...rest, headers: h, body });
  } catch {
    throw new ApiError(0, `Can't reach the data service at ${API_URL}. Is the backend running?`);
  }
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      if (typeof data.detail === "string") detail = data.detail;
      else if (Array.isArray(data.detail) && data.detail[0]?.msg) detail = String(data.detail[0].msg);
    } catch {}
    throw new ApiError(res.status, detail);
  }
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

/* ---- types (mirror the backend schemas) ---- */

export type Variable = { position: number; name: string; dtype: "integer" | "float" | "boolean" | "text"; description: string };

export type VersionSummary = {
  id: string; version_number: number; original_filename: string; size_bytes: number;
  sha256: string; n_rows: number; n_columns: number; change_note: string; created_at: string;
};
export type Version = VersionSummary & { variables: Variable[] };

export type Dataset = {
  id: string; owner_id: string; title: string; description: string; source: string; methodology: string;
  collection_date: string | null; license: string; subject: string; dataset_type: string; visibility: string;
  current_version: number; n_rows: number; n_columns: number; created_at: string; updated_at: string;
};
export type DatasetDetail = Dataset & { latest_version: Version | null };
export type DatasetList = { items: Dataset[]; total: number; limit: number; offset: number };
export type Preview = { columns: string[]; rows: (string | number | boolean | null)[][]; total_rows: number; shown_rows: number };

export type QuestionOption = { id: string; label: string };
export type Question = {
  id: string; prompt: string; description: string;
  question_type: "single_choice" | "multi_choice" | "numeric" | "rating";
  options: QuestionOption[]; numeric_min: number | null; numeric_max: number | null; integer_only: boolean;
  opens_at: string; closes_at: string; state: "draft" | "upcoming" | "open" | "closed";
  allow_revision: boolean; allow_anonymous: boolean; results_visibility: string; dataset_id: string | null;
};
export type QuestionList = { items: Question[]; total: number; limit: number; offset: number };
export type NumericSummary = {
  count: number; missing: number; mean?: number; median?: number; std?: number | null;
  min?: number; max?: number; q1?: number; q3?: number;
};
export type Results = {
  question_id: string; question_type: Question["question_type"]; state: string; final: boolean;
  n_responses: number; by_participant_type: { account: number; anonymous: number };
  options?: { option_id: string; label: string; count: number; percent: number | null }[];
  numeric?: NumericSummary | null;
  histogram?: { bin_edges: number[]; counts: number[] };
  distribution?: { value: number; count: number }[];
  limitations: string[]; notes?: string[];
};
export type MyAnswer = { answered: boolean; option_ids: string[] | null; value: number | null };

export type AnalysisRecord<R = Record<string, unknown>> = {
  analysis_id: string | null; method: string;
  dataset: { id: string; version: number; sha256: string };
  parameters: Record<string, unknown>; environment: Record<string, string>; created_at: string; result: R;
};
