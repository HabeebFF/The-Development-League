"use client";

import { useCallback, useEffect, useState } from "react";

import { api } from "@/lib/api";
import {
  LEVELS,
  type Partner,
  type PartnerLevel,
  type PartnersList,
  type PartnerUsage,
  partnerBase,
  stateText,
} from "@/lib/partners";

const when = (iso: string | null) =>
  iso ? new Date(iso).toLocaleString() : "Never";

/** Staff > Partners: make keys, pause, change level, rotate, revoke, and see each key's calls. */
export default function PartnersManager() {
  const [data, setData] = useState<PartnersList | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [newKey, setNewKey] = useState<{ name: string; key: string } | null>(
    null,
  );
  const [usage, setUsage] = useState<PartnerUsage | null>(null);
  const [busy, setBusy] = useState<number | null>(null);

  const load = useCallback(() => {
    api<PartnersList>("/admin/partners")
      .then(setData)
      .catch((e) =>
        setError(e instanceof Error ? e.message : "Couldn't load partners."),
      );
  }, []);
  useEffect(load, [load]);

  async function act(id: number, run: () => Promise<unknown>) {
    setBusy(id);
    setError(null);
    try {
      await run();
      load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "That didn't work.");
    } finally {
      setBusy(null);
    }
  }

  const patch = (p: Partner, body: Partial<Partner>) =>
    act(p.id, () => api(`/admin/partners/${p.id}`, { method: "PATCH", body }));
  const rotate = (p: Partner) =>
    act(p.id, async () => {
      if (
        !window.confirm(
          `Make a new key for ${p.name}? Their old key stops working straight away.`,
        )
      )
        return;
      const r = await api<{ key: string }>(`/admin/partners/${p.id}/rotate`, {
        method: "POST",
      });
      setNewKey({ name: p.name, key: r.key });
    });
  const revoke = (p: Partner) =>
    act(p.id, async () => {
      if (
        !window.confirm(
          `Revoke ${p.name}'s key for good? You can make them a new partner later.`,
        )
      )
        return;
      await api(`/admin/partners/${p.id}`, { method: "DELETE" });
    });
  const showUsage = (p: Partner) =>
    api<PartnerUsage>(`/admin/partners/${p.id}/usage`).then(setUsage);

  const base =
    typeof window === "undefined" ? "" : partnerBase(window.location.origin);

  return (
    <div className="mt-6 space-y-6">
      {newKey && (
        <KeyShown
          name={newKey.name}
          value={newKey.key}
          base={base}
          onClose={() => setNewKey(null)}
        />
      )}
      {data && (
        <NewPartner
          tournaments={data.tournaments}
          onMade={(name, key) => (setNewKey({ name, key }), load())}
        />
      )}
      {error && <p className="text-sm text-bad">{error}</p>}
      {data && (
        <p className="text-sm text-muted">
          Address: <code>{base}</code> · each key can make{" "}
          {data.calls_per_hour.toLocaleString()} calls an hour.
        </p>
      )}
      {data && data.partners.length === 0 && (
        <p className="text-sm text-muted">No partners yet.</p>
      )}
      <div className="grid gap-4 md:grid-cols-2">
        {data?.partners.map((p) => (
          <div key={p.id} className="card p-4 text-sm">
            <div className="flex items-center justify-between gap-2">
              <h2 className="font-display text-2xl uppercase">{p.name}</h2>
              <span
                className={`chip ${p.state === "active" ? "chip-gold" : ""}`}
              >
                {stateText(p.state)}
              </span>
            </div>
            <p className="text-xs text-muted">
              Key {p.key_hint}… · {p.contact_email || "no email"} · last used{" "}
              {when(p.last_used_at)}
            </p>
            <p className="mt-1 text-xs text-muted">
              {p.calls_this_hour} calls this hour · {p.calls_today} today
              {p.tournaments.length > 0 &&
                ` · only ${p.tournaments.join(", ")}`}
              {p.expires_on && ` · ends ${p.expires_on}`}
            </p>
            {p.state !== "revoked" && (
              <>
                <div className="mt-3 flex flex-wrap gap-2">
                  {(Object.keys(LEVELS) as PartnerLevel[]).map((l) => (
                    <button
                      key={l}
                      type="button"
                      className={`chip ${p.level === l ? "chip-gold" : ""}`}
                      disabled={busy === p.id}
                      onClick={() => p.level !== l && patch(p, { level: l })}
                    >
                      {LEVELS[l].name}
                    </button>
                  ))}
                </div>
                <p className="mt-1 text-xs text-muted">
                  {LEVELS[p.level].text}
                </p>
                <div className="mt-3 flex flex-wrap gap-2">
                  <button
                    type="button"
                    className="btn btn-outline btn-sm"
                    disabled={busy === p.id}
                    onClick={() => patch(p, { active: !p.active })}
                  >
                    {p.active ? "Pause" : "Turn back on"}
                  </button>
                  <button
                    type="button"
                    className="btn btn-outline btn-sm"
                    disabled={busy === p.id}
                    onClick={() => rotate(p)}
                  >
                    New key
                  </button>
                  <button
                    type="button"
                    className="btn btn-outline btn-sm"
                    onClick={() => showUsage(p)}
                  >
                    Usage
                  </button>
                  <button
                    type="button"
                    className="btn btn-outline btn-sm text-bad"
                    disabled={busy === p.id}
                    onClick={() => revoke(p)}
                  >
                    Revoke
                  </button>
                </div>
              </>
            )}
          </div>
        ))}
      </div>
      {usage && <Usage usage={usage} onClose={() => setUsage(null)} />}
    </div>
  );
}

function KeyShown({
  name,
  value,
  base,
  onClose,
}: {
  name: string;
  value: string;
  base: string;
  onClose: () => void;
}) {
  const [copied, setCopied] = useState(false);
  return (
    <div className="card border-accent p-5 text-sm">
      <h2 className="font-display text-2xl uppercase">{name}&apos;s key</h2>
      <p className="mt-1 text-bad">
        Copy it now and send it to them privately. It won&apos;t be shown again.
      </p>
      <code className="mt-3 block break-all rounded bg-black/40 p-3">
        {value}
      </code>
      <p className="mt-2 text-xs text-muted">
        They send it with every call:{" "}
        <code>Authorization: Bearer {value.slice(0, 13)}…</code> to{" "}
        <code>{base}</code>
      </p>
      <div className="mt-3 flex gap-2">
        <button
          type="button"
          className="btn btn-primary btn-sm"
          onClick={() =>
            navigator.clipboard.writeText(value).then(() => setCopied(true))
          }
        >
          {copied ? "Copied" : "Copy key"}
        </button>
        <button
          type="button"
          className="btn btn-outline btn-sm"
          onClick={onClose}
        >
          Done
        </button>
      </div>
    </div>
  );
}

function NewPartner({
  tournaments,
  onMade,
}: {
  tournaments: PartnersList["tournaments"];
  onMade: (name: string, key: string) => void;
}) {
  const [form, setForm] = useState({
    name: "",
    contact_email: "",
    level: "RESULTS" as PartnerLevel,
    expires_on: "",
    tournaments: [] as string[],
  });
  const [msg, setMsg] = useState<string | null>(null);
  async function make() {
    setMsg(null);
    try {
      const r = await api<{ key: string; partner: Partner }>(
        "/admin/partners",
        {
          method: "POST",
          body: { ...form, expires_on: form.expires_on || null },
        },
      );
      onMade(r.partner.name, r.key);
      setForm({
        name: "",
        contact_email: "",
        level: "RESULTS",
        expires_on: "",
        tournaments: [],
      });
    } catch (e) {
      setMsg(e instanceof Error ? e.message : "Couldn't make the key.");
    }
  }
  const toggle = (slug: string) =>
    setForm({
      ...form,
      tournaments: form.tournaments.includes(slug)
        ? form.tournaments.filter((s) => s !== slug)
        : [...form.tournaments, slug],
    });
  return (
    <div className="card p-5 text-sm">
      <h2 className="font-display text-2xl uppercase">New partner</h2>
      <div className="mt-3 grid gap-3 sm:grid-cols-3">
        <label className="block">
          <span className="text-xs font-semibold text-muted uppercase">
            Organisation
          </span>
          <input
            className="input mt-1"
            value={form.name}
            placeholder="AFC"
            onChange={(e) => setForm({ ...form, name: e.target.value })}
          />
        </label>
        <label className="block">
          <span className="text-xs font-semibold text-muted uppercase">
            Contact email
          </span>
          <input
            className="input mt-1"
            type="email"
            value={form.contact_email}
            onChange={(e) =>
              setForm({ ...form, contact_email: e.target.value })
            }
          />
        </label>
        <label className="block">
          <span className="text-xs font-semibold text-muted uppercase">
            Ends on (optional)
          </span>
          <input
            className="input mt-1"
            type="date"
            value={form.expires_on}
            onChange={(e) => setForm({ ...form, expires_on: e.target.value })}
          />
        </label>
      </div>
      <p className="mt-3 text-xs font-semibold text-muted uppercase">
        What they can see
      </p>
      <div className="mt-1 grid gap-2 sm:grid-cols-2">
        {(Object.keys(LEVELS) as PartnerLevel[]).map((l) => (
          <button
            key={l}
            type="button"
            className={`card p-3 text-left ${form.level === l ? "border-accent" : ""}`}
            onClick={() => setForm({ ...form, level: l })}
          >
            <b>{LEVELS[l].name}</b>
            <span className="mt-1 block text-xs text-muted">
              {LEVELS[l].text}
            </span>
          </button>
        ))}
      </div>
      {tournaments.length > 0 && (
        <>
          <p className="mt-3 text-xs font-semibold text-muted uppercase">
            Only these tournaments (leave empty for everything, scrims too)
          </p>
          <div className="mt-1 flex flex-wrap gap-2">
            {tournaments.map((t) => (
              <button
                key={t.slug}
                type="button"
                className={`chip ${form.tournaments.includes(t.slug) ? "chip-gold" : ""}`}
                onClick={() => toggle(t.slug)}
              >
                {t.name}
              </button>
            ))}
          </div>
        </>
      )}
      <button
        type="button"
        className="btn btn-primary btn-sm mt-4"
        disabled={!form.name.trim()}
        onClick={make}
      >
        Make key
      </button>
      {msg && <span className="ml-3 text-xs text-bad">{msg}</span>}
    </div>
  );
}

function Usage({
  usage,
  onClose,
}: {
  usage: PartnerUsage;
  onClose: () => void;
}) {
  return (
    <div className="card p-5 text-sm">
      <div className="flex items-center justify-between">
        <h2 className="font-display text-2xl uppercase">
          {usage.partner.name}: usage
        </h2>
        <button
          type="button"
          className="btn btn-outline btn-sm"
          onClick={onClose}
        >
          Close
        </button>
      </div>
      <p className="mt-2 text-xs font-semibold text-muted uppercase">
        Last 14 days
      </p>
      {usage.days.length === 0 ? (
        <p className="text-muted">No calls yet.</p>
      ) : (
        <ul className="mt-1 grid grid-cols-2 gap-1 sm:grid-cols-4">
          {usage.days.map((d) => (
            <li key={d.day}>
              {d.day}: <b>{d.calls}</b> calls
            </li>
          ))}
        </ul>
      )}
      <p className="mt-4 text-xs font-semibold text-muted uppercase">
        Last 50 calls
      </p>
      <div className="mt-1 overflow-x-auto">
        <table className="w-full text-xs">
          <tbody>
            {usage.recent.map((c, i) => (
              <tr key={i} className="border-t border-white/5">
                <td className="py-1 pr-3 whitespace-nowrap text-muted">
                  {when(c.at)}
                </td>
                <td className={`pr-3 ${c.status >= 400 ? "text-bad" : ""}`}>
                  {c.status}
                </td>
                <td className="break-all">{c.path}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
