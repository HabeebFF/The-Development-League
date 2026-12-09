import type { ComponentProps } from "react";

/** A flat square panel. ``hover`` lifts the surface for cards that are links. */
export default function Card({ hover = false, className = "", ...rest }: { hover?: boolean } & ComponentProps<"div">) {
  return <div {...rest} className={`card ${hover ? "card-hover" : ""} ${className}`.trim()} />;
}
