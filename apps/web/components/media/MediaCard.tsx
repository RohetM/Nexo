"use client";

import Link from "next/link";
import { Play, Check, Clock, Tv, Film, Info } from "lucide-react";
import { ArtworkImage } from "./ArtworkImage";
import { RatingBadge } from "./RatingBadge";
import { ProgressBar } from "./ProgressBar";
import { MovieBrowseItem, SeriesBrowseItem, ContinueWatchingItem, RecentlyWatchedItem } from "@/types";
import { cn } from "@/lib/utils";

interface MediaCardProps {
  item: MovieBrowseItem | SeriesBrowseItem | ContinueWatchingItem | RecentlyWatchedItem;
  type?: "movie" | "series" | "continue-watching";
  aspect?: "poster" | "backdrop";
  className?: string;
}

export function MediaCard({
  item,
  type = "movie",
  aspect = "poster",
  className,
}: MediaCardProps) {
  const isContinueWatching = type === "continue-watching" || "progress_percent" in item;
  const isSeries =
    type === "series" ||
    ("season_count" in item && !("runtime_minutes" in item)) ||
    ("entity_type" in item && item.entity_type === "EPISODE");

  // Determine detail link
  let detailHref = `/movies/${item.id}`;
  if (isSeries) {
    const seriesId = "series_id" in item && item.series_id ? item.series_id : item.id;
    detailHref = `/series/${seriesId}`;
  } else if ("movie_id" in item && item.movie_id) {
    detailHref = `/movies/${item.movie_id}`;
  }

  // Artwork path
  const imagePath =
    aspect === "backdrop"
      ? item.backdrop_path || item.poster_path
      : item.poster_path || item.backdrop_path;

  // Watched state
  const isWatched = "is_watched" in item ? item.is_watched : false;
  const progress = "progress_percent" in item ? item.progress_percent : 0.0;
  const resolution = "resolution" in item ? item.resolution : null;
  const rating = "vote_average" in item ? item.vote_average : null;
  const year = "year" in item ? item.year : null;
  const subtitle = "subtitle" in item ? item.subtitle : null;

  return (
    <div
      className={cn(
        "group relative flex flex-col rounded-xl bg-[#0D0E16] border border-[#1E2130] hover:border-red-500/40 transition-all duration-300 overflow-hidden shadow-md hover:shadow-xl hover:shadow-black/60",
        className
      )}
    >
      <Link href={detailHref} className="block relative w-full overflow-hidden">
        {/* Artwork */}
        <ArtworkImage
          src={imagePath}
          alt={item.title}
          type={aspect}
          fallbackTitle={item.title}
          className="w-full transition-transform duration-500 group-hover:scale-105"
        />

        {/* Gradient Overlay on hover */}
        <div className="absolute inset-0 bg-gradient-to-t from-black/90 via-black/20 to-transparent opacity-0 group-hover:opacity-100 transition-opacity duration-300 flex flex-col justify-end p-3">
          <div className="flex items-center gap-2">
            <span className="w-8 h-8 rounded-full bg-red-600 text-white flex items-center justify-center shadow-lg transform translate-y-2 group-hover:translate-y-0 transition-transform duration-300">
              <Play className="w-3.5 h-3.5 fill-white ml-0.5" />
            </span>
            <span className="text-[11px] font-semibold text-white">Details</span>
          </div>
        </div>

        {/* Top Badges */}
        <div className="absolute top-2 left-2 right-2 flex items-center justify-between pointer-events-none">
          {rating ? <RatingBadge rating={rating} /> : <div />}

          <div className="flex items-center gap-1.5">
            {resolution && (
              <span className="px-1.5 py-0.5 rounded bg-black/70 backdrop-blur-md border border-white/10 text-[9px] font-mono font-bold text-white">
                {resolution}
              </span>
            )}
            {isWatched && (
              <span className="w-5 h-5 rounded-full bg-emerald-600/90 backdrop-blur-md text-white flex items-center justify-center shadow-sm">
                <Check className="w-3 h-3 stroke-[3]" />
              </span>
            )}
          </div>
        </div>

        {/* Bottom Progress Bar */}
        {progress > 0 && !isWatched && (
          <div className="absolute bottom-0 left-0 right-0">
            <ProgressBar percent={progress} />
          </div>
        )}
      </Link>

      {/* Card Info */}
      <div className="p-3 flex flex-col flex-1 justify-between bg-[#0B0D14]">
        <div>
          <Link href={detailHref} className="hover:text-red-400 transition-colors">
            <h4 className="text-xs sm:text-sm font-bold text-white line-clamp-1 group-hover:text-red-300">
              {item.title}
            </h4>
          </Link>
          {subtitle && (
            <p className="text-[11px] text-gray-400 line-clamp-1 mt-0.5">{subtitle}</p>
          )}
        </div>

        <div className="flex items-center justify-between mt-2 pt-2 border-t border-white/5 text-[11px] text-gray-500 font-medium">
          <span>{year || (isSeries ? "TV Series" : "Movie")}</span>
          {"season_count" in item && item.season_count ? (
            <span className="flex items-center gap-1">
              <Tv className="w-3 h-3" />
              {item.season_count} {item.season_count === 1 ? "Season" : "Seasons"}
            </span>
          ) : "runtime_minutes" in item && item.runtime_minutes ? (
            <span className="flex items-center gap-1">
              <Clock className="w-3 h-3" />
              {item.runtime_minutes}m
            </span>
          ) : null}
        </div>
      </div>
    </div>
  );
}
