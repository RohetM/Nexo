import { cn } from "@/lib/utils";

interface SkeletonCardProps {
  type?: "poster" | "backdrop" | "episode";
  className?: string;
}

export function SkeletonCard({ type = "poster", className }: SkeletonCardProps) {
  if (type === "episode") {
    return (
      <div
        className={cn(
          "flex gap-4 p-3 rounded-xl bg-[#11131E]/60 border border-white/5 animate-pulse",
          className
        )}
      >
        <div className="w-36 h-20 bg-white/5 rounded-lg flex-shrink-0 skeleton-shimmer" />
        <div className="flex-1 space-y-2 py-1">
          <div className="h-4 bg-white/10 rounded w-1/3 skeleton-shimmer" />
          <div className="h-3 bg-white/5 rounded w-1/4" />
          <div className="h-3 bg-white/5 rounded w-3/4" />
        </div>
      </div>
    );
  }

  return (
    <div className={cn("flex flex-col space-y-2", className)}>
      <div
        className={cn(
          "w-full rounded-xl bg-[#11131E] border border-white/5 overflow-hidden skeleton-shimmer",
          type === "poster" ? "aspect-[2/3]" : "aspect-[16/9]"
        )}
      />
      <div className="h-3.5 bg-white/10 rounded w-3/4 skeleton-shimmer" />
      <div className="h-3 bg-white/5 rounded w-1/2" />
    </div>
  );
}

export function SkeletonGrid({ count = 12, type = "poster" }: { count?: number; type?: "poster" | "backdrop" }) {
  return (
    <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-6 gap-4 sm:gap-6">
      {Array.from({ length: count }).map((_, i) => (
        <SkeletonCard key={i} type={type} />
      ))}
    </div>
  );
}
