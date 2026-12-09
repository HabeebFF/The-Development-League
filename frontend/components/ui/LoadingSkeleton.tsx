import { TdlMark } from "./TdlLogo";

/** A shimmering square placeholder block. */
export function Skeleton({ className = "" }: { className?: string }) {
  return <div className={`skeleton ${className}`} aria-hidden />;
}

/** The TDL mark breathing next to what is loading (the name stays for its callers). */
export function LionLoader({ label = "Loading" }: { label?: string }) {
  return (
    <span className="flex items-center gap-3 font-mono text-[11px] tracking-[0.14em] text-muted uppercase">
      <TdlMark className="lion-breathe h-6 w-auto" />
      {label}
    </span>
  );
}

/** Placeholder rows shaped like a table or list, under the loading mark. */
export default function LoadingSkeleton({ count = 5, className = "h-12", label }: { count?: number; className?: string; label?: string }) {
  return (
    <div className="space-y-2" role="status" aria-label={label ?? "Loading"}>
      <LionLoader label={label} />
      {Array.from({ length: count }, (_, i) => (
        <Skeleton key={i} className={className} />
      ))}
    </div>
  );
}
