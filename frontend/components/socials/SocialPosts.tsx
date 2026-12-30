"use client";

import { useCallback, useEffect, useState } from "react";

import { api } from "@/lib/api";
import {
  captionRule,
  connectText,
  flagText,
  type Handle,
  type MySocials,
  type OwnerBlock,
  platformName,
  postsText,
  statusText,
  weekLabel,
  windowText,
} from "@/lib/socials";

/** Socials and post links for the monthly tournament: on My account the player's own block
 * (and their team's, for its manager or linked players); on the Team page only the team's. */
export default function SocialPosts({ only }: { only?: "me" | "team" }) {
  const [data, setData] = useState<MySocials | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    api<MySocials>("/me/socials")
      .then(setData)
      .catch((e) =>
        setError(
          e instanceof Error ? e.message : "Couldn't load your socials.",
        ),
      );
  }, []);
  useEffect(load, [load]);

  // Back from the Instagram/TikTok sign-in page (shown once the socials load, so only in the browser).
  const [back] = useState(readBack);
  useEffect(() => {
    if (!back) return;
    const q = new URLSearchParams(window.location.search);
    q.delete("connected");
    q.delete("connect_error");
    const rest = q.toString();
    window.history.replaceState(
      null,
      "",
      `${window.location.pathname}${rest ? `?${rest}` : ""}`,
    );
  }, [back]);

  if (!data) return error ? <p className="text-sm text-bad">{error}</p> : null;
  const blocks = [
    only !== "team" && data.me ? { block: data.me, canEdit: true } : null,
    only !== "me" && data.team
      ? { block: data.team, canEdit: data.can_edit_team }
      : null,
  ].filter((b): b is { block: OwnerBlock; canEdit: boolean } => !!b);
  if (!blocks.length) return null;

  return (
    <div className="space-y-4">
      {back && (
        <p className={`card p-3 text-sm ${back.ok ? "text-ok" : "text-bad"}`}>
          {back.text}
        </p>
      )}
      {blocks.map(({ block, canEdit }) => (
        <OwnerCard
          key={`${block.kind}-${block.id}`}
          data={data}
          block={block}
          canEdit={canEdit}
          onChange={load}
        />
      ))}
    </div>
  );
}

function readBack(): { ok: boolean; text: string } | null {
  if (typeof window === "undefined") return null;
  const q = new URLSearchParams(window.location.search);
  const ok = q.get("connected");
  const bad = q.get("connect_error");
  if (ok)
    return {
      ok: true,
      text: `${ok} connected. Your tagged posts are added automatically every morning.`,
    };
  return bad ? { ok: false, text: bad } : null;
}

function OwnerCard({
  data,
  block,
  canEdit,
  onChange,
}: {
  data: MySocials;
  block: OwnerBlock;
  canEdit: boolean;
  onChange: () => void;
}) {
  const per =
    block.kind === "team"
      ? data.settings.team_posts_per_week
      : data.settings.player_posts_per_week;
  const [url, setUrl] = useState("");
  const [week, setWeek] = useState(data.open_weeks[0]);
  const [ig, setIg] = useState(block.handles.instagram?.handle ?? "");
  const [tt, setTt] = useState(block.handles.tiktok?.handle ?? "");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [note, setNote] = useState<string | null>(null);

  async function run(action: () => Promise<unknown>, done?: string) {
    setBusy(true);
    setError(null);
    setNote(null);
    try {
      await action();
      if (done) setNote(done);
      onChange();
    } catch (e) {
      setError(e instanceof Error ? e.message : "That didn't work.");
    } finally {
      setBusy(false);
    }
  }

  const saveHandles = () =>
    run(
      () =>
        api(
          block.kind === "team"
            ? `/teams/${block.slug}/socials`
            : "/me/socials",
          {
            method: "PUT",
            body: {
              ...(block.handles.instagram?.locked ? {} : { instagram: ig }),
              ...(block.handles.tiktok?.locked ? {} : { tiktok: tt }),
            },
          },
        ),
      "Saved.",
    );

  const addPost = () =>
    run(async () => {
      const post = await api<{ status: string; reason: string }>(
        "/socials/posts",
        {
          method: "POST",
          body: {
            url,
            week,
            ...(block.kind === "team" ? { team: block.slug } : {}),
          },
        },
      );
      setUrl("");
      setNote(
        post.status === "APPROVED"
          ? "Approved."
          : post.status === "REJECTED"
            ? `Not counted: ${post.reason}`
            : "Added. Staff will check it.",
      );
    });

  const thisWeek = block.weeks[0];
  const hasHandle = !!(block.handles.instagram || block.handles.tiktok);

  return (
    <div className="card p-5 text-sm">
      <p className="text-xs font-semibold tracking-[0.2em] text-accent uppercase">
        {block.kind === "team" ? "Team account" : "My posts"}
      </p>
      <h2 className="font-display text-2xl leading-none font-extrabold uppercase">
        {block.name} socials
      </h2>
      <p className="mt-1 text-muted">
        {per} posts a week, each on Instagram <b>and</b> TikTok, with{" "}
        {captionRule(data.settings)}. Posts must be about The Development
        League: TDL scrims, tournament clips, highlights, or promoting TDL. One
        platform only counts as half.
      </p>
      {data.settings.window && (
        <p className="mt-1 font-semibold text-accent">
          {windowText(data.settings.window)}
        </p>
      )}

      <div className="mt-4 grid gap-3 sm:grid-cols-2">
        <HandleField
          label="Instagram"
          value={ig}
          onChange={setIg}
          locked={!!block.handles.instagram?.locked}
          disabled={!canEdit}
        />
        <HandleField
          label="TikTok"
          value={tt}
          onChange={setTt}
          locked={!!block.handles.tiktok?.locked}
          disabled={!canEdit}
        />
      </div>
      {canEdit && (
        <button
          type="button"
          className="btn btn-outline btn-sm mt-2"
          disabled={busy}
          onClick={saveHandles}
        >
          Save handles
        </button>
      )}
      {canEdit && (block.handles.instagram || block.handles.tiktok) && (
        <div className="mt-4 space-y-2 rounded-lg border border-line p-3">
          <p className="text-xs text-muted">
            Connect your accounts so your reach counts towards the prize pool.
            Tagged posts are then added for you every morning, and only the
            numbers are read: the site can&apos;t post or change anything.
          </p>
          {[block.handles.instagram, block.handles.tiktok].map((h) =>
            h ? (
              <ConnectRow
                key={h.id}
                handle={h}
                available={
                  !!data.settings.connect?.[
                    h.platform === "IG" ? "instagram" : "tiktok"
                  ]
                }
                busy={busy}
                run={run}
              />
            ) : null,
          )}
        </div>
      )}

      {thisWeek && (
        <div className="mt-5 grid grid-cols-2 gap-2 sm:grid-cols-4">
          {block.weeks.map((w, i) => (
            <div
              key={w.week}
              className={`rounded-lg border border-line p-2 text-center ${i === 0 ? "bg-panel-2" : ""}`}
            >
              <p className="text-xs text-muted">
                {i === 0 ? "This week" : weekLabel(w.week)}
              </p>
              <p className="font-display text-2xl leading-none font-extrabold text-accent">
                {postsText(w.posts)} / {w.target}
              </p>
              <p className={`text-xs ${w.met ? "text-ok" : "text-muted"}`}>
                IG {w.instagram} · TT {w.tiktok}
                {w.met ? " · done" : ""}
              </p>
            </div>
          ))}
        </div>
      )}

      {hasHandle && (
        <div className="mt-5">
          <label
            className="block text-xs font-semibold text-muted uppercase"
            htmlFor={`url-${block.kind}`}
          >
            Add a post link
          </label>
          <input
            id={`url-${block.kind}`}
            className="input mt-1"
            placeholder="https://www.tiktok.com/@you/video/… or https://www.instagram.com/reel/…"
            value={url}
            onChange={(e) => setUrl(e.target.value)}
          />
          <div className="mt-2 flex flex-wrap items-center gap-2">
            {data.open_weeks.length > 1 &&
              data.open_weeks.map((w, i) => (
                <button
                  key={w}
                  type="button"
                  className={`chip ${week === w ? "chip-gold" : ""}`}
                  onClick={() => setWeek(w)}
                >
                  {i === 0 ? "This week" : "Last week"}
                </button>
              ))}
            <button
              type="button"
              className="btn btn-primary btn-sm ml-auto"
              disabled={busy || !url.trim()}
              onClick={addPost}
            >
              Check post
            </button>
          </div>
          <p className="mt-1 text-xs text-muted">
            TikTok links are checked straight away. Instagram links are checked
            by staff, usually within a day.
          </p>
        </div>
      )}
      {error && <p className="mt-2 text-xs text-bad">{error}</p>}
      {note && <p className="mt-2 text-xs text-muted">{note}</p>}

      {block.posts.length > 0 && (
        <ul className="mt-4 divide-y divide-line">
          {block.posts.map((p) => (
            <li key={p.id} className="flex items-center gap-3 py-2">
              <span className="chip">{p.platform}</span>
              <a
                href={p.url}
                target="_blank"
                rel="noreferrer"
                className="min-w-0 flex-1 truncate"
              >
                {p.caption || `${platformName(p.platform)} post`}
                <span className="block text-xs text-muted">
                  {weekLabel(p.week)}
                </span>
              </a>
              <span
                className={`text-xs ${p.status === "APPROVED" ? "text-ok" : p.status === "PENDING" ? "text-accent" : "text-bad"}`}
              >
                {statusText(p)}
                {p.flag && (
                  <span
                    className={`block ${p.flag === "FAKE" ? "text-bad" : "text-muted"}`}
                  >
                    {flagText(p)}
                  </span>
                )}
              </span>
              {p.status !== "APPROVED" && (
                <button
                  type="button"
                  className="text-xs text-muted underline"
                  disabled={busy}
                  onClick={() =>
                    run(() =>
                      api(`/socials/posts/${p.id}`, { method: "DELETE" }),
                    )
                  }
                >
                  Remove
                </button>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function ConnectRow({
  handle,
  available,
  busy,
  run,
}: {
  handle: Handle;
  available: boolean;
  busy: boolean;
  run: (action: () => Promise<unknown>, done?: string) => Promise<void>;
}) {
  const name = platformName(handle.platform);
  const connect = () =>
    run(async () => {
      const { url } = await api<{ url: string }>("/socials/connect", {
        method: "POST",
        body: { handle: handle.id },
      });
      window.location.assign(url);
    });
  return (
    <div className="flex flex-wrap items-center gap-2">
      <span className="chip">{handle.platform}</span>
      <span className="min-w-0 flex-1">
        @{handle.handle}
        <span
          className={`block text-xs ${handle.sync_error ? "text-bad" : handle.connected ? "text-ok" : "text-muted"}`}
        >
          {available || handle.connected
            ? connectText(handle)
            : `Connecting ${name} opens soon. Paste links for now.`}
        </span>
      </span>
      {available && (!handle.connected || handle.sync_error) && (
        <button
          type="button"
          className="btn btn-primary btn-sm"
          disabled={busy}
          onClick={connect}
        >
          Connect {name}
        </button>
      )}
      {handle.connected && (
        <button
          type="button"
          className="text-xs text-muted underline"
          disabled={busy}
          onClick={() =>
            run(
              () =>
                api("/socials/connect", {
                  method: "DELETE",
                  body: { handle: handle.id },
                }),
              "Disconnected.",
            )
          }
        >
          Disconnect
        </button>
      )}
    </div>
  );
}

function HandleField({
  label,
  value,
  onChange,
  locked,
  disabled,
}: {
  label: string;
  value: string;
  onChange: (v: string) => void;
  locked: boolean;
  disabled: boolean;
}) {
  return (
    <label className="block">
      <span className="text-xs font-semibold text-muted uppercase">
        {label}
      </span>
      <input
        className="input mt-1"
        placeholder="@handle"
        value={value}
        disabled={locked || disabled}
        onChange={(e) => onChange(e.target.value)}
      />
      {locked && (
        <span className="text-xs text-muted">
          Locked for this month. Staff can change it.
        </span>
      )}
    </label>
  );
}
