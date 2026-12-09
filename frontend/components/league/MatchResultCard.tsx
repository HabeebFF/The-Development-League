"use client";

import { matchCardData, type MatchDetail } from "@/lib/league";
import type { MatchSummary } from "@/lib/api";
import { useApi } from "@/lib/useApi";
import MatchCard from "@/components/ui/MatchCard";

/** A played match's card with its top three and MVP, loaded from the match's results. */
export default function MatchResultCard({ match, label, className = "" }: { match: MatchSummary; label: string; className?: string }) {
  const detail = useApi<MatchDetail>(`/matches/${match.id}`);
  const card = detail.data ? matchCardData(detail.data) : null;
  return (
    <MatchCard
      href={`/matches/${match.id}`}
      map={match.map}
      label={label}
      booyah={match.booyah?.name}
      teams={card?.teams.length ? card.teams : undefined}
      mvp={card?.mvp}
      className={className}
    />
  );
}
