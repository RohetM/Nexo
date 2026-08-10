"use client";

import { useEffect, useState, use } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { 
  Sparkles, 
  Check, 
  AlertTriangle, 
  Clock, 
  X, 
  ArrowLeft, 
  Film, 
  Tv, 
  RefreshCw, 
  Search, 
  Layers, 
  FileVideo, 
  History, 
  ChevronRight, 
  SlidersHorizontal,
  Volume2,
  Subtitles,
  Eye,
  Mic,
  ShieldCheck,
  CheckCircle2
} from "lucide-react";
import { 
  fetchReviewDetail, 
  acceptReview, 
  overrideReview, 
  rejectReview, 
  deferReview, 
  fetchReviewHistory,
  searchMetadata 
} from "@/lib/api";
import { ReviewItemDetail, ReviewDecision } from "@/types";
import { formatBytes, formatDuration } from "@/lib/utils";

export default function ReviewDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const resolvedParams = use(params);
  const reviewId = Number(resolvedParams.id);
  const router = useRouter();

  const [review, setReview] = useState<ReviewItemDetail | null>(null);
  const [history, setHistory] = useState<ReviewDecision[]>([]);
  const [loading, setLoading] = useState(true);
  const [actionLoading, setActionLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Modals
  const [showCandidateModal, setShowCandidateModal] = useState(false);
  const [showSearchModal, setShowSearchModal] = useState(false);
  const [showRejectModal, setShowRejectModal] = useState(false);
  const [showAcceptModal, setShowAcceptModal] = useState(false);

  // Manual search state
  const [searchQuery, setSearchQuery] = useState("");
  const [searchResults, setSearchResults] = useState<any[]>([]);
  const [searching, setSearching] = useState(false);
  const [selectedSearchItem, setSelectedSearchItem] = useState<any | null>(null);
  const [manualSeason, setManualSeason] = useState<number>(1);
  const [manualEpisode, setManualEpisode] = useState<number>(1);

  // Notes & reasons
  const [actionNotes, setActionNotes] = useState("");
  const [rejectReason, setRejectReason] = useState("Unknown media / Not in catalog");

  const loadReview = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchReviewDetail(reviewId);
      setReview(data);
      const histData = await fetchReviewHistory(reviewId).catch(() => ({ history: [] }));
      setHistory(histData.history || []);
    } catch (err: any) {
      setError(err.message || "Failed to load review details");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadReview();
  }, [reviewId]);

  // Keyboard Shortcuts Listener
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement) return;
      if (e.key === "a" || e.key === "A") {
        setShowAcceptModal(true);
      } else if (e.key === "o" || e.key === "O") {
        setShowCandidateModal(true);
      } else if (e.key === "r" || e.key === "R") {
        setShowRejectModal(true);
      } else if (e.key === "d" || e.key === "D") {
        handleDefer();
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [review]);

  // Actions
  const handleAccept = async () => {
    if (!review) return;
    setActionLoading(true);
    try {
      await acceptReview(review.id, review.version, actionNotes || "Approved via review interface");
      setShowAcceptModal(false);
      loadReview();
    } catch (err: any) {
      alert(err.message || "Accept failed");
    } finally {
      setActionLoading(false);
    }
  };

  const handleSelectCandidate = async (candidate: any) => {
    if (!review) return;
    setActionLoading(true);
    try {
      await overrideReview(review.id, {
        candidate_id: candidate.id || candidate.candidate_id || candidate.tmdb_id?.toString(),
        candidate_data: candidate,
        expected_version: review.version,
        reason: "Selected alternative candidate from ranked list",
        notes: actionNotes,
      });
      setShowCandidateModal(false);
      loadReview();
    } catch (err: any) {
      alert(err.message || "Override failed");
    } finally {
      setActionLoading(false);
    }
  };

  const handleExecuteManualSearch = async () => {
    if (!searchQuery.trim()) return;
    setSearching(true);
    try {
      const data = await searchMetadata(searchQuery.trim());
      setSearchResults(data.results || []);
    } catch (err: any) {
      alert(err.message || "Search failed");
    } finally {
      setSearching(false);
    }
  };

  const handleApplyManualSearchResult = async () => {
    if (!review || !selectedSearchItem) return;
    setActionLoading(true);
    try {
      const isSeries = selectedSearchItem.media_type === "SERIES" || selectedSearchItem.media_type === "series";
      const candPayload = {
        title: selectedSearchItem.title,
        media_type: isSeries ? "EPISODE" : "MOVIE",
        year: selectedSearchItem.year,
        season: isSeries ? manualSeason : undefined,
        episode: isSeries ? manualEpisode : undefined,
        tmdb_id: selectedSearchItem.tmdb_id,
        poster_path: selectedSearchItem.poster_path,
        backdrop_path: selectedSearchItem.backdrop_path,
        overview: selectedSearchItem.overview,
        score: 1.0,
      };

      await overrideReview(review.id, {
        candidate_data: candPayload,
        expected_version: review.version,
        reason: `Manual search override: ${selectedSearchItem.title}`,
        notes: actionNotes,
      });
      setShowSearchModal(false);
      loadReview();
    } catch (err: any) {
      alert(err.message || "Manual override failed");
    } finally {
      setActionLoading(false);
    }
  };

  const handleReject = async () => {
    if (!review) return;
    setActionLoading(true);
    try {
      await rejectReview(review.id, review.version, rejectReason, actionNotes);
      setShowRejectModal(false);
      loadReview();
    } catch (err: any) {
      alert(err.message || "Reject failed");
    } finally {
      setActionLoading(false);
    }
  };

  const handleDefer = async () => {
    if (!review) return;
    setActionLoading(true);
    try {
      await deferReview(review.id, review.version, "Deferred from detail page");
      loadReview();
    } catch (err: any) {
      alert(err.message || "Defer failed");
    } finally {
      setActionLoading(false);
    }
  };

  if (loading) {
    return (
      <div className="p-16 text-center space-y-3">
        <RefreshCw className="w-8 h-8 text-amber-400 animate-spin mx-auto" />
        <p className="text-sm font-semibold text-white">Loading review item...</p>
      </div>
    );
  }

  if (error || !review) {
    return (
      <div className="p-12 text-center space-y-4 max-w-md mx-auto">
        <p className="text-red-400 font-bold">{error || "Review item not found"}</p>
        <Link href="/reviews" className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-gray-800 text-white text-xs">
          <ArrowLeft className="w-4 h-4" /> Back to Queue
        </Link>
      </div>
    );
  }

  const cand = review.suggested_candidate;

  return (
    <div className="space-y-8 animate-fadeIn max-w-6xl mx-auto pb-16">
      {/* Top Breadcrumb & Actions */}
      <div className="flex items-center justify-between border-b border-[#232634] pb-4">
        <div className="flex items-center gap-3">
          <Link
            href="/reviews"
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-[#141622] hover:bg-[#202336] border border-[#272b40] text-xs font-semibold text-gray-300 transition-colors"
          >
            <ArrowLeft className="w-4 h-4 text-amber-400" />
            Back to Review Queue
          </Link>
          <span className="text-xs text-gray-500 font-mono">Item #{review.id}</span>
        </div>

        <div className="flex items-center gap-2">
          <span className={`px-2.5 py-1 rounded-full text-xs font-bold font-mono uppercase ${
            review.status === "APPROVED" 
              ? "bg-emerald-950/80 text-emerald-300 border border-emerald-700/60"
              : review.status === "REJECTED"
              ? "bg-red-950/80 text-red-300 border border-red-700/60"
              : "bg-amber-950/80 text-amber-300 border border-amber-700/60"
          }`}>
            {review.status}
          </span>
          <span className={`px-2.5 py-1 rounded-full text-xs font-bold uppercase tracking-wider ${
            review.priority === "HIGH" 
              ? "bg-red-950 text-red-300 border border-red-800/60" 
              : review.priority === "MEDIUM" 
              ? "bg-amber-950 text-amber-300 border border-amber-800/60"
              : "bg-blue-950 text-blue-300 border border-blue-800/60"
          }`}>
            {review.priority} Risk
          </span>
        </div>
      </div>

      {/* CONTRADICTION WARNING BANNER */}
      {review.has_conflicts && (
        <div className="p-4 rounded-2xl bg-red-950/30 border border-red-800/50 space-y-2">
          <div className="flex items-center gap-2 text-red-400 font-bold text-sm">
            <AlertTriangle className="w-5 h-5" />
            <span>Conflicting Evidence Detected</span>
          </div>
          <div className="space-y-1 text-xs text-red-200">
            {review.conflict_details?.conflicts.map((c, idx) => (
              <p key={idx} className="font-mono flex items-center gap-1.5">
                • {c.message}
              </p>
            ))}
          </div>
        </div>
      )}

      {/* SUGGESTED MATCH HERO CARD */}
      <div className="glass-panel rounded-3xl border border-[#2c2f44] bg-[#0c0e16] overflow-hidden shadow-2xl space-y-6">
        {/* Backdrop Artwork Header */}
        <div className="relative h-48 sm:h-64 bg-black/60 overflow-hidden">
          {cand?.backdrop_path ? (
            <img 
              src={cand.backdrop_path} 
              alt="Backdrop" 
              className="w-full h-full object-cover opacity-35 blur-[1px]"
            />
          ) : (
            <div className="w-full h-full bg-gradient-to-r from-red-950/20 via-purple-950/20 to-black" />
          )}
          <div className="absolute inset-0 bg-gradient-to-t from-[#0c0e16] via-transparent to-transparent" />

          {/* Floating Poster & Main Info */}
          <div className="absolute bottom-4 left-6 right-6 flex items-end justify-between gap-4">
            <div className="flex items-end gap-5">
              <div className="w-24 h-36 sm:w-28 sm:h-40 rounded-2xl overflow-hidden bg-black/80 border-2 border-white/20 shadow-2xl flex-shrink-0">
                {cand?.poster_path ? (
                  <img src={cand.poster_path} alt={cand.title} className="w-full h-full object-cover" />
                ) : (
                  <div className="w-full h-full flex items-center justify-center text-gray-500">
                    <FileVideo className="w-8 h-8" />
                  </div>
                )}
              </div>

              <div className="space-y-1 drop-shadow-md">
                <span className="px-2 py-0.5 rounded bg-black/70 backdrop-blur-sm border border-white/10 text-[10px] uppercase font-bold text-amber-300">
                  Recommended Identification Match
                </span>
                <h2 className="text-xl sm:text-3xl font-black text-white">
                  {cand?.title || review.filename}
                  {cand?.year && <span className="ml-2 text-gray-300 font-normal">({cand.year})</span>}
                </h2>
                {cand && (
                  <p className="text-xs sm:text-sm text-gray-300 font-mono">
                    {cand.media_type === "EPISODE" && cand.season && cand.episode && (
                      <span className="text-purple-300 font-bold mr-2">
                        Season {cand.season}, Episode {cand.episode}
                      </span>
                    )}
                    {cand.media_type}
                  </p>
                )}
              </div>
            </div>

            <div className="hidden sm:flex flex-col items-end">
              <span className="text-[10px] uppercase font-bold text-gray-400">Confidence Score</span>
              <span className={`text-3xl font-black font-mono ${
                review.confidence >= 0.88 ? "text-emerald-400" : "text-amber-400"
              }`}>
                {Math.round(review.confidence * 100)}%
              </span>
            </div>
          </div>
        </div>

        {/* Action Decision Toolbar */}
        <div className="px-6 pb-6 pt-2 flex flex-wrap items-center justify-between gap-3 border-b border-white/5">
          <div className="flex flex-wrap items-center gap-3">
            <button
              onClick={() => setShowAcceptModal(true)}
              disabled={actionLoading}
              className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-700 disabled:opacity-50 text-xs font-bold text-white shadow-xl shadow-emerald-950/60 transition-all hover:scale-105"
            >
              <Check className="w-4 h-4" />
              Accept Match (A)
            </button>

            <button
              onClick={() => setShowCandidateModal(true)}
              disabled={actionLoading}
              className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-[#161a29] hover:bg-[#232940] border border-[#2d3552] text-xs font-bold text-purple-300 transition-colors"
            >
              <Layers className="w-4 h-4" />
              Choose Different Candidate (O)
            </button>

            <button
              onClick={() => setShowSearchModal(true)}
              disabled={actionLoading}
              className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-[#161a29] hover:bg-[#232940] border border-[#2d3552] text-xs font-bold text-cyan-300 transition-colors"
            >
              <Search className="w-4 h-4" />
              Manual Metadata Search
            </button>
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={handleDefer}
              disabled={actionLoading}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-[#131520] hover:bg-[#1f2233] border border-[#25283b] text-xs font-semibold text-gray-300 transition-colors"
              title="Postpone decision for later (D)"
            >
              <Clock className="w-4 h-4" />
              Defer (D)
            </button>

            <button
              onClick={() => setShowRejectModal(true)}
              disabled={actionLoading}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-red-950/50 hover:bg-red-900/60 border border-red-800/60 text-xs font-semibold text-red-300 transition-colors"
              title="Reject and mark unknown (R)"
            >
              <X className="w-4 h-4" />
              Reject / Unknown (R)
            </button>
          </div>
        </div>

        {/* Synopsis / Candidate Overview */}
        {cand?.overview && (
          <div className="px-6 pb-2">
            <p className="text-xs text-gray-300/90 leading-relaxed italic bg-black/30 p-3.5 rounded-2xl border border-white/5">
              "{cand.overview}"
            </p>
          </div>
        )}

        {/* FILE TECHNICAL DETAILS SECTION */}
        <div className="px-6 pb-6 space-y-2">
          <h4 className="text-xs font-bold text-gray-400 uppercase tracking-wider">Physical File Specifications</h4>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5 text-xs">
            <div className="p-3 rounded-xl bg-[#12141e] border border-[#212433]">
              <p className="text-[10px] text-gray-400 uppercase font-semibold">Filename</p>
              <p className="font-mono text-white text-xs truncate mt-0.5" title={review.filename}>{review.filename}</p>
            </div>
            <div className="p-3 rounded-xl bg-[#12141e] border border-[#212433]">
              <p className="text-[10px] text-gray-400 uppercase font-semibold">File Size</p>
              <p className="font-mono text-white text-xs mt-0.5">{formatBytes(review.file_size)}</p>
            </div>
            <div className="p-3 rounded-xl bg-[#12141e] border border-[#212433]">
              <p className="text-[10px] text-gray-400 uppercase font-semibold">Resolution / Duration</p>
              <p className="font-mono text-cyan-300 text-xs mt-0.5">
                {review.width && review.height ? `${review.width}x${review.height}` : "—"} • {review.duration ? formatDuration(review.duration) : "—"}
              </p>
            </div>
            <div className="p-3 rounded-xl bg-[#12141e] border border-[#212433]">
              <p className="text-[10px] text-gray-400 uppercase font-semibold">Codecs & Container</p>
              <p className="font-mono text-purple-300 text-xs mt-0.5">
                {review.video_codec || "—"} / {review.audio_codec || "—"} ({review.container || "—"})
              </p>
            </div>
          </div>
        </div>
      </div>

      {/* MULTI-MODAL EVIDENCE BREAKDOWN */}
      <div className="glass-panel p-6 rounded-3xl border border-[#26293a] bg-[#0c0e16] space-y-4 shadow-xl">
        <div className="flex items-center gap-2.5 border-b border-white/5 pb-3">
          <Sparkles className="w-5 h-5 text-amber-400" />
          <h3 className="text-base font-bold text-white">Explainable Multi-Modal Evidence Breakdown</h3>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          {review.evidence.map((ev, idx) => (
            <div key={idx} className="p-3.5 rounded-2xl bg-[#121420] border border-[#222638] space-y-1.5 text-xs">
              <div className="flex items-center justify-between">
                <span className="px-2 py-0.5 rounded text-[10px] font-bold uppercase bg-black/50 text-cyan-300 border border-cyan-800/40">
                  {ev.type}
                </span>
                <span className="font-mono text-[10px] text-gray-400">
                  Confidence: <strong className="text-white">{Math.round(ev.confidence * 100)}%</strong>
                </span>
              </div>
              <p className="text-gray-200 font-mono text-[11px] leading-relaxed break-words">
                {ev.value}
              </p>
              {ev.source && (
                <p className="text-[10px] text-gray-500 font-mono">Source: {ev.source}</p>
              )}
            </div>
          ))}
        </div>
      </div>

      {/* DECISION AUDIT HISTORY TIMELINE */}
      <div className="glass-panel p-6 rounded-3xl border border-[#26293a] bg-[#0c0e16] space-y-4 shadow-xl">
        <div className="flex items-center gap-2.5 border-b border-white/5 pb-3">
          <History className="w-5 h-5 text-cyan-400" />
          <h3 className="text-base font-bold text-white">Immutable Decision & Audit Trail ({history.length})</h3>
        </div>

        {history.length === 0 ? (
          <p className="text-xs text-gray-400 italic">No human or automated decisions recorded yet for this item.</p>
        ) : (
          <div className="space-y-2.5">
            {history.map((h) => (
              <div key={h.id} className="p-3 rounded-xl bg-[#121420] border border-[#222638] flex items-start justify-between gap-4 text-xs">
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <span className="px-2 py-0.5 rounded font-mono font-bold text-[10px] bg-purple-950 text-purple-300 border border-purple-800/50">
                      {h.decision}
                    </span>
                    <span className="text-gray-400">by <strong className="text-white">{h.reviewed_by}</strong></span>
                    <span className="text-gray-500 font-mono text-[10px]">
                      {new Date(h.created_at).toLocaleString()}
                    </span>
                  </div>
                  {h.reason && <p className="text-gray-300 font-mono text-[11px]">Reason: "{h.reason}"</p>}
                  {h.notes && <p className="text-gray-400 text-[11px]">Notes: "{h.notes}"</p>}
                </div>
                <span className="font-mono text-[10px] text-gray-500">v{h.pipeline_version}</span>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* ACCEPT MODAL */}
      {showAcceptModal && (
        <div className="fixed inset-0 z-50 bg-black/80 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="glass-panel max-w-md w-full rounded-2xl p-6 border border-[#2f3346] bg-[#0f1118] shadow-2xl space-y-5 animate-fadeIn">
            <div className="flex items-center gap-3 border-b border-white/10 pb-3">
              <div className="w-9 h-9 rounded-xl bg-emerald-500/10 border border-emerald-500/20 flex items-center justify-center text-emerald-400">
                <ShieldCheck className="w-5 h-5" />
              </div>
              <div>
                <h3 className="text-base font-bold text-white">Confirm Identification Match</h3>
                <p className="text-xs text-gray-400">{review.filename}</p>
              </div>
            </div>

            <div className="space-y-3 text-xs text-gray-300">
              <p>
                Confirm that this file represents:
              </p>
              <div className="p-3 rounded-xl bg-[#141622] border border-[#23273a] font-mono">
                <p className="text-white font-bold">{cand?.title}</p>
                {cand?.season && cand?.episode && (
                  <p className="text-purple-300">Season {cand.season}, Episode {cand.episode}</p>
                )}
                {cand?.year && <p className="text-gray-400">Year: {cand.year}</p>}
              </div>

              <div>
                <label className="text-[11px] text-gray-400 block mb-1">Optional Notes</label>
                <input
                  type="text"
                  placeholder="e.g. Verified subtitle dialogue match"
                  value={actionNotes}
                  onChange={(e) => setActionNotes(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl bg-[#10121a] border border-[#232736] text-xs text-white"
                />
              </div>
            </div>

            <div className="pt-2 flex justify-end gap-3">
              <button onClick={() => setShowAcceptModal(false)} className="px-4 py-2 rounded-xl bg-[#1a1d29] text-xs text-gray-300">
                Cancel
              </button>
              <button
                onClick={handleAccept}
                disabled={actionLoading}
                className="px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-xs font-bold text-white shadow-lg shadow-emerald-950"
              >
                {actionLoading ? "Approving..." : "Confirm & Approve (A)"}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* CHOOSE DIFFERENT CANDIDATE MODAL */}
      {showCandidateModal && (
        <div className="fixed inset-0 z-50 bg-black/80 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="glass-panel max-w-2xl w-full rounded-2xl p-6 border border-[#2f3346] bg-[#0f1118] shadow-2xl space-y-5 animate-fadeIn max-h-[85vh] overflow-y-auto">
            <div className="flex items-center justify-between border-b border-white/10 pb-3">
              <div className="flex items-center gap-2.5">
                <Layers className="w-5 h-5 text-purple-400" />
                <h3 className="text-base font-bold text-white">Select Ranked Metadata Candidate</h3>
              </div>
              <button onClick={() => setShowCandidateModal(false)} className="text-gray-400 hover:text-white">✕</button>
            </div>

            <div className="space-y-3">
              {review.candidates.map((c, idx) => (
                <div
                  key={idx}
                  onClick={() => handleSelectCandidate(c)}
                  className="p-3.5 rounded-xl bg-[#131522] hover:bg-[#1f2338] border border-[#23273d] hover:border-purple-500/60 cursor-pointer transition-all flex items-center justify-between gap-4"
                >
                  <div className="flex items-center gap-3">
                    <div className="w-12 h-16 rounded-lg bg-black/60 border border-white/10 overflow-hidden flex-shrink-0">
                      {c.poster_path ? (
                        <img src={c.poster_path} alt={c.title} className="w-full h-full object-cover" />
                      ) : (
                        <div className="w-full h-full flex items-center justify-center text-gray-500 text-xs">N/A</div>
                      )}
                    </div>

                    <div className="space-y-0.5">
                      <h4 className="text-sm font-bold text-white">{c.title}</h4>
                      <p className="text-xs text-gray-400 font-mono">
                        {c.media_type === "EPISODE" && c.season && c.episode && (
                          <span className="text-purple-300 mr-2">S{c.season}E{c.episode}</span>
                        )}
                        {c.year && <span>({c.year})</span>}
                      </p>
                      {c.overview && <p className="text-[11px] text-gray-400 line-clamp-1 italic">{c.overview}</p>}
                    </div>
                  </div>

                  <div className="flex items-center gap-3 flex-shrink-0">
                    <span className="font-mono text-xs font-bold text-purple-300">
                      {Math.round((c.score || 0) * 100)}%
                    </span>
                    <button className="px-3 py-1.5 rounded-lg bg-purple-600 hover:bg-purple-700 text-xs font-bold text-white">
                      Select
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* MANUAL METADATA SEARCH MODAL */}
      {showSearchModal && (
        <div className="fixed inset-0 z-50 bg-black/80 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="glass-panel max-w-2xl w-full rounded-2xl p-6 border border-[#2f3346] bg-[#0f1118] shadow-2xl space-y-5 animate-fadeIn max-h-[90vh] overflow-y-auto">
            <div className="flex items-center justify-between border-b border-white/10 pb-3">
              <div className="flex items-center gap-2.5">
                <Search className="w-5 h-5 text-cyan-400" />
                <h3 className="text-base font-bold text-white">Manual Metadata Catalog Search</h3>
              </div>
              <button onClick={() => setShowSearchModal(false)} className="text-gray-400 hover:text-white">✕</button>
            </div>

            {/* Search Input */}
            <div className="flex gap-2">
              <input
                type="text"
                placeholder="Search movie or TV series title..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && handleExecuteManualSearch()}
                className="flex-1 px-4 py-2.5 rounded-xl bg-[#10121a] border border-[#232736] text-xs text-white focus:outline-none focus:border-cyan-500"
              />
              <button
                onClick={handleExecuteManualSearch}
                disabled={searching}
                className="px-4 py-2.5 rounded-xl bg-cyan-600 hover:bg-cyan-700 text-xs font-bold text-white"
              >
                {searching ? "Searching..." : "Search"}
              </button>
            </div>

            {/* Results */}
            {searchResults.length > 0 && (
              <div className="space-y-2.5 max-h-60 overflow-y-auto pr-1">
                {searchResults.map((res, idx) => {
                  const isSelected = selectedSearchItem?.tmdb_id === res.tmdb_id;
                  return (
                    <div
                      key={idx}
                      onClick={() => setSelectedSearchItem(res)}
                      className={`p-3 rounded-xl border transition-all cursor-pointer flex items-center justify-between gap-3 ${
                        isSelected ? "bg-cyan-950/40 border-cyan-500" : "bg-[#131522] border-[#212433] hover:border-cyan-500/40"
                      }`}
                    >
                      <div className="flex items-center gap-3">
                        <div className="w-10 h-14 rounded-lg bg-black/60 border border-white/10 overflow-hidden flex-shrink-0">
                          {res.poster_path ? (
                            <img src={res.poster_path} alt={res.title} className="w-full h-full object-cover" />
                          ) : (
                            <div className="w-full h-full flex items-center justify-center text-gray-500 text-xs">N/A</div>
                          )}
                        </div>
                        <div>
                          <h5 className="text-xs font-bold text-white">{res.title}</h5>
                          <p className="text-[11px] text-gray-400 font-mono">{res.media_type} {res.year && `(${res.year})`}</p>
                        </div>
                      </div>
                      {isSelected && <Check className="w-4 h-4 text-cyan-400" />}
                    </div>
                  );
                })}
              </div>
            )}

            {/* If Selected item is TV series, specify Season and Episode */}
            {selectedSearchItem && (selectedSearchItem.media_type === "SERIES" || selectedSearchItem.media_type === "series") && (
              <div className="p-3.5 rounded-xl bg-[#141726] border border-[#272e48] space-y-3">
                <p className="text-xs font-bold text-white">Specify Season & Episode for TV Series</p>
                <div className="flex items-center gap-4 text-xs">
                  <div>
                    <label className="text-gray-400 block mb-1">Season Number</label>
                    <input
                      type="number"
                      min={1}
                      value={manualSeason}
                      onChange={(e) => setManualSeason(Number(e.target.value))}
                      className="w-20 px-3 py-1.5 rounded-lg bg-[#0e1017] border border-[#232736] text-white font-mono"
                    />
                  </div>
                  <div>
                    <label className="text-gray-400 block mb-1">Episode Number</label>
                    <input
                      type="number"
                      min={1}
                      value={manualEpisode}
                      onChange={(e) => setManualEpisode(Number(e.target.value))}
                      className="w-20 px-3 py-1.5 rounded-lg bg-[#0e1017] border border-[#232736] text-white font-mono"
                    />
                  </div>
                </div>
              </div>
            )}

            <div className="pt-2 flex justify-end gap-3">
              <button onClick={() => setShowSearchModal(false)} className="px-4 py-2 rounded-xl bg-[#1a1d29] text-xs text-gray-300">
                Cancel
              </button>
              <button
                onClick={handleApplyManualSearchResult}
                disabled={!selectedSearchItem || actionLoading}
                className="px-4 py-2 rounded-xl bg-cyan-600 hover:bg-cyan-700 disabled:opacity-50 text-xs font-bold text-white"
              >
                {actionLoading ? "Applying..." : "Apply & Approve Match"}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* REJECT MODAL */}
      {showRejectModal && (
        <div className="fixed inset-0 z-50 bg-black/80 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="glass-panel max-w-md w-full rounded-2xl p-6 border border-[#2f3346] bg-[#0f1118] shadow-2xl space-y-5 animate-fadeIn">
            <div className="flex items-center gap-3 border-b border-white/10 pb-3">
              <div className="w-9 h-9 rounded-xl bg-red-500/10 border border-red-500/20 flex items-center justify-center text-red-400">
                <X className="w-5 h-5" />
              </div>
              <div>
                <h3 className="text-base font-bold text-white">Reject Identification Match</h3>
                <p className="text-xs text-gray-400">Mark file as unmatched/unknown</p>
              </div>
            </div>

            <div className="space-y-3 text-xs text-gray-300">
              <p>
                Rejecting will mark this file as <strong>REJECTED</strong> and exclude it from automatic filesystem organization.
              </p>

              <div>
                <label className="text-[11px] text-gray-400 block mb-1">Reason for Rejection</label>
                <select
                  value={rejectReason}
                  onChange={(e) => setRejectReason(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl bg-[#10121a] border border-[#232736] text-xs text-white"
                >
                  <option value="Unknown media / Not in catalog">Unknown media / Not in catalog</option>
                  <option value="Home video / Non-commercial clip">Home video / Non-commercial clip</option>
                  <option value="Duplicate or corrupted file">Duplicate or corrupted file</option>
                  <option value="Other">Other</option>
                </select>
              </div>
            </div>

            <div className="pt-2 flex justify-end gap-3">
              <button onClick={() => setShowRejectModal(false)} className="px-4 py-2 rounded-xl bg-[#1a1d29] text-xs text-gray-300">
                Cancel
              </button>
              <button
                onClick={handleReject}
                disabled={actionLoading}
                className="px-4 py-2 rounded-xl bg-red-600 hover:bg-red-700 text-xs font-bold text-white"
              >
                {actionLoading ? "Rejecting..." : "Confirm Rejection (R)"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
