"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { api, ApiError, type Me } from "@/lib/api";
import { homeFor } from "@/lib/home";

export default function LoginForm({ next }: { next: string | null }) {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(form: FormData) {
    setBusy(true);
    setError(null);
    try {
      const me = await api<Me>("/auth/login", {
        method: "POST",
        body: { login: form.get("login"), password: form.get("password") },
      });
      router.replace(next ?? homeFor(me));
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Something went wrong. Try again.");
      setBusy(false);
    }
  }

  return (
    <form action={submit} className="mt-8 space-y-4">
      <label className="block text-sm">
        <span className="label">Email or game UID</span>
        <input
          name="login"
          type="text"
          autoComplete="username"
          autoCapitalize="none"
          spellCheck={false}
          required
          className="input mt-1"
        />
        <span className="mt-1 block text-xs text-muted">
          Your UID works once it&apos;s linked to your account.
        </span>
      </label>
      <label className="block text-sm">
        <span className="flex items-baseline justify-between">
          <span className="label">Password</span>
          <Link href="/auth/forgot" className="text-xs font-semibold text-accent hover:underline">
            Forgot password?
          </Link>
        </span>
        <input
          name="password"
          type="password"
          autoComplete="current-password"
          required
          className="input mt-1"
        />
      </label>
      {error && (
        <p className="border border-hot/50 bg-hot/10 px-3 py-2.5 text-sm text-hot-text" role="alert">
          {error}
        </p>
      )}
      <button type="submit" disabled={busy} className="btn btn-primary w-full">
        {busy ? "Signing in..." : "Sign in"}
      </button>
    </form>
  );
}
