/**
 * Who runs the site and how to reach them, shown on the legal pages and the footer.
 * Change these in one place (or set the NEXT_PUBLIC_ variables at build time).
 */
export const LEGAL = {
  /** The person or registered business that runs TDL. */
  operator: process.env.NEXT_PUBLIC_LEGAL_OPERATOR || "The Development League",
  /** Where the operator is based. */
  location: process.env.NEXT_PUBLIC_LEGAL_LOCATION || "Lagos, Nigeria",
  /** General questions, appeals and refunds. */
  email: process.env.NEXT_PUBLIC_CONTACT_EMAIL || "hello@thedevelopmentleague.com",
  /** Privacy and data requests. */
  privacyEmail: process.env.NEXT_PUBLIC_PRIVACY_EMAIL || "privacy@thedevelopmentleague.com",
  /** Shown as "Last updated" on every legal page. Bump when a text changes. */
  updated: "9 December 2026",
  /** Bump when the Terms or Privacy Policy change in a way people must accept again. */
  termsVersion: "2026-12-09",
} as const;

/** The legal pages, in footer order. */
export const LEGAL_LINKS = [
  { href: "/about", label: "About & contact" },
  { href: "/terms", label: "Terms" },
  { href: "/privacy", label: "Privacy" },
  { href: "/cookies", label: "Cookies" },
  { href: "/refunds", label: "Refunds" },
  { href: "/accessibility", label: "Accessibility" },
] as const;

/** One line for the footer and About page: TDL is not Garena. */
export const GARENA_NOTICE =
  "TDL is an independent community league, not run, sponsored or endorsed by Garena. Free Fire and its maps, characters and logos belong to Garena.";
