"use client";

import { useState } from "react";
import Image from "next/image";
import { Film } from "lucide-react";
import { cn } from "@/lib/utils";

const TMDB_IMAGE_BASE = "https://image.tmdb.org/t/p";

interface ArtworkImageProps {
  src?: string | null;
  alt: string;
  type?: "poster" | "backdrop" | "still" | "square";
  quality?: "low" | "medium" | "high" | "original";
  className?: string;
  fallbackTitle?: string;
  priority?: boolean;
}

export function formatArtworkUrl(
  path?: string | null,
  type: "poster" | "backdrop" | "still" | "square" = "poster",
  quality: "low" | "medium" | "high" | "original" = "medium"
): string | null {
  if (!path) return null;
  if (path.startsWith("http://") || path.startsWith("https://") || path.startsWith("data:")) {
    return path;
  }

  // TMDB size resolution
  let size = "w500";
  if (type === "backdrop") {
    size = quality === "high" || quality === "original" ? "w1280" : "w780";
  } else if (type === "still") {
    size = quality === "high" ? "w300" : "w185";
  } else {
    // poster
    size = quality === "high" ? "w780" : "w500";
  }

  const cleanPath = path.startsWith("/") ? path : `/${path}`;
  return `${TMDB_IMAGE_BASE}/${size}${cleanPath}`;
}

export function ArtworkImage({
  src,
  alt,
  type = "poster",
  quality = "medium",
  className,
  fallbackTitle,
  priority = false,
}: ArtworkImageProps) {
  const [error, setError] = useState(false);
  const imageUrl = formatArtworkUrl(src, type, quality);

  const aspectClasses = {
    poster: "aspect-[2/3]",
    backdrop: "aspect-[16/9]",
    still: "aspect-[16/9]",
    square: "aspect-square",
  }[type];

  if (!imageUrl || error) {
    return (
      <div
        className={cn(
          "w-full flex flex-col items-center justify-center bg-gradient-to-br from-[#12141F] via-[#181B2A] to-[#0D0F18] border border-white/5 text-gray-500 select-none overflow-hidden relative p-3 text-center",
          aspectClasses,
          className
        )}
      >
        <Film className="w-8 h-8 opacity-20 mb-2 text-white" />
        <span className="text-[11px] font-semibold text-gray-400 line-clamp-2 px-1">
          {fallbackTitle || alt}
        </span>
      </div>
    );
  }

  return (
    <div className={cn("relative overflow-hidden bg-[#10121D]", aspectClasses, className)}>
      <img
        src={imageUrl}
        alt={alt}
        loading={priority ? "eager" : "lazy"}
        onError={() => setError(true)}
        className="w-full h-full object-cover transition-transform duration-500 group-hover:scale-105"
      />
    </div>
  );
}
