"use client";

import Link from "next/link";

import { useAuth } from "@/components/Auth";
import EmptyState from "@/components/ui/EmptyState";
import { coins } from "@/lib/predictions";

import { useOddsFormat } from "./oddsFormat";
import type { WalletState } from "./useWallet";


/** The odds switch and the balance (or a sign-up prompt); the section tabs above the page link the prediction pages. */
export default function PredictNav({ wallet }: { wallet: WalletState }) {
  const { me } = useAuth();
  const underage = !!me && !me.is_adult && me.age_group === "teen" && wallet.kind !== "staff";
  return (
    <div className="flex flex-col gap-2 md:flex-row md:items-center">
      {underage && (
        <p className="border-l-[3px] border-accent bg-panel-2 px-3 py-2 text-sm text-text-2">
          Predictions are for 18+ only. You can follow the markets, but you can&apos;t make picks.
        </p>
      )}
      <span className="flex items-center justify-between gap-3 md:ml-auto md:justify-end">
        <OddsSwitch />
        <Balance wallet={wallet} />
      </span>
    </div>
  );
}

/** Decimal (2.50) or fractional (6/4) odds: how this viewer likes to read them. */
function OddsSwitch() {
  const [format, setFormat] = useOddsFormat();
  return (
    <span className="segmented" role="group" aria-label="Odds format">
      {(
        [
          ["decimal", "2.50"],
          ["fractional", "6/4"],
        ] as const
      ).map(([key, label]) => (
        <button
          key={key}
          type="button"
          aria-pressed={format === key}
          title={key === "decimal" ? "Decimal odds" : "Fractional odds"}
          onClick={() => setFormat(key)}
        >
          {label}
        </button>
      ))}
    </span>
  );
}

export function Balance({ wallet }: { wallet: WalletState }) {
  if (wallet.kind === "ok")
    return (
      <span className="flex items-center gap-2">
        {wallet.wallet.bonus ? (
          <span className="chip text-ok" title="Daily bonus: DC for your first visit each day">
            +{wallet.wallet.bonus} today
          </span>
        ) : null}
        <span className="flex h-10 items-center border border-line bg-panel px-3 font-display text-2xl font-black tabular-nums" aria-label="Your Development Coins (DC)">
          {coins(wallet.wallet.balance)}
        </span>
      </span>
    );
  if (wallet.kind === "out")
    return (
      <span className="flex gap-2">
        <Link href="/auth/signup" className="btn btn-primary btn-sm">
          Sign up to play
        </Link>
        <Link href="/auth/login?next=/predict" className="btn btn-outline btn-sm">
          Sign in
        </Link>
      </span>
    );
  if (wallet.kind === "staff") return <span className="text-sm text-muted">League staff can&apos;t play.</span>;
  return null;
}

/** Shown in place of a page when predictions are off. */
export function NotOpen() {
  return <EmptyState title="Predictions aren't open yet">Check back soon. Picks use DC, a virtual coin with no cash value.</EmptyState>;
}

export const NOTE = "DC (Development Coin) are play coins: they can't be bought, cashed out or sent to anyone, and have no money value.";
