import type { Metadata } from "next";
import Link from "next/link";

import LegalPage, { LegalTable, Section } from "@/components/legal/LegalPage";
import { LEGAL } from "@/lib/legal";

export const metadata: Metadata = { title: "Privacy Policy" };

export default function PrivacyPage() {
  const mail = <a href={`mailto:${LEGAL.privacyEmail}`}>{LEGAL.privacyEmail}</a>;
  return (
    <LegalPage
      title="Privacy"
      current="/privacy"
      intro="What this website records about you, why, who can see it, and how to see, download or delete it."
    >
      <Section title="Who we are">
        <p>
          The Development League (&quot;TDL&quot;, &quot;we&quot;) runs thedevelopmentleague.com. The controller of your data is{" "}
          <strong>{LEGAL.operator}</strong>, {LEGAL.location}. Questions about your data: {mail}.
        </p>
        <p>
          We follow the Nigeria Data Protection Act 2023. If you live in the UK or the European Union, we also give you the rights you have under
          the GDPR.
        </p>
      </Section>

      <Section title="What we collect and why">
        <LegalTable
          head={["What", "Why", "Legal basis"]}
          rows={[
            [
              "Account: email, password (stored scrambled, never readable), name on the leaderboard, your Google account ID if you sign in with Google, your age group and when you accepted our terms",
              "To give you an account, sign you in and keep it safe",
              "Contract",
            ],
            ["Game details: Free Fire UID, in-game name, team and role", "To link you to your matches and your team", "Contract"],
            [
              "Match data from the game's logs: kills, knocks, damage, positions, placements",
              "To run the league: standings, stats, replays, rotations, cards and awards",
              "Legitimate interest in running a fair competition",
            ],
            ["Photos you upload for your player card", "To show on your card and profile once staff approve them", "Consent (remove it any time)"],
            ["Predictions, DC balance and history, shop items", "To run the free Predictions game and the shop", "Contract"],
            ["Teams, invites, join requests and scrim sign-ups", "To manage teams and scrims", "Contract"],
            ["Questions your team asks the AI coach", "To answer them for your team", "Contract"],
            [
              "Visit statistics: pages, time on page, buttons and options you pick, device type, browser, and the site that sent you",
              "To improve the site and help teams",
              "Legitimate interest; you can stop your visits being linked to your name on My account",
            ],
            ["Emails we send you (password resets, team invites)", "To deliver them", "Contract"],
          ]}
        />
        <p>
          We <strong>never record what you type into text boxes, or your password</strong>. We ask only for what the site needs; most of it is
          optional.
        </p>
      </Section>

      <Section title="Visit statistics">
        <p>
          If you are not signed in you stay anonymous: your visits on one day are grouped under a random code made from your connection and
          browser. <strong>The code changes every day and your IP address is not stored</strong>, so you cannot be followed from one day to the
          next.
        </p>
        <p>
          If you are signed in, your visits are linked to your account so league staff can help teams and fix problems. You can turn this off
          on <Link href="/account">My account</Link>; your visits are then counted anonymously like everyone else&apos;s. Visits linked to a name
          are made anonymous after 90 days.
        </p>
        <p>Statistics are kept in our own database. We use no advertising or third-party tracking services.</p>
      </Section>

      <Section title="Who can see it">
        <ul>
          <li>
            <strong>Everyone:</strong> your name on the leaderboard, team, match stats, player card and approved photo, and Predictions
            leaderboards.
          </li>
          <li>
            <strong>Your team and staff:</strong> team-only pages such as replays, daily cards and the AI coach.
          </li>
          <li>
            <strong>League staff:</strong> account details and visit statistics, to run the league and fix problems.
          </li>
          <li>Your email address is never shown publicly. We do not sell your data.</li>
        </ul>
      </Section>

      <Section title="Services we use">
        <ul>
          <li>
            <strong>Oracle Cloud</strong> hosts the site and database, on servers in London, United Kingdom.
          </li>
          <li>
            <strong>Brevo</strong> (European Union) sends our emails.
          </li>
          <li>
            <strong>Google</strong>, only if you choose &quot;Sign in with Google&quot;. Google&apos;s own privacy policy applies to that
            sign-in.
          </li>
        </ul>
        <p>
          Because our servers are in the UK and Brevo is in the EU, your data leaves Nigeria. Both places have strong data protection laws, and
          we rely on our providers&apos; standard data protection terms. If we add another service that receives personal data, we will update
          this page first.
        </p>
      </Section>

      <Section title="How long we keep it">
        <ul>
          <li>Account details: until you delete your account.</li>
          <li>Visits linked to your name: 90 days, then made anonymous. Anonymous statistics: about 13 months.</li>
          <li>
            Match results and stats: kept as the league&apos;s history. If you delete your account we remove your email, photo and sign-in, and
            your account shows as &quot;Deleted user&quot;.
          </li>
          <li>Our web server does not keep access logs with IP addresses.</li>
        </ul>
      </Section>

      <Section title="Children">
        <p>
          You must be <strong>13 or older</strong> to have an account. If you are under 18, your parent or guardian must agree to you joining,
          and you cannot use Predictions. If we learn that someone under 13 has an account, we delete it. Parents and guardians can contact us at{" "}
          {mail}.
        </p>
      </Section>

      <Section title="Your rights">
        <p>
          You can ask to see, correct, download or delete your data, to restrict or object to how we use it, and to withdraw consent at any
          time. You can do most of this yourself on <Link href="/account">My account</Link>: download your data, delete your account, change your
          name, remove your photo, and turn off named visit statistics. For anything else email {mail} and we will reply within 30 days.
        </p>
        <p>
          If you are unhappy with how we handle your data, you can complain to the{" "}
          <a href="https://ndpc.gov.ng" target="_blank" rel="noopener noreferrer">
            Nigeria Data Protection Commission
          </a>{" "}
          or the data protection authority where you live.
        </p>
      </Section>

      <Section title="Security">
        <p>
          Passwords are stored scrambled, the whole site uses HTTPS, and only staff accounts can see private data. If a breach puts your data at
          risk, we will tell the Nigeria Data Protection Commission within 72 hours and tell you without delay.
        </p>
      </Section>

      <Section title="Cookies">
        <p>
          We only use cookies the site needs to keep you signed in and secure. See the <Link href="/cookies">Cookie Policy</Link>.
        </p>
      </Section>

      <Section title="Changes">
        <p>We will post changes on this page and ask signed-in users to accept big ones.</p>
      </Section>
    </LegalPage>
  );
}
