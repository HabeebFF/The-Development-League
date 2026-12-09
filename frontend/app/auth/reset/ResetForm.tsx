"use client";

import Link from "next/link";
import { useState } from "react";

import { api, ApiError } from "@/lib/api";

export default function ResetForm({ uid, token }: { uid: string; token: string }) {
  const [done, setDone] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  if (!uid || !token) {
    return (
      <div className="mt-8 space-y-4 text-sm text-text-2">
        <p>This reset link is incomplete. Open the link from the email again, or ask for a new one.</p>
        <Link href="/auth/forgot" className="btn btn-primary w-full">
          Send a new link
        </Link>
      </div>
    );
  }

  if (done) {
    return (
      <div className="mt-8 space-y-4 text-sm text-text-2">
        <p className="border border-line bg-panel px-3 py-2.5" role="status">
          Your password is changed. You&rsquo;ve been signed out everywhere, so sign in again with the new one.
        </p>
        <Link href="/auth/login" className="btn btn-primary w-full">
          Sign in
        </Link>
      </div>
    );
  }

  async function submit(form: FormData) {
    const password = String(form.get("password") ?? "");
    if (password !== String(form.get("confirm") ?? "")) {
      setError("The two passwords don't match.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await api("/auth/password-reset/confirm", { method: "POST", body: { uid, token, new_password: password } });
      setDone(true);
    } catch (e) {
      setError(
        e instanceof ApiError && e.status === 429
          ? "Too many tries. Wait an hour and try again."
          : e instanceof ApiError
            ? e.message.replace(/^new_password: /, "")
            : "Something went wrong. Try again.",
      );
    } finally {
      setBusy(false);
    }
  }

  const expired = error?.includes("invalid or has expired");
  return (
    <form action={submit} className="mt-8 space-y-4">
      <label className="block text-sm">
        <span className="label">New password</span>
        <input name="password" type="password" autoComplete="new-password" required minLength={8} className="input mt-1" />
      </label>
      <label className="block text-sm">
        <span className="label">Type it again</span>
        <input name="confirm" type="password" autoComplete="new-password" required minLength={8} className="input mt-1" />
      </label>
      {error && (
        <p className="border border-hot/50 bg-hot/10 px-3 py-2.5 text-sm text-hot-text" role="alert">
          {error}{" "}
          {expired && (
            <Link href="/auth/forgot" className="font-semibold underline">
              Send a new link
            </Link>
          )}
        </p>
      )}
      <button type="submit" disabled={busy} className="btn btn-primary w-full">
        {busy ? "Saving..." : "Save new password"}
      </button>
    </form>
  );
}
