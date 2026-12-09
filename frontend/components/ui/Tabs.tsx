"use client";

import Link from "next/link";
import { useRef, type KeyboardEvent } from "react";

export type Tab<K extends string> = { key: K; label: string; href?: string };

/**
 * A segmented control (square, the chosen one filled in text colour). With ``onChange`` they are buttons (arrow keys move between them); give each tab an
 * ``href`` instead for tabs that are separate pages.
 */
export default function Tabs<K extends string>({
  tabs,
  value,
  onChange,
  label,
  className = "",
}: {
  tabs: Tab<K>[];
  value: K;
  onChange?: (k: K) => void;
  /** What the tabs choose, for screen readers ("Period"). */
  label: string;
  className?: string;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const onKey = (e: KeyboardEvent) => {
    if (!onChange || (e.key !== "ArrowRight" && e.key !== "ArrowLeft")) return;
    const i = tabs.findIndex((t) => t.key === value);
    const next = tabs[(i + (e.key === "ArrowRight" ? 1 : tabs.length - 1)) % tabs.length];
    onChange(next.key);
    ref.current?.querySelector<HTMLElement>(`[data-key="${next.key}"]`)?.focus();
  };
  const cls = (on: boolean) =>
    `flex min-h-11 shrink-0 items-center px-4 text-[13px] font-semibold whitespace-nowrap transition-colors sm:min-h-10 ${
      on ? "bg-text text-accent-ink" : "text-text-2 hover:text-text"
    }`;
  return (
    <div
      ref={ref}
      role={onChange ? "tablist" : undefined}
      aria-label={label}
      onKeyDown={onKey}
      className={`flex w-fit max-w-full overflow-x-auto border border-line [scrollbar-width:none] ${className}`}
    >
      {tabs.map((t) => {
        const on = t.key === value;
        return t.href ? (
          <Link key={t.key} href={t.href} className={cls(on)} aria-current={on ? "page" : undefined}>
            {t.label}
          </Link>
        ) : (
          <button
            key={t.key}
            type="button"
            role="tab"
            data-key={t.key}
            aria-selected={on}
            tabIndex={on ? 0 : -1}
            className={cls(on)}
           
            onClick={() => onChange?.(t.key)}
          >
            {t.label}
          </button>
        );
      })}
    </div>
  );
}
