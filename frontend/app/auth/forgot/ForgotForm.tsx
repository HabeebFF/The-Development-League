"use client";

import Link from "next/link";
import { useState } from "react";

import { api, ApiError } from "@/lib/api";

/** Asks for the account email; the server emails a reset link (same answer whether or not it exists). */
export default function ForgotForm() {
  const [sentTo, setSentTo] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(form: FormData) {
    const email = String(form.get("email") ?? "").trim();
    setBusy(true);
    setError(null);
    try {
      await api("/auth/password-reset", { method: "POST", body: { email } });
      setSentTo(email);
    } catch (e) {
      setError(
        e instanceof ApiError && e.status === 429
          ? "Too many tries. Wait an hour and try again."
          : e instanceof ApiError
            ? e.message
            : "Something went wrong. Try again.",
      );
    } finally {
      setBusy(false);
    }
  }

  if (sentTo) {
    return (
      <div className="mt-8 space-y-4 text-sm text-text-2">
        <p className="border border-line bg-panel px-3 py-2.5" role="status">
          If <span className="font-semibold text-text">{sentTo}</span> has a TDL account, we&rsquo;ve emailed it a link to
          choose a new password. It can take a few minutes. Check your spam or promotions folder too.
        </p>
        <p className="text-muted">
          Signed up with Google? You don&rsquo;t have a TDL password: go back and use &ldquo;Sign in with Google&rdquo;.
        </p>
        <Link href="/auth/login" className="btn btn-primary w-full">
          Back to sign in
        </Link>
      </div>
    );
  }

  return (
    <form action={submit} className="mt-8 space-y-4">
      <p className="text-sm text-text-2">Enter the email you signed up with and we&rsquo;ll send you a reset link.</p>
      <label className="block text-sm">
        <span className="label">Email</span>
        <input name="email" type="email" autoComplete="email" required className="input mt-1" />
      </label>
      {error && (
        <p className="border border-hot/50 bg-hot/10 px-3 py-2.5 text-sm text-hot-text" role="alert">
          {error}
        </p>
      )}
      <button type="submit" disabled={busy} className="btn btn-primary w-full">
        {busy ? "Sending..." : "Send reset link"}
      </button>
      <p className="text-sm text-muted">
        Remembered it?{" "}
        <Link href="/auth/login" className="font-semibold text-accent hover:underline">
          Sign in
        </Link>
      </p>
    </form>
  );
}
