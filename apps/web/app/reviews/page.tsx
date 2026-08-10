"use client";

import { useEffect, useState, Suspense } from "react";
import { useSearchParams, useRouter } from "next/navigation";
import Link from "next/link";
import { 
  Sparkles, 
  CheckCircle2, 
  AlertTriangle, 
  Clock, 
  XCircle, 
  Search, 
  Filter, 
  ChevronLeft, 
  ChevronRight, 
  ArrowRight, 
  HelpCircle, 
  Film, 
  Tv, 
  RefreshCw,
  ShieldCheck,
  Check,
  RotateCcw,
  Zap,
  SlidersHorizontal
} from "lucide-react";
import { 
  fetchReviews, 
  fetchReviewStats, 
  acceptReview, 
  deferReview, 
  bulkAcceptReviews, 
  bulkDeferReviews 
} from "@/lib/api";
import { ReviewItemSummary, ReviewStats } from "@/types";
import { formatBytes, formatDuration } from "@/lib/utils";

function ReviewQueueContent() {
  const searchParams = useSearchParams();
  const router = useRouter();

  const [reviews, setReviews] = useState<ReviewItemSummary[]>([]);
  const [stats, setStats] = useState<ReviewStats | null>(null);
  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(1);
  const [page, setPage] = useState(Number(searchParams.get("page")) || 1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Filters
  const [selectedStatus, setSelectedStatus] = useState<string>(searchParams.get("status") || "NEEDS_REVIEW");
  const [selectedPriority, setSelectedPriority] = useState<string>(searchParams.get("priority") || "ALL");
  const [sortBy, setSortBy] = useState<string>(searchParams.get("sort_by") || "priority");
  const [searchQuery, setSearchQuery] = useState("");

  // Multi-select bulk state
  const [selectedIds, setSelectedIds] = useState<number[]>([]);
  const [bulkLoading, setBulkLoading] = useState(false);
  const [showBulkConfirm, setShowBulkConfirm] = useState(false);
  const [showShortcutsModal, setShowShortcutsModal] = useState(false);

  const loadStats = async () => {
    try {
      const data = await fetchReviewStats();
      setStats(data);
    } catch (e) {
      console.warn("Error fetching review stats", e);
    }
  };

  const loadQueue = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchReviews({
        status: selectedStatus !== "ALL" ? selectedStatus : undefined,
        priority: selectedPriority !== "ALL" ? selectedPriority : undefined,
        sort_by: sortBy,
        search: searchQuery || undefined,
        page,
        limit: 18,
      });
      setReviews(data.items);
      setTotal(data.total);
      setTotalPages(data.total_pages);
    } catch (err: any) {
      setError(err.message || "Failed to load review queue");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadStats();
  }, []);

  useEffect(() => {
    loadQueue();
  }, [selectedStatus, selectedPriority, sortBy, page]);

  // Handle Quick Accept on single card
  const handleQuickAccept = async (e: React.MouseEvent, item: ReviewItemSummary) => {
    e.stopPropagation();
    try {
      await acceptReview(item.id, item.version, "Quick accepted from review queue");
      loadQueue();
      loadStats();
    } catch (err: any) {
      alert(err.message || "Accept failed");
    }
  };

  // Handle Quick Defer on single card
  const handleQuickDefer = async (e: React.MouseEvent, item: ReviewItemSummary) => {
    e.stopPropagation();
    try {
      await deferReview(item.id, item.version, "Quick deferred from review queue");
      loadQueue();
      loadStats();
    } catch (err: any) {
      alert(err.message || "Defer failed");
    }
  };

  // Multi-select toggles
  const toggleSelect = (id: number) => {
    setSelectedIds((prev) => 
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id]
    );
  };

  const selectAll = () => {
    if (selectedIds.length === reviews.length) {
      setSelectedIds([]);
    } else {
      setSelectedIds(reviews.map((r) => r.id));
    }
  };

  // Bulk Actions
  const handleExecuteBulkAccept = async () => {
    setBulkLoading(true);
    try {
      await bulkAcceptReviews(selectedIds);
      setSelectedIds([]);
      setShowBulkConfirm(false);
      loadQueue();
      loadStats();
    } catch (err: any) {
      alert(err.message || "Bulk accept failed");
    } finally {
      setBulkLoading(false);
    }
  };

  const handleBulkDefer = async () => {
    setBulkLoading(true);
    try {
      await bulkDeferReviews(selectedIds);
      setSelectedIds([]);
      loadQueue();
      loadStats();
    } catch (err: any) {
      alert(err.message || "Bulk defer failed");
    } finally {
      setBulkLoading(false);
    }
  };

  // Keyboard shortcut for '?'
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement) return;
      if (e.key === "?") {
        setShowShortcutsModal((v) => !v);
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, []);

  const selectedReviews = reviews.filter((r) => selectedIds.includes(r.id));
  const minConfidenceSelected = selectedReviews.length > 0
    ? Math.min(...selectedReviews.map((r) => r.confidence))
    : 1.0;

  return (
    <div className="space-y-8 animate-fadeIn max-w-7xl mx-auto pb-16">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-[#232634] pb-6">
        <div>
          <div className="flex items-center gap-2.5">
            <Sparkles className="w-7 h-7 text-amber-400" />
            <h1 className="text-2xl sm:text-3xl font-black text-white tracking-tight">
              Human Review & Decision Queue
            </h1>
            <span className="px-2 py-0.5 rounded text-xs font-mono font-bold bg-amber-950/80 text-amber-300 border border-amber-800/50">
              Phase 6
            </span>
          </div>
          <p className="text-sm text-gray-400 mt-1">
            AI recommends, human decides. Verify candidates and resolve ambiguous media before organization.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <button
            onClick={() => setShowShortcutsModal(true)}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[#161822] hover:bg-[#202330] border border-[#272a38] text-xs font-medium text-gray-300 transition-colors"
          >
            <HelpCircle className="w-4 h-4 text-cyan-400" />
            Shortcuts (?)
          </button>

          <button
            onClick={() => {
              loadQueue();
              loadStats();
            }}
            className="p-2 rounded-lg bg-[#161822] hover:bg-[#202330] border border-[#272a38] text-gray-300 hover:text-white transition-colors"
            title="Refresh Queue"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? "animate-spin text-cyan-400" : ""}`} />
          </button>
        </div>
      </div>

      {/* KPI METRIC CARDS */}
      {stats && (
        <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
          <div className="p-4 rounded-2xl bg-[#0f1118] border border-[#23273a] shadow-lg">
            <div className="flex items-center justify-between text-xs text-gray-400 font-semibold uppercase">
              <span>Needs Review</span>
              <Clock className="w-4 h-4 text-amber-400" />
            </div>
            <p className="text-2xl font-black font-mono text-amber-400 mt-1">{stats.needs_review_count}</p>
            <p className="text-[10px] text-gray-500 mt-0.5">Awaiting human approval</p>
          </div>

          <div className="p-4 rounded-2xl bg-[#0f1118] border border-[#23273a] shadow-lg">
            <div className="flex items-center justify-between text-xs text-gray-400 font-semibold uppercase">
              <span>High Risk / Contradictions</span>
              <AlertTriangle className="w-4 h-4 text-red-400" />
            </div>
            <p className="text-2xl font-black font-mono text-red-400 mt-1">{stats.high_risk_count}</p>
            <p className="text-[10px] text-gray-500 mt-0.5">Low score or conflicting signals</p>
          </div>

          <div className="p-4 rounded-2xl bg-[#0f1118] border border-[#23273a] shadow-lg">
            <div className="flex items-center justify-between text-xs text-gray-400 font-semibold uppercase">
              <span>Approved</span>
              <CheckCircle2 className="w-4 h-4 text-emerald-400" />
            </div>
            <p className="text-2xl font-black font-mono text-emerald-400 mt-1">{stats.approved_count}</p>
            <p className="text-[10px] text-gray-500 mt-0.5">Ready for organization</p>
          </div>

          <div className="p-4 rounded-2xl bg-[#0f1118] border border-[#23273a] shadow-lg">
            <div className="flex items-center justify-between text-xs text-gray-400 font-semibold uppercase">
              <span>Rejected / Unknown</span>
              <XCircle className="w-4 h-4 text-gray-400" />
            </div>
            <p className="text-2xl font-black font-mono text-gray-300 mt-1">{stats.rejected_count}</p>
            <p className="text-[10px] text-gray-500 mt-0.5">Excluded from organization</p>
          </div>

          <div className="p-4 rounded-2xl bg-[#0f1118] border border-[#23273a] shadow-lg">
            <div className="flex items-center justify-between text-xs text-gray-400 font-semibold uppercase">
              <span>AI Agreement Rate</span>
              <Zap className="w-4 h-4 text-purple-400" />
            </div>
            <p className="text-2xl font-black font-mono text-purple-300 mt-1">{stats.ai_agreement_rate_pct}%</p>
            <p className="text-[10px] text-gray-500 mt-0.5">{stats.human_correction_rate_pct}% human overrides</p>
          </div>
        </div>
      )}

      {/* FILTER TABS & TOOLBAR */}
      <div className="glass-panel p-4 rounded-2xl border border-[#23273a] bg-[#0c0e15] space-y-4">
        {/* Top Status Tabs */}
        <div className="flex flex-wrap items-center gap-2 border-b border-white/5 pb-3">
          {[
            { label: "Needs Review", value: "NEEDS_REVIEW", count: stats?.needs_review_count },
            { label: "All Items", value: "ALL" },
            { label: "Approved", value: "APPROVED", count: stats?.approved_count },
            { label: "Deferred", value: "DEFERRED", count: stats?.deferred_count },
            { label: "Rejected", value: "REJECTED", count: stats?.rejected_count },
          ].map((tab) => (
            <button
              key={tab.value}
              onClick={() => {
                setSelectedStatus(tab.value);
                setPage(1);
              }}
              className={`px-3.5 py-1.5 rounded-xl text-xs font-bold transition-all flex items-center gap-1.5 ${
                selectedStatus === tab.value
                  ? "bg-amber-500/20 text-amber-300 border border-amber-500/40 shadow-md"
                  : "text-gray-400 hover:text-white hover:bg-white/5 border border-transparent"
              }`}
            >
              {tab.label}
              {tab.count !== undefined && (
                <span className="px-1.5 py-0.2 rounded-full text-[10px] bg-black/40 text-gray-300 font-mono">
                  {tab.count}
                </span>
              )}
            </button>
          ))}
        </div>

        {/* Search and Dropdowns */}
        <div className="flex flex-col md:flex-row gap-3 items-center justify-between">
          {/* Search */}
          <div className="relative w-full md:w-80">
            <Search className="w-4 h-4 absolute left-3 top-3 text-gray-400" />
            <input
              type="text"
              placeholder="Search filename or path..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && loadQueue()}
              className="w-full pl-9 pr-4 py-2 rounded-xl bg-[#10121a] border border-[#232736] text-xs text-white focus:outline-none focus:border-amber-500 transition-colors"
            />
          </div>

          <div className="flex flex-wrap items-center gap-3 w-full md:w-auto">
            {/* Priority Filter */}
            <div className="flex items-center gap-2 text-xs text-gray-400">
              <Filter className="w-3.5 h-3.5" />
              <span>Priority:</span>
              <select
                value={selectedPriority}
                onChange={(e) => {
                  setSelectedPriority(e.target.value);
                  setPage(1);
                }}
                className="px-2.5 py-1.5 rounded-lg bg-[#10121a] border border-[#232736] text-xs text-white focus:outline-none focus:border-amber-500"
              >
                <option value="ALL">All Priorities</option>
                <option value="HIGH">High Priority Only</option>
                <option value="MEDIUM">Medium Priority</option>
                <option value="LOW">Low Priority</option>
              </select>
            </div>

            {/* Sort Dropdown */}
            <div className="flex items-center gap-2 text-xs text-gray-400">
              <SlidersHorizontal className="w-3.5 h-3.5" />
              <span>Sort:</span>
              <select
                value={sortBy}
                onChange={(e) => {
                  setSortBy(e.target.value);
                  setPage(1);
                }}
                className="px-2.5 py-1.5 rounded-lg bg-[#10121a] border border-[#232736] text-xs text-white focus:outline-none focus:border-amber-500"
              >
                <option value="priority">Priority (High Risk First)</option>
                <option value="confidence_asc">Lowest Confidence First</option>
                <option value="confidence_desc">Highest Confidence First</option>
                <option value="newest">Newest First</option>
                <option value="oldest">Oldest First</option>
                <option value="filename">Filename (A-Z)</option>
              </select>
            </div>
          </div>
        </div>
      </div>

      {/* MULTI-SELECT BULK BAR */}
      {selectedIds.length > 0 && (
        <div className="glass-panel p-3.5 rounded-2xl border border-amber-500/40 bg-[#161324] flex items-center justify-between gap-4 animate-slideDown shadow-xl">
          <div className="flex items-center gap-3">
            <span className="px-2.5 py-1 rounded-lg bg-amber-500/20 text-amber-300 font-mono font-bold text-xs">
              {selectedIds.length} Selected
            </span>
            <span className="text-xs text-gray-300">
              Lowest confidence: <strong className="font-mono">{Math.round(minConfidenceSelected * 100)}%</strong>
            </span>
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={() => setShowBulkConfirm(true)}
              disabled={bulkLoading}
              className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 disabled:opacity-50 text-xs font-bold text-white shadow-md shadow-emerald-950 transition-all hover:scale-105"
            >
              <Check className="w-3.5 h-3.5" />
              Accept Selected
            </button>

            <button
              onClick={handleBulkDefer}
              disabled={bulkLoading}
              className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg bg-[#1a1d29] hover:bg-[#252a3b] border border-[#31374d] text-xs font-semibold text-gray-300 transition-colors"
            >
              <Clock className="w-3.5 h-3.5" />
              Defer Selected
            </button>

            <button
              onClick={() => setSelectedIds([])}
              className="px-2.5 py-1.5 rounded-lg text-xs text-gray-400 hover:text-white"
            >
              Cancel
            </button>
          </div>
        </div>
      )}

      {/* QUEUE CARDS GRID */}
      {loading ? (
        <div className="p-16 text-center space-y-3 bg-[#0d0f17] rounded-2xl border border-[#23273a]">
          <RefreshCw className="w-8 h-8 text-amber-400 animate-spin mx-auto" />
          <p className="text-sm font-semibold text-white">Loading review queue...</p>
        </div>
      ) : reviews.length === 0 ? (
        <div className="p-16 text-center space-y-4 bg-[#0d0f17] rounded-2xl border border-[#23273a]">
          <div className="w-12 h-12 rounded-2xl bg-emerald-500/10 border border-emerald-500/20 flex items-center justify-center text-emerald-400 mx-auto">
            <CheckCircle2 className="w-6 h-6" />
          </div>
          <div>
            <h3 className="text-lg font-bold text-white">No items requiring review in this view</h3>
            <p className="text-xs text-gray-400 mt-1 max-w-sm mx-auto">
              All discovered media files have been verified, approved, or match the selected filters.
            </p>
          </div>
          <button
            onClick={() => {
              setSelectedStatus("ALL");
              setSelectedPriority("ALL");
            }}
            className="px-4 py-2 rounded-xl bg-[#171926] hover:bg-[#222538] border border-[#2a2e45] text-xs font-bold text-cyan-300 transition-all"
          >
            Show All Library Files
          </button>
        </div>
      ) : (
        <div className="space-y-4">
          {/* Select all checkbox bar */}
          <div className="flex items-center justify-between text-xs text-gray-400 px-1">
            <label className="flex items-center gap-2 cursor-pointer select-none">
              <input
                type="checkbox"
                checked={selectedIds.length === reviews.length && reviews.length > 0}
                onChange={selectAll}
                className="rounded border-[#2a2e45] text-amber-500 focus:ring-amber-500 bg-[#12141e]"
              />
              <span>Select all {reviews.length} items on this page</span>
            </label>
            <span>Showing {reviews.length} of {total} items</span>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {reviews.map((item) => {
              const isSelected = selectedIds.includes(item.id);
              const cand = item.suggested_candidate;
              const isHighPriority = item.priority === "HIGH";

              return (
                <div
                  key={item.id}
                  onClick={() => router.push(`/reviews/${item.id}`)}
                  className={`group relative rounded-2xl border transition-all cursor-pointer overflow-hidden p-4 flex flex-col justify-between gap-4 bg-[#0d0f17] hover:border-amber-500/50 hover:shadow-2xl hover:shadow-black/60 ${
                    isSelected ? "border-amber-500 ring-1 ring-amber-500/40 bg-[#121422]" : "border-[#23273a]"
                  }`}
                >
                  {/* Backdrop / Poster Top Section */}
                  <div className="flex items-start gap-3.5">
                    {/* Checkbox */}
                    <div 
                      onClick={(e) => {
                        e.stopPropagation();
                        toggleSelect(item.id);
                      }}
                      className="pt-1"
                    >
                      <input
                        type="checkbox"
                        checked={isSelected}
                        onChange={() => {}}
                        className="rounded border-[#2a2e45] text-amber-500 focus:ring-amber-500 bg-[#12141e] cursor-pointer"
                      />
                    </div>

                    {/* Poster thumbnail */}
                    <div className="w-16 h-24 rounded-xl overflow-hidden bg-black/60 border border-white/10 flex-shrink-0 relative shadow-md">
                      {cand?.poster_path ? (
                        <img 
                          src={cand.poster_path} 
                          alt={cand.title} 
                          className="w-full h-full object-cover group-hover:scale-105 transition-transform" 
                        />
                      ) : (
                        <div className="w-full h-full flex items-center justify-center text-gray-600">
                          {cand?.media_type === "EPISODE" ? <Tv className="w-6 h-6" /> : <Film className="w-6 h-6" />}
                        </div>
                      )}
                      <div className="absolute top-1 right-1">
                        <span className={`text-[9px] px-1 py-0.2 rounded font-mono font-bold ${
                          item.confidence >= 0.88 ? "bg-emerald-950 text-emerald-300 border border-emerald-800/60" : "bg-amber-950 text-amber-300 border border-amber-800/60"
                        }`}>
                          {Math.round(item.confidence * 100)}%
                        </span>
                      </div>
                    </div>

                    {/* Candidate Details */}
                    <div className="flex-1 min-w-0 space-y-1">
                      <div className="flex items-center gap-1.5">
                        <span className={`px-1.5 py-0.5 rounded text-[9px] font-bold uppercase tracking-wider ${
                          isHighPriority 
                            ? "bg-red-950/90 text-red-300 border border-red-800/60" 
                            : item.priority === "MEDIUM" 
                            ? "bg-amber-950/90 text-amber-300 border border-amber-800/60"
                            : "bg-blue-950/90 text-blue-300 border border-blue-800/60"
                        }`}>
                          {item.priority}
                        </span>

                        <span className={`px-1.5 py-0.5 rounded text-[9px] font-mono font-bold uppercase ${
                          item.status === "APPROVED" 
                            ? "bg-emerald-950 text-emerald-300"
                            : item.status === "REJECTED"
                            ? "bg-red-950 text-red-300"
                            : "bg-gray-800 text-gray-300"
                        }`}>
                          {item.status}
                        </span>
                      </div>

                      <h4 className="text-sm font-bold text-white truncate drop-shadow-sm group-hover:text-amber-300 transition-colors">
                        {cand?.title || item.filename}
                      </h4>

                      {cand && (
                        <p className="text-xs text-gray-400 font-mono">
                          {cand.media_type === "EPISODE" && cand.season && cand.episode && (
                            <span className="text-purple-300 font-bold mr-1.5">
                              S{cand.season.toString().padStart(2, "0")}E{cand.episode.toString().padStart(2, "0")}
                            </span>
                          )}
                          {cand.year && <span>({cand.year})</span>}
                        </p>
                      )}

                      <p className="text-[11px] text-gray-500 font-mono truncate" title={item.filename}>
                        {item.filename}
                      </p>
                    </div>
                  </div>

                  {/* Contradiction Warning */}
                  {item.has_conflicts && (
                    <div className="p-2 rounded-xl bg-red-950/40 border border-red-800/50 flex items-center gap-2 text-[11px] text-red-300 font-medium">
                      <AlertTriangle className="w-3.5 h-3.5 flex-shrink-0 text-red-400" />
                      <span className="truncate">Contradictory evidence detected</span>
                    </div>
                  )}

                  {/* Card Bottom / Actions */}
                  <div className="pt-2 border-t border-white/5 flex items-center justify-between text-xs">
                    <span className="text-[11px] text-gray-400 font-mono">
                      {item.candidate_count} candidate{item.candidate_count !== 1 ? "s" : ""}
                    </span>

                    <div className="flex items-center gap-1.5">
                      {item.status === "NEEDS_REVIEW" && (
                        <>
                          <button
                            onClick={(e) => handleQuickAccept(e, item)}
                            className="p-1.5 rounded-lg bg-emerald-950/80 hover:bg-emerald-900 border border-emerald-700/60 text-emerald-300 transition-colors"
                            title="Accept Match"
                          >
                            <Check className="w-3.5 h-3.5" />
                          </button>

                          <button
                            onClick={(e) => handleQuickDefer(e, item)}
                            className="p-1.5 rounded-lg bg-gray-800 hover:bg-gray-700 border border-gray-700 text-gray-300 transition-colors"
                            title="Defer Review"
                          >
                            <Clock className="w-3.5 h-3.5" />
                          </button>
                        </>
                      )}

                      <span className="inline-flex items-center gap-1 text-[11px] font-bold text-amber-400 group-hover:translate-x-0.5 transition-transform pl-1">
                        Review <ArrowRight className="w-3 h-3" />
                      </span>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>

          {/* Pagination */}
          {totalPages > 1 && (
            <div className="p-4 border-t border-[#232634] flex items-center justify-between text-xs text-gray-400">
              <span>Showing {reviews.length} of {total} items</span>
              <div className="flex items-center gap-2">
                <button
                  disabled={page <= 1}
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                  className="p-1.5 rounded bg-[#161822] hover:bg-[#202330] border border-[#272a38] disabled:opacity-40 transition-colors"
                >
                  <ChevronLeft className="w-4 h-4" />
                </button>
                <span className="font-mono px-2">Page {page} of {totalPages}</span>
                <button
                  disabled={page >= totalPages}
                  onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                  className="p-1.5 rounded bg-[#161822] hover:bg-[#202330] border border-[#272a38] disabled:opacity-40 transition-colors"
                >
                  <ChevronRight className="w-4 h-4" />
                </button>
              </div>
            </div>
          )}
        </div>
      )}

      {/* BULK ACCEPT SAFETY CONFIRMATION MODAL */}
      {showBulkConfirm && (
        <div className="fixed inset-0 z-50 bg-black/80 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="glass-panel max-w-md w-full rounded-2xl p-6 border border-[#2f3346] bg-[#0f1118] shadow-2xl space-y-5 animate-fadeIn">
            <div className="flex items-center gap-3 border-b border-white/10 pb-3">
              <div className="w-9 h-9 rounded-xl bg-emerald-500/10 border border-emerald-500/20 flex items-center justify-center text-emerald-400">
                <ShieldCheck className="w-5 h-5" />
              </div>
              <div>
                <h3 className="text-base font-bold text-white">Confirm Bulk Approval</h3>
                <p className="text-xs text-gray-400">{selectedIds.length} media items selected</p>
              </div>
            </div>

            <div className="space-y-3 text-xs text-gray-300">
              <p>
                You are about to approve <strong>{selectedIds.length}</strong> items.
              </p>
              <div className="p-3 rounded-xl bg-[#141622] border border-[#23273a] space-y-1.5 font-mono">
                <div className="flex justify-between">
                  <span className="text-gray-400">Selected Count:</span>
                  <span className="text-white font-bold">{selectedIds.length}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-gray-400">Lowest Confidence:</span>
                  <span className={`font-bold ${minConfidenceSelected >= 0.85 ? "text-emerald-400" : "text-amber-400"}`}>
                    {Math.round(minConfidenceSelected * 100)}%
                  </span>
                </div>
              </div>

              {minConfidenceSelected < 0.85 && (
                <div className="p-3 rounded-xl bg-red-950/40 border border-red-800/60 text-red-300 text-xs flex items-center gap-2">
                  <AlertTriangle className="w-4 h-4 text-red-400 flex-shrink-0" />
                  <span>
                    Warning: Some selected items have confidence &lt; 85%. The safety guard will require individual verification for low-confidence files.
                  </span>
                </div>
              )}
            </div>

            <div className="pt-2 flex items-center justify-end gap-3">
              <button
                onClick={() => setShowBulkConfirm(false)}
                className="px-4 py-2 rounded-xl bg-[#1a1d29] hover:bg-[#252a3b] text-xs font-semibold text-gray-300"
              >
                Cancel
              </button>
              <button
                onClick={handleExecuteBulkAccept}
                disabled={bulkLoading}
                className="px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-700 disabled:opacity-50 text-xs font-bold text-white shadow-lg shadow-emerald-950"
              >
                {bulkLoading ? "Approving..." : "Confirm Bulk Approval"}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* KEYBOARD SHORTCUTS MODAL */}
      {showShortcutsModal && (
        <div className="fixed inset-0 z-50 bg-black/80 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="glass-panel max-w-md w-full rounded-2xl p-6 border border-[#2f3346] bg-[#0f1118] shadow-2xl space-y-5 animate-fadeIn">
            <div className="flex items-center justify-between border-b border-white/10 pb-3">
              <div className="flex items-center gap-2">
                <HelpCircle className="w-5 h-5 text-cyan-400" />
                <h3 className="text-base font-bold text-white">Review Keyboard Shortcuts</h3>
              </div>
              <button
                onClick={() => setShowShortcutsModal(false)}
                className="p-1 text-gray-400 hover:text-white"
              >
                ✕
              </button>
            </div>

            <div className="space-y-2.5 text-xs text-gray-300">
              <div className="flex justify-between p-2 rounded-lg bg-[#141622] border border-[#212433]">
                <span>Accept Suggested Match</span>
                <kbd className="px-2 py-0.5 rounded bg-black/60 border border-white/10 text-cyan-300 font-mono font-bold">A</kbd>
              </div>
              <div className="flex justify-between p-2 rounded-lg bg-[#141622] border border-[#212433]">
                <span>Choose Different Candidate / Override</span>
                <kbd className="px-2 py-0.5 rounded bg-black/60 border border-white/10 text-purple-300 font-mono font-bold">O</kbd>
              </div>
              <div className="flex justify-between p-2 rounded-lg bg-[#141622] border border-[#212433]">
                <span>Reject / Mark Unknown</span>
                <kbd className="px-2 py-0.5 rounded bg-black/60 border border-white/10 text-red-300 font-mono font-bold">R</kbd>
              </div>
              <div className="flex justify-between p-2 rounded-lg bg-[#141622] border border-[#212433]">
                <span>Defer / Postpone</span>
                <kbd className="px-2 py-0.5 rounded bg-black/60 border border-white/10 text-gray-300 font-mono font-bold">D</kbd>
              </div>
              <div className="flex justify-between p-2 rounded-lg bg-[#141622] border border-[#212433]">
                <span>Previous / Next Item</span>
                <kbd className="px-2 py-0.5 rounded bg-black/60 border border-white/10 text-gray-300 font-mono font-bold">← / →</kbd>
              </div>
            </div>

            <div className="pt-2 flex justify-end">
              <button
                onClick={() => setShowShortcutsModal(false)}
                className="px-4 py-2 rounded-xl bg-[#1a1d29] hover:bg-[#252a3b] text-xs font-semibold text-white"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default function ReviewQueuePage() {
  return (
    <Suspense fallback={<div className="p-8 text-center text-gray-400">Loading review queue...</div>}>
      <ReviewQueueContent />
    </Suspense>
  );
}
