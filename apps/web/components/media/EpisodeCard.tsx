"use client";

import { useState } from "react";
import { Play, Check, Clock, Calendar, CheckCircle2 } from "lucide-react";
import { ArtworkImage } from "./ArtworkImage";
import { RatingBadge } from "./RatingBadge";
import { ProgressBar } from "./ProgressBar";
import { EpisodeItem } from "@/types";
import { cn } from "@/lib/utils";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

interface EpisodeCardProps {
  episode: EpisodeItem;
  seriesTitle?: string;
  onWatchStateChange?: (episodeId: number, isWatched: boolean) => void;
  onPlay?: (episode: EpisodeItem) => void;
  className?: string;
}

export function EpisodeCard({
  episode,
  seriesTitle,
  onWatchStateChange,
  onPlay,
  className,
}: EpisodeCardProps) {
  const [isWatched, setIsWatched] = useState(episode.is_watched);
  const [loadingWatch, setLoadingWatch] = useState(false);

  const toggleWatch = async (e: React.MouseEvent) => {
    e.stopPropagation();
    setLoadingWatch(true);
    const newStatus = !isWatched;
    try {
      const resp = await fetch(`${API_BASE}/api/library/watch-state/episode/${episode.id}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ completed: newStatus, is_watched: newStatus }),
      });
      if (resp.ok) {
        setIsWatched(newStatus);
        if (onWatchStateChange) {
          onWatchStateChange(episode.id, newStatus);
        }
      }
    } catch (err) {
      console.error("Failed to update episode watch state", err);
    } finally {
      setLoadingWatch(false);
    }
  };

  const formattedDate = episode.air_date
    ? new Date(episode.air_date).toLocaleDateString(undefined, {
        year: "numeric",
        month: "short",
        day: "numeric",
      })
    : null;

  return (
    <div
      className={cn(
        "group relative flex flex-col sm:flex-row gap-4 p-3.5 sm:p-4 rounded-xl bg-[#0D0E16] border border-[#1E2130] hover:border-[#353950] transition-all duration-300 shadow-md",
        isWatched && "opacity-80 hover:opacity-100",
        className
      )}
    >
      {/* Still image & play action */}
      <div className="relative w-full sm:w-48 aspect-[16/9] rounded-lg overflow-hidden flex-shrink-0 bg-[#12141F]">
        <ArtworkImage
          src={episode.still_path}
          alt={episode.title}
          type="still"
          fallbackTitle={`Episode ${episode.episode_number}`}
          className="w-full h-full"
        />

        {/* Episode Number badge */}
        <div className="absolute top-2 left-2 px-1.5 py-0.5 rounded bg-black/75 backdrop-blur-md border border-white/10 text-[10px] font-mono font-bold text-white">
          E{episode.episode_number}
        </div>

        {episode.vote_average ? (
          <div className="absolute top-2 right-2">
            <RatingBadge rating={episode.vote_average} />
          </div>
        ) : null}

        {/* Play Overlay */}
        {onPlay && (
          <button
            onClick={(e) => {
              e.preventDefault();
              e.stopPropagation();
              onPlay(episode);
            }}
            className="absolute inset-0 bg-black/40 opacity-0 group-hover:opacity-100 transition-opacity flex items-center justify-center cursor-pointer"
            title={episode.media_file_id ? "Play episode" : "Video file not linked"}
          >
            <div className="w-10 h-10 rounded-full bg-red-600/90 text-white flex items-center justify-center shadow-lg shadow-red-950/80 transform scale-90 group-hover:scale-100 transition-transform">
              <Play className="w-4 h-4 fill-white ml-0.5" />
            </div>
          </button>
        )}

        {/* Progress Bar */}
        {episode.progress_percent > 0 && !isWatched && (
          <div className="absolute bottom-0 left-0 right-0">
            <ProgressBar percent={episode.progress_percent} />
          </div>
        )}
      </div>

      {/* Episode Content */}
      <div className="flex-1 flex flex-col justify-between">
        <div>
          <div className="flex items-start justify-between gap-3 mb-1">
            <h4 className="text-sm sm:text-base font-bold text-white group-hover:text-red-300 transition-colors">
              {episode.episode_number}. {episode.title}
            </h4>

            {/* Watch state action */}
            <button
              onClick={toggleWatch}
              disabled={loadingWatch}
              title={isWatched ? "Mark Unwatched" : "Mark Watched"}
              className={cn(
                "p-1.5 rounded-lg border transition-all flex items-center gap-1 text-xs",
                isWatched
                  ? "bg-emerald-950/40 border-emerald-700/60 text-emerald-300 hover:bg-emerald-900/50"
                  : "bg-white/5 border-white/10 text-gray-400 hover:text-white hover:bg-white/10"
              )}
            >
              <CheckCircle2 className={cn("w-4 h-4", isWatched && "text-emerald-400")} />
              <span className="hidden sm:inline text-[11px] font-medium">
                {isWatched ? "Watched" : "Mark"}
              </span>
            </button>
          </div>

          <div className="flex items-center gap-3 text-xs text-gray-400 mb-2">
            {episode.runtime_minutes ? (
              <span className="flex items-center gap-1">
                <Clock className="w-3 h-3 text-gray-500" />
                {episode.runtime_minutes}m
              </span>
            ) : null}
            {formattedDate ? (
              <span className="flex items-center gap-1">
                <Calendar className="w-3 h-3 text-gray-500" />
                {formattedDate}
              </span>
            ) : null}
          </div>

          {episode.overview ? (
            <p className="text-xs text-gray-300 line-clamp-2 sm:line-clamp-3 leading-relaxed">
              {episode.overview}
            </p>
          ) : null}
        </div>

        {episode.technical_info && (
          <div className="flex items-center gap-2 mt-3 pt-2 border-t border-white/5 text-[10px] text-gray-500 font-mono">
            {episode.technical_info.resolution_label && (
              <span className="px-1.5 py-0.5 rounded bg-white/5 border border-white/10 text-gray-300">
                {episode.technical_info.resolution_label}
              </span>
            )}
            {episode.technical_info.video_codec && (
              <span className="uppercase">{episode.technical_info.video_codec}</span>
            )}
            {episode.technical_info.has_subtitles && (
              <span className="text-gray-400">CC / Subtitles</span>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
