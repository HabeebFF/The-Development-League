import type { Metadata } from "next";

import PageHeader from "@/components/league/PageHeader";
import StandingsView, { StandingsTiles } from "@/components/league/StandingsView";

export const metadata: Metadata = { title: "Standings" };

export default function StandingsPage() {
  return (
    <>
      <PageHeader eyebrow="League · Standings" title="Standings" aside={<StandingsTiles />} />
      <section className="mx-auto max-w-7xl px-4 py-6">
        <StandingsView />
      </section>
    </>
  );
}
