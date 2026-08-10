import { Star } from "lucide-react";
import { cn } from "@/lib/utils";

interface RatingBadgeProps {
  rating?: number | null;
  className?: string;
  size?: "sm" | "md";
}

export function RatingBadge({ rating, className, size = "sm" }: RatingBadgeProps) {
  if (rating === undefined || rating === null || rating <= 0) return null;

  return (
    <div
      className={cn(
        "inline-flex items-center gap-1 rounded-md bg-black/60 backdrop-blur-md border border-amber-500/30 text-amber-300 font-bold font-mono shadow-sm",
        size === "sm" ? "px-1.5 py-0.5 text-[10px]" : "px-2.5 py-1 text-xs",
        className
      )}
    >
      <Star className={cn("fill-amber-400 text-amber-400", size === "sm" ? "w-2.5 h-2.5" : "w-3.5 h-3.5")} />
      <span>{rating.toFixed(1)}</span>
    </div>
  );
}
