import type { Metadata } from "next";
import Link from "next/link";

import LegalPage, { LegalTable, Section } from "@/components/legal/LegalPage";

export const metadata: Metadata = { title: "Cookie Policy" };

export default function CookiesPage() {
  return (
    <LegalPage title="Cookies" current="/cookies" intro="The cookies and browser storage this site uses, and why.">
      <Section title="Only what the site needs">
        <p>
          We only use cookies and browser storage that the site needs to work or to remember choices you make.{" "}
          <strong>We do not use advertising or tracking cookies</strong>, so we do not need to ask for cookie consent. If that ever changes, we
          will ask you first.
        </p>
        <p>
          Our visit statistics do not use cookies at all (see the <Link href="/privacy">Privacy Policy</Link>).
        </p>
      </Section>

      <Section title="Cookies">
        <LegalTable
          head={["Name", "What it does", "How long"]}
          rows={[
            ["tdl_access", "Keeps you signed in", "15 minutes, renewed while you use the site"],
            ["tdl_refresh", "Keeps you signed in between visits", "14 days"],
            ["csrftoken", "Protects forms against attacks from other sites", "1 year"],
            [
              "Google sign-in cookies",
              "Only if you use \"Sign in with Google\". Set by Google, see Google's privacy policy",
              "Set by Google",
            ],
          ]}
        />
      </Section>

      <Section title="Browser storage">
        <p>These are kept only in your browser and are never sent to us.</p>
        <LegalTable
          head={["What", "What it does", "How long"]}
          rows={[
            ["Odds format", "Remembers decimal or fractional odds", "Until you clear it"],
            ["Pick slip", "Keeps the picks in your slip", "Until you clear it"],
            ["Opened cards", "Remembers which reveal cards you opened", "Until you clear it"],
            ["Upload progress (staff only)", "Lets staff resume a match upload", "Until the upload is finished"],
          ]}
        />
      </Section>

      <Section title="Turning them off">
        <p>
          You can clear or block cookies and site data in your browser settings. If you block the sign-in cookies, you will not be able to sign
          in.
        </p>
      </Section>
    </LegalPage>
  );
}
