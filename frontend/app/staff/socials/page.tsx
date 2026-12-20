"use client";

import SocialsQueue from "@/components/staff/SocialsQueue";

export default function StaffSocials() {
  return (
    <section className="mx-auto max-w-7xl px-4 py-10">
      <h1 className="font-display text-5xl leading-none font-extrabold uppercase">Socials</h1>
      <p className="mt-2 text-sm text-muted">
        Post links from teams and players for the monthly tournament. TikTok links are checked by the site; Instagram ones wait here for a quick
        look.
      </p>
      <SocialsQueue />
    </section>
  );
}
