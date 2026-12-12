"use client";

import { useState, useEffect, use, useRef } from "react";
import Link from "next/link";
import {
  ArrowLeft,
  Tv,
  CheckCircle2,
  Calendar,
  Sparkles,
  Layers,
  Clock,
  Play,
  Loader2,
  Check,
  X,
  AlertTriangle,
} from "lucide-react";
import { ArtworkImage, formatArtworkUrl } from "@/components/media/ArtworkImage";
import { RatingBadge } from "@/components/media/RatingBadge";
import { GenreBadge } from "@/components/media/GenreBadge";
import { EpisodeCard } from "@/components/media/EpisodeCard";
import { SeriesDetail, SeasonDetail, EpisodeItem } from "@/types";
import { cn } from "@/lib/utils";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export default function SeriesDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);

  const [series, setSeries] = useState<SeriesDetail | null>(null);
  const [selectedSeasonNumber, setSelectedSeasonNumber] = useState<number>(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [markingAll, setMarkingAll] = useState(false);
  const [activeEpisode, setActiveEpisode] = useState<EpisodeItem | null>(null);
  const [playerError, setPlayerError] = useState<string | null>(null);

  const videoRef = useRef<HTMLVideoElement | null>(null);
  const lastSavedRef = useRef<number>(0);
  const SAVE_INTERVAL_MS = 10000;

  const fetchSeries = async () => {
    setLoading(true);
    setError(null);
    try {
      const resp = await fetch(`${API_BASE}/api/library/series/${id}`);
      if (!resp.ok) {
        if (resp.status === 404) throw new Error("Series not found");
        throw new Error("Failed to load TV series details");
      }
      const data: SeriesDetail = await resp.json();
      setSeries(data);
      if (data.seasons && data.seasons.length > 0) {
        setSelectedSeasonNumber(data.seasons[0].season_number);
      }
    } catch (err: any) {
      setError(err.message || "An error occurred");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchSeries();
  }, [id]);

  const activeSeason = series?.seasons?.find(
    (s) => s.season_number === selectedSeasonNumber
  );

  const handleEpisodeWatchStateChange = (episodeId: number, isWatched: boolean) => {
    if (!series) return;
    const updatedSeasons = series.seasons.map((season) => ({
      ...season,
      episodes: season.episodes.map((ep) =>
        ep.id === episodeId ? { ...ep, is_watched: isWatched } : ep
      ),
    }));
    const totalWatched = updatedSeasons.reduce(
      (acc, s) => acc + s.episodes.filter((e) => e.is_watched).length,
      0
    );
    setSeries({
      ...series,
      seasons: updatedSeasons,
      watched_episodes: totalWatched,
    });
  };

  const markSeasonAllWatched = async () => {
    if (!activeSeason) return;
    setMarkingAll(true);
    try {
      for (const ep of activeSeason.episodes) {
        if (!ep.is_watched) {
          await fetch(`${API_BASE}/api/library/watch-state/episode/${ep.id}`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ completed: true, is_watched: true }),
          });
        }
      }
      // Refresh
      fetchSeries();
    } catch (e) {
      console.error("Failed to mark all watched", e);
    } finally {
      setMarkingAll(false);
    }
  };

  const saveProgress = async (positionSeconds: number, completed = false) => {
    if (!activeEpisode) return;
    try {
      await fetch(`${API_BASE}/api/library/watch-state/episode/${activeEpisode.id}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ position_seconds: Math.floor(positionSeconds), completed, is_watched: completed }),
      });
    } catch (err) {
      console.error("Failed to save episode playback progress", err);
    }
  };

  const handleEpisodePlay = (ep: EpisodeItem) => {
    if (!ep.media_file_id) {
      setPlayerError("This episode has no linked video file yet. Run a scan and approve organization first.");
      return;
    }
    setPlayerError(null);
    setActiveEpisode(ep);
  };

  const persistProgressNow = async () => {
    const v = videoRef.current;
    if (!v || !v.duration) return;
    const nearEnd = v.currentTime / v.duration >= 0.95;
    await saveProgress(v.currentTime, nearEnd);
  };

  const handleLoadedMetadata = () => {
    const v = videoRef.current;
    if (!v || !activeEpisode) return;
    const resumeAt = activeEpisode.last_position_seconds ?? 0;
    if (resumeAt > 5 && v.duration && resumeAt < v.duration - 30) {
      v.currentTime = resumeAt;
    }
  };

  const handleTimeUpdate = () => {
    const v = videoRef.current;
    if (!v) return;
    const now = Date.now();
    if (now - lastSavedRef.current > SAVE_INTERVAL_MS) {
      lastSavedRef.current = now;
      const nearEnd = v.duration ? v.currentTime / v.duration >= 0.95 : false;
      saveProgress(v.currentTime, nearEnd);
    }
  };

  const handleEnded = () => {
    const v = videoRef.current;
    if (v) saveProgress(v.duration ? v.duration - 1 : 0, true);
  };

  const handleVideoError = () => {
    setPlayerError(
      "This video format cannot be played directly in the browser (unsupported codec or file unreadable). " +
      "Browsers can natively play MP4 (H.264/AAC), WebM, and similar formats."
    );
  };

  const closePlayer = async () => {
    await persistProgressNow();
    setActiveEpisode(null);
    setPlayerError(null);
    fetchSeries();
  };

  if (loading) {
    return (
      <div className="min-h-[70vh] flex items-center justify-center">
        <Loader2 className="w-8 h-8 text-red-500 animate-spin" />
      </div>
    );
  }

  if (error || !series) {
    return (
      <div className="max-w-xl mx-auto px-4 py-20 text-center space-y-4">
        <h2 className="text-xl font-bold text-white">TV Series Not Found</h2>
        <p className="text-sm text-gray-400">{error || "The requested TV show does not exist."}</p>
        <Link
          href="/series"
          className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-white/10 hover:bg-white/15 text-white text-xs font-semibold"
        >
          <ArrowLeft className="w-4 h-4" />
          Back to TV Shows
        </Link>
      </div>
    );
  }

  const backdropUrl = formatArtworkUrl(series.backdrop_path, "backdrop", "high");

  return (
    <div className="relative pb-24 animate-fade-in">
      {/* 1. Backdrop Hero */}
      <div className="relative w-full min-h-[420px] sm:min-h-[500px] lg:min-h-[580px] flex items-end justify-start overflow-hidden bg-[#08080A]">
        {backdropUrl ? (
          <div className="absolute inset-0 z-0">
            <img
              src={backdropUrl}
              alt={series.title}
              className="w-full h-full object-cover object-center"
            />
          </div>
        ) : (
          <div className="absolute inset-0 bg-gradient-to-br from-[#1A1D2E] via-[#0E1018] to-[#08080A]" />
        )}

        {/* Gradients */}
        <div className="absolute inset-0 bg-gradient-to-t from-[#08080A] via-[#08080A]/70 to-transparent z-10" />
        <div className="absolute inset-0 bg-gradient-to-r from-[#08080A] via-[#08080A]/85 to-transparent z-10 w-full sm:w-2/3" />
        <div className="absolute top-0 inset-x-0 h-20 bg-gradient-to-b from-[#08080A]/80 to-transparent z-10" />

        {/* Back navigation button */}
        <div className="absolute top-6 left-4 sm:left-8 z-30">
          <Link
            href="/series"
            className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-black/60 hover:bg-black/80 backdrop-blur-md border border-white/10 text-xs font-semibold text-white transition-all hover:scale-105"
          >
            <ArrowLeft className="w-3.5 h-3.5" />
            TV Shows
          </Link>
        </div>

        {/* Hero Title & Primary Info */}
        <div className="relative z-20 max-w-[1600px] w-full mx-auto px-4 sm:px-6 lg:px-8 pb-10">
          <div className="max-w-3xl space-y-4">
            <div className="flex flex-wrap items-center gap-2 text-xs font-semibold">
              {series.vote_average ? <RatingBadge rating={series.vote_average} size="sm" /> : null}
              {series.year && (
                <span className="text-gray-300 bg-black/60 backdrop-blur-md px-2 py-0.5 rounded text-xs">
                  {series.year}
                </span>
              )}
              <span className="text-gray-300 flex items-center gap-1">
                <Tv className="w-3.5 h-3.5 text-gray-400" />
                {series.season_count} {series.season_count === 1 ? "Season" : "Seasons"}
              </span>
              <span className="text-gray-400">
                {series.watched_episodes} / {series.total_episodes} episodes watched
              </span>
            </div>

            <h1 className="text-3xl sm:text-5xl lg:text-6xl font-black text-white tracking-tight drop-shadow-md">
              {series.title}
            </h1>

            {series.genres && series.genres.length > 0 && (
              <div className="flex flex-wrap gap-1.5 pt-1">
                {series.genres.map((g) => (
                  <GenreBadge key={g.id} name={g.name} size="sm" />
                ))}
              </div>
            )}

            {series.overview && (
              <p className="text-xs sm:text-sm text-gray-300 line-clamp-3 max-w-xl leading-relaxed drop-shadow-sm pt-1">
                {series.overview}
              </p>
            )}
          </div>
        </div>
      </div>

      {/* 2. Main Body & Season Episodes Section */}
      <div className="max-w-[1600px] mx-auto px-4 sm:px-6 lg:px-8 pt-8 space-y-8">
        {/* Season Selector Bar */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-[#202336] pb-4">
          <div className="flex items-center gap-2 overflow-x-auto no-scrollbar pb-1">
            {series.seasons.map((season) => (
              <button
                key={season.id}
                onClick={() => setSelectedSeasonNumber(season.season_number)}
                className={cn(
                  "px-4 py-2 rounded-xl text-xs font-bold whitespace-nowrap transition-all border",
                  selectedSeasonNumber === season.season_number
                    ? "bg-red-600 border-red-500 text-white shadow-lg shadow-red-950/60"
                    : "bg-[#0F111B] border-[#222538] text-gray-400 hover:text-white hover:bg-white/5"
                )}
              >
                Season {season.season_number} ({season.episode_count} eps)
              </button>
            ))}
          </div>

          {activeSeason && activeSeason.episodes.length > 0 && (
            <button
              onClick={markSeasonAllWatched}
              disabled={markingAll}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-white/5 hover:bg-white/10 border border-white/10 text-xs font-semibold text-gray-300 hover:text-white transition-all self-start sm:self-auto"
            >
              <CheckCircle2 className="w-4 h-4 text-emerald-400" />
              {markingAll ? "Marking..." : "Mark Season as Watched"}
            </button>
          )}
        </div>

        {/* Episode List */}
        {activeSeason && activeSeason.episodes.length > 0 ? (
          <div className="space-y-3">
            {activeSeason.episodes.map((ep) => (
              <EpisodeCard
                key={ep.id}
                episode={ep}
                seriesTitle={series.title}
                onWatchStateChange={handleEpisodeWatchStateChange}
                onPlay={handleEpisodePlay}
              />
            ))}
          </div>
        ) : (
          <div className="p-12 text-center rounded-2xl bg-[#0D0F18] border border-white/5 text-gray-400">
            No episodes found for this season.
          </div>
        )}

        {/* Cast section */}
        {series.cast && series.cast.length > 0 && (
          <div className="p-6 rounded-2xl bg-[#0D0E16] border border-[#1E2130] space-y-3">
            <h4 className="text-xs font-bold uppercase tracking-wider text-gray-400">
              Cast & Characters
            </h4>
            <div className="flex flex-wrap gap-2">
              {series.cast.slice(0, 12).map((actor, i) => (
                <span
                  key={i}
                  className="px-3 py-1.5 rounded-xl bg-[#141624] border border-[#272B40] text-xs text-gray-300 font-medium"
                >
                  {actor}
                </span>
              ))}
            </div>
          </div>
        )}
      </div>
      {/* Player overlay */}
      {activeEpisode && series && (
        <div className="fixed inset-0 z-[100] bg-black/95 backdrop-blur-sm flex flex-col animate-fadeIn">
          <div className="flex items-center justify-between px-4 sm:px-6 py-3 border-b border-white/10">
            <div className="min-w-0">
              <h3 className="text-white text-sm sm:text-base font-bold truncate">{series.title}</h3>
              <p className="text-xs text-gray-400 truncate">
                S{activeEpisode.season_number.toString().padStart(2, "0")}
                E{activeEpisode.episode_number.toString().padStart(2, "0")} • {activeEpisode.title}
              </p>
            </div>
            <button
              onClick={closePlayer}
              className="p-2 rounded-lg text-gray-300 hover:text-white hover:bg-white/10 transition-colors flex-shrink-0"
              title="Close player (progress is saved)"
            >
              <X className="w-5 h-5" />
            </button>
          </div>

          {playerError && (
            <div className="mx-4 mt-3 p-3 rounded-lg bg-amber-950/70 border border-amber-700/60 text-amber-200 text-xs flex items-start gap-2">
              <AlertTriangle className="w-4 h-4 flex-shrink-0 mt-0.5" />
              <p>{playerError}</p>
            </div>
          )}

          <div className="flex-1 flex items-center justify-center p-2 sm:p-4 overflow-hidden">
            <video
              ref={videoRef}
              src={`${API_BASE}/api/library/stream/episode/${activeEpisode.id}`}
              controls
              autoPlay
              crossOrigin="anonymous"
              preload="auto"
              onLoadedMetadata={handleLoadedMetadata}
              onTimeUpdate={handleTimeUpdate}
              onPause={persistProgressNow}
              onEnded={handleEnded}
              onError={handleVideoError}
              className="max-h-[80vh] w-auto max-w-full rounded-lg bg-black shadow-2xl"
            />
          </div>
        </div>
      )}
    </div>
  );
}
