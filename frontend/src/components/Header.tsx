"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Wordmark } from "./Logo";
import { ButtonLink, Button } from "./ui/Button";
import { useAuth } from "@/lib/auth";
import { cn } from "@/lib/utils";

const links = [
  { href: "/datasets", label: "Datasets" },
  { href: "/daily", label: "Question of the day" },
];

export function Header() {
  const pathname = usePathname();
  const { ready, email, signOut } = useAuth();

  return (
    <header className="relative z-20 border-b border-hairline/70 bg-paper/85 backdrop-blur">
      <div className="mx-auto flex h-[72px] max-w-6xl items-center justify-between gap-4 px-5 md:px-8">
        <Link href="/" aria-label="Library of Statistics home" className="rounded-pill">
          <Wordmark />
        </Link>

        <nav aria-label="Main" className="hidden items-center gap-1 md:flex">
          {links.map((l) => {
            const active = pathname === l.href || pathname.startsWith(l.href + "/");
            return (
              <Link
                key={l.href}
                href={l.href}
                aria-current={active ? "page" : undefined}
                className={cn(
                  "rounded-pill px-4 py-2 text-[0.95rem] transition-colors",
                  active ? "bg-mint-tint font-medium text-mint-deep" : "text-muted hover:bg-wash hover:text-ink",
                )}
              >
                {l.label}
              </Link>
            );
          })}
        </nav>

        <div className="flex items-center gap-2">
          {ready && email ? (
            <>
              <ButtonLink href="/datasets/new" size="sm" className="hidden sm:inline-flex">Add a dataset</ButtonLink>
              <span
                title={email}
                className="grid size-9 place-items-center rounded-pill bg-violet-tint text-sm font-semibold text-violet-deep"
              >
                {email[0].toUpperCase()}
              </span>
              <Button variant="quiet" size="sm" onClick={() => signOut()}>Sign out</Button>
            </>
          ) : (
            ready && <ButtonLink href="/login" variant="secondary" size="sm">Sign in</ButtonLink>
          )}
        </div>
      </div>

      <nav aria-label="Main (mobile)" className="flex gap-1 overflow-x-auto border-t border-hairline/70 px-4 py-2 md:hidden">
        {links.map((l) => (
          <Link key={l.href} href={l.href} className="whitespace-nowrap rounded-pill px-3 py-1.5 text-sm text-muted hover:bg-wash hover:text-ink">
            {l.label}
          </Link>
        ))}
      </nav>
    </header>
  );
}
