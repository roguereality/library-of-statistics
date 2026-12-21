import type { Metadata } from "next";
import Link from "next/link";
import { api, type QuestionList } from "@/lib/api";
import { fetchToday, TodayBadge } from "@/components/question/TodayHero";
import { QuestionWidget } from "@/components/question/QuestionWidget";
import { EmptyState, Notice } from "@/components/ui/bits";
import { FileObject } from "@/components/FileObject";
import { ACCENT_ORDER, formatDate } from "@/lib/utils";

export const metadata: Metadata = { title: "Question of the day" };
export const dynamic = "force-dynamic";

export default async function DailyPage() {
  const today = await fetchToday();
  let past: QuestionList | null = null;
  try { past = await api<QuestionList>("/daily-questions?state=closed&limit=30", { cache: "no-store" }); } catch {}

  return (
    <div className="mx-auto max-w-6xl px-5 py-14 md:px-8">
      <h1 className="text-5xl">Question of the day</h1>
      <p className="mt-3 max-w-xl text-lg text-muted">One question, answered by whoever shows up. When it closes, the answers become a dataset anyone can analyze.</p>

      <section className="mt-12 rounded-panel bg-wash p-8 md:p-12">
        {today.question ? (
          <div className="max-w-2xl">
            <TodayBadge q={today.question} />
            <h2 className="wonk mt-5 text-4xl leading-tight md:text-5xl">{today.question.prompt}</h2>
            {today.question.description && <p className="mt-3 text-lg text-muted">{today.question.description}</p>}
            <div className="mt-8"><QuestionWidget question={today.question} /></div>
          </div>
        ) : today.error ? <Notice tone="error">{today.error}</Notice> : (
          <EmptyState title="Nothing is open right now">A new question will appear here soon. Meanwhile, the past questions below are open for analysis.</EmptyState>
        )}
      </section>

      <section className="mt-20">
        <h2 className="border-b border-hairline pb-3 text-3xl">Past questions</h2>
        {past && past.items.length > 0 ? (
          <ul className="divide-y divide-hairline">
            {past.items.map((q, i) => (
              <li key={q.id}>
                <Link href={`/daily/${q.id}`} className="group/file -mx-4 flex items-center gap-5 rounded-panel px-4 py-5 transition-colors hover:bg-wash">
                  <FileObject accent={ACCENT_ORDER[i % ACCENT_ORDER.length]} size={44} label={q.dataset_id ? "CSV" : "POLL"} />
                  <div className="min-w-0 flex-1">
                    <p className="font-display text-xl leading-snug">{q.prompt}</p>
                    <p className="mt-1 text-sm text-muted">Closed {formatDate(q.closes_at)}{q.dataset_id ? ", released as a dataset" : ""}</p>
                  </div>
                </Link>
              </li>
            ))}
          </ul>
        ) : (
          <p className="mt-6 text-muted">No questions have closed yet.</p>
        )}
      </section>
    </div>
  );
}
