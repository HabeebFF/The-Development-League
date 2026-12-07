import type { ReactNode } from "react";

/** The square icon box on empty and error states: gold outline, or red for an error. */
export function StateIcon({ tone = "gold" }: { tone?: "gold" | "error" }) {
  return (
    <span className={`flex h-10 w-10 items-center justify-center border ${tone === "error" ? "border-hot text-hot" : "border-accent text-accent"}`} aria-hidden>
      {tone === "error" ? (
        <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="1.8">
          <path d="M12 4 21 20H3z" />
          <path d="M12 10v4M12 17v.5" />
        </svg>
      ) : (
        <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="1.8">
          <path d="M6 20V11M12 20V5M18 20v-6" />
        </svg>
      )}
    </span>
  );
}

/** What a section shows when there is nothing in it yet: an icon box, a big title, a line on why
 * and an optional action. */
export default function EmptyState({ title, children, action }: { title: string; children?: ReactNode; action?: ReactNode }) {
  return (
    <div className="card flex flex-col items-start gap-4 p-6 sm:p-8">
      <StateIcon />
      <h3 className="font-display text-[34px] leading-[0.95] font-black uppercase sm:text-[40px]">{title}</h3>
      {children && <div className="max-w-md text-[15px] text-text-2">{children}</div>}
      {action && <div className="mt-1">{action}</div>}
    </div>
  );
}
