import type { Metadata } from "next";
import Link from "next/link";

import LegalPage, { Section } from "@/components/legal/LegalPage";
import { GARENA_NOTICE, LEGAL } from "@/lib/legal";

export const metadata: Metadata = { title: "Terms of Use" };

export default function TermsPage() {
  const mail = <a href={`mailto:${LEGAL.email}`}>{LEGAL.email}</a>;
  return (
    <LegalPage title="Terms" current="/terms" intro="The rules for using the TDL website, Predictions, the shop and our tournaments.">
      <Section title="1. Who we are">
        <p>
          These terms are an agreement between you and <strong>{LEGAL.operator}</strong>, {LEGAL.location} (&quot;TDL&quot;, &quot;we&quot;). By
          using the site or creating an account you accept them. Please also read our <Link href="/privacy">Privacy Policy</Link>.
        </p>
      </Section>

      <Section title="2. Age">
        <p>
          You must be <strong>13 or older</strong> to create an account. If you are under 18, your parent or guardian must agree to these terms
          for you. <strong>Predictions, and paying DC to enter a tournament, are for people aged 18 or over only.</strong> We may close an account if
          we believe the age given is wrong.
        </p>
      </Section>

      <Section title="3. Your account">
        <ul>
          <li>One account per person. Keep your password safe; you are responsible for what happens on your account.</li>
          <li>Only link your own Free Fire UID. Do not pretend to be another player, team or member of staff.</li>
          <li>Names on the leaderboard must not be offensive or misleading. Staff may change them.</li>
        </ul>
      </Section>

      <Section title="4. Teams and scrims">
        <p>
          Team managers may only add players who have agreed to join the team and to their Free Fire UID being used for TDL stats. Staff decide
          which teams are approved, invited or allowed to sign up for scrims, and may remove teams that break these terms.
        </p>
      </Section>

      <Section title="5. Fair play">
        <p>
          No cheating, hacks, teaming, match fixing, account sharing, abuse, threats or hate. If you break these rules, staff may remove results,
          take back DC, prizes or awards, and suspend or ban accounts, players and teams. You can appeal a decision by emailing {mail} within 7
          days.
        </p>
      </Section>

      <Section title="6. Predictions and DC" id="predictions">
        <ul>
          <li>
            <strong>DC is a free virtual coin.</strong> You get it free: when you sign up, as a daily bonus and for playing. It{" "}
            <strong>cannot be bought, sold, transferred or exchanged for money or anything of value, and has no cash value.</strong>
          </li>
          <li>
            Predictions are a free game for fun. <strong>It is not betting:</strong> no real money is ever staked or won. Predictions are for
            people aged 18 or over.
          </li>
          <li>
            We may change odds, cancel or void markets, correct mistakes and adjust DC balances, including after a market has settled if a result
            was wrong.
          </li>
          <li>Players cannot pick on their own team, themselves or their team-mates.</li>
          <li>DC is not your property. We may change or end Predictions and DC at any time.</li>
        </ul>
      </Section>

      <Section title="7. The shop">
        <p>Shop items are cosmetic, bought only with DC, and have no cash value. See the <Link href="/refunds">Refund Policy</Link>.</p>
      </Section>

      <Section title="8. Tournaments and prizes" id="prizes">
        <ul>
          <li>Each tournament has its own rules, published on its page, which form part of these terms.</li>
          <li>
            Cash prizes are paid to the winning team&apos;s manager (or, for player prizes, to the player or their parent or guardian if under
            18) by bank transfer within 14 days of results being confirmed, after we check identity.
          </li>
          <li>Winners are responsible for any tax due on their prize.</li>
          <li>If a team or player is disqualified, we may withhold their prize or pass it to the next place.</li>
          <li>
            Results can be challenged by emailing {mail} within 48 hours of being posted. After that, staff decisions on results are final.
          </li>
        </ul>
      </Section>

      <Section title="9. What you upload">
        <p>
          You keep ownership of photos and text you upload. You allow TDL to show, crop and edit them on the site and on TDL&apos;s social media
          while your account exists. Only upload photos of yourself that you have the right to use. We may remove anything at any time.
        </p>
      </Section>

      <Section title="10. Our content">
        <p>TDL&apos;s name, logo, card art and site design belong to TDL. {GARENA_NOTICE}</p>
      </Section>

      <Section title="11. The site is provided as it is">
        <p>
          Stats come from game logs and can be incomplete or wrong. We do our best, but we do not promise the site will always be available or
          free of errors. As far as the law allows, we are not liable for indirect losses, and our total liability to you is limited to any prize
          we owe you. Nothing in these terms limits rights you have by law.
        </p>
      </Section>

      <Section title="12. Ending">
        <p>
          You can delete your account at any time on <Link href="/account">My account</Link>. We may suspend or close accounts that break these
          terms.
        </p>
      </Section>

      <Section title="13. Changes">
        <p>We may update these terms. We will post changes here and ask signed-in users to accept important ones.</p>
      </Section>

      <Section title="14. Law">
        <p>
          These terms are governed by the laws of the Federal Republic of Nigeria, and disputes go to the courts of Lagos State. This does not
          take away rights you have under the law of the country where you live.
        </p>
      </Section>

      <Section title="15. Contact">
        <p>Questions about these terms: {mail}.</p>
      </Section>
    </LegalPage>
  );
}
