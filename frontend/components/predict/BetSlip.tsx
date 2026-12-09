"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { createPortal } from "react-dom";

import { api, ApiError } from "@/lib/api";
import {
  coins,
  combinedOdds,
  isBuilder,
  MAX_PER_MATCH,
  MAX_PICKS,
  MAX_RETURN,
  MIN_STAKE,
  multipleReturn,
  newKey,
  showOdds,
  slipProblem,
  slipMaxStake,
  stakeProblem,
  type Bet,
  type Multiple,
  type OddsFormat,
  type Quote,
  type SlipPick,
} from "@/lib/predictions";

import { useOddsFormat } from "./oddsFormat";
import { NOTE } from "./PredictNav";
import { useSlip } from "./slip";
import { useWallet } from "./useWallet";

const QUICK = [10, 100, 500, 1000, 5000];

type Review = { picks: SlipPick[]; stake: number; key: string };
type Placed = { kind: "single"; bet: Bet } | { kind: "multiple"; multiple: Multiple };
type Refusal = { code?: string; detail?: string; market?: number; odds?: string; markets?: number[] };
/** The server's price for the slip as it was when asked (``sig``), or why it refused. */
type Priced = { sig: string; quote?: Quote; error?: string; markets?: number[] };

const signature = (picks: SlipPick[]) => picks.map((p) => `${p.market}:${p.outcome}:${p.odds}`).join(",");

/** The bet slip: a bar along the bottom of every prediction page that opens into the slip.
 * One pick is placed as a single, two or more as a multiple. */
export default function BetSlip() {
  const slip = useSlip();
  const { state: wallet, setBalance } = useWallet();
  const [format] = useOddsFormat();
  const [stake, setStake] = useState("100");
  const [review, setReview] = useState<Review | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [flagged, setFlagged] = useState<number[]>([]);
  const [placed, setPlaced] = useState<Placed | null>(null);

  const { picks } = slip;
  const builder = picks.length > 1 && isBuilder(picks);
  const sig = signature(picks);
  const [priced, setPriced] = useState<Priced | null>(null);
  // Picks on the same match: the server works out what each counts for. Asked again whenever
  // the picks or their odds change; an answer for an older slip is ignored.
  useEffect(() => {
    if (!builder) return;
    let live = true;
    api<Quote>("/predictions/multiples/quote", { method: "POST", body: { picks: slip.picks.map((p) => ({ market: p.market, outcome: p.outcome })) } })
      .then((quote) => live && setPriced({ sig, quote }))
      .catch((e) => {
        const data = e instanceof ApiError ? (e.data as Refusal | null) : null;
        if (live) setPriced({ sig, error: data?.detail ?? "Couldn't work out the bet builder odds. Try again.", markets: data?.markets });
      });
    return () => {
      live = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps -- sig stands for the picks
  }, [sig, builder]);

  // Nothing on the server render: the picks are only known in the browser.
  if ((picks.length === 0 && !placed) || typeof document === "undefined") return null;

  const balance = wallet.kind === "ok" ? wallet.wallet.balance : null;
  const price = builder && priced?.sig === sig ? priced : null;
  const counted = new Map((price?.quote?.picks ?? []).map((q) => [q.market, q]));
  const odds = picks.map((p) => counted.get(p.market)?.counted ?? p.odds);
  const multiple = picks.length > 1;
  const pricing = builder && !price;
  const shown = pricing ? "…" : showOdds(multiple ? combinedOdds(odds) : (odds[0] ?? "1.00"), format);
  const kind = builder ? "Bet builder" : multiple ? "Multiple" : "Single";
  const maxStake = slipMaxStake(picks);
  const stakeNote = stakeProblem(stake, balance, maxStake);
  const picksNote = slipProblem(picks) ?? price?.error ?? null;
  const marked = [...flagged, ...(price?.markets ?? [])];
  const amount = stakeNote ? 0 : Number(stake);
  const returns = multipleReturn(amount, odds);

  async function confirm() {
    if (!review) return;
    setBusy(true);
    setError(null);
    try {
      if (review.picks.length === 1) {
        const [p] = review.picks;
        const bet = await api<Bet & { balance: number }>("/predictions/bets", {
          method: "POST",
          body: { market: p.market, outcome: p.outcome, stake: review.stake, client_key: review.key, expected_odds: p.odds },
        });
        setBalance(bet.balance);
        setPlaced({ kind: "single", bet });
      } else {
        const made = await api<Multiple & { balance: number }>("/predictions/multiples", {
          method: "POST",
          body: {
            picks: review.picks.map((p) => ({ market: p.market, outcome: p.outcome, expected_odds: p.odds })),
            stake: review.stake,
            client_key: review.key,
          },
        });
        setBalance(made.balance);
        setPlaced({ kind: "multiple", multiple: made });
      }
      slip.clear();
      setFlagged([]);
      setReview(null);
    } catch (e) {
      const data = e instanceof ApiError ? (e.data as Refusal | null) : null;
      if (data?.code) {
        // Something changed: show it on the slip and ask again with a new confirmation.
        setReview(null);
        // A single's refusal doesn't name the market: it's the only pick.
        const market = data.market ?? (review.picks.length === 1 ? review.picks[0].market : undefined);
        if (data.code === "odds_changed" && data.odds && market !== undefined) slip.setOdds(market, data.odds);
        setFlagged(data.markets ?? (market !== undefined ? [market] : []));
      }
      setError(data?.detail ?? (e instanceof ApiError ? e.message : "No connection. Your DC weren't touched if this didn't go through; check My predictions."));
    } finally {
      setBusy(false);
    }
  }

  // Into <body>: page transitions transform the page, which would carry a fixed bar with it.
  return createPortal(
    <>
      {/* Above the phone tab bar (its height is 0 on wider screens). */}
      <div className="fixed inset-x-0 bottom-[calc(var(--bottom-nav-h)+env(safe-area-inset-bottom))] z-30 px-2 pb-2 sm:left-auto sm:right-4 sm:bottom-[calc(var(--bottom-nav-h)+1rem)] sm:w-96 sm:px-0 sm:pb-0">
        <div className="card overflow-hidden border-t-[3px] border-t-accent shadow-2xl shadow-black/60">
          <button
            type="button"
            className="flex w-full items-center gap-3 border-b border-line px-4 py-3.5 text-left"
            aria-expanded={slip.open}
            onClick={() => slip.setOpen(!slip.open)}
          >
            <span className="font-display text-2xl leading-none font-extrabold uppercase">
              Bet slip{picks.length > 0 && <span className="text-accent"> · {picks.length}</span>}
            </span>
            <span className="ml-auto font-mono text-[11px] tracking-[0.14em] text-muted uppercase">{picks.length === 0 ? "Placed" : `${kind} @ ${shown}`}</span>
            <span aria-hidden className="text-muted">
              {slip.open ? "▾" : "▴"}
            </span>
          </button>

          {slip.open && (
            <div className="max-h-[70vh] space-y-3 overflow-y-auto p-4 text-sm">
              {placed && picks.length === 0 ? (
                <PlacedNote placed={placed} format={format} onDone={() => setPlaced(null)} />
              ) : (
                <>
                  <ul className="space-y-1.5">
                    {picks.map((p) => {
                      const q = counted.get(p.market);
                      const cut = q && q.counted !== p.odds;
                      return (
                        <li
                          key={p.market}
                          className={`flex items-start gap-2 border bg-panel-2 px-2 py-1.5 ${marked.includes(p.market) ? "border-bad" : "border-line"}`}
                        >
                          <span className="min-w-0 flex-1">
                            <span className="block truncate font-semibold">{p.label}</span>
                            <Link href={`/predict/markets/${p.market}`} className="block truncate text-xs text-muted hover:text-accent">
                              {p.marketTitle}
                              {p.fixture ? ` · ${p.fixture.title}` : ""}
                            </Link>
                            {q?.note && <span className="block text-xs text-accent">{q.note}</span>}
                          </span>
                          <span className="text-right">
                            {cut && <s className="block text-xs text-muted">{showOdds(p.odds, format)}</s>}
                            <span className="text-[17px] font-bold tabular-nums">{showOdds(q?.counted ?? p.odds, format)}</span>
                          </span>
                          <button
                            type="button"
                            className="px-1 text-muted hover:text-bad"
                            aria-label={`Remove ${p.label}`}
                            onClick={() => {
                              slip.remove(p.market);
                              setFlagged(flagged.filter((m) => m !== p.market));
                              setError(null);
                            }}
                          >
                            ×
                          </button>
                        </li>
                      );
                    })}
                  </ul>
                  {builder ? (
                    <p className="text-xs text-muted">
                      Bet builder: picks in the same match go together, so their odds are cut before they multiply. Every pick has to win. Up to {MAX_PER_MATCH}{" "}
                      picks per match and {MAX_PICKS} in all.
                    </p>
                  ) : (
                    multiple && (
                      <p className="text-xs text-muted">
                        Multiple: the odds multiply and every pick has to win. A refunded pick drops out and the rest still count. Up to {MAX_PICKS} picks.
                      </p>
                    )
                  )}
                  {picksNote ? (
                    <p className="text-bad">{picksNote}</p>
                  ) : wallet.kind !== "ok" ? (
                    <p className="text-muted">
                      {wallet.kind === "staff" ? (
                        "League staff can't play."
                      ) : (
                        <>
                          <Link href="/auth/signup" className="text-accent hover:underline">
                            Sign up
                          </Link>{" "}
                          or{" "}
                          <Link href="/auth/login?next=/predict" className="text-accent hover:underline">
                            sign in
                          </Link>{" "}
                          to place it.
                        </>
                      )}
                    </p>
                  ) : (
                    <>
                      <label className="block">
                        <span className="font-mono text-[11px] tracking-[0.14em] text-muted uppercase">
                          {maxStake === null ? `Stake (${MIN_STAKE} DC or more)` : `Stake (${MIN_STAKE} to ${maxStake} DC)`}
                        </span>
                        <input className="input mt-1" inputMode="numeric" value={stake} onChange={(e) => setStake(e.target.value)} aria-invalid={!!stakeNote} />
                      </label>
                      <div className="flex flex-wrap gap-1">
                        {QUICK.filter((q) => maxStake === null || q <= maxStake).map((q) => (
                          <button key={q} type="button" className="btn btn-outline btn-sm min-w-14" onClick={() => setStake(String(q))}>
                            {q}
                          </button>
                        ))}
                      </div>
                      {stakeNote ? (
                        <p className="text-bad">{stakeNote}</p>
                      ) : (
                        <dl className="grid grid-cols-2 gap-y-1">
                          <dt className="text-muted">Odds</dt>
                          <dd className="text-right">{shown}</dd>
                          <dt className="text-muted">Returns if it wins</dt>
                          <dd className="text-right font-display text-2xl leading-none font-black text-accent">{coins(returns)}</dd>
                          <dt className="text-muted">Profit</dt>
                          <dd className="text-right font-semibold text-ok">{coins(returns - amount)}</dd>
                          <dt className="text-muted">Your DC</dt>
                          <dd className="text-right">{balance !== null ? coins(balance) : "–"}</dd>
                        </dl>
                      )}
                      {multiple && returns >= MAX_RETURN && <p className="text-xs text-muted">Returns are capped at {coins(MAX_RETURN)}.</p>}
                      <button
                        type="button"
                        className="btn btn-primary w-full"
                        disabled={!!stakeNote || pricing}
                        onClick={() => {
                          setError(null);
                          setReview({ picks, stake: amount, key: newKey() });
                        }}
                      >
                        {pricing
                          ? "Working out the odds..."
                          : `Review ${builder ? `${picks.length}-pick bet builder` : multiple ? `${picks.length}-pick multiple` : "prediction"}`}
                      </button>
                    </>
                  )}
                  {error && <p className="text-bad">{error}</p>}
                  <div className="flex items-center justify-between text-xs">
                    <button type="button" className="text-muted hover:text-bad" onClick={() => slip.clear()}>
                      Clear slip
                    </button>
                    <span className="text-muted">DC: play coins only</span>
                  </div>
                </>
              )}
            </div>
          )}
        </div>
      </div>

      {review && (
        <div
          className="fixed inset-0 z-[60] flex items-end justify-center bg-black/70 p-4 pb-[calc(1rem+env(safe-area-inset-bottom))] sm:items-center"
          role="dialog"
          aria-modal="true"
          aria-label="Confirm prediction"
        >
          <div className="card page-enter max-h-[90vh] w-full max-w-sm overflow-y-auto p-5">
            <h3 className="font-display text-2xl uppercase">
              {review.picks.length > 1 ? `Confirm ${review.picks.length}-pick ${builder ? "bet builder" : "multiple"}` : "Confirm prediction"}
            </h3>
            <ul className="mt-3 space-y-1 text-sm">
              {review.picks.map((p) => (
                <li key={p.market} className="flex gap-2">
                  <span className="min-w-0 flex-1">
                    <b>{p.label}</b>
                    <span className="block truncate text-xs text-muted">{p.marketTitle}</span>
                  </span>
                  <span className="text-accent">{showOdds(counted.get(p.market)?.counted ?? p.odds, format)}</span>
                </li>
              ))}
            </ul>
            <dl className="mt-4 grid grid-cols-2 gap-y-1.5 text-sm">
              <dt className="text-muted">Stake</dt>
              <dd className="text-right">{coins(review.stake)}</dd>
              <dt className="text-muted">Odds</dt>
              <dd className="text-right">{shown}</dd>
              <dt className="text-muted">Returns if it wins</dt>
              <dd className="text-right font-semibold">{coins(multipleReturn(review.stake, odds))}</dd>
              <dt className="text-muted">DC after</dt>
              <dd className="text-right">{balance !== null ? coins(balance - review.stake) : "–"}</dd>
            </dl>
            <p className="mt-3 text-xs text-muted">
              {review.picks.length > 1 ? "If any pick loses, the whole stake is gone." : "If it loses, the stake is gone."} The odds are fixed once you confirm.{" "}
              {NOTE}
            </p>
            {error && <p className="mt-2 text-sm text-bad">{error}</p>}
            <div className="mt-4 grid grid-cols-2 gap-2">
              <button type="button" className="btn" onClick={() => setReview(null)} disabled={busy}>
                Back
              </button>
              {/* A retry after a network error reuses the same key, so it can't be a second bet. */}
              <button type="button" className="btn btn-primary" onClick={confirm} disabled={busy}>
                {busy ? "Placing..." : "Confirm"}
              </button>
            </div>
          </div>
        </div>
      )}
    </>,
    document.body,
  );
}

function PlacedNote({ placed, format, onDone }: { placed: Placed; format: OddsFormat; onDone: () => void }) {
  return (
    <div className="space-y-2">
      <p className="font-display text-2xl text-ok uppercase">{placed.kind === "multiple" ? "Multiple placed" : "Prediction placed"}</p>
      {placed.kind === "single" ? (
        <p>
          {placed.bet.outcome.label} · {coins(placed.bet.stake)} at {showOdds(placed.bet.odds_accepted, format)}. Pays {coins(placed.bet.potential_return)} if
          it wins.
        </p>
      ) : (
        <p>
          {placed.multiple.picks.length} picks · {coins(placed.multiple.stake)} at {showOdds(placed.multiple.odds, format)}. Pays{" "}
          {coins(placed.multiple.potential_return)} if every pick wins.
        </p>
      )}
      <div className="grid grid-cols-2 gap-2">
        <Link href="/predict/mine" className="btn" onClick={onDone}>
          My predictions
        </Link>
        <button type="button" className="btn" onClick={onDone}>
          Done
        </button>
      </div>
    </div>
  );
}
