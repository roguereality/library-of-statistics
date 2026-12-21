import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { api, ApiError, type Question } from "@/lib/api";
import { QuestionWidget } from "@/components/question/QuestionWidget";
import { TodayBadge } from "@/components/question/TodayHero";
import { ButtonLink } from "@/components/ui/Button";

export const dynamic = "force-dynamic";

async function load(id: string): Promise<Question | null> {
  try { return await api<Question>(`/daily-questions/${id}`, { cache: "no-store" }); }
  catch (e) { if (e instanceof ApiError && (e.status === 404 || e.status === 422)) return null; throw e; }
}

export async function generateMetadata({ params }: { params: Promise<{ id: string }> }): Promise<Metadata> {
  const q = await load((await params).id).catch(() => null);
  return { title: q?.prompt ?? "Question" };
}

export default async function QuestionPage({ params }: { params: Promise<{ id: string }> }) {
  const q = await load((await params).id);
  if (!q) notFound();
  return (
    <div className="mx-auto max-w-3xl px-5 py-14 md:px-8">
      <Link href="/daily" className="text-sm font-medium text-muted hover:text-ink">All questions</Link>
      <div className="mt-6"><TodayBadge q={q} /></div>
      <h1 className="wonk mt-5 text-4xl leading-tight md:text-5xl">{q.prompt}</h1>
      {q.description && <p className="mt-4 text-lg text-muted">{q.description}</p>}
      <div className="mt-10"><QuestionWidget question={q} /></div>
      {q.dataset_id && (
        <div className="mt-12 rounded-panel bg-mint-tint p-8">
          <h2 className="text-2xl text-mint-deep">The answers are a dataset</h2>
          <p className="mt-2 max-w-lg text-mint-deep/90">Identifiers are removed and times are rounded to the hour. Download it, or analyze it right here.</p>
          <div className="mt-5"><ButtonLink href={`/datasets/${q.dataset_id}`}>Open the dataset</ButtonLink></div>
        </div>
      )}
    </div>
  );
}
