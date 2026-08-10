import { cn } from "@/lib/utils";

interface ProgressBarProps {
  percent: number;
  className?: string;
  showText?: boolean;
}

export function ProgressBar({ percent, className, showText = false }: ProgressBarProps) {
  const clamped = Math.min(100, Math.max(0, percent));
  if (clamped <= 0) return null;

  return (
    <div className={cn("w-full", className)}>
      <div className="w-full h-1 bg-black/60 backdrop-blur-sm rounded-full overflow-hidden">
        <div
          className="h-full bg-gradient-to-r from-red-600 to-red-500 rounded-full transition-all duration-300"
          style={{ width: `${clamped}%` }}
        />
      </div>
      {showText && (
        <span className="text-[10px] text-gray-400 font-mono mt-1 block">
          {Math.round(clamped)}% watched
        </span>
      )}
    </div>
  );
}
