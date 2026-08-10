"use client";

import { useEffect, useState, Suspense } from "react";
import { useSearchParams, useRouter } from "next/navigation";
import Link from "next/link";
import { 
  FileVideo, 
  FolderSearch, 
  Search, 
  Filter, 
  CheckCircle2, 
  AlertCircle, 
  Clock, 
  HardDrive, 
  Layers, 
  Maximize2, 
  X, 
  Volume2, 
  Subtitles, 
  Code,
  ChevronLeft,
  ChevronRight,
  Info,
  Sparkles,
  RefreshCw,
  Tv,
  Film,
  HelpCircle,
  Play
} from "lucide-react";
import { 
  fetchMediaFiles, 
  fetchMediaRoots, 
  identifyMediaFile, 
  fetchIdentificationResult, 
  startBatchIdentification,
  fetchAIResult,
  startAIAnalysis,
  startBatchAI
} from "@/lib/api";
import { MediaFile, MediaRoot, IdentificationResult, IntelligenceResult } from "@/types";
import { formatBytes, formatDuration } from "@/lib/utils";

function FilesContent() {
  const searchParams = useSearchParams();
  const router = useRouter();

  const [files, setFiles] = useState<MediaFile[]>([]);
  const [roots, setRoots] = useState<MediaRoot[]>([]);
  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(1);
  const [page, setPage] = useState(Number(searchParams.get("page")) || 1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Filters
  const [selectedRoot, setSelectedRoot] = useState<string>(searchParams.get("media_root_id") || "ALL");
  const [selectedStatus, setSelectedStatus] = useState<string>(searchParams.get("status") || "ALL");
  const [searchQuery, setSearchQuery] = useState("");

  // Inspect & Identification Modal
  const [inspectFile, setInspectFile] = useState<MediaFile | null>(null);
  const [identResult, setIdentResult] = useState<IdentificationResult | null>(null);
  const [aiResult, setAiResult] = useState<IntelligenceResult | null>(null);
  const [identLoading, setIdentLoading] = useState(false);
  const [aiLoading, setAiLoading] = useState(false);
  const [batchLoading, setBatchLoading] = useState(false);
  const [aiBatchLoading, setAiBatchLoading] = useState(false);

  const loadRoots = async () => {
    try {
      const data = await fetchMediaRoots();
      setRoots(data.roots);
    } catch (e) {
      console.error(e);
    }
  };

  const loadFiles = async () => {
    setLoading(true);
    setError(null);
    try {
      const rootId = selectedRoot !== "ALL" ? Number(selectedRoot) : undefined;
      const data = await fetchMediaFiles({
        media_root_id: rootId,
        status: selectedStatus !== "ALL" ? selectedStatus : undefined,
        page,
        limit: 25,
      });
      setFiles(data.items);
      setTotal(data.total);
      setTotalPages(data.total_pages);
    } catch (err: any) {
      setError(err.message || "Failed to load media files");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadRoots();
  }, []);

  useEffect(() => {
    loadFiles();
  }, [selectedRoot, selectedStatus, page]);

  const handleInspect = async (file: MediaFile) => {
    setInspectFile(file);
    setIdentResult(null);
    setAiResult(null);
    setIdentLoading(true);
    try {
      // Fetch or automatically identify if not yet identified
      const res = await identifyMediaFile(file.id);
      setIdentResult(res);
      
      // Also attempt to load existing AI Result if available
      try {
        const aiRes = await fetchAIResult(file.id);
        setAiResult(aiRes);
      } catch (aiErr) {
        // AI result not yet run, user can click trigger
      }
      // Refresh list to update status badge
      loadFiles();
    } catch (e: any) {
      console.warn("Identification error", e);
    } finally {
      setIdentLoading(false);
    }
  };

  const handleRunAI = async (forceAI: boolean = true) => {
    if (!inspectFile) return;
    setAiLoading(true);
    try {
      await startAIAnalysis(inspectFile.id, forceAI);
      // Polling result
      setTimeout(async () => {
        try {
          const res = await fetchAIResult(inspectFile.id);
          setAiResult(res);
          loadFiles();
        } catch (e) {
          console.warn("AI result fetch", e);
        } finally {
          setAiLoading(false);
        }
      }, 1000);
    } catch (err: any) {
      setError(err.message || "AI Analysis failed");
      setAiLoading(false);
    }
  };

  const handleBatchIdentify = async () => {
    setBatchLoading(true);
    try {
      const rootId = selectedRoot !== "ALL" ? Number(selectedRoot) : undefined;
      await startBatchIdentification({ media_root_id: rootId });
      // Brief delay then refresh
      setTimeout(() => {
        loadFiles();
        setBatchLoading(false);
      }, 1200);
    } catch (err: any) {
      setError(err.message || "Batch identification failed");
      setBatchLoading(false);
    }
  };

  const handleBatchAI = async () => {
    setAiBatchLoading(true);
    try {
      const rootId = selectedRoot !== "ALL" ? Number(selectedRoot) : undefined;
      await startBatchAI({ media_root_id: rootId, force_all: false });
      setTimeout(() => {
        loadFiles();
        setAiBatchLoading(false);
      }, 1500);
    } catch (err: any) {
      setError(err.message || "Batch AI analysis failed");
      setAiBatchLoading(false);
    }
  };

  const filteredFiles = files.filter((f) =>
    f.filename.toLowerCase().includes(searchQuery.toLowerCase()) ||
    f.relative_path.toLowerCase().includes(searchQuery.toLowerCase())
  );

  const getStatusBadge = (status: string) => {
    switch (status) {
      case "IDENTIFIED":
        return <span className="px-2 py-0.5 rounded text-[11px] font-bold bg-emerald-950/80 text-emerald-300 border border-emerald-800/60 flex items-center gap-1"><CheckCircle2 className="w-3 h-3" /> IDENTIFIED</span>;
      case "NEEDS_REVIEW":
        return <span className="px-2 py-0.5 rounded text-[11px] font-bold bg-amber-950/80 text-amber-300 border border-amber-800/60 flex items-center gap-1"><HelpCircle className="w-3 h-3" /> NEEDS REVIEW</span>;
      case "NEW":
        return <span className="px-2 py-0.5 rounded text-[11px] font-bold bg-blue-950/80 text-blue-400 border border-blue-800/60">NEW</span>;
      case "UNCHANGED":
        return <span className="px-2 py-0.5 rounded text-[11px] font-bold bg-slate-900 text-gray-300 border border-gray-700">UNCHANGED</span>;
      case "MODIFIED":
        return <span className="px-2 py-0.5 rounded text-[11px] font-bold bg-purple-950/80 text-purple-400 border border-purple-800/60">MODIFIED</span>;
      case "MISSING":
        return <span className="px-2 py-0.5 rounded text-[11px] font-bold bg-red-950/80 text-red-400 border border-red-800/60">MISSING</span>;
      default:
        return <span className="px-2 py-0.5 rounded text-[11px] font-bold bg-gray-800 text-gray-400 border border-gray-700">{status}</span>;
    }
  };

  return (
    <div className="space-y-8 animate-fadeIn max-w-7xl mx-auto">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-[#232634] pb-6">
        <div>
          <div className="flex items-center gap-2">
            <FileVideo className="w-6 h-6 text-cyan-400" />
            <h1 className="text-2xl sm:text-3xl font-extrabold text-white tracking-tight">Discovered Media Files</h1>
          </div>
          <p className="text-sm text-gray-400 mt-1">
            Deterministic token parsing, movie/TV detection, and confidence scoring.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <button
            onClick={handleBatchIdentify}
            disabled={batchLoading || files.length === 0}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-[#1a2030] hover:bg-[#252c42] border border-[#313a56] disabled:opacity-50 font-semibold text-xs text-cyan-300 shadow-md transition-all hover:scale-105"
          >
            <Sparkles className={`w-4 h-4 ${batchLoading ? "animate-spin" : ""}`} />
            Deterministic Identify All
          </button>

          <button
            onClick={handleBatchAI}
            disabled={aiBatchLoading || files.length === 0}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-purple-600 hover:bg-purple-700 disabled:opacity-50 font-semibold text-xs text-white shadow-lg shadow-purple-900/30 transition-all hover:scale-105"
          >
            <Sparkles className={`w-4 h-4 ${aiBatchLoading ? "animate-spin" : ""}`} />
            AI Analyze Uncertain Files
          </button>

          <Link
            href="/library"
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-[#161822] hover:bg-[#202330] border border-[#272a38] text-xs font-medium text-gray-200 transition-all"
          >
            <FolderSearch className="w-4 h-4 text-red-400" />
            Folder Roots
          </Link>
        </div>
      </div>

      {/* Filter and Search Bar */}
      <div className="glass-panel p-4 rounded-xl border border-[#232634] flex flex-col md:flex-row gap-4 items-center justify-between">
        {/* Search */}
        <div className="relative w-full md:w-80">
          <Search className="w-4 h-4 absolute left-3 top-3 text-gray-400" />
          <input
            type="text"
            placeholder="Search filenames or paths..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="w-full pl-9 pr-4 py-2 rounded-lg bg-[#10121a] border border-[#232736] text-sm text-white focus:outline-none focus:border-cyan-500 transition-colors"
          />
        </div>

        {/* Filters */}
        <div className="flex flex-wrap items-center gap-3 w-full md:w-auto">
          {/* Root Filter */}
          <div className="flex items-center gap-2 text-xs text-gray-400">
            <Filter className="w-3.5 h-3.5" />
            <span>Folder:</span>
            <select
              value={selectedRoot}
              onChange={(e) => {
                setSelectedRoot(e.target.value);
                setPage(1);
              }}
              className="px-2.5 py-1.5 rounded-lg bg-[#10121a] border border-[#232736] text-xs text-white focus:outline-none focus:border-cyan-500"
            >
              <option value="ALL">All Roots</option>
              {roots.map((r) => (
                <option key={r.id} value={r.id.toString()}>{r.name}</option>
              ))}
            </select>
          </div>

          {/* Status Filter */}
          <div className="flex items-center gap-2 text-xs text-gray-400">
            <span>Status:</span>
            <select
              value={selectedStatus}
              onChange={(e) => {
                setSelectedStatus(e.target.value);
                setPage(1);
              }}
              className="px-2.5 py-1.5 rounded-lg bg-[#10121a] border border-[#232736] text-xs text-white focus:outline-none focus:border-cyan-500"
            >
              <option value="ALL">All Statuses</option>
              <option value="IDENTIFIED">Identified</option>
              <option value="NEEDS_REVIEW">Needs Review</option>
              <option value="NEW">New</option>
              <option value="UNCHANGED">Unchanged</option>
              <option value="MODIFIED">Modified</option>
              <option value="MISSING">Missing</option>
            </select>
          </div>
        </div>
      </div>

      {error && (
        <div className="p-4 rounded-xl bg-red-950/40 border border-red-800/60 text-red-200 text-sm flex items-start gap-3">
          <AlertCircle className="w-5 h-5 text-red-400 flex-shrink-0 mt-0.5" />
          <p>{error}</p>
        </div>
      )}

      {/* Files Table */}
      <div className="glass-panel rounded-xl border border-[#232634] overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-[#12141d] border-b border-[#232634] text-gray-400 uppercase tracking-wider font-semibold">
              <tr>
                <th className="py-3.5 px-4">Filename & Relative Path</th>
                <th className="py-3.5 px-4">Size</th>
                <th className="py-3.5 px-4">Resolution</th>
                <th className="py-3.5 px-4">Duration</th>
                <th className="py-3.5 px-4">Codec</th>
                <th className="py-3.5 px-4">Identification State</th>
                <th className="py-3.5 px-4 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#1b1e2a] text-gray-300">
              {loading ? (
                <tr>
                  <td colSpan={7} className="py-12 text-center text-gray-400">
                    Loading discovered files...
                  </td>
                </tr>
              ) : filteredFiles.length === 0 ? (
                <tr>
                  <td colSpan={7} className="py-12 text-center text-gray-400 space-y-2">
                    <p className="font-semibold text-white">No Media Files Found</p>
                    <p className="text-xs text-gray-400">Scan a media folder from the Library page to populate files.</p>
                  </td>
                </tr>
              ) : (
                filteredFiles.map((file) => (
                  <tr key={file.id} className="hover:bg-[#161822]/60 transition-colors">
                    {/* Filename & Path */}
                    <td className="py-3 px-4 max-w-sm">
                      <p className="font-semibold text-white truncate font-mono text-[13px]">{file.filename}</p>
                      <p className="text-[11px] text-gray-400 truncate font-mono">{file.relative_path}</p>
                    </td>

                    {/* Size */}
                    <td className="py-3 px-4 whitespace-nowrap font-mono text-gray-300">
                      {formatBytes(file.file_size)}
                    </td>

                    {/* Resolution */}
                    <td className="py-3 px-4 whitespace-nowrap">
                      {file.width && file.height ? (
                        <span className="px-2 py-0.5 rounded bg-[#10121a] border border-[#272b3c] font-mono text-[11px] text-cyan-300">
                          {file.width}x{file.height}
                        </span>
                      ) : (
                        <span className="text-gray-400 font-mono">—</span>
                      )}
                    </td>

                    {/* Duration */}
                    <td className="py-3 px-4 whitespace-nowrap font-mono text-gray-300">
                      {file.duration ? formatDuration(file.duration) : "—"}
                    </td>

                    {/* Codec */}
                    <td className="py-3 px-4 whitespace-nowrap font-mono text-gray-200">
                      {file.video_codec || file.extension}
                    </td>

                    {/* Status */}
                    <td className="py-3 px-4 whitespace-nowrap">
                      {getStatusBadge(file.scan_status)}
                    </td>

                    {/* Action */}
                    <td className="py-3 px-4 text-right whitespace-nowrap">
                      <button
                        onClick={() => handleInspect(file)}
                        className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[#181a24] hover:bg-[#232736] border border-[#2e3244] text-xs font-semibold text-white transition-all hover:scale-105"
                      >
                        <Sparkles className="w-3.5 h-3.5 text-cyan-400" />
                        Inspect & Identify
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        {/* Pagination Bar */}
        {totalPages > 1 && (
          <div className="p-4 border-t border-[#232634] flex items-center justify-between text-xs text-gray-400">
            <span>Showing {files.length} of {total} items</span>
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

      {/* Rich File Technical & Identification Modal */}
      {inspectFile && (
        <div className="fixed inset-0 z-50 bg-black/85 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="glass-panel max-w-3xl w-full rounded-2xl p-6 border border-[#2f3346] bg-[#0f1118] shadow-2xl space-y-6 animate-fadeIn max-h-[90vh] overflow-y-auto">
            {/* Modal Header */}
            <div className="flex items-center justify-between border-b border-[#232634] pb-4">
              <div className="flex items-center gap-2.5">
                <div className="w-8 h-8 rounded-lg bg-cyan-500/10 border border-cyan-500/20 flex items-center justify-center text-cyan-400">
                  <FileVideo className="w-4 h-4" />
                </div>
                <div>
                  <h3 className="text-base font-bold text-white truncate max-w-md">{inspectFile.filename}</h3>
                  <p className="text-[11px] text-gray-400 font-mono truncate">{inspectFile.relative_path}</p>
                </div>
              </div>
              <button
                onClick={() => setInspectFile(null)}
                className="p-1.5 rounded-lg text-gray-400 hover:text-white hover:bg-white/10"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {/* IDENTIFICATION RESULT BANNER */}
            {identLoading ? (
              <div className="p-8 rounded-xl bg-[#141622] border border-[#23273a] text-center space-y-2">
                <RefreshCw className="w-6 h-6 text-cyan-400 animate-spin mx-auto" />
                <p className="text-xs font-semibold text-white">Running deterministic parsing & candidate ranking...</p>
              </div>
            ) : identResult ? (
              <div className={`p-5 rounded-2xl border ${
                identResult.is_accepted 
                  ? "bg-emerald-950/20 border-emerald-700/40" 
                  : "bg-amber-950/20 border-amber-700/40"
              } space-y-5 shadow-lg`}>
                {/* Poster & Backdrop Banner */}
                {identResult.candidates?.[0]?.backdrop_path && (
                  <div className="relative h-36 rounded-xl overflow-hidden border border-white/10 bg-black/40">
                    <img 
                      src={identResult.candidates[0].backdrop_path} 
                      alt="Backdrop" 
                      className="w-full h-full object-cover opacity-40 blur-[1px]"
                    />
                    <div className="absolute inset-0 bg-gradient-to-t from-[#0f1118] via-transparent to-transparent" />
                    <div className="absolute bottom-3 left-3 flex items-center gap-3">
                      {identResult.candidates[0].poster_path && (
                        <img
                          src={identResult.candidates[0].poster_path}
                          alt="Poster"
                          className="w-14 h-20 rounded-lg shadow-xl object-cover border border-white/20"
                        />
                      )}
                      <div>
                        <span className="px-2 py-0.5 rounded bg-black/60 backdrop-blur-sm border border-white/10 text-[10px] uppercase font-bold text-amber-300">
                          Metadata Cached
                        </span>
                        <h4 className="text-lg font-black text-white drop-shadow-md">
                          {identResult.title}
                          {identResult.year && <span className="ml-1.5 font-normal text-gray-300">({identResult.year})</span>}
                        </h4>
                      </div>
                    </div>
                  </div>
                )}

                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-white/5 pb-3">
                  <div>
                    <div className="flex items-center gap-2">
                      {identResult.media_type === "EPISODE" ? (
                        <Tv className="w-4 h-4 text-purple-400" />
                      ) : (
                        <Film className="w-4 h-4 text-blue-400" />
                      )}
                      <h4 className="text-base font-bold text-white">
                        {identResult.title}
                        {identResult.season && identResult.episode && (
                          <span className="ml-2 font-mono text-cyan-300 font-bold">
                            S{identResult.season.toString().padStart(2, "0")}E{identResult.episode.toString().padStart(2, "0")}
                          </span>
                        )}
                        {identResult.year && !identResult.candidates?.[0]?.backdrop_path && (
                          <span className="ml-2 text-gray-400 font-normal">({identResult.year})</span>
                        )}
                      </h4>
                    </div>
                    <span className="text-xs text-gray-400 font-mono">
                      Media Type: {identResult.media_type} • Method: {identResult.method}
                    </span>
                  </div>

                  <div className="flex items-center gap-2">
                    <div className="text-right">
                      <p className="text-[10px] uppercase font-bold text-gray-400">Confidence</p>
                      <p className={`text-xl font-black ${
                        identResult.confidence >= 0.88 ? "text-emerald-400" : "text-amber-400"
                      }`}>
                        {Math.round(identResult.confidence * 100)}%
                      </p>
                    </div>
                  </div>
                </div>

                {/* Candidate Overview */}
                {identResult.candidates?.[0]?.overview && (
                  <p className="text-xs text-gray-300/90 leading-relaxed italic bg-black/30 p-3 rounded-xl border border-white/5">
                    "{identResult.candidates[0].overview}"
                  </p>
                )}

                {/* Explainable Evidence Checklist */}
                <div className="space-y-1.5 text-xs">
                  <p className="text-[11px] font-bold text-gray-300 uppercase tracking-wider">Explainable Evidence</p>
                  <div className="space-y-1">
                    {identResult.evidence.map((ev, idx) => (
                      <p key={idx} className="text-emerald-300/90 font-mono text-[11px] flex items-center gap-1.5">
                        {ev}
                      </p>
                    ))}
                  </div>
                </div>

                {/* Alternative Candidates */}
                {identResult.candidates && identResult.candidates.length > 1 && (
                  <div className="pt-2 border-t border-white/5 space-y-2">
                    <p className="text-[11px] font-bold text-gray-400 uppercase tracking-wider">
                      Alternative Metadata Candidates ({identResult.candidates.length - 1})
                    </p>
                    <div className="space-y-1.5">
                      {identResult.candidates.slice(1, 4).map((cand, idx) => (
                        <div key={idx} className="p-2.5 rounded-lg bg-[#0e1017] border border-[#1e202d] flex items-center justify-between text-xs">
                          <div>
                            <span className="font-semibold text-white">{cand.title}</span>
                            {cand.season && cand.episode && (
                              <span className="ml-1.5 text-gray-400 font-mono">S{cand.season}E{cand.episode}</span>
                            )}
                            {cand.year && <span className="ml-1.5 text-gray-400 font-mono">({cand.year})</span>}
                          </div>
                          <span className="font-mono text-gray-400 text-[11px]">
                            {Math.round(cand.score * 100)}% match
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            ) : null}

            {/* AI MULTI-MODAL REASONING & EVIDENCE FUSION SECTION */}
            <div className="glass-panel p-5 rounded-2xl border border-purple-900/40 bg-[#120f24] space-y-4 shadow-xl">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-purple-950/60 pb-3">
                <div className="flex items-center gap-2.5">
                  <div className="w-8 h-8 rounded-lg bg-purple-500/10 border border-purple-500/20 flex items-center justify-center text-purple-400">
                    <Sparkles className="w-4 h-4" />
                  </div>
                  <div>
                    <h4 className="text-sm font-bold text-white flex items-center gap-2">
                      AI Multi-Modal Intelligence
                      <span className="px-2 py-0.5 rounded text-[10px] font-mono font-semibold bg-purple-950 text-purple-300 border border-purple-800/60">
                        Zero-Setup Engine
                      </span>
                    </h4>
                    <p className="text-[11px] text-gray-400">
                      Progressive escalation: Subtitles → Audio (Whisper) → Keyframes (Vision) → LLM Fusion
                    </p>
                  </div>
                </div>

                <div className="flex items-center gap-2">
                  <button
                    onClick={() => handleRunAI(true)}
                    disabled={aiLoading}
                    className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg bg-purple-600 hover:bg-purple-700 disabled:opacity-50 text-xs font-bold text-white shadow-md shadow-purple-950/50 transition-all hover:scale-105"
                  >
                    <Sparkles className={`w-3.5 h-3.5 ${aiLoading ? "animate-spin" : ""}`} />
                    {aiLoading ? "Analyzing..." : "Analyze with AI"}
                  </button>
                </div>
              </div>

              {aiLoading ? (
                <div className="p-6 rounded-xl bg-[#17142d] border border-[#2b2254] text-center space-y-2">
                  <RefreshCw className="w-6 h-6 text-purple-400 animate-spin mx-auto" />
                  <p className="text-xs font-semibold text-white">Extracting multi-modal evidence & computing candidate likelihoods...</p>
                  <p className="text-[11px] text-gray-400 font-mono">Progressive Escalation: Level 1 (SRT) → Level 2 (Audio) → Level 3 (Vision) → Level 4 (Reasoner)</p>
                </div>
              ) : aiResult ? (
                <div className="space-y-4">
                  {/* Confidence Comparison Bar */}
                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-2 text-xs">
                    <div className="p-3 rounded-xl bg-[#191533] border border-[#2c2357]">
                      <p className="text-gray-400 text-[10px] uppercase font-semibold">Deterministic Gate</p>
                      <p className="text-base font-bold font-mono text-cyan-300 mt-0.5">
                        {Math.round(aiResult.deterministic_confidence * 100)}%
                        {aiResult.skipped_ai && <span className="ml-1.5 text-[10px] text-emerald-400 font-normal">(Skipped AI)</span>}
                      </p>
                    </div>

                    <div className="p-3 rounded-xl bg-[#191533] border border-[#2c2357]">
                      <p className="text-gray-400 text-[10px] uppercase font-semibold">AI Confidence Boost</p>
                      <p className="text-base font-bold font-mono text-purple-300 mt-0.5">
                        {aiResult.ai_confidence ? `${Math.round(aiResult.ai_confidence * 100)}%` : "N/A"}
                      </p>
                    </div>

                    <div className="p-3 rounded-xl bg-[#191533] border border-[#2c2357]">
                      <p className="text-gray-400 text-[10px] uppercase font-semibold">Final Fused Confidence</p>
                      <p className={`text-base font-black font-mono mt-0.5 ${
                        aiResult.final_confidence >= 0.88 ? "text-emerald-400" : "text-amber-400"
                      }`}>
                        {Math.round(aiResult.final_confidence * 100)}%
                      </p>
                    </div>
                  </div>

                  {/* Stages Executed */}
                  {aiResult.stages_executed && aiResult.stages_executed.length > 0 && (
                    <div className="space-y-1">
                      <p className="text-[10px] uppercase font-bold text-gray-400">Stages Executed</p>
                      <div className="flex flex-wrap gap-1.5">
                        {aiResult.stages_executed.map((stg, sIdx) => (
                          <span key={sIdx} className="px-2 py-0.5 rounded bg-purple-950/80 border border-purple-800/50 text-[10px] font-mono text-purple-300">
                            ✓ {stg}
                          </span>
                        ))}
                      </div>
                    </div>
                  )}

                  {/* Multi-Modal Evidence Breakdown */}
                  <div className="space-y-2">
                    <p className="text-[10px] uppercase font-bold text-gray-400">Multi-Factor Evidence Items ({aiResult.evidence.length})</p>
                    <div className="space-y-1.5 max-h-48 overflow-y-auto pr-1">
                      {aiResult.evidence.map((ev, eIdx) => (
                        <div key={eIdx} className="p-2 rounded-lg bg-[#191533] border border-[#2c2357] flex flex-col gap-1 text-xs">
                          <div className="flex items-center justify-between">
                            <span className="px-1.5 py-0.5 rounded text-[9px] font-bold uppercase bg-black/40 text-purple-300 border border-purple-800/40">
                              {ev.type}
                            </span>
                            <span className="font-mono text-[10px] text-gray-400">
                              Source: {ev.source} • Conf: {Math.round(ev.confidence * 100)}%
                            </span>
                          </div>
                          <p className="text-[11px] font-mono text-gray-200 truncate">
                            {ev.value}
                          </p>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              ) : (
                <div className="p-4 rounded-xl bg-[#17142d]/60 border border-[#2b2254]/50 flex items-center justify-between text-xs text-gray-400">
                  <span>No progressive AI analysis recorded for this file yet.</span>
                  <button
                    onClick={() => handleRunAI(true)}
                    className="text-purple-300 hover:text-purple-200 font-semibold underline"
                  >
                    Run Multi-Modal Analysis
                  </button>
                </div>
              )}
            </div>

            {/* Technical Stream Specifications */}
            <div className="space-y-3">
              <h4 className="text-xs font-bold text-gray-300 uppercase tracking-wider">Technical Stream Metadata</h4>
              <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 text-xs">
                <div className="p-3 rounded-lg bg-[#141620] border border-[#232738]">
                  <p className="text-gray-400 text-[10px] uppercase font-semibold">Container</p>
                  <p className="text-sm font-mono font-bold text-white">{inspectFile.container || inspectFile.extension}</p>
                </div>
                <div className="p-3 rounded-lg bg-[#141620] border border-[#232738]">
                  <p className="text-gray-400 text-[10px] uppercase font-semibold">File Size</p>
                  <p className="text-sm font-mono font-bold text-white">{formatBytes(inspectFile.file_size)}</p>
                </div>
                <div className="p-3 rounded-lg bg-[#141620] border border-[#232738]">
                  <p className="text-gray-400 text-[10px] uppercase font-semibold">Duration</p>
                  <p className="text-sm font-mono font-bold text-white">{inspectFile.duration ? formatDuration(inspectFile.duration) : "—"}</p>
                </div>
                <div className="p-3 rounded-lg bg-[#141620] border border-[#232738]">
                  <p className="text-gray-400 text-[10px] uppercase font-semibold">Video Codec</p>
                  <p className="text-sm font-mono font-bold text-cyan-300">{inspectFile.video_codec || "—"}</p>
                </div>
                <div className="p-3 rounded-lg bg-[#141620] border border-[#232738]">
                  <p className="text-gray-400 text-[10px] uppercase font-semibold">Resolution</p>
                  <p className="text-sm font-mono font-bold text-white">
                    {inspectFile.width && inspectFile.height ? `${inspectFile.width}x${inspectFile.height}` : "—"}
                  </p>
                </div>
                <div className="p-3 rounded-lg bg-[#141620] border border-[#232738]">
                  <p className="text-gray-400 text-[10px] uppercase font-semibold">Audio Codec</p>
                  <p className="text-sm font-mono font-bold text-purple-300">{inspectFile.audio_codec || "—"}</p>
                </div>
              </div>
            </div>

            {/* Modal Footer */}
            <div className="pt-4 border-t border-[#232634] flex justify-end">
              <button
                onClick={() => setInspectFile(null)}
                className="px-5 py-2 rounded-lg bg-[#1a1c26] hover:bg-[#232736] text-xs font-semibold text-white transition-colors"
              >
                Close Inspector
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default function DiscoveredFilesPage() {
  return (
    <Suspense fallback={<div className="p-8 text-center text-gray-400">Loading media library...</div>}>
      <FilesContent />
    </Suspense>
  );
}
