import Link from "next/link";

import { mapName, teamTag } from "@/lib/league";

/** Maps with bundled art in /public/maps (the same images the map tools use, shrunk for cards). */
const MAP_ART = new Set(["bermuda", "purgatory", "kalahari", "nexterra", "solara"]);

/** The bundled art for a map, or null for a map we have no picture of. */
export function mapArt(slug: string | null): string | null {
  return slug && MAP_ART.has(slug) ? `/maps/${slug}.webp` : null;
}

export type MatchCardTeam = { name: string; tag?: string | null; kills?: number | null; points?: number | null };
export type MatchCardMvp = { name: string; kills: number; damage?: number | null };

/**
 * One match as a broadcast lower-third (design system "Card / Match"): a gold rule on top (red when
 * live), the map as a mono kicker with the day and match number, the Booyah team big with its plate,
 * then #2 and #3, and the MVP along the foot.
 */
export default function MatchCard({
  href,
  map,
  label,
  booyah,
  teams,
  mvp,
  live = false,
  footer,
  className = "",
}: {
  href: string;
  map: string | null;
  label: string;
  booyah?: string | null;
  /** Teams in finishing order; the first is the Booyah. Three are shown. */
  teams?: MatchCardTeam[];
  mvp?: MatchCardMvp | null;
  live?: boolean;
  footer?: string;
  className?: string;
}) {
  const top = teams?.slice(0, 3) ?? [];
  return (
    <Link href={href} className={`group block bg-panel transition-colors hover:bg-[#17171a] ${live ? "card-rule-live" : "card-rule"} ${className}`}>
      <span className="flex items-start justify-between gap-3 px-4 pt-3">
        <span className="kicker min-w-0 leading-[1.5]">
          <span className="text-accent">{mapName(map)}</span> <span className="text-muted">· {label}</span>
        </span>
        {live ? (
          <span className="tag tag-live shrink-0">
            <span className="live-dot" aria-hidden />
            Live
          </span>
        ) : (
          <span className="tag shrink-0">Final</span>
        )}
      </span>
      {top.length > 0 ? (
        <>
          {!live && (
            <span className="block px-4 pt-2.5">
              <BooyahBadge />
            </span>
          )}
          <ol>
            {top.map((t, i) => (
              <li
                key={t.name}
                className={`flex items-center gap-2.5 px-4 ${i === 0 ? "pt-3.5 pb-3" : "border-t border-line-soft py-2.5"}`}
              >
                {i > 0 && <span className="kicker w-[22px] text-muted">#{i + 1}</span>}
                <span className={`plate ${i === 0 ? "plate-1" : ""}`}>{teamTag(t)}</span>
                <span
                  className={`min-w-0 flex-1 truncate font-display font-extrabold ${i === 0 ? "text-[26px] leading-none" : "text-[17px] leading-tight text-text-2"}`}
                >
                  {t.name}
                </span>
                {t.kills != null && <span className="shrink-0 text-xs text-muted tabular-nums">{t.kills} K</span>}
                {t.points != null && (
                  <span className={`w-[30px] shrink-0 text-right font-bold tabular-nums ${i === 0 ? "text-lg" : "text-sm"}`}>{t.points}</span>
                )}
              </li>
            ))}
          </ol>
          {mvp && (
            <span className="flex min-w-0 items-center gap-2 border-t border-line bg-[#101012] px-4 py-2.5">
              <span className="tag tag-outline">MVP</span>
              <span className="truncate text-[13px] font-semibold">{mvp.name}</span>
              <span className="shrink-0 truncate text-xs text-muted tabular-nums">
                {mvp.kills} kills{mvp.damage != null ? ` · ${mvp.damage.toLocaleString("en-GB")} dmg` : ""}
              </span>
            </span>
          )}
        </>
      ) : (
        <span className="flex items-center gap-2.5 px-4 pt-3 pb-4">
          {booyah ? (
            <>
              <BooyahBadge />
              <span className="min-w-0 flex-1 truncate font-display text-[22px] font-extrabold">{booyah}</span>
            </>
          ) : (
            <span className="text-sm text-muted">No Booyah recorded</span>
          )}
        </span>
      )}
      {footer && <span className="kicker block border-t border-line-soft px-4 py-2.5 text-accent">{footer}</span>}
    </Link>
  );
}

/** The gold "Booyah" tag for a match winner. */
export function BooyahBadge() {
  return <span className="tag tag-gold shrink-0">Booyah</span>;
}
