import { ratingText, ratingTone, TONE_CLASSES, type Band } from "@/lib/ratings";

const SIZES = { sm: "h-6 min-w-9 px-1 text-[13px] font-bold", md: "h-7 min-w-10 px-1.5 text-sm font-bold", lg: "h-12 min-w-16 px-3 font-display text-[34px] font-black" };

/**
 * A rating chip out of 10: solid gold at 9+, gold outline at 7.5+, neutral 6 to 7.4, red text under 6.
 * ``band`` is still accepted from the API rows but the colour follows the number.
 */
export default function RatingBadge({ rating, size = "md" }: { rating: number; band?: Band; size?: keyof typeof SIZES }) {
  const tone = ratingTone(rating);
  return (
    <span
      className={`inline-flex shrink-0 items-center justify-center leading-none tabular-nums ${SIZES[size]} ${TONE_CLASSES[tone]}`}
      title={`Rating ${ratingText(rating)} out of 10`}
    >
      {ratingText(rating)}
    </span>
  );
}
