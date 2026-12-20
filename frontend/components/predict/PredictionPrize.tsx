"use client";

import { naira, percent, type PredictionPrize as Data, toEnter } from "@/lib/monthly";
import { useApi } from "@/lib/useApi";

/** The month's ₦100k for the best prediction accuracy: the race and where I stand. */
export default function PredictionPrize() {
  const { data } = useApi<Data>("/monthly/prediction-prize");
  if (!data) return null;
  const { prize, racing, me } = data;
  const month = new Date(`${prize.month}T12:00:00Z`).toLocaleDateString("en-GB", { month: "long", year: "numeric", timeZone: "UTC" });
  return (
    <div className="card card-rule p-5 text-sm">
      <p className="text-xs font-semibold tracking-[0.2em] text-accent uppercase">{month}</p>
      <h2 className="font-display text-3xl leading-none font-extrabold uppercase">{naira(prize.amount)} prediction prize</h2>
      <p className="mt-1 text-muted">
        Best accuracy of the month wins {naira(prize.amount)}. DC can&apos;t be bought, so it&apos;s free to enter. At least {prize.min_picks}{" "}
        picks on {prize.min_nights} different nights; only picks at odds of {prize.min_odds} or more count, and only your first pick on each
        market. Fans only: players and staff can&apos;t win.
      </p>
      {prize.winner && <p className="mt-2 font-semibold text-accent">Winner: {prize.winner}</p>}
      {me && (
        <div className="mt-4 grid grid-cols-3 gap-2 rounded-lg bg-panel-2 p-3 text-center">
          <div>
            <p className="text-xs text-muted">Accuracy</p>
            <p className="font-display text-2xl font-extrabold text-accent">{me.picks ? percent(me.accuracy) : "–"}</p>
          </div>
          <div>
            <p className="text-xs text-muted">Picks</p>
            <p className="font-display text-2xl font-extrabold">
              {me.picks}/{prize.min_picks}
            </p>
          </div>
          <div>
            <p className="text-xs text-muted">Nights</p>
            <p className="font-display text-2xl font-extrabold">
              {me.nights}/{prize.min_nights}
            </p>
          </div>
          <p className="col-span-3 text-xs text-muted">
            {!me.fan ? "Players and staff can't win this prize." : toEnter(me, prize) || (me.rank ? `You're #${me.rank} in the race.` : "You're in the race.")}
          </p>
        </div>
      )}
      {racing.length > 0 ? (
        <table className="mt-4 w-full tabular-nums">
          <thead>
            <tr className="text-left text-xs text-muted uppercase">
              <th className="py-1">#</th>
              <th>Fan</th>
              <th className="text-right">Accuracy</th>
              <th className="text-right">Picks</th>
            </tr>
          </thead>
          <tbody>
            {racing.map((r) => (
              <tr key={`${r.rank}-${r.name}`} className="border-t border-line">
                <td className="py-1.5 text-muted">{r.rank}</td>
                <td className="font-semibold">{r.name}</td>
                <td className="text-right font-display text-lg font-extrabold text-accent">{percent(r.accuracy)}</td>
                <td className="text-right">{r.picks}</td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : (
        <p className="mt-4 text-muted">Nobody has made {prize.min_picks} picks yet this month.</p>
      )}
      <p className="mt-3 text-xs text-muted">Ties go to whoever made more picks. The winner confirms their name matches the bank account the prize goes to.</p>
    </div>
  );
}
