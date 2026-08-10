"use client";

import { useState, useEffect, useCallback, Suspense } from "react";
import { useSearchParams, useRouter } from "next/navigation";
import { Film, Filter, SlidersHorizontal, ChevronLeft, ChevronRight, Loader2, Search } from "lucide-react";
import { MediaCard } from "@/components/media/MediaCard";
import { SkeletonGrid } from "@/components/media/SkeletonCard";
import { EmptyState } from "@/components/media/EmptyState";
import { PaginatedMovies, MovieBrowseItem } from "@/types";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

function MoviesContent() {
  const searchParams = useSearchParams();
  const router = useRouter();

  const [data, setData] = useState<PaginatedMovies | null>(null);
  const [loading, setLoading] = useState(true);

  // Filters state
  const page = parseInt(searchParams.get("page") || "1", 10);
  const sortBy = searchParams.get("sort_by") || "recently_added";
  const genreId = searchParams.get("genre_id") || "";
  const year = searchParams.get("year") || "";
  const watched = searchParams.get("watched") || "";
  const query = searchParams.get("q") || "";

  const fetchMovies = useCallback(async () => {
    setLoading(true);
    const params = new URLSearchParams();
    params.set("page", page.toString());
    params.set("limit", "24");
    if (sortBy) params.set("sort_by", sortBy);
    if (genreId) params.set("genre_id", genreId);
    if (year) params.set("year", year);
    if (watched !== "") params.set("watched", watched);
    if (query) params.set("q", query);

    try {
      const resp = await fetch(`${API_BASE}/api/library/movies?${params.toString()}`);
      if (resp.ok) {
        const json: PaginatedMovies = await resp.json();
        setData(json);
      }
    } catch (e) {
      console.error("Failed to fetch movies", e);
    } finally {
      setLoading(false);
    }
  }, [page, sortBy, genreId, year, watched, query]);

  useEffect(() => {
    fetchMovies();
  }, [fetchMovies]);

  const updateParam = (key: string, value: string) => {
    const next = new URLSearchParams(searchParams.toString());
    if (value) {
      next.set(key, value);
    } else {
      next.delete(key);
    }
    // reset to page 1 on filter change
    if (key !== "page") {
      next.set("page", "1");
    }
    router.push(`/movies?${next.toString()}`);
  };

  return (
    <div className="max-w-[1600px] mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl sm:text-3xl font-extrabold text-white tracking-tight flex items-center gap-2.5">
            <Film className="w-6 h-6 text-red-500" />
            Movies
          </h1>
          <p className="text-xs sm:text-sm text-gray-400 mt-1">
            Browse all movie titles identified in your personal library
          </p>
        </div>

        {data && (
          <div className="text-xs text-gray-400 font-medium">
            Showing {data.items.length} of {data.total} movies
          </div>
        )}
      </div>

      {/* Filter and Sort Bar */}
      <div className="flex flex-wrap items-center gap-3 p-3 rounded-2xl bg-[#0D0F18] border border-[#202336]">
        {/* Sort selector */}
        <div className="flex items-center gap-2">
          <span className="text-xs font-semibold text-gray-400">Sort:</span>
          <select
            value={sortBy}
            onChange={(e) => updateParam("sort_by", e.target.value)}
            className="bg-[#151724] border border-[#2B2F44] rounded-lg px-2.5 py-1.5 text-xs text-white focus:outline-none focus:border-red-500"
          >
            <option value="recently_added">Recently Added</option>
            <option value="title">Title (A-Z)</option>
            <option value="rating">Top Rated</option>
            <option value="year">Release Year</option>
            <option value="runtime">Runtime</option>
          </select>
        </div>

        {/* Watched status filter */}
        <div className="flex items-center gap-2">
          <span className="text-xs font-semibold text-gray-400">Status:</span>
          <select
            value={watched}
            onChange={(e) => updateParam("watched", e.target.value)}
            className="bg-[#151724] border border-[#2B2F44] rounded-lg px-2.5 py-1.5 text-xs text-white focus:outline-none focus:border-red-500"
          >
            <option value="">All</option>
            <option value="true">Watched</option>
            <option value="false">Unwatched</option>
          </select>
        </div>

        {/* Year filter */}
        <div className="flex items-center gap-2">
          <span className="text-xs font-semibold text-gray-400">Year:</span>
          <input
            type="number"
            placeholder="e.g. 2024"
            value={year}
            onChange={(e) => updateParam("year", e.target.value)}
            className="w-24 bg-[#151724] border border-[#2B2F44] rounded-lg px-2.5 py-1.5 text-xs text-white placeholder-gray-500 focus:outline-none focus:border-red-500"
          />
        </div>
      </div>

      {/* Movie Grid */}
      {loading ? (
        <SkeletonGrid count={24} type="poster" />
      ) : !data || data.items.length === 0 ? (
        <EmptyState
          title="No Movies Found"
          description={
            year || watched || query
              ? "No movies matched your current filters. Try resetting the filters."
              : "No movies have been identified in your library yet."
          }
          actionText="Add Media Folder"
          actionHref="/library"
        />
      ) : (
        <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-6 gap-4 sm:gap-6">
          {data.items.map((movie) => (
            <MediaCard key={movie.id} item={movie} type="movie" />
          ))}
        </div>
      )}

      {/* Pagination */}
      {data && data.total_pages > 1 && (
        <div className="flex items-center justify-center gap-4 pt-6 pb-12">
          <button
            onClick={() => updateParam("page", (page - 1).toString())}
            disabled={page <= 1}
            className="inline-flex items-center gap-1 px-4 py-2 rounded-xl bg-[#141624] border border-[#2A2E44] text-xs font-semibold text-white disabled:opacity-40 disabled:cursor-not-allowed hover:bg-white/10 transition-colors"
          >
            <ChevronLeft className="w-4 h-4" />
            Previous
          </button>

          <span className="text-xs text-gray-400 font-medium font-mono">
            Page {page} of {data.total_pages}
          </span>

          <button
            onClick={() => updateParam("page", (page + 1).toString())}
            disabled={page >= data.total_pages}
            className="inline-flex items-center gap-1 px-4 py-2 rounded-xl bg-[#141624] border border-[#2A2E44] text-xs font-semibold text-white disabled:opacity-40 disabled:cursor-not-allowed hover:bg-white/10 transition-colors"
          >
            Next
            <ChevronRight className="w-4 h-4" />
          </button>
        </div>
      )}
    </div>
  );
}

export default function MoviesPage() {
  return (
    <Suspense
      fallback={
        <div className="min-h-[60vh] flex items-center justify-center">
          <Loader2 className="w-8 h-8 text-red-500 animate-spin" />
        </div>
      }
    >
      <MoviesContent />
    </Suspense>
  );
}
