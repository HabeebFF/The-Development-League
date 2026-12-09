import type { Metadata } from "next";

import LegalPage, { Section } from "@/components/legal/LegalPage";
import { LEGAL } from "@/lib/legal";

export const metadata: Metadata = { title: "Accessibility" };

export default function AccessibilityPage() {
  return (
    <LegalPage title="Accessibility" current="/accessibility" intro="We want everyone to be able to follow the league.">
      <Section title="Our aim">
        <p>
          We aim to meet the Web Content Accessibility Guidelines (WCAG) 2.2 at level AA: the site should work on phones and keyboards, with
          screen readers, and for people with low vision.
        </p>
      </Section>
      <Section title="What we do">
        <ul>
          <li>Every page works with a keyboard, with a visible focus outline and a &quot;Skip to content&quot; link.</li>
          <li>Large tap targets and text labels on every control.</li>
          <li>Text alternatives for photos; decorative images are hidden from screen readers.</li>
          <li>High-contrast text on a dark background.</li>
          <li>Animations are reduced if your device asks for less motion.</li>
        </ul>
      </Section>
      <Section title="Known gaps">
        <p>
          The 2D replays and rotation maps are visual. The kill lists, results and stats tables give the same key facts as text. We are working
          on making more of the map pages usable without sight.
        </p>
      </Section>
      <Section title="Tell us">
        <p>
          If something is hard to use, or you need information in another format, email{" "}
          <a href={`mailto:${LEGAL.email}`}>{LEGAL.email}</a> and we will reply within 7 days.
        </p>
      </Section>
    </LegalPage>
  );
}
