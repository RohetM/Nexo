"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  Settings,
  HardDrive,
  Film,
  Bot,
  Database,
  FolderOpen,
  Server,
  RefreshCw,
  CheckCircle2,
  AlertCircle,
  XCircle,
  HelpCircle,
  FileCog,
} from "lucide-react";
import {
  fetchSystemStatus,
  fetchMetadataStatus,
  fetchAIStatus,
  fetchMediaRoots,
  fetchReviewStats,
} from "@/lib/api";
import {
  SystemStatusResponse,
  MetadataStatusResponse,
  AIStatusSummary,
  MediaRoot,
  MediaRootListResponse,
} from "@/types";

/**
 * Organization & System Settings.
 *
 * Read-only, real-data settings surface: every card below reflects live state
 * fetched from the backend. Mutable values (library folders, organization
 * destination) point to the pages that actually manage them. Non-configurable
 * values are documented with the exact .env key that controls them â€” nothing
 * on this page pretends to save state.
 */
export default function OrganizeSettingsPage() {
  const [status, setStatus] = useState<SystemStatusResponse | null>(null);
  const [metaStatus, setMetaStatus] = useState<MetadataStatusResponse | null>(null);
  const [aiStatus, setAIStatus] = useState<AIStatusSummary | null>(null);
  const [roots, setRoots] = useState<MediaRoot[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [refreshing, setRefreshing] = useState(false);

  const load = async () => {
    setRefreshing(true);
    setError(null);
    try {
      const [sysData, metaData, aiData, rootsData] = await Promise.all([
        fetchSystemStatus(),
        fetchMetadataStatus().catch(() => null),
        fetchAIStatus().catch(() => null),
        fetchMediaRoots().catch(() => null),
      ]);
      setStatus(sysData);
      setMetaStatus(metaData);
      setAIStatus(aiData);
      const rl = rootsData as MediaRootListResponse | null;
      setRoots(rl?.roots ?? []);
    } catch (err: any) {
      setError(err.message || "Failed to reach the Nexo backend API.");
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const StatusIcon = ({ value }: { value?: string }) => {
    const v = (value || "").toLowerCase();
    if (["connected", "available", "operational", "healthy", "ready"].some((s) => v.includes(s))) {
      return <CheckCircle2 className="w-5 h-5 text-emerald-400 flex-shrink-0" />;
    }
    if (["not_configured", "degraded", "mock", "warning"].some((s) => v.includes(s))) {
      return <AlertCircle className="w-5 h-5 text-amber-400 flex-shrink-0" />;
    }
    return <XCircle className="w-5 h-5 text-red-400 flex-shrink-0" />;
  };

  const badgeClass = (value: string) => {
    const v = value.toLowerCase();
    if (["connected", "available", "operational", "healthy", "ready"].some((s) => v.includes(s))) {
      return "bg-emerald-950/60 border-emerald-700/60 text-emerald-300";
    }
    if (["not_configured", "degraded", "mock", "warning"].some((s) => v.includes(s))) {
      return "bg-amber-950/60 border-amber-700/60 text-amber-300";
    }
    return "bg-red-950/60 border-red-700/60 text-red-300";
  };

  const EnvRow = ({ k, label }: { k: string; label: string }) => (
    <div className="flex items-center justify-between py-2 border-b border-white/5 last:border-0">
      <span className="text-xs text-gray-400">{label}</span>
      <code className="text-[11px] font-mono text-cyan-300 bg-white/5 border border-white/10 rounded px-2 py-0.5">
        {k}
      </code>
    </div>
  );

  return (
    <div className="space-y-8 animate-fadeIn max-w-6xl mx-auto">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-[#232634] pb-6">
        <div>
          <div className="flex items-center gap-2">
            <Settings className="w-6 h-6 text-red-500" />
            <h1 className="text-2xl sm:text-3xl font-extrabold text-white tracking-tight">
              Organization Settings &amp; System Status
            </h1>
          </div>
          <p className="text-sm text-gray-400 mt-1">
            Live system configuration and safety-related settings. Values are read from the running backend â€”
            to change them, edit <code className="font-mono text-cyan-300">.env</code> and restart.
          </p>
        </div>
        <button
          onClick={load}
          disabled={refreshing}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-[#161822] hover:bg-[#202330] border border-[#272a38] text-sm font-medium text-gray-200 transition-all"
        >
          <RefreshCw className={`w-4 h-4 ${refreshing ? "animate-spin" : ""}`} />
          Refresh
        </button>
      </div>

      {error && (
        <div className="p-4 rounded-xl bg-red-950/40 border border-red-800/60 text-red-200 text-sm flex items-start gap-3">
          <AlertCircle className="w-5 h-5 text-red-400 flex-shrink-0 mt-0.5" />
          <p>{error}</p>
        </div>
      )}

      {loading && !status ? (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="glass-panel p-6 rounded-xl border border-[#232634] animate-pulse h-44" />
          ))}
        </div>
      ) : status ? (
        <>
          {/* Runtime health grid */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            <div className="glass-panel p-6 rounded-xl border border-[#232634] space-y-4">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <Film className="w-5 h-5 text-red-500" />
                  <h3 className="text-base font-bold text-white">FFmpeg / FFprobe</h3>
                </div>
                <span className={`text-[11px] font-semibold uppercase px-2 py-1 rounded-full border ${badgeClass(status.ffmpeg.status)}`}>
                  {status.ffmpeg.status}
                </span>
              </div>
              <p className="text-xs text-gray-300">{status.ffmpeg.message}</p>
              {status.ffmpeg.details?.version && (
                <p className="text-[11px] text-gray-500 font-mono truncate">{String(status.ffmpeg.details.version)}</p>
              )}
              {!status.ffmpeg.status.toLowerCase().includes("ready") && (
                <div className="p-3 rounded-lg bg-amber-950/40 border border-amber-800/50 text-amber-200 text-xs space-y-1">
                  <p className="font-semibold">Probing, frame sampling, audio extraction and transcoding require FFmpeg.</p>
                  <p>Install FFmpeg (e.g. <code className="font-mono">winget install ffmpeg</code> or download from ffmpeg.org) and ensure ffmpeg.exe and ffprobe.exe are on PATH, then restart Nexo.</p>
                </div>
              )}
            </div>

            <div className="glass-panel p-6 rounded-xl border border-[#232634] space-y-4">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <Bot className="w-5 h-5 text-purple-400" />
                  <h3 className="text-base font-bold text-white">AI &amp; Metadata Providers</h3>
                </div>
                <span className={`text-[11px] font-semibold uppercase px-2 py-1 rounded-full border ${badgeClass(status.ai_provider.status)}`}>
                  {status.ai_provider.status}
                </span>
              </div>
              <div className="space-y-2 text-xs">
                <div className="flex justify-between">
                  <span className="text-gray-500">Status</span>
                  <span className="text-gray-200">{status.ai_provider.message}</span>
                </div>
                {metaStatus && (
                  <div className="flex justify-between">
                    <span className="text-gray-500">Metadata provider</span>
                    <span className="text-gray-200">{JSON.stringify(metaStatus).includes("tmdb") ? "TMDB" : "â€”"}</span>
                  </div>
                )}
                <div className="flex justify-between">
                  <span className="text-gray-500">Metadata status badge</span>
                  <span className={`text-[10px] font-semibold uppercase px-2 py-0.5 rounded border ${badgeClass(status.metadata_provider.status)}`}>
                    {status.metadata_provider.status}
                  </span>
                </div>
              </div>
              <div className="p-3 rounded-lg bg-white/[0.03] border border-white/10 text-gray-400 text-xs space-y-1">
                <EnvRow k="TMDB_API_KEY / METADATA_PROVIDER=tmdb" label="Real TMDB metadata & posters" />
                <EnvRow k="AI_API_KEY / AI_PROVIDER=openai" label="Vision/LLM/Whisper evidence analysis" />
                <EnvRow k="WHISPER_MODEL" label="Transcription model preference" />
              </div>
            </div>

            <div className="glass-panel p-6 rounded-xl border border-[#232634] space-y-4">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <Database className="w-5 h-5 text-cyan-400" />
                  <h3 className="text-base font-bold text-white">Database &amp; Jobs</h3>
                </div>
                <span className={`text-[11px] font-semibold uppercase px-2 py-1 rounded-full border ${badgeClass(status.database.status)}`}>
                  {status.database.status}
                </span>
              </div>
              <div className="space-y-2 text-xs">
                <div className="flex justify-between">
                  <span className="text-gray-500">Database</span>
                  <span className="text-gray-200">{status.database.message}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-gray-500">Job engine</span>
                  <span className={`text-[10px] font-semibold uppercase px-2 py-0.5 rounded border ${badgeClass(status.job_engine.status)}`}>
                    {status.job_engine.status}
                  </span>
                </div>
                <div className="flex justify-between">
                  <span className="text-gray-500">Version / Environment</span>
                  <span className="text-gray-200 font-mono">{status.version} Â· {status.environment}</span>
                </div>
              </div>
            </div>

            <div className="glass-panel p-6 rounded-xl border border-[#232634] space-y-4">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <HardDrive className="w-5 h-5 text-orange-400" />
                  <h3 className="text-base font-bold text-white">Storage</h3>
                </div>
                {status.storage && (
                  <span className={`text-[11px] font-semibold uppercase px-2 py-1 rounded-full border ${badgeClass(status.storage.status)}`}>
                    {status.storage.status}
                  </span>
                )}
              </div>
              <p className="text-xs text-gray-300">
                {status.storage?.message || "Storage status unavailable."}
              </p>
              {status.storage?.details && (
                <div className="space-y-1 text-xs text-gray-400">
                  {Object.entries(status.storage.details).map(([k, v]) => (
                    <div key={k} className="flex justify-between">
                      <span className="text-gray-500">{k}</span>
                      <span className="font-mono">{String(v)}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>

          {/* Library folders & destination */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            <div className="glass-panel p-6 rounded-xl border border-[#232634] space-y-4">
              <div className="flex items-center gap-2">
                <FolderOpen className="w-5 h-5 text-red-500" />
                <h3 className="text-base font-bold text-white">Library Folders ({roots.length})</h3>
              </div>
              <p className="text-xs text-gray-400">
                Folders that Nexo is allowed to scan and stream. Add/remove them from the Library page.
              </p>
              <div className="space-y-2 max-h-48 overflow-y-auto pr-1">
                {roots.length === 0 ? (
                  <p className="text-xs text-gray-500">No folders registered yet.</p>
                ) : (
                  roots.map((r) => (
                    <div key={r.id} className="p-2.5 rounded-lg bg-white/[0.02] border border-white/10">
                      <p className="text-xs text-white font-semibold">{r.name}</p>
                      <p className="text-[11px] text-gray-500 font-mono truncate">{r.path}</p>
                    </div>
                  ))
                )}
              </div>
              <Link
                href="/library"
                className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-red-600 hover:bg-red-700 text-xs font-semibold text-white transition-all"
              >
                <FolderOpen className="w-4 h-4" />
                Manage Folders
              </Link>
            </div>

            <div className="glass-panel p-6 rounded-xl border border-[#232634] space-y-4">
              <div className="flex items-center gap-2">
                <FileCog className="w-5 h-5 text-emerald-400" />
                <h3 className="text-base font-bold text-white">Organization Destination</h3>
              </div>
              <p className="text-xs text-gray-400">
                The organized library destination (<span className="font-mono text-gray-300">organization_root</span>)
                is chosen per organization plan, from the Organization page. Nothing is ever moved without an
                approved plan and explicit confirmation.
              </p>
              <div className="p-3 rounded-lg bg-white/[0.03] border border-white/10 text-gray-400 text-xs space-y-1">
                <EnvRow k="AUTO_ACCEPT_CONFIDENCE" label="Confidence gate for auto-accept" />
                <EnvRow k="NEEDS_REVIEW_CONFIDENCE" label="Below this, items require human review" />
                <EnvRow k="AI_MAX_FRAMES" label="Maximum video frames sampled per analysis" />
                <EnvRow k="ALLOWED_EXTENSIONS" label="Video formats accepted by the scanner" />
              </div>
              <Link
                href="/organize"
                className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-[#161822] hover:bg-[#202330] border border-[#272a38] text-xs font-semibold text-gray-200 transition-all"
              >
                <FileCog className="w-4 h-4" />
                Open Organization Planner
              </Link>
            </div>
          </div>

          {/* Confidence / calibration note */}
          <div className="glass-panel p-5 rounded-xl border border-[#232634] flex items-start gap-3">
            <HelpCircle className="w-5 h-5 text-gray-500 flex-shrink-0 mt-0.5" />
            <p className="text-xs text-gray-400 leading-relaxed">
              This page only displays verified runtime state â€” there are no hidden controls here. Any value shown
              as a <code className="font-mono text-cyan-300">.env</code> key requires editing the environment file
              at the project root and restarting both servers to take effect.
            </p>
          </div>
        </>
      ) : null}
    </div>
  );
}
