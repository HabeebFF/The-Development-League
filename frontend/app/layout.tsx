import type { Metadata, Viewport } from "next";
import { Big_Shoulders, IBM_Plex_Mono, Inter } from "next/font/google";

import { AuthGate, AuthProvider } from "@/components/Auth";
import PageTracker from "@/components/PageTracker";
import SiteFooter from "@/components/SiteFooter";
import SiteNav from "@/components/SiteNav";

import "./globals.css";
import "./card-fx.css";
import "./card-art.css";

const body = Inter({ variable: "--font-body", subsets: ["latin"] });
// Big Shoulders (Google's merged family; the opsz axis gives the Display cut at headline sizes).
const display = Big_Shoulders({ variable: "--font-display", weight: ["800", "900"], subsets: ["latin"] });
const mono = IBM_Plex_Mono({ variable: "--font-mono", weight: ["500", "600"], subsets: ["latin"] });

export const metadata: Metadata = {
  title: { default: "The Development League", template: "%s | The Development League" },
  description: "The official home of The Development League, a Free Fire esports league.",
  // Absolute links for the share image (app/opengraph-image.png); SITE_URL overrides once there's a domain.
  metadataBase: new URL(process.env.SITE_URL || "https://141-147-116-231.sslip.io"),
};

export const viewport: Viewport = { themeColor: "#0c0c0e", colorScheme: "dark", viewportFit: "cover" };

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className={`${body.variable} ${display.variable} ${mono.variable} h-full antialiased`} suppressHydrationWarning>
      <body className="flex min-h-full flex-col pb-[var(--bottom-nav-h)] font-sans">
        <AuthProvider>
          <a href="#main" className="skip-link">
            Skip to content
          </a>
          <PageTracker />
          <SiteNav />
          <main id="main" tabIndex={-1} className="flex-1 outline-none">
            <AuthGate>{children}</AuthGate>
          </main>
          <SiteFooter />
        </AuthProvider>
      </body>
    </html>
  );
}
