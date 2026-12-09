import type { Metadata } from "next";
import Link from "next/link";

import LegalPage, { Section } from "@/components/legal/LegalPage";
import { GARENA_NOTICE, LEGAL } from "@/lib/legal";

export const metadata: Metadata = { title: "About & contact" };

export default function AboutPage() {
  return (
    <LegalPage title="About" current="/about" intro="Who runs The Development League and how to reach us.">
      <Section title="Who we are">
        <p>
          The Development League (TDL) is a Free Fire esports league for teams across Sub-Saharan Africa, with scrims, standings, stats and
          tournaments.
        </p>
        <p>
          TDL is run by <strong>{LEGAL.operator}</strong>, based in {LEGAL.location}.
        </p>
      </Section>
      <Section title="Contact">
        <ul>
          <li>
            General questions, appeals and prizes: <a href={`mailto:${LEGAL.email}`}>{LEGAL.email}</a>
          </li>
          <li>
            Privacy and your data: <a href={`mailto:${LEGAL.privacyEmail}`}>{LEGAL.privacyEmail}</a>
          </li>
        </ul>
      </Section>
      <Section title="Not affiliated with Garena">
        <p>{GARENA_NOTICE}</p>
      </Section>
      <Section title="DC">
        <p>
          Predictions and the shop use DC, a free virtual coin with <strong>no cash value</strong>. It cannot be bought or exchanged for money.
          See the <Link href="/terms#predictions">Terms</Link>.
        </p>
      </Section>
    </LegalPage>
  );
}
