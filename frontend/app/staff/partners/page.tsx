"use client";

import PartnersManager from "@/components/staff/PartnersManager";

export default function StaffPartners() {
  return (
    <section className="mx-auto max-w-7xl px-4 py-10">
      <h1 className="font-display text-5xl leading-none font-extrabold uppercase">
        Partners
      </h1>
      <p className="mt-2 text-sm text-muted">
        Organisations like AFC that pull TDL scrim and tournament data with
        their own key. They can only read, never change anything.
      </p>
      <PartnersManager />
    </section>
  );
}
