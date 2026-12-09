import Link from "next/link";

import { teamTag, type TeamRef } from "@/lib/league";

const BOX = {
  sm: "h-[26px] w-[38px] text-[11px]",
  md: "h-7 w-10 text-[11px]",
  lg: "h-12 w-16 text-base",
  xl: "h-20 w-24 text-2xl sm:h-24 sm:w-28 sm:text-3xl",
};

/** A team's mark: its logo, or its tag on a square mono plate (the light plate for #1). */
export function TeamMark({ team, size = "sm", lead = false }: { team: TeamRef; size?: keyof typeof BOX; lead?: boolean }) {
  const box = BOX[size];
  return team.logo ? (
    // eslint-disable-next-line @next/next/no-img-element
    <img src={team.logo} alt="" className={`${box} shrink-0 object-contain`} loading="lazy" />
  ) : (
    <span className={`plate ${box} ${lead ? "plate-1" : ""}`} aria-hidden>
      {teamTag(team)}
    </span>
  );
}

/** A team's mark and name, linking to its page. */
export default function TeamBadge({
  team,
  link = true,
  size = "sm",
  wrap = false,
}: {
  team: TeamRef;
  link?: boolean;
  size?: "sm" | "lg";
  /** Let a long name run onto a second line instead of cutting it off. */
  wrap?: boolean;
}) {
  if (size === "lg") return <TeamMark team={team} size="lg" />;
  const body = (
    <span className="flex min-w-0 items-center gap-2.5">
      {/* In wrapping tables the logo gives its room to the name on phones. */}
      <span className={wrap ? "hidden sm:contents" : "contents"}>
        <TeamMark team={team} />
      </span>
      <span className={`font-semibold ${wrap ? "line-clamp-2 text-[13px] leading-tight sm:text-sm" : "truncate"}`}>{team.name}</span>
    </span>
  );
  return link ? (
    <Link href={`/teams/${team.slug}`} className="min-w-0 transition-colors hover:text-accent">
      {body}
    </Link>
  ) : (
    body
  );
}
