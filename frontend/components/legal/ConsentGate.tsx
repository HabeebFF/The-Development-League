"use client";

import { usePathname } from "next/navigation";
import { useState } from "react";

import { useAuth } from "@/components/Auth";
import { api, ApiError } from "@/lib/api";
import { consentFrom } from "@/lib/consent";
import { isOpenPath } from "@/lib/home";

import ConsentFields from "./ConsentFields";

/** Signed-in accounts that haven't told us their age or accepted the current Terms are asked once, over the page. */
export default function ConsentGate() {
  const { me, refresh, signOut } = useAuth();
  const path = usePathname();
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);

  // The legal pages stay readable so people can see what they're agreeing to.
  if (!me?.needs_consent || isOpenPath(path)) return null;

  async function submit(form: FormData) {
    setBusy(true);
    setErrors({});
    try {
      await api("/me/consent", { method: "POST", body: consentFrom(form) });
      await refresh();
    } catch (e) {
      const out: Record<string, string> = {};
      if (e instanceof ApiError && e.data && typeof e.data === "object")
        for (const [k, v] of Object.entries(e.data as Record<string, unknown>)) out[k] = Array.isArray(v) ? String(v[0]) : String(v);
      else out.detail = "Something went wrong. Try again.";
      setErrors(out);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center bg-black/70 p-4 sm:items-center" role="dialog" aria-modal="true" aria-labelledby="consent-title">
      <form action={submit} className="card max-h-full w-full max-w-md space-y-4 overflow-y-auto p-5">
        <h2 id="consent-title" className="font-display text-3xl leading-none font-extrabold uppercase">
          Before you carry on
        </h2>
        <p className="text-sm text-text-2">We&apos;ve added Terms of Use and updated our Privacy Policy. Please tell us your age and accept them to keep using your account.</p>
        <ConsentFields errors={errors} />
        {errors.detail && <p className="text-sm text-bad">{errors.detail}</p>}
        <button type="submit" disabled={busy} className="btn btn-primary w-full">
          {busy ? "Saving..." : "Continue"}
        </button>
        <button type="button" onClick={() => void signOut()} className="inline-flex min-h-11 w-full items-center justify-center text-sm text-muted hover:text-accent">
          Sign out instead
        </button>
      </form>
    </div>
  );
}
