import type { Metadata } from "next";

import MonthlyRoad from "@/components/league/MonthlyRoad";
import PageHeader from "@/components/league/PageHeader";

export const metadata: Metadata = { title: "₦1M Monthly" };

export default function MonthlyPage() {
  return (
    <>
      <PageHeader eyebrow="TDL Monthly" title="Road to the ₦1M" />
      <section className="mx-auto max-w-7xl px-4 py-8">
        <MonthlyRoad />
      </section>
    </>
  );
}
