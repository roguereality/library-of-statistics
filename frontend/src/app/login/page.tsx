"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { useAuth } from "@/lib/auth";
import { Button } from "@/components/ui/Button";
import { Input, Label, Notice } from "@/components/ui/bits";
import { FileObject } from "@/components/FileObject";
import { cn } from "@/lib/utils";

export default function LoginPage() {
  const router = useRouter();
  const { signIn, signUp, configured } = useAuth();
  const [mode, setMode] = useState<"in" | "up">("in");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [confirm, setConfirm] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    if (mode === "in") {
      const err = await signIn(email, password);
      if (err) setError(err); else router.push("/");
    } else {
      const r = await signUp(email, password);
      if (r.error) setError(r.error);
      else if (r.needsConfirmation) setConfirm(true);
      else router.push("/");
    }
    setBusy(false);
  }

  return (
    <div className="mx-auto grid max-w-5xl items-center gap-16 px-5 py-16 md:grid-cols-2 md:px-8 md:py-24">
      <div className="group/file hidden place-items-center md:grid">
        <FileObject accent="violet" stack={3} size={170} />
        <p className="mt-10 max-w-xs text-center font-display text-2xl leading-snug text-ink">Accounts keep your datasets, saved analyses and verified answers in one place.</p>
      </div>
      <div className="mx-auto w-full max-w-md">
        <h1 className="text-4xl">{mode === "in" ? "Welcome back" : "Create your account"}</h1>
        <div role="tablist" aria-label="Sign in or sign up" className="mt-6 inline-flex rounded-pill bg-wash p-1">
          {([["in", "Sign in"], ["up", "Sign up"]] as const).map(([m, label]) => (
            <button key={m} role="tab" aria-selected={mode === m} onClick={() => { setMode(m); setError(null); setConfirm(false); }}
              className={cn("rounded-pill px-5 py-2 text-sm font-medium transition-colors", mode === m ? "bg-paper text-ink shadow-lift" : "text-muted hover:text-ink")}>
              {label}
            </button>
          ))}
        </div>

        {!configured && <div className="mt-6"><Notice>Sign-in isn't set up on this copy of the site yet. Add the Supabase address and publishable key to <code>.env.local</code>.</Notice></div>}

        {confirm ? (
          <div className="mt-8"><Notice>Check <strong>{email}</strong> for a confirmation link, then come back and sign in.</Notice></div>
        ) : (
          <form onSubmit={submit} className="mt-8 space-y-5">
            <div><Label htmlFor="email">Email</Label><Input id="email" type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} /></div>
            <div>
              <Label htmlFor="password" hint={mode === "up" ? "At least 8 characters" : undefined}>Password</Label>
              <Input id="password" type="password" autoComplete={mode === "in" ? "current-password" : "new-password"} required minLength={8} value={password} onChange={(e) => setPassword(e.target.value)} />
            </div>
            {error && <Notice tone="error">{error}</Notice>}
            <Button type="submit" size="lg" className="w-full" disabled={busy || !configured}>{busy ? "One moment" : mode === "in" ? "Sign in" : "Create account"}</Button>
          </form>
        )}
        <p className="mt-8 text-sm text-muted">You can browse and answer the daily question without an account. <Link href="/" className="font-medium text-ink underline decoration-mint-base decoration-2 underline-offset-4">Back to the home page</Link></p>
      </div>
    </div>
  );
}
