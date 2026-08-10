"use client";

import { useEffect, useState, useRef } from "react";
import Link from "next/link";
import { 
  FolderPlus, 
  Folder, 
  FolderSearch, 
  Play, 
  Trash2, 
  RefreshCw, 
  CheckCircle2, 
  AlertCircle, 
  X, 
  FileVideo, 
  HardDrive, 
  Clock, 
  Layers,
  StopCircle,
  ArrowRight
} from "lucide-react";
import { fetchMediaRoots, createMediaRoot, deleteMediaRoot, startScan, cancelScan } from "@/lib/api";
import { MediaRoot, ScanJob, ScanProgressEvent } from "@/types";
import { formatBytes } from "@/lib/utils";

export default function LibraryPage() {
  const [roots, setRoots] = useState<MediaRoot[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Add folder modal state
  const [showAddModal, setShowAddModal] = useState(false);
  const [folderName, setFolderName] = useState("");
  const [folderPath, setFolderPath] = useState("");
  const [addLoading, setAddLoading] = useState(false);
  const [addError, setAddError] = useState<string | null>(null);

  // Active scan state
  const [activeScanId, setActiveScanId] = useState<string | null>(null);
  const [activeScanRootName, setActiveScanRootName] = useState<string>("");
  const [scanProgress, setScanProgress] = useState<ScanProgressEvent | null>(null);
  const [scanStatus, setScanStatus] = useState<"idle" | "running" | "completed" | "failed" | "cancelled">("idle");
  const eventSourceRef = useRef<EventSource | null>(null);

  const loadRoots = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchMediaRoots();
      setRoots(data.roots);
    } catch (err: any) {
      setError(err.message || "Failed to load media roots.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadRoots();
  }, []);

  // Handle Scan Trigger and SSE subscription
  const handleStartScan = async (root: MediaRoot) => {
    setError(null);
    try {
      setActiveScanRootName(root.name);
      setScanStatus("running");
      setScanProgress({
        type: "scan.started",
        processed: 0,
        total: 0,
        percentage: 0,
        current_file: "Preparing recursive scanner...",
        new: 0,
        unchanged: 0,
        modified: 0,
        missing: 0,
        failed: 0,
      });

      const scanJob = await startScan(root.id);
      setActiveScanId(scanJob.scan_id);

      // Close any previous SSE
      if (eventSourceRef.current) {
        eventSourceRef.current.close();
      }

      // Connect to SSE stream
      const sseUrl = `${process.env.NEXT_PUBLIC_API_URL || ""}/api/scans/${scanJob.scan_id}/events`;
      const es = new EventSource(sseUrl);
      eventSourceRef.current = es;

      es.onmessage = (event) => {
        try {
          const data: ScanProgressEvent = JSON.parse(event.data);
          if (data.type === "ping") return;

          setScanProgress(data);

          if (data.type === "scan.completed") {
            setScanStatus("completed");
            loadRoots();
            es.close();
          } else if (data.type === "scan.failed") {
            setScanStatus("failed");
            loadRoots();
            es.close();
          } else if (data.type === "scan.cancelled") {
            setScanStatus("cancelled");
            loadRoots();
            es.close();
          }
        } catch (e) {
          console.error("SSE parse error", e);
        }
      };

      es.onerror = (e) => {
        console.warn("SSE connection closed or ended", e);
        es.close();
      };
    } catch (err: any) {
      setError(err.message || "Failed to start scan");
      setScanStatus("idle");
    }
  };

  const handleCancelScan = async () => {
    if (!activeScanId) return;
    try {
      await cancelScan(activeScanId);
      setScanStatus("cancelled");
      if (eventSourceRef.current) eventSourceRef.current.close();
      loadRoots();
    } catch (err: any) {
      setError(err.message);
    }
  };

  const handleAddFolder = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!folderName.trim() || !folderPath.trim()) return;
    setAddLoading(true);
    setAddError(null);
    try {
      await createMediaRoot(folderName.trim(), folderPath.trim());
      setShowAddModal(false);
      setFolderName("");
      setFolderPath("");
      loadRoots();
    } catch (err: any) {
      setAddError(err.message || "Failed to add folder");
    } finally {
      setAddLoading(false);
    }
  };

  const handleDeleteRoot = async (rootId: number, name: string) => {
    if (!confirm(`Are you sure you want to remove folder "${name}"? This will only remove Nexo's library records, not your actual video files.`)) {
      return;
    }
    try {
      await deleteMediaRoot(rootId);
      loadRoots();
    } catch (err: any) {
      setError(err.message);
    }
  };

  return (
    <div className="space-y-8 animate-fadeIn max-w-6xl mx-auto">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-[#232634] pb-6">
        <div>
          <div className="flex items-center gap-2">
            <FolderSearch className="w-6 h-6 text-red-500" />
            <h1 className="text-2xl sm:text-3xl font-extrabold text-white tracking-tight">Media Library Folders</h1>
          </div>
          <p className="text-sm text-gray-400 mt-1">
            Configure local filesystem media roots and run recursive incremental scans.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <Link
            href="/library/files"
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-[#161822] hover:bg-[#202330] border border-[#272a38] text-sm font-medium text-gray-200 transition-all"
          >
            <FileVideo className="w-4 h-4 text-cyan-400" />
            View Discovered Files
          </Link>

          <button
            onClick={() => setShowAddModal(true)}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-red-600 hover:bg-red-700 font-semibold text-sm text-white shadow-lg shadow-red-900/30 transition-all hover:scale-105"
          >
            <FolderPlus className="w-4 h-4" />
            Add Media Folder
          </button>
        </div>
      </div>

      {error && (
        <div className="p-4 rounded-xl bg-red-950/40 border border-red-800/60 text-red-200 text-sm flex items-start gap-3">
          <AlertCircle className="w-5 h-5 text-red-400 flex-shrink-0 mt-0.5" />
          <p>{error}</p>
        </div>
      )}

      {/* Live Scan Progress Card */}
      {scanStatus !== "idle" && scanProgress && (
        <div className="glass-panel rounded-xl p-6 border border-blue-600/40 bg-gradient-to-br from-[#121626] to-[#0d0f17] shadow-xl space-y-4 animate-fadeIn">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div className="w-9 h-9 rounded-lg bg-blue-500/20 border border-blue-500/30 flex items-center justify-center text-blue-400">
                <RefreshCw className={`w-5 h-5 ${scanStatus === "running" ? "animate-spin" : ""}`} />
              </div>
              <div>
                <h3 className="text-base font-bold text-white flex items-center gap-2">
                  Scanning: {activeScanRootName}
                  <span className={`text-xs px-2 py-0.5 rounded-full font-semibold uppercase ${
                    scanStatus === "running" ? "bg-blue-950 text-blue-400 border border-blue-800" :
                    scanStatus === "completed" ? "bg-emerald-950 text-emerald-300 border border-emerald-800" :
                    "bg-amber-950 text-amber-300 border border-amber-800"
                  }`}>
                    {scanStatus}
                  </span>
                </h3>
                <p className="text-xs text-gray-400 font-mono truncate max-w-xl">
                  {scanProgress.current_file || scanProgress.message || "Examining files..."}
                </p>
              </div>
            </div>

            {scanStatus === "running" ? (
              <button
                onClick={handleCancelScan}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-red-950/80 hover:bg-red-900 border border-red-800/60 text-xs font-semibold text-red-300 transition-all"
              >
                <StopCircle className="w-4 h-4" />
                Cancel Scan
              </button>
            ) : (
              <Link
                href="/library/files"
                className="inline-flex items-center gap-1.5 px-4 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-xs font-semibold text-white shadow-lg transition-all"
              >
                View Discovered Files
                <ArrowRight className="w-3.5 h-3.5" />
              </Link>
            )}
          </div>

          {/* Animated Progress Bar */}
          <div className="space-y-1.5">
            <div className="flex justify-between text-xs text-gray-400 font-mono">
              <span>{scanProgress.processed ?? 0} / {scanProgress.total ?? 0} files examined</span>
              <span>{Math.round(scanProgress.percentage ?? 0)}%</span>
            </div>
            <div className="w-full h-3 rounded-full bg-[#1e2230] overflow-hidden p-0.5">
              <div
                className="h-full rounded-full bg-gradient-to-r from-blue-600 via-indigo-500 to-emerald-400 transition-all duration-300"
                style={{ width: `${Math.min(100, Math.max(0, scanProgress.percentage ?? 0))}%` }}
              />
            </div>
          </div>

          {/* Granular Counters */}
          <div className="grid grid-cols-2 sm:grid-cols-5 gap-3 pt-2">
            <div className="p-3 rounded-lg bg-[#141722] border border-[#232738] text-center">
              <p className="text-[10px] uppercase font-bold text-emerald-400 tracking-wider">New</p>
              <p className="text-lg font-extrabold text-white">{scanProgress.new ?? 0}</p>
            </div>
            <div className="p-3 rounded-lg bg-[#141722] border border-[#232738] text-center">
              <p className="text-[10px] uppercase font-bold text-blue-400 tracking-wider">Unchanged</p>
              <p className="text-lg font-extrabold text-white">{scanProgress.unchanged ?? 0}</p>
            </div>
            <div className="p-3 rounded-lg bg-[#141722] border border-[#232738] text-center">
              <p className="text-[10px] uppercase font-bold text-amber-400 tracking-wider">Modified</p>
              <p className="text-lg font-extrabold text-white">{scanProgress.modified ?? 0}</p>
            </div>
            <div className="p-3 rounded-lg bg-[#141722] border border-[#232738] text-center">
              <p className="text-[10px] uppercase font-bold text-purple-400 tracking-wider">Missing</p>
              <p className="text-lg font-extrabold text-white">{scanProgress.missing ?? 0}</p>
            </div>
            <div className="p-3 rounded-lg bg-[#141722] border border-[#232738] text-center col-span-2 sm:col-span-1">
              <p className="text-[10px] uppercase font-bold text-red-400 tracking-wider">Failed</p>
              <p className="text-lg font-extrabold text-white">{scanProgress.failed ?? 0}</p>
            </div>
          </div>
        </div>
      )}

      {/* Media Roots Grid */}
      {loading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          {[1, 2].map((i) => (
            <div key={i} className="glass-panel p-6 rounded-xl border border-[#232634] animate-pulse h-48" />
          ))}
        </div>
      ) : roots.length === 0 ? (
        <div className="glass-panel p-12 rounded-xl border border-[#232634] text-center space-y-4">
          <div className="w-16 h-16 rounded-2xl bg-red-600/10 border border-red-500/20 text-red-400 flex items-center justify-center mx-auto">
            <FolderPlus className="w-8 h-8" />
          </div>
          <h3 className="text-lg font-bold text-white">No Media Folders Configured</h3>
          <p className="text-sm text-gray-400 max-w-md mx-auto">
            Add a local directory containing video files (e.g. Downloads or Movies folder) to start discovering media.
          </p>
          <button
            onClick={() => setShowAddModal(true)}
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-lg bg-red-600 hover:bg-red-700 font-semibold text-sm text-white shadow-lg shadow-red-900/30 transition-all"
          >
            <FolderPlus className="w-4 h-4" />
            Add First Folder
          </button>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          {roots.map((root) => (
            <div
              key={root.id}
              className="glass-panel p-6 rounded-xl border border-[#232634] hover:border-[#383d54] transition-all space-y-4 flex flex-col justify-between"
            >
              <div className="space-y-3">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-3">
                    <div className="w-10 h-10 rounded-lg bg-red-600/10 border border-red-500/20 flex items-center justify-center text-red-500">
                      <Folder className="w-5 h-5" />
                    </div>
                    <div>
                      <h3 className="text-base font-bold text-white">{root.name}</h3>
                      <span className="text-[11px] text-emerald-400 flex items-center gap-1">
                        <CheckCircle2 className="w-3 h-3" /> Active Boundary
                      </span>
                    </div>
                  </div>

                  <button
                    onClick={() => handleDeleteRoot(root.id, root.name)}
                    className="p-2 rounded-lg text-gray-400 hover:text-red-400 hover:bg-red-950/40 transition-colors"
                    title="Remove folder"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>

                <p className="text-xs text-gray-400 font-mono bg-[#0c0d12] p-2.5 rounded border border-[#1e202b] truncate" title={root.path}>
                  {root.path}
                </p>

                <div className="grid grid-cols-2 gap-3 pt-1 text-xs">
                  <div className="flex items-center gap-2 text-gray-300">
                    <FileVideo className="w-4 h-4 text-blue-400" />
                    <span><strong>{root.file_count}</strong> files discovered</span>
                  </div>
                  <div className="flex items-center gap-2 text-gray-300">
                    <HardDrive className="w-4 h-4 text-purple-400" />
                    <span>{formatBytes(root.total_size_bytes)}</span>
                  </div>
                  <div className="flex items-center gap-2 text-gray-400 col-span-2">
                    <Clock className="w-3.5 h-3.5" />
                    <span>
                      Last Scanned: {root.last_scanned_at ? new Date(root.last_scanned_at).toLocaleString() : "Never"}
                    </span>
                  </div>
                </div>
              </div>

              <div className="pt-3 border-t border-[#1e202b] flex items-center justify-between gap-3">
                <Link
                  href={`/library/files?media_root_id=${root.id}`}
                  className="text-xs font-medium text-gray-400 hover:text-white transition-colors"
                >
                  Browse Files →
                </Link>

                <button
                  onClick={() => handleStartScan(root)}
                  disabled={scanStatus === "running"}
                  className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-red-600 hover:bg-red-700 disabled:opacity-50 font-semibold text-xs text-white shadow-md transition-all hover:scale-105"
                >
                  <Play className="w-3.5 h-3.5 fill-current" />
                  Scan Now
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Add Folder Modal */}
      {showAddModal && (
        <div className="fixed inset-0 z-50 bg-black/80 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="glass-panel max-w-lg w-full rounded-2xl p-6 border border-[#2f3346] bg-[#0f1118] shadow-2xl space-y-6 animate-fadeIn">
            <div className="flex items-center justify-between border-b border-[#232634] pb-4">
              <div className="flex items-center gap-2">
                <FolderPlus className="w-5 h-5 text-red-500" />
                <h3 className="text-lg font-bold text-white">Add Local Media Folder</h3>
              </div>
              <button
                onClick={() => setShowAddModal(false)}
                className="p-1 rounded-lg text-gray-400 hover:text-white hover:bg-white/10"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {addError && (
              <div className="p-3 rounded-lg bg-red-950/60 border border-red-800/60 text-red-200 text-xs flex items-start gap-2">
                <AlertCircle className="w-4 h-4 text-red-400 flex-shrink-0 mt-0.5" />
                <p>{addError}</p>
              </div>
            )}

            <form onSubmit={handleAddFolder} className="space-y-4">
              <div className="space-y-1.5">
                <label className="text-xs font-semibold text-gray-300">Folder Name / Label</label>
                <input
                  type="text"
                  required
                  placeholder="e.g. Downloads, Movies, TV Collection"
                  value={folderName}
                  onChange={(e) => setFolderName(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-lg bg-[#161822] border border-[#272a38] text-white text-sm focus:outline-none focus:border-red-500 transition-colors"
                />
              </div>

              <div className="space-y-1.5">
                <label className="text-xs font-semibold text-gray-300">Absolute Directory Path</label>
                <input
                  type="text"
                  required
                  placeholder="e.g. C:\Users\YourUser\Downloads or ./demo_media"
                  value={folderPath}
                  onChange={(e) => setFolderPath(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-lg bg-[#161822] border border-[#272a38] text-white text-sm font-mono focus:outline-none focus:border-red-500 transition-colors"
                />
                <p className="text-[11px] text-gray-400">
                  Tip: For testing, you can use <code className="text-red-400 font-mono">./demo_media</code> which is automatically created.
                </p>
              </div>

              <div className="pt-4 flex items-center justify-end gap-3 border-t border-[#232634]">
                <button
                  type="button"
                  onClick={() => setShowAddModal(false)}
                  className="px-4 py-2 rounded-lg bg-[#1a1c26] hover:bg-[#232736] text-sm text-gray-300 transition-colors"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={addLoading}
                  className="inline-flex items-center gap-2 px-5 py-2 rounded-lg bg-red-600 hover:bg-red-700 disabled:opacity-50 text-sm font-semibold text-white shadow-lg transition-all"
                >
                  {addLoading && <RefreshCw className="w-4 h-4 animate-spin" />}
                  Register Media Root
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
