import { cn } from "@/lib/utils";

interface GenreBadgeProps {
  name: string;
  className?: string;
  size?: "sm" | "md";
}

export function GenreBadge({ name, className, size = "sm" }: GenreBadgeProps) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full font-medium transition-colors border",
        "bg-[#181B28]/80 text-gray-300 border-[#2A2E44] hover:border-gray-500 hover:text-white",
        size === "sm" ? "px-2 py-0.5 text-[10px]" : "px-3 py-1 text-xs",
        className
      )}
    >
      {name}
    </span>
  );
}
