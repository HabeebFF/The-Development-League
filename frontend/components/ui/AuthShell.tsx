import type { ReactNode } from "react";

/**
 * Sign in, sign up and invites: on wide screens a hatched panel with the league line on the left
 * and the form on the right; on phones just the form.
 */
export default function AuthShell({ eyebrow, title, children }: { eyebrow?: string; title?: string; children: ReactNode }) {
  return (
    <section className="grid lg:min-h-[calc(100dvh-var(--header-h))] lg:grid-cols-[minmax(0,1fr)_560px]">
      <div className="hatch relative hidden flex-col justify-end border-r border-line p-12 lg:flex xl:p-20">
        <p className="font-display text-[112px] leading-[0.86] font-black uppercase xl:text-[136px]">
          Every drop
          <br />
          <span className="text-accent">counts.</span>
        </p>
        <p className="mt-6 max-w-md text-lg text-text-2">Free Fire esports across Sub-Saharan Africa. One league, one table.</p>
      </div>
      <div className="flex items-start px-4 py-10 sm:items-center sm:px-12 sm:py-16 lg:px-20">
        <div className="mx-auto w-full max-w-[400px]">
          {eyebrow && <p className="kicker">{eyebrow}</p>}
          {/* Without a title the page inside brings its own heading. */}
          {title && <h1 className="mt-2 font-display text-[64px] leading-[0.9] font-black uppercase sm:text-[80px]">{title}</h1>}
          {children}
          <p className="mt-8 text-xs text-muted">DC is a virtual coin for predictions and cosmetics. No cash value.</p>
        </div>
      </div>
    </section>
  );
}
