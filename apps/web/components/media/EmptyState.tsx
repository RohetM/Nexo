import Link from "next/link";
import { Film, FolderPlus, Sparkles, FolderSearch, RefreshCw } from "lucide-react";
import { cn } from "@/lib/utils";

interface EmptyStateProps {
  title: string;
  description: string;
  actionText?: string;
  actionHref?: string;
  onAction?: () => void;
  icon?: React.ElementType;
  className?: string;
}

export function EmptyState({
  title,
  description,
  actionText,
  actionHref,
  onAction,
  icon: Icon = Film,
  className,
}: EmptyStateProps) {
  return (
    <div
      className={cn(
        "flex flex-col items-center justify-center text-center p-8 sm:p-12 rounded-2xl bg-[#0D0F18]/80 border border-[#202336] max-w-lg mx-auto",
        className
      )}
    >
      <div className="w-14 h-14 rounded-2xl bg-gradient-to-br from-red-600/20 to-red-950/40 border border-red-500/20 flex items-center justify-center mb-4 text-red-400">
        <Icon className="w-7 h-7" />
      </div>

      <h3 className="text-lg font-bold text-white mb-1.5">{title}</h3>
      <p className="text-sm text-gray-400 max-w-sm mb-6 leading-relaxed">{description}</p>

      {actionText && (actionHref || onAction) && (
        actionHref ? (
          <Link
            href={actionHref}
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-red-600 hover:bg-red-500 text-white font-semibold text-xs tracking-wide shadow-lg shadow-red-900/30 transition-all hover:scale-105"
          >
            <FolderPlus className="w-4 h-4" />
            {actionText}
          </Link>
        ) : (
          <button
            onClick={onAction}
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-red-600 hover:bg-red-500 text-white font-semibold text-xs tracking-wide shadow-lg shadow-red-900/30 transition-all hover:scale-105"
          >
            <RefreshCw className="w-4 h-4" />
            {actionText}
          </button>
        )
      )}
    </div>
  );
}
