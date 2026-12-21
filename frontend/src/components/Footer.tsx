import Link from "next/link";
import { LogoMark } from "./Logo";

export function Footer() {
  return (
    <footer className="mt-28 border-t border-hairline">
      <div className="mx-auto flex max-w-6xl flex-col gap-8 px-5 py-12 md:flex-row md:items-start md:justify-between md:px-8">
        <div className="max-w-sm">
          <div className="flex items-center gap-2.5">
            <LogoMark size={24} />
            <span className="font-display text-lg">Library of Statistics</span>
          </div>
          <p className="mt-3 text-sm leading-relaxed text-muted">
            Open data, open methods, and a new question every day. The code is open source, and datasets
            keep the license their authors chose.
          </p>
        </div>
        <nav aria-label="Footer" className="flex gap-10 text-sm">
          <div className="flex flex-col gap-2.5">
            <Link href="/datasets" className="text-muted hover:text-ink">Browse datasets</Link>
            <Link href="/datasets/new" className="text-muted hover:text-ink">Add a dataset</Link>
          </div>
          <div className="flex flex-col gap-2.5">
            <Link href="/daily" className="text-muted hover:text-ink">Question of the day</Link>
            <Link href="/login" className="text-muted hover:text-ink">Sign in</Link>
          </div>
        </nav>
      </div>
    </footer>
  );
}
