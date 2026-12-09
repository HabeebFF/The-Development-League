import SectionTabs from "@/components/SectionTabs";

/**
 * The top of a public page: a mono kicker, the big Big Shoulders title, an optional note, an
 * optional block on the right (stat tiles), and the section's tabs underneath.
 */
export default function PageHeader({
  eyebrow,
  title,
  children,
  aside,
}: {
  eyebrow?: string;
  title: string;
  children?: React.ReactNode;
  aside?: React.ReactNode;
}) {
  return (
    <div className="mx-auto max-w-7xl px-4 pt-6 sm:pt-16">
      <div className="flex flex-col gap-6 lg:flex-row lg:items-end lg:justify-between">
        <div className="min-w-0">
          {eyebrow && <p className="kicker">{eyebrow}</p>}
          <h1 className="mt-2 font-display text-[56px] leading-[0.88] font-black break-words uppercase sm:text-[112px]">{title}</h1>
          {children && <div className="mt-4 max-w-2xl text-[15px] leading-relaxed text-text-2">{children}</div>}
        </div>
        {aside && <div className="shrink-0">{aside}</div>}
      </div>
      <SectionTabs />
    </div>
  );
}
