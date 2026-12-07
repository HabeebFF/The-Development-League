import type { ReactNode } from "react";

import { TdlMark } from "./TdlLogo";

/** What a section shows when there is nothing in it yet: the faded mark, a title and a line on why. */
export default function EmptyState({ title, children, action }: { title: string; children?: ReactNode; action?: ReactNode }) {
  return (
    <div className="card flex flex-col items-center gap-3 px-6 py-12 text-center">
      <TdlMark className="h-8 w-auto opacity-30 grayscale" />
      <h3 className="font-display text-[28px] font-extrabold">{title}</h3>
      {children && <div className="max-w-sm text-sm text-muted">{children}</div>}
      {action && <div className="mt-2">{action}</div>}
    </div>
  );
}
