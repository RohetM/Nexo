"use client";

import Link from "next/link";
import { Play, Info, Check, Star, Clock, Tv, Film } from "lucide-react";
import { RatingBadge } from "./RatingBadge";
import { GenreBadge } from "./GenreBadge";
import { formatArtworkUrl } from "./ArtworkImage";
import { HomeHero } from "@/types";
import { cn } from "@/lib/utils";

interface HeroBannerProps {
  hero?: HomeHero | null;
  className?: string;
}

export function HeroBanner({ hero, className }: HeroBannerProps) {
  if (!hero) return null;

  const backdropUrl = formatArtworkUrl(hero.backdrop_path, "backdrop", "high");
  const detailHref = hero.entity_type === "MOVIE" ? `/movies/${hero.id}` : `/series/${hero.id}`;

  return (
    <div
      className={cn(
        "relative w-full min-h-[480px] sm:min-h-[560px] lg:min-h-[640px] flex items-end justify-start overflow-hidden bg-[#08080A]",
        className
      )}
    >
      {/* Backdrop Image */}
      {backdropUrl ? (
        <div className="absolute inset-0 z-0">
          <img
            src={backdropUrl}
            alt={hero.title}
            className="w-full h-full object-cover object-center scale-105 transform animate-fade-in"
          />
        </div>
      ) : (
        <div className="absolute inset-0 bg-gradient-to-br from-[#1A1D2C] via-[#0E101A] to-[#08080A]" />
      )}

      {/* Cinematic Multi-layer Gradient Overlays for perfect legibility */}
      <div className="absolute inset-0 bg-gradient-to-t from-[#08080A] via-[#08080A]/60 to-transparent z-10" />
      <div className="absolute inset-0 bg-gradient-to-r from-[#08080A] via-[#08080A]/80 to-transparent z-10 w-full sm:w-2/3" />
      <div className="absolute top-0 inset-x-0 h-24 bg-gradient-to-b from-[#08080A]/80 to-transparent z-10" />

      {/* Hero Content */}
      <div className="relative z-20 max-w-[1600px] w-full mx-auto px-4 sm:px-6 lg:px-8 pb-12 sm:pb-16 pt-24 sm:pt-32">
        <div className="max-w-2xl space-y-4">
          {/* Metadata pill & badges */}
          <div className="flex flex-wrap items-center gap-2 text-xs font-semibold">
            <span className="px-2.5 py-0.5 rounded-full bg-red-600/90 text-white uppercase tracking-wider text-[10px] font-bold">
              Featured {hero.entity_type === "MOVIE" ? "Movie" : "Series"}
            </span>

            {hero.vote_average ? <RatingBadge rating={hero.vote_average} size="sm" /> : null}

            {hero.year && (
              <span className="text-gray-300 bg-black/50 backdrop-blur-md px-2 py-0.5 rounded text-xs">
                {hero.year}
              </span>
            )}

            {hero.runtime_minutes ? (
              <span className="text-gray-400 flex items-center gap-1">
                <Clock className="w-3.5 h-3.5" />
                {hero.runtime_minutes} min
              </span>
            ) : hero.season_count ? (
              <span className="text-gray-400 flex items-center gap-1">
                <Tv className="w-3.5 h-3.5" />
                {hero.season_count} {hero.season_count === 1 ? "Season" : "Seasons"}
              </span>
            ) : null}
          </div>

          {/* Title */}
          <h1 className="text-3xl sm:text-5xl lg:text-6xl font-black text-white tracking-tight drop-shadow-md">
            {hero.title}
          </h1>

          {/* Genres */}
          {hero.genres && hero.genres.length > 0 && (
            <div className="flex flex-wrap gap-1.5 pt-1">
              {hero.genres.map((g) => (
                <GenreBadge key={g} name={g} size="sm" />
              ))}
            </div>
          )}

          {/* Overview */}
          {hero.overview && (
            <p className="text-xs sm:text-sm text-gray-300 line-clamp-3 max-w-xl leading-relaxed drop-shadow-sm pt-1">
              {hero.overview}
            </p>
          )}

          {/* Action CTA Buttons */}
          <div className="flex flex-wrap items-center gap-3 pt-3">
            <Link
              href={detailHref}
              className="inline-flex items-center gap-2.5 px-6 py-3 rounded-xl bg-red-600 hover:bg-red-500 text-white font-bold text-sm tracking-wide shadow-xl shadow-red-950/80 transition-all hover:scale-105 active:scale-95"
            >
              <Play className="w-4 h-4 fill-white" />
              {hero.progress_percent > 0 ? "Resume" : "Play"}
            </Link>

            <Link
              href={detailHref}
              className="inline-flex items-center gap-2 px-5 py-3 rounded-xl bg-white/10 hover:bg-white/20 text-white font-semibold text-sm backdrop-blur-md border border-white/15 transition-all hover:scale-105"
            >
              <Info className="w-4 h-4" />
              More Info
            </Link>

            {hero.is_watched && (
              <div className="flex items-center gap-1.5 px-3 py-2 rounded-xl bg-emerald-950/50 border border-emerald-600/40 text-emerald-400 text-xs font-semibold backdrop-blur-md">
                <Check className="w-3.5 h-3.5 stroke-[3]" />
                Watched
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
