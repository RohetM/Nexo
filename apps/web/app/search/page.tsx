"use client";

import { useState, useEffect, useRef, useCallback, Suspense } from "react";
import { useSearchParams, useRouter } from "next/navigation";
import { Search, Film, Tv, Play, Loader2, X } from "lucide-react";
import { MediaCard } from "@/components/media/MediaCard";
import { EpisodeCard } from "@/components/media/EpisodeCard";
import { EmptyState } from "@/components/media/EmptyState";
import { SearchResponse } from "@/types";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

function SearchContent() {
  const searchParams = useSearchParams();
  const router = useRouter();
  const initialQuery = searchParams.get("q") || "";

  const [query, setQuery] = useState(initialQuery);
  const [data, setData] = useState<SearchResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  // Sync state if URL query changes
  useEffect(() => {
    const q = searchParams.get("q") || "";
    setQuery(q);
  }, [searchParams]);

  // Focus input on load
  useEffect(() => {
    inputRef.current?.focus();
  }, []);

  const performSearch = useCallback(async (searchQuery: string) => {
    if (!searchQuery.trim()) {
      setData(null);
      setLoading(false);
      return;
    }
    setLoading(true);
    try {
      const resp = await fetch(
        `${API_BASE}/api/library/search?q=${encodeURIComponent(searchQuery.trim())}`
      );
      if (resp.ok) {
        const json: SearchResponse = await resp.json();
        setData(json);
      }
    } catch (e) {
      console.error("Search failed", e);
    } finally {
      setLoading(false);
    }
  }, []);

  // Debounced search on typing
  useEffect(() => {
    const timer = setTimeout(() => {
      if (query.trim()) {
        router.replace(`/search?q=${encodeURIComponent(query.trim())}`);
        performSearch(query);
      } else {
        router.replace(`/search`);
        setData(null);
      }
    }, 300);

    return () => clearTimeout(timer);
  }, [query, performSearch, router]);

  return (
    <div className="max-w-[1600px] mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-8">
      {/* Search Input Hero Box */}
      <div className="max-w-2xl mx-auto text-center space-y-4">
        <h1 className="text-2xl sm:text-3xl font-extrabold text-white tracking-tight">
          Search Your Media Library
        </h1>
        <div className="relative w-full">
          <input
            ref={inputRef}
            type="text"
            placeholder="Search by title, genre, actor, or episode..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            className="w-full bg-[#10121D] border border-[#262A3E] rounded-2xl py-3.5 pl-12 pr-10 text-sm text-white placeholder-gray-500 focus:outline-none focus:border-red-500 focus:bg-[#141724] shadow-2xl transition-all"
          />
          <Search className="w-5 h-5 text-gray-400 absolute left-4 top-1/2 -translate-y-1/2" />
          {query && (
            <button
              onClick={() => setQuery("")}
              className="p-1 rounded-full text-gray-500 hover:text-white absolute right-4 top-1/2 -translate-y-1/2"
            >
              <X className="w-4 h-4" />
            </button>
          )}
        </div>
      </div>

      {/* Results view */}
      {loading ? (
        <div className="py-20 flex flex-col items-center justify-center text-gray-400 gap-3">
          <Loader2 className="w-8 h-8 text-red-500 animate-spin" />
          <span className="text-xs">Searching library...</span>
        </div>
      ) : !query.trim() ? (
        <div className="py-16 text-center text-gray-500 text-sm">
          Type a movie title, series name, or genre above to discover your media.
        </div>
      ) : !data || data.total_results === 0 ? (
        <EmptyState
          title="No Results Found"
          description={`We couldn't find any movies, series, or episodes matching "${query}".`}
          actionText="Clear Search"
          onAction={() => setQuery("")}
        />
      ) : (
        <div className="space-y-10">
          {/* Movies Results */}
          {data.movies.length > 0 && (
            <div className="space-y-4">
              <h3 className="text-lg font-bold text-white flex items-center gap-2">
                <Film className="w-5 h-5 text-red-500" />
                Movies ({data.movies.length})
              </h3>
              <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-6 gap-4 sm:gap-6">
                {data.movies.map((m) => (
                  <MediaCard key={m.id} item={m} type="movie" />
                ))}
              </div>
            </div>
          )}

          {/* TV Shows Results */}
          {data.series.length > 0 && (
            <div className="space-y-4">
              <h3 className="text-lg font-bold text-white flex items-center gap-2">
                <Tv className="w-5 h-5 text-red-500" />
                TV Shows ({data.series.length})
              </h3>
              <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-6 gap-4 sm:gap-6">
                {data.series.map((s) => (
                  <MediaCard key={s.id} item={s} type="series" />
                ))}
              </div>
            </div>
          )}

          {/* Episodes Results */}
          {data.episodes.length > 0 && (
            <div className="space-y-4">
              <h3 className="text-lg font-bold text-white flex items-center gap-2">
                <Play className="w-5 h-5 text-red-500" />
                Episodes ({data.episodes.length})
              </h3>
              <div className="space-y-3">
                {data.episodes.map((ep) => (
                  <EpisodeCard key={ep.id} episode={ep} />
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

export default function SearchPage() {
  return (
    <Suspense
      fallback={
        <div className="min-h-[60vh] flex items-center justify-center">
          <Loader2 className="w-8 h-8 text-red-500 animate-spin" />
        </div>
      }
    >
      <SearchContent />
    </Suspense>
  );
}
