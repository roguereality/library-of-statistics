import Link from "next/link";
import { API_URL, type Question } from "@/lib/api";
import { QuestionWidget } from "./QuestionWidget";
import { ButtonLink } from "@/components/ui/Button";
import { Chip } from "@/components/ui/bits";

export async function fetchToday(): Promise<{ question: Question | null; error: string | null }> {
  try {
    const res = await fetch(`${API_URL}/daily-questions/today`, { cache: "no-store" });
    if (res.status === 404) return { question: null, error: null };
    if (!res.ok) return { question: null, error: `The data service answered with an error (${res.status}).` };
    return { question: (await res.json()) as Question, error: null };
  } catch {
    return { question: null, error: `Can't reach the data service at ${API_URL}. Is the backend running?` };
  }
}

export function TodayBadge({ q }: { q: Question }) {
  return (
    <Chip tone="mint">
      <span className={`size-2 rounded-pill bg-mint-base ${q.state === "open" ? "[animation:pulse-dot_2.2s_ease-out_infinite]" : "opacity-60"}`} />
      {q.state === "open" ? "Open today" : q.state === "closed" ? "Closed" : "Opens soon"}
    </Chip>
  );
}

export function TodayQuestion({ question, error }: { question: Question | null; error: string | null }) {
  if (!question) {
    return (
      <div className="max-w-xl">
        <h1 className="wonk text-5xl leading-[1.05] md:text-6xl">
          {error ? "The question board is offline." : "Today's question is on its way."}
        </h1>
        <p className="mt-6 text-lg leading-relaxed text-muted">
          {error ?? "Nothing is open right now. Past questions and their results are in the archive, and the datasets are always open."}
        </p>
        <div className="mt-8 flex flex-wrap gap-3">
          <ButtonLink href="/daily" size="lg">See past questions</ButtonLink>
          <ButtonLink href="/datasets" variant="secondary" size="lg">Browse datasets</ButtonLink>
        </div>
      </div>
    );
  }
  return (
    <div className="max-w-xl">
      <TodayBadge q={question} />
      <h1 className="wonk mt-5 text-[2.8rem] leading-[1.04] md:text-[3.9rem]">{question.prompt}</h1>
      {question.description && <p className="mt-4 text-lg leading-relaxed text-muted">{question.description}</p>}
      <div className="mt-9">
        <QuestionWidget question={question} />
      </div>
      <p className="mt-8 text-sm text-muted">
        Every closed question becomes a dataset you can analyze.{" "}
        <Link href="/daily" className="font-medium text-ink underline decoration-violet-base decoration-2 underline-offset-4">See past questions</Link>
      </p>
    </div>
  );
}
