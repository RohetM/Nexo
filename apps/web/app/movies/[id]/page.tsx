"use client";

import { useState, useEffect, use, useRef } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  ArrowLeft,
  Play,
  CheckCircle2,
  Clock,
  Calendar,
  Sparkles,
  HardDrive,
  Film,
  Volume2,
  Languages,
  ShieldCheck,
  FileVideo,
  Info,
  Loader2,
  X,
  AlertTriangle,
} from "lucide-react";
import { ArtworkImage, formatArtworkUrl } from "@/components/media/ArtworkImage";
import { RatingBadge } from "@/components/media/RatingBadge";
import { GenreBadge } from "@/components/media/GenreBadge";
import { ProgressBar } from "@/components/media/ProgressBar";
import { MovieDetail } from "@/types";
import { cn } from "@/lib/utils";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export default function MovieDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const router = useRouter();

  const [movie, setMovie] = useState<MovieDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [updatingWatch, setUpdatingWatch] = useState(false);
  const [showPlayer, setShowPlayer] = useState(false);
  const [subtitleUrl, setSubtitleUrl] = useState<string | null>(null);
  const [playerError, setPlayerError] = useState<string | null>(null);

  const videoRef = useRef<HTMLVideoElement | null>(null);
  const lastSavedRef = useRef<number>(0);
  const SAVE_INTERVAL_MS = 10000;

  const fetchMovie = async () => {
    setLoading(true);
    setError(null);
    try {
      const resp = await fetch(`${API_BASE}/api/library/movies/${id}`);
      if (!resp.ok) {
        if (resp.status === 404) throw new Error("Movie not found");
        throw new Error("Failed to load movie details");
      }
      const data: MovieDetail = await resp.json();
      setMovie(data);
    } catch (err: any) {
      setError(err.message || "An error occurred");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchMovie();
  }, [id]);

  const toggleWatch = async () => {
    if (!movie) return;
    setUpdatingWatch(true);
    const newStatus = !movie.is_watched;
    try {
      const resp = await fetch(`${API_BASE}/api/library/watch-state/movie/${movie.id}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ completed: newStatus, is_watched: newStatus }),
      });
      if (resp.ok) {
        setMovie({
          ...movie,
          is_watched: newStatus,
          last_position_seconds: newStatus ? (movie.runtime_minutes ? movie.runtime_minutes * 60 : 3600) : 0,
          progress_percent: newStatus ? 100 : 0,
        });
      }
    } catch (err) {
      console.error("Failed to update watch state", err);
    } finally {
      setUpdatingWatch(false);
    }
  };

  const saveProgress = async (positionSeconds: number, completed = false) => {
    if (!movie) return;
    try {
      await fetch(`${API_BASE}/api/library/watch-state/movie/${movie.id}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ position_seconds: Math.floor(positionSeconds), completed, is_watched: completed }),
      });
      if (!completed) {
        setMovie((prev) =>
          prev
            ? {
                ...prev,
                last_position_seconds: Math.floor(positionSeconds),
                progress_percent: prev.runtime_minutes
                  ? Math.min(100, Math.round((positionSeconds / (prev.runtime_minutes * 60)) * 100))
                  : prev.progress_percent,
              }
            : prev
        );
      }
    } catch (err) {
      console.error("Failed to save playback progress", err);
    }
  };

  const persistProgressNow = async () => {
    const v = videoRef.current;
    if (!v || !v.duration) return;
    const nearEnd = v.currentTime / v.duration >= 0.95;
    await saveProgress(v.currentTime, nearEnd);
  };

  // Load subtitle tracks for the active stream
  useEffect(() => {
    if (!showPlayer || !movie?.media_file_id) return;
    let cancelled = false;
    (async () => {
      try {
        const res = await fetch(`${API_BASE}/api/library/stream/media/${movie.media_file_id}/subtitles`);
        if (!res.ok) return;
        const data = await res.json();
        const first = (data.subtitles || [])[0];
        if (!cancelled && first?.url) setSubtitleUrl(`${API_BASE}${first.url}`);
      } catch {
        // Subtitle availability is optional; playback continues without it.
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [showPlayer, movie?.media_file_id]);

  const handleLoadedMetadata = () => {
    const v = videoRef.current;
    if (!v || !movie) return;
    const resumeAt = movie.last_position_seconds ?? 0;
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

  const handlePause = () => {
    persistProgressNow();
  };

  const handleEnded = () => {
    const v = videoRef.current;
    if (v) saveProgress(v.duration ? v.duration - 1 : 0, true);
  };

  const handleVideoError = () => {
    setPlayerError(
      "This video format cannot be played directly in the browser (unsupported codec or file unreadable). " +
      "Nexo serves the file with HTTP Range support, but browsers can only natively play MP4 (H.264/AAC), WebM, and similar."
    );
  };

  const closePlayer = async () => {
    await persistProgressNow();
    setShowPlayer(false);
    setSubtitleUrl(null);
    setPlayerError(null);
    fetchMovie();
  };

  if (loading) {
    return (
      <div className="min-h-[70vh] flex items-center justify-center">
        <Loader2 className="w-8 h-8 text-red-500 animate-spin" />
      </div>
    );
  }

  if (error || !movie) {
    return (
      <div className="max-w-xl mx-auto px-4 py-20 text-center space-y-4">
        <h2 className="text-xl font-bold text-white">Movie Not Found</h2>
        <p className="text-sm text-gray-400">{error || "The requested movie does not exist."}</p>
        <Link
          href="/movies"
          className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-white/10 hover:bg-white/15 text-white text-xs font-semibold"
        >
          <ArrowLeft className="w-4 h-4" />
          Back to Movies
        </Link>
      </div>
    );
  }

  const backdropUrl = formatArtworkUrl(movie.backdrop_path, "backdrop", "high");
  const formattedDate = movie.release_date
    ? new Date(movie.release_date).toLocaleDateString(undefined, {
        year: "numeric",
        month: "long",
        day: "numeric",
      })
    : null;

  return (
    <div className="relative pb-24 animate-fade-in">
      {/* 1. Backdrop Hero */}
      <div className="relative w-full min-h-[420px] sm:min-h-[500px] lg:min-h-[580px] flex items-end justify-start overflow-hidden bg-[#08080A]">
        {backdropUrl ? (
          <div className="absolute inset-0 z-0">
            <img
              src={backdropUrl}
              alt={movie.title}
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
            href="/movies"
            className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-black/60 hover:bg-black/80 backdrop-blur-md border border-white/10 text-xs font-semibold text-white transition-all hover:scale-105"
          >
            <ArrowLeft className="w-3.5 h-3.5" />
            Movies
          </Link>
        </div>

        {/* Hero Title & Primary Info */}
        <div className="relative z-20 max-w-[1600px] w-full mx-auto px-4 sm:px-6 lg:px-8 pb-10">
          <div className="max-w-3xl space-y-4">
            <div className="flex flex-wrap items-center gap-2 text-xs font-semibold">
              {movie.vote_average ? <RatingBadge rating={movie.vote_average} size="sm" /> : null}
              {movie.year && (
                <span className="text-gray-300 bg-black/60 backdrop-blur-md px-2 py-0.5 rounded text-xs">
                  {movie.year}
                </span>
              )}
              {movie.runtime_minutes && (
                <span className="text-gray-300 flex items-center gap-1">
                  <Clock className="w-3.5 h-3.5 text-gray-400" />
                  {movie.runtime_minutes} min
                </span>
              )}
              {movie.technical_info?.resolution_label && (
                <span className="px-2 py-0.5 rounded bg-black/60 backdrop-blur-md border border-white/10 text-[10px] font-mono font-bold text-white">
                  {movie.technical_info.resolution_label}
                </span>
              )}
            </div>

            <h1 className="text-3xl sm:text-5xl lg:text-6xl font-black text-white tracking-tight drop-shadow-md">
              {movie.title}
            </h1>

            {movie.original_title && movie.original_title !== movie.title && (
              <p className="text-sm text-gray-400 italic">
                Original Title: {movie.original_title}
              </p>
            )}

            {/* Genres */}
            {movie.genres && movie.genres.length > 0 && (
              <div className="flex flex-wrap gap-1.5 pt-1">
                {movie.genres.map((g) => (
                  <GenreBadge key={g.id} name={g.name} size="sm" />
                ))}
              </div>
            )}

            {/* Actions */}
            <div className="flex flex-wrap items-center gap-3 pt-3">
              <button
                onClick={() => setShowPlayer(true)}
                className="inline-flex items-center gap-2.5 px-6 py-3 rounded-xl bg-red-600 hover:bg-red-500 text-white font-bold text-sm tracking-wide shadow-xl shadow-red-950/80 transition-all hover:scale-105"
              >
                <Play className="w-4 h-4 fill-white" />
                {movie.progress_percent > 0 ? "Resume" : "Play"}
              </button>

              <button
                onClick={toggleWatch}
                disabled={updatingWatch}
                className={cn(
                  "inline-flex items-center gap-2 px-5 py-3 rounded-xl text-xs font-semibold backdrop-blur-md border transition-all hover:scale-105",
                  movie.is_watched
                    ? "bg-emerald-950/50 border-emerald-600/50 text-emerald-300"
                    : "bg-white/10 border-white/15 text-gray-300 hover:text-white"
                )}
              >
                <CheckCircle2 className="w-4 h-4" />
                {movie.is_watched ? "Watched" : "Mark as Watched"}
              </button>
            </div>
          </div>
        </div>
      </div>

      {/* 2. Main Content Grid */}
      <div className="max-w-[1600px] mx-auto px-4 sm:px-6 lg:px-8 pt-8 grid grid-cols-1 lg:grid-cols-3 gap-8">
        {/* Left Column: Poster & Details */}
        <div className="lg:col-span-2 space-y-8">
          {/* Overview */}
          {movie.overview && (
            <div className="space-y-2">
              <h3 className="text-sm uppercase font-bold tracking-wider text-gray-400">
                Overview
              </h3>
              <p className="text-base text-gray-200 leading-relaxed">
                {movie.overview}
              </p>
            </div>
          )}

          {/* Cast & Directors */}
          {(movie.cast?.length > 0 || movie.directors?.length > 0) && (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-6 p-6 rounded-2xl bg-[#0D0E16] border border-[#1E2130]">
              {movie.directors?.length > 0 && (
                <div>
                  <h4 className="text-xs font-bold uppercase tracking-wider text-gray-400 mb-2">
                    Directed by
                  </h4>
                  <p className="text-sm font-semibold text-white">
                    {movie.directors.join(", ")}
                  </p>
                </div>
              )}

              {movie.cast?.length > 0 && (
                <div>
                  <h4 className="text-xs font-bold uppercase tracking-wider text-gray-400 mb-2">
                    Starring
                  </h4>
                  <p className="text-sm text-gray-300 leading-relaxed">
                    {movie.cast.slice(0, 8).join(", ")}
                  </p>
                </div>
              )}
            </div>
          )}

          {/* Nexo Intelligence Evidence Breakdown */}
          {movie.intelligence && (
            <div className="p-6 rounded-2xl bg-[#0D0F18] border border-amber-500/20 space-y-4">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <Sparkles className="w-4 h-4 text-amber-400" />
                  <h4 className="text-sm font-bold text-white tracking-wide">
                    Nexo AI Intelligence Breakdown
                  </h4>
                </div>
                <span className="px-2.5 py-0.5 rounded-full bg-amber-950/60 border border-amber-600/40 text-amber-300 text-xs font-mono font-bold">
                  {movie.intelligence.confidence_label}
                </span>
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 text-xs">
                <div className="p-3 rounded-xl bg-white/[0.02] border border-white/5">
                  <span className="text-gray-500 block text-[10px] uppercase">Method</span>
                  <span className="font-semibold text-white capitalize">
                    {movie.intelligence.method}
                  </span>
                </div>
                <div className="p-3 rounded-xl bg-white/[0.02] border border-white/5">
                  <span className="text-gray-500 block text-[10px] uppercase">Confidence</span>
                  <span className="font-semibold text-emerald-400">
                    {(movie.intelligence.confidence * 100).toFixed(1)}%
                  </span>
                </div>
                <div className="p-3 rounded-xl bg-white/[0.02] border border-white/5">
                  <span className="text-gray-500 block text-[10px] uppercase">Human Reviewed</span>
                  <span className="font-semibold text-white">
                    {movie.intelligence.is_reviewed ? "Yes" : "Auto"}
                  </span>
                </div>
              </div>

              {movie.intelligence.evidence?.length > 0 && (
                <div className="space-y-1.5 pt-1">
                  <span className="text-[11px] font-semibold uppercase text-gray-500">
                    Corroborating Evidence Signals:
                  </span>
                  <div className="flex flex-wrap gap-2">
                    {movie.intelligence.evidence.map((ev, i) => (
                      <span
                        key={i}
                        className="px-2.5 py-1 rounded-lg bg-[#141624] border border-[#272B40] text-[11px] text-gray-300 font-mono"
                      >
                        ✓ {ev}
                      </span>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
        </div>

        {/* Right Column: Poster + Technical Metadata */}
        <div className="space-y-6">
          {/* Poster */}
          <div className="w-56 sm:w-64 mx-auto lg:w-full rounded-2xl overflow-hidden shadow-2xl border border-white/10">
            <ArtworkImage
              src={movie.poster_path}
              alt={movie.title}
              type="poster"
              fallbackTitle={movie.title}
            />
          </div>

          {/* Technical Specifications Card */}
          {movie.technical_info && (
            <div className="p-5 rounded-2xl bg-[#0D0E16] border border-[#1E2130] space-y-3.5">
              <h4 className="text-xs font-bold uppercase tracking-wider text-gray-400 flex items-center gap-2">
                <HardDrive className="w-4 h-4 text-red-400" />
                Technical Specifications
              </h4>

              <div className="space-y-2 text-xs divide-y divide-white/5">
                {movie.technical_info.resolution_label && (
                  <div className="flex justify-between pt-2 text-gray-300">
                    <span className="text-gray-500">Resolution</span>
                    <span className="font-mono font-semibold text-white">
                      {movie.technical_info.resolution_label} ({movie.technical_info.width}x{movie.technical_info.height})
                    </span>
                  </div>
                )}

                {movie.technical_info.video_codec && (
                  <div className="flex justify-between pt-2 text-gray-300">
                    <span className="text-gray-500">Video Codec</span>
                    <span className="font-mono uppercase text-white">
                      {movie.technical_info.video_codec}
                    </span>
                  </div>
                )}

                {movie.technical_info.audio_codec && (
                  <div className="flex justify-between pt-2 text-gray-300">
                    <span className="text-gray-500">Audio Codec</span>
                    <span className="font-mono uppercase text-white">
                      {movie.technical_info.audio_codec}
                    </span>
                  </div>
                )}

                {movie.technical_info.has_subtitles && (
                  <div className="flex justify-between pt-2 text-gray-300">
                    <span className="text-gray-500">Subtitles</span>
                    <span className="text-emerald-400 font-semibold">Available</span>
                  </div>
                )}

                {movie.technical_info.file_size && (
                  <div className="flex justify-between pt-2 text-gray-300">
                    <span className="text-gray-500">File Size</span>
                    <span className="font-mono text-gray-300">
                      {(movie.technical_info.file_size / (1024 * 1024 * 1024)).toFixed(2)} GB
                    </span>
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      </div>
      {/* 3. Video Player Overlay */}
      {showPlayer && movie && (
        <div className="fixed inset-0 z-[100] bg-black/95 backdrop-blur-sm flex flex-col animate-fadeIn">
          <div className="flex items-center justify-between px-4 sm:px-6 py-3 border-b border-white/10">
            <div className="min-w-0">
              <h3 className="text-white text-sm sm:text-base font-bold truncate">{movie.title}</h3>
              <p className="text-xs text-gray-400 truncate">
                {movie.year ? `${movie.year} • ` : ""}Now Playing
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
              src={`${API_BASE}/api/library/stream/movie/${movie.id}`}
              controls
              autoPlay
              crossOrigin="anonymous"
              preload="auto"
              onLoadedMetadata={handleLoadedMetadata}
              onTimeUpdate={handleTimeUpdate}
              onPause={handlePause}
              onEnded={handleEnded}
              onError={handleVideoError}
              className="max-h-[80vh] w-auto max-w-full rounded-lg bg-black shadow-2xl"
            >
              {subtitleUrl && <track kind="subtitles" src={subtitleUrl} srcLang="en" label="Subtitles" default />}
            </video>
          </div>
        </div>
      )}
    </div>
  );
}
