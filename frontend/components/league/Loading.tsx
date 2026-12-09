import ErrorState from "@/components/ui/ErrorState";
import LoadingSkeleton, { Skeleton } from "@/components/ui/LoadingSkeleton";

export { Skeleton };

/** Placeholder rows shaped like a table or list, under the loading mark. */
export function SkeletonRows({ count = 5, className = "h-12" }: { count?: number; className?: string }) {
  return <LoadingSkeleton count={count} className={className} />;
}

/** What a public page shows while its data loads (a skeleton), or when it fails. */
export default function Loading({ error, count = 5 }: { error?: string | null; count?: number }) {
  return error ? (
    <ErrorState error={error} />
  ) : (
    <SkeletonRows count={count} />
  );
}
