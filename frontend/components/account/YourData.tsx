"use client";

import Link from "next/link";
import { useState } from "react";

import { useAuth } from "@/components/Auth";
import { api, ApiError } from "@/lib/api";

/** Privacy controls on My account: named visit stats, download my data, delete my account. */
export default function YourData() {
  const { me, refresh } = useAuth();
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [deleting, setDeleting] = useState(false);
  if (!me) return null;
  const isStaff = !!me.staff_role;

  async function toggleNamed() {
    setBusy("named");
    setError(null);
    try {
      await api("/me", { method: "PATCH", body: { analytics_named: !me!.analytics_named } });
      await refresh();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Couldn't save that.");
    } finally {
      setBusy(null);
    }
  }

  async function download() {
    setBusy("export");
    setError(null);
    try {
      const data = await api<unknown>("/me/export");
      const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }));
      const a = document.createElement("a");
      a.href = url;
      a.download = `tdl-my-data-${new Date().toISOString().slice(0, 10)}.json`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Couldn't get your data.");
    } finally {
      setBusy(null);
    }
  }

  async function remove(form: FormData) {
    setBusy("delete");
    setError(null);
    try {
      await api("/me/delete", { method: "POST", body: { confirm: form.get("confirm"), password: form.get("password") ?? "" } });
      // A full load, so the whole site forgets the account.
      // eslint-disable-next-line @next/next/no-location-assign-relative-destination
      window.location.assign("/");
    } catch (e) {
      const data = e instanceof ApiError ? (e.data as Record<string, string[]> | null) : null;
      setError(data?.password?.[0] ?? data?.confirm?.[0] ?? (e instanceof Error ? e.message : "Couldn't delete the account."));
      setBusy(null);
    }
  }

  return (
    <div className="card p-5 text-sm">
      <p className="font-display text-2xl leading-none font-extrabold uppercase">Your data</p>
      <p className="mt-1 text-muted">
        What we keep and why is in the <Link href="/privacy" className="text-accent underline">Privacy Policy</Link>.
      </p>

      <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-line pt-4">
        <div className="min-w-0 flex-1">
          <p className="font-semibold text-white" id="named-label">Link my visits to my account</p>
          <p className="text-muted">
            {me.analytics_named
              ? "On: league staff can see which pages you used, to help your team and fix problems."
              : "Off: your visits are counted anonymously, like a signed-out visitor's."}
          </p>
        </div>
        <button
          type="button"
          role="switch"
          aria-checked={me.analytics_named}
          aria-labelledby="named-label"
          disabled={busy !== null}
          onClick={toggleNamed}
          className="btn btn-outline btn-sm min-w-20"
        >
          {busy === "named" ? "Saving..." : me.analytics_named ? "Turn off" : "Turn on"}
        </button>
      </div>

      <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-line pt-4">
        <div className="min-w-0 flex-1">
          <p className="font-semibold text-white">Download my data</p>
          <p className="text-muted">A file with everything stored against your account.</p>
        </div>
        <button type="button" disabled={busy !== null} onClick={download} className="btn btn-outline btn-sm">
          {busy === "export" ? "Preparing..." : "Download"}
        </button>
      </div>

      {!isStaff && (
        <div className="mt-4 border-t border-line pt-4">
          <p className="font-semibold text-white">Delete my account</p>
          <p className="text-muted">
            Your email, name, photo, team places and game UID link are removed and you can&apos;t sign in again. Your DC and shop items are lost.
            Match results stay in the league&apos;s history.
          </p>
          {!deleting ? (
            <button type="button" onClick={() => setDeleting(true)} className="btn btn-sm mt-3 border-bad text-bad">
              Delete my account
            </button>
          ) : (
            <form action={remove} className="mt-3 space-y-3">
              <label className="block">
                <span className="label">Type DELETE to confirm</span>
                <input name="confirm" required autoComplete="off" className="input mt-1" pattern="[Dd][Ee][Ll][Ee][Tt][Ee]" />
              </label>
              <label className="block">
                <span className="label">Your password (leave empty if you only use Google)</span>
                <input name="password" type="password" autoComplete="current-password" className="input mt-1" />
              </label>
              <div className="flex flex-wrap gap-2">
                <button type="submit" disabled={busy !== null} className="btn btn-sm border-bad bg-bad text-[var(--bg)]">
                  {busy === "delete" ? "Deleting..." : "Delete for good"}
                </button>
                <button type="button" onClick={() => setDeleting(false)} className="btn btn-outline btn-sm">
                  Keep my account
                </button>
              </div>
            </form>
          )}
        </div>
      )}
      {error && <p className="mt-3 text-bad" role="alert">{error}</p>}
    </div>
  );
}
