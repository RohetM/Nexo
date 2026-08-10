"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  Sparkles,
  FolderPlus,
  FolderSearch,
  CheckCircle2,
  AlertTriangle,
  Play,
  ArrowRight,
  Shield,
  Layers,
  Cpu,
  RefreshCw,
} from "lucide-react";
import { HeroBanner } from "@/components/media/HeroBanner";
import { Carousel } from "@/components/media/Carousel";
import { MediaCard } from "@/components/media/MediaCard";
import { SkeletonGrid } from "@/components/media/SkeletonCard";
import { EmptyState } from "@/components/media/EmptyState";
import { HomeResponse } from "@/types";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export default function HomePage() {
  const [data, setData] = useState<HomeResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchHome = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetch(`${API_BASE}/api/library/home`);
      if (!res.ok) throw new Error("Failed to load library home data");
      const json: HomeResponse = await res.json();
      setData(json);
    } catch (err: any) {
      setError(err.message || "Failed to connect to Nexo backend");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchHome();
  }, []);

  if (loading) {
    return (
      <div className="space-y-8 pb-16">
        <div className="w-full h-[500px] bg-[#0E101A] skeleton-shimmer" />
        <div className="max-w-[1600px] mx-auto px-4 sm:px-6 lg:px-8 space-y-6">
          <div className="h-6 bg-white/10 rounded w-48 skeleton-shimmer" />
          <SkeletonGrid count={6} />
        </div>
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="max-w-[1600px] mx-auto px-4 sm:px-6 lg:px-8 py-20">
        <EmptyState
          title="Couldn't Load Library"
          description={error || "Could not reach the Nexo media server. Please ensure the backend is running."}
          actionText="Retry"
          onAction={fetchHome}
        />
      </div>
    );
  }

  const isLibraryEmpty =
    !data.hero &&
    data.recently_added_movies.length === 0 &&
    data.recently_added_series.length === 0;

  // Onboarding empty state when no media files exist in library
  if (isLibraryEmpty) {
    return (
      <div className="max-w-[1600px] mx-auto px-4 sm:px-6 lg:px-8 py-12 space-y-12">
        {/* Welcome Onboarding Card */}
        <div className="relative rounded-3xl overflow-hidden border border-[#222536] bg-gradient-to-br from-[#141622] via-[#0E1018] to-[#08080A] p-8 sm:p-12 lg:p-16 shadow-2xl">
          <div className="absolute top-0 right-0 w-96 h-96 bg-red-600/10 rounded-full blur-3xl pointer-events-none" />
          <div className="relative z-10 max-w-3xl space-y-6">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-red-950/60 border border-red-800/50 text-red-400 text-xs font-semibold uppercase tracking-wider">
              <Sparkles className="w-3.5 h-3.5" />
              Welcome to Nexo Intelligence
            </div>

            <h1 className="text-4xl sm:text-5xl lg:text-6xl font-black text-white leading-tight tracking-tight">
              Your Library Is Waiting.
            </h1>

            <p className="text-base sm:text-lg text-gray-300 leading-relaxed max-w-2xl">
              Add your local media folders and let Nexo scan, probe, identify with AI, enrich with artwork, and organize into your personal streaming library.
            </p>

            <div className="flex flex-wrap gap-4 pt-4">
              <Link
                href="/library"
                className="inline-flex items-center gap-2 px-6 py-3.5 rounded-xl bg-red-600 hover:bg-red-500 font-bold text-sm text-white shadow-xl shadow-red-950/80 transition-all hover:scale-105"
              >
                <FolderPlus className="w-4 h-4" />
                Add Media Folder
              </Link>
              <Link
                href="/system"
                className="inline-flex items-center gap-2 px-6 py-3.5 rounded-xl bg-white/10 hover:bg-white/15 border border-white/10 font-semibold text-sm text-white transition-all hover:scale-105"
              >
                <Cpu className="w-4 h-4" />
                System Health
              </Link>
            </div>
          </div>
        </div>

        {/* Nexo 6-Step Pipeline Visual */}
        <div className="space-y-4">
          <h3 className="text-lg font-bold text-white tracking-wide">
            How Nexo Transforms Your Media
          </h3>
          <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3">
            {[
              { step: "01", name: "Scan", desc: "Recursive local disk discovery" },
              { step: "02", name: "Probe", desc: "FFprobe technical metadata" },
              { step: "03", name: "Identify", desc: "Deterministic & TMDB matching" },
              { step: "04", name: "AI Reason", desc: "Multimodal verification" },
              { step: "05", name: "Review", desc: "Human-in-the-loop approval" },
              { step: "06", name: "Stream", desc: "Safe organized library" },
            ].map((item) => (
              <div
                key={item.step}
                className="p-4 rounded-xl bg-[#0D0E16] border border-white/5 space-y-1"
              >
                <span className="text-[11px] font-mono font-bold text-red-400">
                  {item.step}
                </span>
                <h4 className="text-sm font-bold text-white">{item.name}</h4>
                <p className="text-[11px] text-gray-400 leading-snug">{item.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-4 pb-20 animate-fade-in">
      {/* 1. Cinematic Hero Banner */}
      <HeroBanner hero={data.hero} />

      {/* 2. Needs Review Banner Alert (if items pending) */}
      {data.needs_review_count > 0 && (
        <div className="max-w-[1600px] mx-auto px-4 sm:px-6 lg:px-8 pt-4">
          <div className="flex items-center justify-between gap-4 p-4 rounded-2xl bg-amber-950/30 border border-amber-500/40 backdrop-blur-md">
            <div className="flex items-center gap-3">
              <div className="w-9 h-9 rounded-xl bg-amber-500/20 text-amber-400 flex items-center justify-center flex-shrink-0">
                <Sparkles className="w-5 h-5 animate-pulse" />
              </div>
              <div>
                <h4 className="text-sm font-bold text-amber-200">
                  {data.needs_review_count} {data.needs_review_count === 1 ? "file needs" : "files need"} your review
                </h4>
                <p className="text-xs text-amber-300/70">
                  AI identified ambiguous files that require your verification before organization.
                </p>
              </div>
            </div>
            <Link
              href="/reviews"
              className="px-4 py-2 rounded-xl bg-amber-500 hover:bg-amber-400 text-black font-bold text-xs transition-all flex items-center gap-1.5 flex-shrink-0"
            >
              Open Queue
              <ArrowRight className="w-3.5 h-3.5" />
            </Link>
          </div>
        </div>
      )}

      {/* 3. Continue Watching Carousel */}
      {data.continue_watching.length > 0 && (
        <Carousel
          title="Continue Watching"
          subtitle="Pick up where you left off"
        >
          {data.continue_watching.map((item) => (
            <div key={`${item.entity_type}-${item.id}`} className="w-64 sm:w-72 flex-shrink-0">
              <MediaCard item={item} aspect="backdrop" type="continue-watching" />
            </div>
          ))}
        </Carousel>
      )}

      {/* 4. Recently Added Movies */}
      {data.recently_added_movies.length > 0 && (
        <Carousel
          title="Recently Added Movies"
          seeAllHref="/movies?sort_by=recently_added"
        >
          {data.recently_added_movies.map((m) => (
            <div key={m.id} className="w-36 sm:w-48 lg:w-52 flex-shrink-0">
              <MediaCard item={m} type="movie" />
            </div>
          ))}
        </Carousel>
      )}

      {/* 5. Recently Added TV Shows */}
      {data.recently_added_series.length > 0 && (
        <Carousel
          title="TV Shows & Series"
          seeAllHref="/series?sort_by=recently_added"
        >
          {data.recently_added_series.map((s) => (
            <div key={s.id} className="w-36 sm:w-48 lg:w-52 flex-shrink-0">
              <MediaCard item={s} type="series" />
            </div>
          ))}
        </Carousel>
      )}

      {/* 6. Popular / Top Rated Movies */}
      {data.popular_movies.length > 0 && (
        <Carousel
          title="Top Rated Movies"
          seeAllHref="/movies?sort_by=rating"
        >
          {data.popular_movies.map((m) => (
            <div key={m.id} className="w-36 sm:w-48 lg:w-52 flex-shrink-0">
              <MediaCard item={m} type="movie" />
            </div>
          ))}
        </Carousel>
      )}

      {/* 7. Recently Watched */}
      {data.recently_watched.length > 0 && (
        <Carousel title="Recently Watched">
          {data.recently_watched.map((item) => (
            <div key={`rec-${item.entity_type}-${item.id}`} className="w-60 sm:w-64 flex-shrink-0">
              <MediaCard item={item} aspect="backdrop" />
            </div>
          ))}
        </Carousel>
      )}
    </div>
  );
}
