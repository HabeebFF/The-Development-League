import type { Metadata } from "next";
import Link from "next/link";

import LegalPage, { Section } from "@/components/legal/LegalPage";
import { LEGAL } from "@/lib/legal";

export const metadata: Metadata = { title: "Refund Policy" };

export default function RefundsPage() {
  const mail = <a href={`mailto:${LEGAL.email}`}>{LEGAL.email}</a>;
  return (
    <LegalPage title="Refunds" current="/refunds" intro="What happens to DC and prizes when something changes.">
      <Section title="We do not sell anything for money">
        <p>
          There are no payments on this site, so there is nothing to refund in cash. <strong>DC has no cash value</strong> and can never be
          refunded or paid out as money.
        </p>
      </Section>

      <Section title="When DC comes back to you">
        <p>DC is returned automatically when:</p>
        <ul>
          <li>a scrim night is called off (sign-up fees and open picks come back);</li>
          <li>a market is voided, or a team in it does not show up (picks on it come back);</li>
          <li>you switch from fan to player (open picks on your own team come back);</li>
          <li>we credited or took DC by mistake (we correct it, in either direction).</li>
        </ul>
      </Section>

      <Section title="Shop items">
        <p>
          Shop items are bought with DC and are not refundable. If you bought one by mistake in the last 24 hours and have not used it, email{" "}
          {mail} and we will look at it.
        </p>
      </Section>

      <Section title="Cash prizes">
        <p>
          Prizes are paid as set out in the tournament&apos;s rules and our <Link href="/terms#prizes">Terms</Link>. If you think a prize is wrong
          or late, email {mail} within 30 days.
        </p>
      </Section>
    </LegalPage>
  );
}
