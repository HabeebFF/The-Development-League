import Link from "next/link";

import PageHeader from "@/components/league/PageHeader";
import { LEGAL, LEGAL_LINKS } from "@/lib/legal";

/** The frame of every legal page: title, a short intro, "last updated", the sections, and links to the other pages. */
export default function LegalPage({
  title,
  intro,
  current,
  children,
}: {
  title: string;
  intro: React.ReactNode;
  current: (typeof LEGAL_LINKS)[number]["href"];
  children: React.ReactNode;
}) {
  return (
    <>
      <PageHeader eyebrow="The Development League" title={title}>
        {intro}
      </PageHeader>
      <div className="mx-auto max-w-3xl px-4 pb-16">
        <p className="mt-6 text-xs text-muted">Last updated {LEGAL.updated}</p>
        {children}
        <nav aria-label="Legal pages" className="mt-12 border-t border-line pt-6">
          <ul className="flex flex-wrap gap-x-5 gap-y-2 text-sm">
            {LEGAL_LINKS.filter((l) => l.href !== current).map((l) => (
              <li key={l.href}>
                <Link href={l.href} className="inline-flex min-h-11 items-center text-accent hover:underline">
                  {l.label}
                </Link>
              </li>
            ))}
          </ul>
        </nav>
      </div>
    </>
  );
}

/** A titled block of plain text on a legal page. */
export function Section({ title, id, children }: { title: string; id?: string; children: React.ReactNode }) {
  return (
    <section className="mt-8" id={id}>
      <h2 className="section-title">{title}</h2>
      <div className="mt-3 space-y-3 text-sm leading-relaxed text-text-2 [&_a]:text-accent [&_a]:underline [&_li]:ml-5 [&_ol]:list-decimal [&_ol]:space-y-2 [&_strong]:text-white [&_ul]:list-disc [&_ul]:space-y-2">
        {children}
      </div>
    </section>
  );
}

/** A simple table for the legal pages, scrolling sideways on phones. */
export function LegalTable({ head, rows }: { head: string[]; rows: React.ReactNode[][] }) {
  return (
    <div className="-mx-4 overflow-x-auto px-4">
      <table className="w-full min-w-[34rem] border-collapse text-left text-sm">
        <thead>
          <tr className="border-b border-line">
            {head.map((h) => (
              <th key={h} scope="col" className="py-2 pr-4 font-semibold text-white">
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i} className="border-b border-line-soft align-top">
              {r.map((c, j) => (
                <td key={j} className="py-2 pr-4">
                  {c}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
