"use client";

import { useCallback, useEffect, useState } from "react";

import { api } from "@/lib/api";
import {
  flagText,
  type SocialSettings,
  type StaffQueue,
  platformName,
  statusText,
  weekLabel,
  windowText,
} from "@/lib/socials";

/** Staff > Socials: Instagram posts (and unclear TikToks) to check, and what a post must have. */
export default function SocialsQueue() {
  const [status, setStatus] = useState<
    "PENDING" | "FLAGGED" | "APPROVED" | "REJECTED"
  >("PENDING");
  const [data, setData] = useState<StaffQueue | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<number | null>(null);
  const [reasons, setReasons] = useState<Record<number, string>>({});

  const load = useCallback(() => {
    api<StaffQueue>(`/admin/socials/queue?status=${status}`)
      .then(setData)
      .catch((e) =>
        setError(e instanceof Error ? e.message : "Couldn't load the queue."),
      );
  }, [status]);
  useEffect(load, [load]);

  async function review(id: number, approve: boolean) {
    setBusy(id);
    setError(null);
    try {
      await api(`/admin/socials/posts/${id}/review`, {
        method: "POST",
        body: { approve, reason: reasons[id] ?? "" },
      });
      load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "That didn't work.");
    } finally {
      setBusy(null);
    }
  }

  async function decide(id: number, fake: boolean) {
    setBusy(id);
    setError(null);
    try {
      await api(`/admin/socials/posts/${id}/flag`, {
        method: "POST",
        body: { fake },
      });
      load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "That didn't work.");
    } finally {
      setBusy(null);
    }
  }

  return (
    <div className="mt-6 space-y-6">
      {data && <Settings initial={data.settings} onSaved={load} />}
      <div className="flex flex-wrap gap-2">
        {(["PENDING", "FLAGGED", "APPROVED", "REJECTED"] as const).map((s) => (
          <button
            key={s}
            type="button"
            className={`chip ${status === s ? "chip-gold" : ""}`}
            onClick={() => setStatus(s)}
          >
            {s === "PENDING"
              ? `Waiting${data ? ` (${data.counts.waiting})` : ""}`
              : s === "FLAGGED"
                ? `Numbers to check${data?.counts.flagged ? ` (${data.counts.flagged})` : ""}`
                : s === "APPROVED"
                  ? "Approved"
                  : "Rejected"}
          </button>
        ))}
      </div>
      {status === "FLAGGED" && (
        <p className="text-sm text-muted">
          These posts&apos; numbers look bought (or a fan reported them). Until
          you decide they count at the account&apos;s normal. Clear = counts in
          full. Bought = counts 0, the account&apos;s reach counts 0 this month,
          and the team&apos;s social score is 0 for the Road (two bought posts
          and the team can&apos;t be a seed).
        </p>
      )}
      {error && <p className="text-sm text-bad">{error}</p>}
      {data && data.results.length === 0 && (
        <p className="text-sm text-muted">Nothing here.</p>
      )}
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {data?.results.map((p) => (
          <div key={p.id} className="card p-4 text-sm">
            <div className="flex justify-between gap-2">
              <b>{p.owner}</b>
              <span className="text-muted">
                {p.owner_kind === "team" ? "team account" : p.team}
              </span>
            </div>
            <p className="text-xs text-muted">
              {platformName(p.platform)} @{p.handle} · {weekLabel(p.week)}
            </p>
            <a
              href={p.url}
              target="_blank"
              rel="noreferrer"
              className="btn btn-outline btn-sm mt-3 w-full"
            >
              Open the post
            </a>
            {p.caption && (
              <p className="mt-2 line-clamp-3 text-xs">{p.caption}</p>
            )}
            {p.reason && <p className="mt-2 text-xs text-muted">{p.reason}</p>}
            <ul className="mt-3 space-y-0.5 text-xs text-muted">
              <li>Posted by @{p.handle}</li>
              <li>Has #{data.settings.hashtag}</li>
              <li>
                Tags @
                {(p.platform === "IG"
                  ? data.settings.instagram_handle
                  : data.settings.tiktok_handle) || "TDL"}
              </li>
              <li>Posted in the week of {weekLabel(p.week)}</li>
              {data.settings.window && (
                <li className="text-accent">
                  {windowText(data.settings.window)} Check the post&apos;s date.
                </li>
              )}
              <li>
                Feed post, Reel or video (not a Story) about The Development
                League
              </li>
            </ul>
            {status === "FLAGGED" ? (
              <>
                <p className="mt-3 text-xs text-bad">{flagText(p)}</p>
                <div className="mt-2 flex gap-2">
                  <button
                    type="button"
                    className="btn btn-primary btn-sm"
                    disabled={busy === p.id}
                    onClick={() => decide(p.id, false)}
                  >
                    Clear
                  </button>
                  <button
                    type="button"
                    className="btn btn-outline btn-sm text-bad"
                    disabled={busy === p.id}
                    onClick={() => decide(p.id, true)}
                  >
                    Bought numbers
                  </button>
                </div>
              </>
            ) : status === "PENDING" ? (
              <>
                <input
                  className="input mt-3"
                  placeholder="Reason if rejected (they see it)"
                  value={reasons[p.id] ?? ""}
                  onChange={(e) =>
                    setReasons({ ...reasons, [p.id]: e.target.value })
                  }
                />
                <div className="mt-2 flex gap-2">
                  <button
                    type="button"
                    className="btn btn-primary btn-sm"
                    disabled={busy === p.id}
                    onClick={() => review(p.id, true)}
                  >
                    Approve
                  </button>
                  <button
                    type="button"
                    className="btn btn-outline btn-sm text-bad"
                    disabled={busy === p.id}
                    onClick={() => review(p.id, false)}
                  >
                    Reject
                  </button>
                </div>
              </>
            ) : (
              <p className="mt-3 text-xs">{statusText(p)}</p>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}

function Settings({
  initial,
  onSaved,
}: {
  initial: SocialSettings;
  onSaved: () => void;
}) {
  const [form, setForm] = useState(initial);
  const [msg, setMsg] = useState<string | null>(null);
  const field = (key: keyof SocialSettings, label: string, type = "text") => (
    <label className="block">
      <span className="text-xs font-semibold text-muted uppercase">
        {label}
      </span>
      <input
        className="input mt-1"
        type={type}
        value={String(form[key])}
        onChange={(e) =>
          setForm({
            ...form,
            [key]: type === "number" ? Number(e.target.value) : e.target.value,
          })
        }
      />
    </label>
  );
  async function save() {
    setMsg(null);
    try {
      setForm(
        await api<SocialSettings>("/admin/socials/settings", {
          method: "PUT",
          body: form,
        }),
      );
      setMsg("Saved.");
      onSaved();
    } catch (e) {
      setMsg(e instanceof Error ? e.message : "Couldn't save.");
    }
  }
  return (
    <div className="card p-5 text-sm">
      <h2 className="font-display text-2xl uppercase">What a post needs</h2>
      {(!initial.instagram_handle || !initial.tiktok_handle) && (
        <p className="mt-1 text-bad">
          Add TDL&apos;s handles: until then TikTok posts can&apos;t be approved
          automatically.
        </p>
      )}
      <div className="mt-3 grid gap-3 sm:grid-cols-3">
        {field("hashtag", "Hashtag (no #)")}
        {field("instagram_handle", "TDL Instagram (no @)")}
        {field("tiktok_handle", "TDL TikTok (no @)")}
        {field("team_posts_per_week", "Team posts a week", "number")}
        {field("player_posts_per_week", "Player posts a week", "number")}
      </div>
      <button
        type="button"
        className="btn btn-primary btn-sm mt-3"
        onClick={save}
      >
        Save
      </button>
      {msg && <span className="ml-3 text-xs text-muted">{msg}</span>}
    </div>
  );
}
