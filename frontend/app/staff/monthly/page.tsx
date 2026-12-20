"use client";

import MonthlyManager from "@/components/staff/MonthlyManager";

export default function StaffMonthly() {
  return (
    <section className="mx-auto max-w-7xl px-4 py-10">
      <h1 className="font-display text-5xl leading-none font-extrabold uppercase">₦1M Monthly</h1>
      <p className="mt-2 text-sm text-muted">
        The Road (4 weeks of scrims and posts) picks the 12 seeds for next month&apos;s tournament. Games run Monday to Thursday.
      </p>
      <MonthlyManager />
    </section>
  );
}
