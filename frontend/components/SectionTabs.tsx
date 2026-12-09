"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef } from "react";

import { activeLink, sectionFor } from "@/lib/nav";

import { useAuth } from "./Auth";

/**
 * The section's tabs under the page title (Standings · Results · Teams · Cups · PP): where you
 * are, and the pages next to it. Renders nothing on pages outside a section.
 */
export default function SectionTabs() {
  const path = usePathname();
  const { me, status, publicSite, site } = useAuth();
  const s = sectionFor(path);
  const current = s ? activeLink(path, s) : null;
  const row = useRef<HTMLElement>(null);
  // On narrow phones the row scrolls: bring the current tab into view.
  useEffect(() => {
    const el = row.current?.querySelector<HTMLElement>('[aria-current="page"]');
    if (el && row.current) row.current.scrollLeft = el.offsetLeft - (row.current.clientWidth - el.offsetWidth) / 2;
  }, [current]);
  const shown = status === "in" || publicSite === true;
  if (!s || !shown || (s.flag && !site[s.flag])) return null;
  const links = s.links.filter((l) => !l.playersOnly || !!me?.player);
  return (
    <nav ref={row} className="tabs mt-6 gap-6 sm:mt-10 sm:gap-8" aria-label={s.label}>
      {links.map((l) => (
        <Link key={l.href} href={l.href} aria-current={l.href === current ? "page" : undefined} className="tab">
          <span className="sm:hidden">{l.short ?? l.label}</span>
          <span className="hidden sm:inline">{l.label}</span>
        </Link>
      ))}
    </nav>
  );
}
