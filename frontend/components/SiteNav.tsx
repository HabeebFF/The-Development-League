"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useRef, useState, type FocusEvent, type FormEvent } from "react";

import { HOME, SECTIONS, isActive as active, meLinks, searchHref, sectionFor, type NavLink } from "@/lib/nav";
import { coins } from "@/lib/predictions";

import { useWallet } from "./predict/useWallet";
import { TdlMark } from "./ui/TdlLogo";
import PlayerAvatar from "./ui/PlayerAvatar";

import { useAuth } from "./Auth";

/** Line icons for the phone bar (24px grid, 1.8 stroke, square caps), from the design system. */
const BAR_ICON: Record<string, React.ReactNode> = {
  home: <path d="M4 11 12 4l8 7v9h-5v-6H9v6H4z" />,
  league: <path d="M5 20V10M12 20V4M19 20v-7" />,
  players: (
    <>
      <circle cx="12" cy="8" r="4" />
      <path d="M4 21c1-4 4-6 8-6s7 2 8 6" />
    </>
  ),
  predict: (
    <>
      <path d="M12 3 21 8v8l-9 5-9-5V8z" />
      <path d="M12 8v8M8 12h8" />
    </>
  ),
  me: (
    <>
      <rect x="4" y="4" width="16" height="16" />
      <circle cx="12" cy="10" r="3" />
      <path d="M7 19c1-3 3-4 5-4s4 1 5 4" />
    </>
  ),
  search: (
    <>
      <circle cx="11" cy="11" r="7" />
      <path d="m20 20-4-4" />
    </>
  ),
};

function LineIcon({ name, className = "h-[22px] w-[22px]" }: { name: string; className?: string }) {
  return (
    <svg viewBox="0 0 24 24" className={className} fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="square" aria-hidden>
      {BAR_ICON[name]}
    </svg>
  );
}

/** The DC diamond: gold with a dark centre. */
export function DcIcon({ className = "h-3.5 w-3.5" }: { className?: string }) {
  return (
    <svg viewBox="0 0 16 16" className={`shrink-0 ${className}`} aria-hidden>
      <path d="M8 1 15 8 8 15 1 8z" fill="var(--lion)" />
      <path d="M8 4.5 11.5 8 8 11.5 4.5 8z" fill="var(--bg)" />
    </svg>
  );
}

/**
 * The site's navigation, the same on every device: three sections (League, Players, Predict)
 * plus Me. Desktop: one 72px bar with the sections, search, your DC and Me. Phones: a slim top
 * bar (logo, DC, search) and a five-slot bottom bar (Home · League · Players · Predict · Me).
 * Each section's own tabs sit under the page title (see PageHeader).
 */
export default function SiteNav() {
  const path = usePathname();
  const { me, status, publicSite, site, signOut } = useAuth();
  const sections = SECTIONS.filter((s) => !s.flag || site[s.flag]);
  const signedIn = status === "in";
  // Visitors see the league pages too while the site is public.
  const shown = signedIn || publicSite === true;
  const mine = meLinks(signedIn ? me : null);
  const section = sectionFor(path);
  const meOn = !section && path !== "/" && mine.some((l) => active(path, l.href));
  const [sheet, setSheet] = useState(false);
  const [searching, setSearching] = useState(false);
  // Close the phone sheet and search whenever the page changes.
  const [openedOn, setOpenedOn] = useState(path);
  if (openedOn !== path) {
    setOpenedOn(path);
    setSheet(false);
    setSearching(false);
  }
  useEffect(() => {
    if (!sheet && !searching) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== "Escape") return;
      setSheet(false);
      setSearching(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [sheet, searching]);
  const login = `/auth/login?next=${encodeURIComponent(path)}`;

  return (
    <>
      <header className="sticky top-0 z-30 h-[var(--header-h)] border-b border-line-soft bg-bg md:border-line">
        <nav className="mx-auto flex h-full max-w-7xl items-center gap-4 px-4 md:gap-12" aria-label="Site">
          <Link href="/" className="flex min-h-11 shrink-0 items-center gap-2.5 md:gap-3" aria-label="The Development League, home">
            <TdlMark className="h-5 w-auto md:h-6" />
            <span className="font-display text-xl leading-none font-extrabold tracking-[0.02em] md:hidden">TDL</span>
            <span className="hidden flex-col gap-0.5 font-display text-[17px] leading-none font-extrabold tracking-[0.04em] md:flex">
              <span>The Development</span>
              <span className="text-accent">League</span>
            </span>
          </Link>

          {shown && (
            <div className="hidden h-full items-center gap-9 md:flex">
              {sections.map((s) => {
                const on = section?.key === s.key;
                return (
                  <Link
                    key={s.key}
                    href={s.href}
                    aria-current={on ? "page" : undefined}
                    className={`flex h-full items-center text-[15px] font-semibold transition-colors ${
                      on ? "text-text shadow-[inset_0_-3px_0_var(--lion)]" : "text-muted hover:text-text"
                    }`}
                  >
                    {s.label}
                  </Link>
                );
              })}
            </div>
          )}

          <div className="ml-auto flex items-center gap-3 md:gap-4">
            {shown && <SearchBox className="hidden w-[260px] lg:flex" />}
            {signedIn && site.predictions && <DcChip />}
            {shown && (
              <button
                type="button"
                className="flex h-11 w-11 items-center justify-center text-text lg:hidden"
                onClick={() => setSearching((o) => !o)}
                aria-expanded={searching}
                aria-label="Search teams and players"
              >
                <LineIcon name="search" />
              </button>
            )}
            {signedIn ? (
              <MeMenu links={mine} on={meOn} name={me?.display_name ?? "Me"} photo={me?.player?.photo} onSignOut={signOut} />
            ) : status === "out" ? (
              <span className="flex items-center gap-2">
                <Link href={login} className={`btn btn-sm ${site.signup ? "btn-outline hidden md:inline-flex" : "btn-primary"}`}>
                  Sign in
                </Link>
                {site.signup && (
                  <Link href="/auth/signup" className="btn btn-primary btn-sm">
                    Sign up
                  </Link>
                )}
              </span>
            ) : null}
          </div>
        </nav>
        {searching && shown && (
          <div className="border-b border-line bg-bg px-4 py-3 lg:hidden">
            <SearchBox autoFocus className="flex w-full" />
          </div>
        )}
      </header>

      {sheet && shown && (
        <div className="fixed inset-0 z-40 md:hidden" onClick={() => setSheet(false)}>
          <div className="absolute inset-0 bg-black/70" />
          <div
            className="page-enter absolute inset-x-0 bottom-0 max-h-[85vh] overflow-y-auto border-t border-line bg-panel px-4 pt-4 pb-[calc(var(--bottom-nav-h)+env(safe-area-inset-bottom)+1rem)]"
            onClick={(e) => e.stopPropagation()}
            role="dialog"
            aria-label="Me"
          >
            <div className="flex items-center justify-between">
              <p className="flex min-w-0 items-center gap-3">
                {signedIn ? (
                  <>
                    <PlayerAvatar src={me?.player?.photo} name={me?.display_name ?? "?"} size="md" />
                    <span className="min-w-0">
                      <span className="block truncate font-display text-2xl">{me?.display_name}</span>
                      <span className="kicker block text-muted">{me?.player ? "League player" : me?.staff_role ? "Staff" : "Fan"}</span>
                    </span>
                  </>
                ) : (
                  <span className="kicker">Join the league</span>
                )}
              </p>
              <button type="button" className="flex h-11 w-11 items-center justify-center text-2xl leading-none text-muted" onClick={() => setSheet(false)} aria-label="Close">
                &times;
              </button>
            </div>
            {signedIn ? (
              <div className="mt-3">
                {mine.map((l) => (
                  <MenuRow key={l.href} link={l} on={active(path, l.href)} />
                ))}
                <button type="button" onClick={signOut} className="btn btn-outline mt-4 w-full">
                  Sign out
                </button>
              </div>
            ) : (
              <div className="mt-3">
                <p className="text-sm text-muted">
                  A free account gets you 1,000 DC to predict matches, a fan card, and, if you play in the league, your own player card and team pages.
                </p>
                <div className="mt-4 grid grid-cols-2 gap-2">
                  {site.signup && (
                    <Link href="/auth/signup" className="btn btn-primary">
                      Sign up
                    </Link>
                  )}
                  <Link href={login} className={`btn btn-outline ${site.signup ? "" : "col-span-2"}`}>
                    Sign in
                  </Link>
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      <nav
        className={`fixed inset-x-0 bottom-0 z-50 ${shown ? "" : "hidden"} border-t border-line bg-bg pb-[env(safe-area-inset-bottom)] md:hidden`}
        aria-label="Main"
      >
        <div className="grid h-[var(--bottom-nav-h)]" style={{ gridTemplateColumns: `repeat(${sections.length + 2}, minmax(0, 1fr))` }}>
          {[{ key: "home", label: HOME.label, href: "/" }, ...sections].map((s) => {
            const on = !sheet && (s.key === "home" ? path === "/" : section?.key === s.key);
            return (
              <Link key={s.key} href={s.href} className={`${TAB} ${on ? "font-semibold text-accent" : "text-muted"}`} aria-current={on ? "page" : undefined}>
                {on && <span className={TAB_ON} aria-hidden />}
                <LineIcon name={s.key} />
                {s.label}
              </Link>
            );
          })}
          <button type="button" className={`${TAB} ${sheet || meOn ? "font-semibold text-accent" : "text-muted"}`} onClick={() => setSheet((o) => !o)} aria-expanded={sheet}>
            {(sheet || meOn) && <span className={TAB_ON} aria-hidden />}
            <LineIcon name="me" />
            Me
          </button>
        </div>
      </nav>
    </>
  );
}

const TAB = "relative flex min-h-11 flex-col items-center justify-center gap-1 text-[11px] font-medium transition-colors";
const TAB_ON = "absolute inset-x-[22px] top-0 h-0.5 bg-accent";

/** "Teams, players, IGNs": sends the search to the ratings table, which lists every player and team. */
function SearchBox({ className = "", autoFocus = false }: { className?: string; autoFocus?: boolean }) {
  const router = useRouter();
  const [q, setQ] = useState("");
  const submit = (e: FormEvent) => {
    e.preventDefault();
    router.push(searchHref(q));
  };
  return (
    <form role="search" onSubmit={submit} className={`h-10 items-center gap-2.5 border border-line px-3 focus-within:border-accent ${className}`}>
      <LineIcon name="search" className="h-[18px] w-[18px] shrink-0 text-muted" />
      <input
        type="search"
        value={q}
        onChange={(e) => setQ(e.target.value)}
        placeholder="Teams, players, IGNs"
        aria-label="Search teams and players"
        autoFocus={autoFocus}
        enterKeyHint="search"
        className="min-w-0 flex-1 bg-transparent text-sm text-text outline-none placeholder:text-muted [&::-webkit-search-cancel-button]:appearance-none"
      />
    </form>
  );
}

/** Your DC balance (and today's bonus when it was just given), linking to your coin history. */
function DcChip() {
  const { state } = useWallet();
  if (state.kind !== "ok") return null;
  const { balance, bonus } = state.wallet;
  return (
    <Link
      href="/predict/wallet"
      className="flex h-8 items-center gap-1.5 border border-line px-2.5 text-[13px] font-semibold tabular-nums transition-colors hover:border-accent md:h-10 md:px-3 md:text-sm"
      aria-label={`Your Development Coins: ${coins(balance)}`}
      title={bonus ? `+${bonus} DC daily bonus today` : "Your Development Coins (DC)"}
    >
      <DcIcon />
      {coins(balance)}
      {bonus ? <span className="ml-1 text-[11px] text-ok">+{bonus}</span> : null}
    </Link>
  );
}

/** Desktop: your picture and "Me" on the right, opening your own pages and Sign out. */
function MeMenu({ links, on, name, photo, onSignOut }: { links: NavLink[]; on: boolean; name: string; photo?: string | null; onSignOut: () => void }) {
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  const onBlur = (e: FocusEvent) => {
    if (!box.current?.contains(e.relatedTarget as Node | null)) setOpen(false);
  };
  return (
    <div
      ref={box}
      className="relative hidden h-full items-center md:flex"
      onMouseEnter={() => setOpen(true)}
      onMouseLeave={() => setOpen(false)}
      onBlur={onBlur}
      onKeyDown={(e) => e.key === "Escape" && setOpen(false)}
    >
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        aria-expanded={open}
        aria-haspopup="true"
        title={name}
        className={`flex min-h-11 items-center gap-2.5 text-sm font-semibold ${on ? "text-accent" : "text-text"}`}
      >
        <PlayerAvatar src={photo} name={name} size="sm" />
        Me
      </button>
      <div className="mega absolute top-full right-0 w-72 pt-2" data-open={open} style={{ transform: "none" }}>
        <div className="border border-line bg-panel p-2">
          <p className="truncate px-2 pt-1 pb-2 font-display text-xl">{name}</p>
          {links.map((l) => (
            <Link key={l.href} href={l.href} className="block p-2 transition-colors hover:bg-panel-2">
              <span className="block text-[15px] font-semibold">{l.label}</span>
              <span className="block truncate text-xs text-muted">{l.blurb}</span>
            </Link>
          ))}
          <button type="button" onClick={onSignOut} className="btn btn-outline btn-sm mt-2 w-full">
            Sign out
          </button>
        </div>
      </div>
    </div>
  );
}

/** A row in the phone menu: name and what the page is for. */
function MenuRow({ link: l, on }: { link: { href: string; label: string; blurb: string }; on: boolean }) {
  return (
    <Link href={l.href} className={`flex min-h-14 items-center gap-3 border-b border-line-soft py-3 last:border-0 ${on ? "text-accent" : ""}`}>
      <span className="min-w-0 flex-1">
        <span className="block text-base font-semibold">{l.label}</span>
        <span className="block truncate text-xs text-muted">{l.blurb}</span>
      </span>
      <span className="text-muted" aria-hidden>
        &rsaquo;
      </span>
    </Link>
  );
}
