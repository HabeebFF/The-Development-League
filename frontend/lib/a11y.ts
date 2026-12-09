import type { KeyboardEvent } from "react";

/** Enter or Space opens and closes a clickable row, like a button. */
export function rowKey(e: KeyboardEvent, act: () => void): void {
  if (e.key === "Enter" || e.key === " ") {
    e.preventDefault();
    act();
  }
}
