"use client";

import { StateIcon } from "./EmptyState";

/** A failed load: red icon box, what went wrong and a Try again button that reloads the page. */
export default function ErrorState({ title = "Couldn't load this", error }: { title?: string; error: string }) {
  return (
    <div className="card flex flex-col items-start gap-4 p-6 sm:p-8" role="alert">
      <StateIcon tone="error" />
      <h3 className="font-display text-[34px] leading-[0.95] font-black uppercase sm:text-[40px]">{title}</h3>
      <p className="max-w-md text-[15px] text-text-2">{error}</p>
      <button type="button" className="btn btn-outline" onClick={() => window.location.reload()}>
        Try again
      </button>
    </div>
  );
}
