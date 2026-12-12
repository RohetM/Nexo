"use client";

import { useEffect, useState } from "react";
import { 
  Database, 
  Radio, 
  Film, 
  Bot, 
  Globe, 
  Cpu, 
  HardDrive, 
  FolderOpen,
  RefreshCw, 
  CheckCircle2, 
  AlertCircle, 
  XCircle,
  Activity,
  Layers,
  Zap,
  Clock,
  Folder,
  Shield
} from "lucide-react";
import { fetchSystemStatus, fetchMetadataStatus, fetchAIStatus } from "@/lib/api";
import { SystemStatusResponse, ComponentStatus, MetadataStatusResponse, AIStatusSummary } from "@/types";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

interface MediaRoot {
  id: number;
  name: string;
  path: string;
  is_active: boolean;
  file_count?: number;
  last_scan_at?: string;
}

export default function SystemStatusPage() {
  const [status, setStatus] = useState<SystemStatusResponse | null>(null);
  const [metaStatus, setMetaStatus] = useState<MetadataStatusResponse | null>(null);
  const [aiStatus, setAiStatus] = useState<AIStatusSummary | null>(null);
  const [mediaRoots, setMediaRoots] = useState<MediaRoot[]>([]);
  const [secretsData, setSecretsData] = useState<any>(null);
  const [publicApis, setPublicApis] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [lastRefreshed, setLastRefreshed] = useState<Date | null>(null);

  const loadStatus = async () => {
    setLoading(true);
    setError(null);
    try {
      const [sysData, metaData, aiData, rootsData, secretsRes, apisRes] = await Promise.all([
        fetchSystemStatus(),
        fetchMetadataStatus().catch(() => null),
        fetchAIStatus().catch(() => null),
        fetch(`${API_BASE}/api/library/roots`).then(r => r.ok ? r.json() : []).catch(() => []),
        fetch(`${API_BASE}/api/system/security/secrets`).then(r => r.ok ? r.json() : null).catch(() => null),
        fetch(`${API_BASE}/api/system/public-apis`).then(r => r.ok ? r.json() : []).catch(() => []),
      ]);
      setStatus(sysData);
      setMetaStatus(metaData);
      setAiStatus(aiData);
      setMediaRoots(Array.isArray(rootsData) ? rootsData : rootsData?.roots ?? []);
      setSecretsData(secretsRes);
      setPublicApis(apisRes);
      setLastRefreshed(new Date());
    } catch (err: any) {
      setError(err.message || "Failed to reach Nexo backend API. Please ensure the backend server is running.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadStatus();
  }, []);

  const getStatusBadge = (comp?: ComponentStatus) => {
    if (!comp) return null;
    const st = comp.status.toLowerCase();
    if (st === "connected" || st === "available" || st === "operational" || st === "healthy") {
      return (
        <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-950/80 text-emerald-300 border border-emerald-800/50">
          <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />
          {comp.status.toUpperCase()}
        </span>
      );
    }
    if (st === "mock" || st === "local" || st === "not_configured") {
      return (
        <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-blue-950/80 text-blue-300 border border-blue-800/50">
          <Activity className="w-3.5 h-3.5 text-blue-400" />
          {comp.status.toUpperCase()} (Zero-Setup)
        </span>
      );
    }
    if (st === "not_installed" || st === "missing_key") {
      return (
        <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-amber-950/80 text-amber-300 border border-amber-800/50">
          <AlertCircle className="w-3.5 h-3.5 text-amber-400" />
          {comp.status.toUpperCase()}
        </span>
      );
    }
    return (
      <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-red-950/80 text-red-300 border border-red-800/50">
        <XCircle className="w-3.5 h-3.5 text-red-400" />
        {comp.status.toUpperCase()}
      </span>
    );
  };

  return (
    <div className="space-y-8 animate-fadeIn max-w-6xl mx-auto">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-[#232634] pb-6">
        <div>
          <div className="flex items-center gap-2">
            <Activity className="w-6 h-6 text-red-500" />
            <h1 className="text-2xl sm:text-3xl font-extrabold text-white tracking-tight">System Observability</h1>
          </div>
          <p className="text-sm text-gray-400 mt-1">
            Real-time health monitor, caching metrics, and dependency status for Nexo services.
          </p>
        </div>

        <button
          onClick={loadStatus}
          disabled={loading}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-[#1a1c26] hover:bg-[#252837] border border-[#323647] text-sm font-medium text-gray-200 hover:text-white transition-all disabled:opacity-50"
        >
          <RefreshCw className={`w-4 h-4 ${loading ? "animate-spin text-red-500" : ""}`} />
          Refresh Status
        </button>
      </div>

      {error && (
        <div className="p-4 rounded-xl bg-red-950/40 border border-red-800/60 text-red-200 text-sm flex items-start gap-3">
          <AlertCircle className="w-5 h-5 text-red-400 flex-shrink-0 mt-0.5" />
          <div>
            <p className="font-semibold">Backend Connection Issue</p>
            <p className="text-xs text-red-300/80 mt-1">{error}</p>
          </div>
        </div>
      )}

      {/* Top Banner Status */}
      {status && (
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <div className="glass-panel p-5 rounded-xl border border-[#232634] flex items-center gap-4">
            <div className="w-10 h-10 rounded-lg bg-emerald-500/10 border border-emerald-500/20 flex items-center justify-center text-emerald-400 font-bold">
              OK
            </div>
            <div>
              <p className="text-xs font-semibold text-gray-400 uppercase tracking-wider">Overall Health</p>
              <p className="text-lg font-bold text-white uppercase">{status.status}</p>
            </div>
          </div>

          <div className="glass-panel p-5 rounded-xl border border-[#232634] flex items-center gap-4">
            <div className="w-10 h-10 rounded-lg bg-blue-500/10 border border-blue-500/20 flex items-center justify-center text-blue-400 font-mono">
              v{status.version}
            </div>
            <div>
              <p className="text-xs font-semibold text-gray-400 uppercase tracking-wider">API Version</p>
              <p className="text-lg font-bold text-white capitalize">{status.environment}</p>
            </div>
          </div>

          <div className="glass-panel p-5 rounded-xl border border-[#232634] flex items-center gap-4">
            <div className="w-10 h-10 rounded-lg bg-purple-500/10 border border-purple-500/20 flex items-center justify-center text-purple-400">
              <Layers className="w-5 h-5" />
            </div>
            <div>
              <p className="text-xs font-semibold text-gray-400 uppercase tracking-wider">Job Architecture</p>
              <p className="text-lg font-bold text-white capitalize">{status.job_engine.status}</p>
            </div>
          </div>
        </div>
      )}

      {/* LIBRARY SOURCE — Real media root indicator */}
      <div className="glass-panel p-6 rounded-2xl border border-[#292d3f] bg-[#0d0f17] space-y-4 shadow-xl">
        <div className="flex items-center gap-3 border-b border-white/5 pb-4">
          <div className="w-9 h-9 rounded-xl bg-red-500/10 border border-red-500/20 flex items-center justify-center text-red-400">
            <FolderOpen className="w-5 h-5" />
          </div>
          <div>
            <h3 className="text-base font-bold text-white">Library Source</h3>
            <p className="text-xs text-gray-400">Real media roots configured for scanning and indexing</p>
          </div>
        </div>

        {mediaRoots.length === 0 ? (
          <div className="flex items-center gap-3 p-4 rounded-xl bg-amber-950/20 border border-amber-800/30">
            <AlertCircle className="w-5 h-5 text-amber-400 flex-shrink-0" />
            <div>
              <p className="text-sm font-semibold text-amber-300">No media roots registered</p>
              <p className="text-xs text-amber-300/60 mt-0.5">Configure DEFAULT_MEDIA_ROOT in your .env file and restart the server.</p>
            </div>
          </div>
        ) : (
          <div className="space-y-3">
            {mediaRoots.map((root) => (
              <div key={root.id} className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 p-4 rounded-xl bg-[#131520] border border-[#212536]">
                <div className="flex items-start gap-3 min-w-0">
                  <Folder className="w-5 h-5 text-red-400 flex-shrink-0 mt-0.5" />
                  <div className="min-w-0">
                    <p className="text-sm font-bold text-white truncate">{root.name}</p>
                    <p className="text-xs text-gray-400 font-mono break-all mt-0.5">{root.path}</p>
                  </div>
                </div>
                <div className="flex items-center gap-3 flex-shrink-0">
                  {root.file_count !== undefined && (
                    <span className="text-xs text-gray-400 font-mono">{root.file_count} files</span>
                  )}
                  <span className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold ${
                    root.is_active
                      ? "bg-emerald-950/80 text-emerald-300 border border-emerald-800/50"
                      : "bg-gray-900/80 text-gray-400 border border-gray-700/50"
                  }`}>
                    {root.is_active ? <CheckCircle2 className="w-3 h-3" /> : <XCircle className="w-3 h-3" />}
                    {root.is_active ? "Active" : "Inactive"}
                  </span>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* METADATA PROVIDER & CACHING PERFORMANCE */}
      {metaStatus && (
        <div className="glass-panel p-6 rounded-2xl border border-[#292d3f] bg-[#0d0f17] space-y-4 shadow-xl">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-white/5 pb-4">
            <div className="flex items-center gap-3">
              <div className="w-9 h-9 rounded-xl bg-amber-500/10 border border-amber-500/20 flex items-center justify-center text-amber-400">
                <Globe className="w-5 h-5" />
              </div>
              <div>
                <h3 className="text-base font-bold text-white">Metadata Provider & Caching Layer</h3>
                <p className="text-xs text-gray-400">
                  Provider: <span className="font-semibold text-amber-300 uppercase">{metaStatus.provider}</span> • State: <span className="text-emerald-400 font-semibold">{metaStatus.status}</span>
                </p>
              </div>
            </div>

            <div className="flex items-center gap-2">
              <span className="px-3 py-1 rounded-full bg-emerald-950/80 border border-emerald-700/50 text-emerald-300 font-mono text-xs font-bold flex items-center gap-1.5">
                <Zap className="w-3.5 h-3.5 text-emerald-400" />
                {metaStatus.cache_hit_rate_pct}% Cache Hit Rate
              </span>
            </div>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
            <div className="p-3 rounded-xl bg-[#131520] border border-[#212536]">
              <p className="text-gray-400 text-[10px] uppercase font-semibold">Total Requests</p>
              <p className="text-lg font-bold font-mono text-white mt-0.5">{metaStatus.total_requests}</p>
            </div>
            <div className="p-3 rounded-xl bg-[#131520] border border-[#212536]">
              <p className="text-gray-400 text-[10px] uppercase font-semibold">Cache Hits</p>
              <p className="text-lg font-bold font-mono text-emerald-400 mt-0.5">{metaStatus.cache_hits}</p>
            </div>
            <div className="p-3 rounded-xl bg-[#131520] border border-[#212536]">
              <p className="text-gray-400 text-[10px] uppercase font-semibold">Cache Misses</p>
              <p className="text-lg font-bold font-mono text-blue-400 mt-0.5">{metaStatus.cache_misses}</p>
            </div>
            <div className="p-3 rounded-xl bg-[#131520] border border-[#212536]">
              <p className="text-gray-400 text-[10px] uppercase font-semibold">Provider Errors</p>
              <p className="text-lg font-bold font-mono text-amber-400 mt-0.5">{metaStatus.provider_errors}</p>
            </div>
          </div>
        </div>
      )}

      {/* AI INTELLIGENCE & TELEMETRY SUBSYSTEM */}
      {aiStatus && (
        <div className="glass-panel p-6 rounded-2xl border border-[#2d264f] bg-[#0f0e1a] space-y-4 shadow-xl">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-white/5 pb-4">
            <div className="flex items-center gap-3">
              <div className="w-9 h-9 rounded-xl bg-purple-500/10 border border-purple-500/20 flex items-center justify-center text-purple-400">
                <Bot className="w-5 h-5" />
              </div>
              <div>
                <h3 className="text-base font-bold text-white">AI Intelligence Subsystem (v{aiStatus.pipeline_version})</h3>
                <p className="text-xs text-gray-400">
                  Provider: <span className="font-semibold text-purple-300 capitalize">{aiStatus.provider}</span> • Status: <span className="text-emerald-400 font-semibold uppercase">{aiStatus.status}</span>
                </p>
              </div>
            </div>

            <div className="flex items-center gap-2">
              <span className="px-3 py-1 rounded-full bg-purple-950/80 border border-purple-700/50 text-purple-300 font-mono text-xs font-bold flex items-center gap-1.5">
                <Zap className="w-3.5 h-3.5 text-purple-400" />
                {aiStatus.cache_hit_rate_pct}% AI Cache Hit Rate
              </span>
            </div>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-5 gap-3 text-xs">
            <div className="p-3 rounded-xl bg-[#141224] border border-[#262042]">
              <p className="text-gray-400 text-[10px] uppercase font-semibold">Total Analyzed</p>
              <p className="text-lg font-bold font-mono text-white mt-0.5">{aiStatus.total_analyses}</p>
            </div>
            <div className="p-3 rounded-xl bg-[#141224] border border-[#262042]">
              <p className="text-gray-400 text-[10px] uppercase font-semibold">Identified High-Conf</p>
              <p className="text-lg font-bold font-mono text-emerald-400 mt-0.5">{aiStatus.successful_count}</p>
            </div>
            <div className="p-3 rounded-xl bg-[#141224] border border-[#262042]">
              <p className="text-gray-400 text-[10px] uppercase font-semibold">Needs Review</p>
              <p className="text-lg font-bold font-mono text-amber-400 mt-0.5">{aiStatus.failed_count}</p>
            </div>
            <div className="p-3 rounded-xl bg-[#141224] border border-[#262042]">
              <p className="text-gray-400 text-[10px] uppercase font-semibold">Estimated Cost</p>
              <p className="text-lg font-bold font-mono text-indigo-400 mt-0.5">${aiStatus.estimated_cost_usd.toFixed(4)}</p>
            </div>
            <div className="p-3 rounded-xl bg-[#141224] border border-[#262042]">
              <p className="text-gray-400 text-[10px] uppercase font-semibold">Active Jobs</p>
              <p className="text-lg font-bold font-mono text-cyan-400 mt-0.5">{aiStatus.active_jobs}</p>
            </div>
          </div>
        </div>
      )}

      {/* Detailed Component Grid */}
      {status && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          {/* Database */}
          <div className="glass-panel p-6 rounded-xl border border-[#232634] space-y-3">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-3">
                <Database className="w-5 h-5 text-emerald-400" />
                <h3 className="text-base font-bold text-white">Database Engine</h3>
              </div>
              {getStatusBadge(status.database)}
            </div>
            <p className="text-xs text-gray-300">{status.database.message}</p>
            {status.database.details && (
              <pre className="text-[11px] p-2.5 rounded bg-[#0e0f14] border border-[#1d1f2a] text-gray-400 font-mono overflow-x-auto">
                {JSON.stringify(status.database.details, null, 2)}
              </pre>
            )}
          </div>

          {/* Redis */}
          <div className="glass-panel p-6 rounded-xl border border-[#232634] space-y-3">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-3">
                <Radio className="w-5 h-5 text-red-400" />
                <h3 className="text-base font-bold text-white">Message Broker / Redis</h3>
              </div>
              {getStatusBadge(status.redis)}
            </div>
            <p className="text-xs text-gray-300">{status.redis.message}</p>
          </div>

          {/* FFmpeg */}
          <div className="glass-panel p-6 rounded-xl border border-[#232634] space-y-3">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-3">
                <Film className="w-5 h-5 text-cyan-400" />
                <h3 className="text-base font-bold text-white">FFmpeg & ffprobe</h3>
              </div>
              {getStatusBadge(status.ffmpeg)}
            </div>
            <p className="text-xs text-gray-300">{status.ffmpeg.message}</p>
            {status.ffmpeg.details && (
              <pre className="text-[11px] p-2.5 rounded bg-[#0e0f14] border border-[#1d1f2a] text-gray-400 font-mono overflow-x-auto">
                {JSON.stringify(status.ffmpeg.details, null, 2)}
              </pre>
            )}
          </div>

          {/* AI Provider */}
          <div className="glass-panel p-6 rounded-xl border border-[#232634] space-y-3">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-3">
                <Bot className="w-5 h-5 text-purple-400" />
                <h3 className="text-base font-bold text-white">AI Intelligence Engine</h3>
              </div>
              {getStatusBadge(status.ai_provider)}
            </div>
            <p className="text-xs text-gray-300">{status.ai_provider.message}</p>
            {status.ai_provider.details && (
              <pre className="text-[11px] p-2.5 rounded bg-[#0e0f14] border border-[#1d1f2a] text-gray-400 font-mono overflow-x-auto">
                {JSON.stringify(status.ai_provider.details, null, 2)}
              </pre>
            )}
          </div>

          {/* Background Job Engine */}
          <div className="glass-panel p-6 rounded-xl border border-[#232634] space-y-3">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-3">
                <Cpu className="w-5 h-5 text-indigo-400" />
                <h3 className="text-base font-bold text-white">Background Job Engine</h3>
              </div>
              {getStatusBadge(status.job_engine)}
            </div>
            <p className="text-xs text-gray-300">{status.job_engine.message}</p>
          </div>

          {/* Media Storage */}
          {status.storage && (
            <div className="glass-panel p-6 rounded-xl border border-[#232634] space-y-3">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-3">
                  <HardDrive className="w-5 h-5 text-gray-300" />
                  <h3 className="text-base font-bold text-white">Media Library Root</h3>
                </div>
                {getStatusBadge(status.storage)}
              </div>
              <p className="text-xs text-gray-300">{status.storage.message}</p>
            </div>
          )}
        </div>
      )}

      {/* SECURITY AUDIT */}
      <div className="glass-panel p-6 rounded-2xl border border-[#292d3f] bg-[#0d0f17] space-y-4 shadow-xl">
        <div className="flex items-center justify-between border-b border-white/5 pb-4">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-xl bg-red-500/10 border border-red-500/20 flex items-center justify-center text-red-400">
              <Shield className="w-5 h-5" />
            </div>
            <div>
              <h3 className="text-base font-bold text-white">Security Audit</h3>
              <p className="text-xs text-gray-400">Secret detection & credential scanning reports</p>
            </div>
          </div>
          {secretsData && (
            <span className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold ${
              secretsData.status === "clean"
                ? "bg-emerald-950/80 text-emerald-300 border border-emerald-800/50"
                : secretsData.status === "warning"
                ? "bg-amber-950/80 text-amber-300 border border-amber-800/50"
                : "bg-red-950/80 text-red-300 border border-red-800/50"
            }`}>
              {secretsData.status === "clean" && <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />}
              {secretsData.status === "warning" && <AlertCircle className="w-3.5 h-3.5 text-amber-400" />}
              {secretsData.status === "degraded" && <XCircle className="w-3.5 h-3.5 text-red-400" />}
              {secretsData.status.toUpperCase()}
            </span>
          )}
        </div>

        {!secretsData ? (
          <div className="text-xs text-gray-400 py-2">Security scan failed or unavailable.</div>
        ) : (
          <div className="space-y-3">
            {secretsData.errors && secretsData.errors.map((err: string, i: number) => (
              <div key={i} className="p-3 rounded-lg bg-red-950/20 border border-red-800/30 text-xs text-red-300 flex items-center gap-2">
                <AlertCircle className="w-4 h-4 text-red-400 flex-shrink-0" />
                <span>Scan Warning: {err}</span>
              </div>
            ))}

            {secretsData.findings.length === 0 ? (
              <div className="flex items-center gap-3 p-4 rounded-xl bg-emerald-950/10 border border-emerald-800/20 text-emerald-300 text-xs">
                <CheckCircle2 className="w-4 h-4 text-emerald-400 flex-shrink-0" />
                <div>
                  <p className="font-semibold">No secrets detected</p>
                  <p className="text-emerald-300/60 mt-0.5">Complementary scanner found no exposed OpenAI API keys, Telegram tokens, or private keys.</p>
                </div>
              </div>
            ) : (
              <div className="space-y-2">
                <p className="text-xs font-semibold text-amber-400">⚠️ Detected Credentials & Tokens ({secretsData.findings.length})</p>
                <div className="max-h-60 overflow-y-auto space-y-2 pr-2">
                  {secretsData.findings.map((f: any, i: number) => (
                    <div key={i} className="p-3 rounded-lg bg-[#131520] border border-[#212536] text-xs flex flex-col sm:flex-row sm:items-center justify-between gap-2 font-mono">
                      <div>
                        <span className="px-1.5 py-0.5 rounded bg-amber-950/50 text-amber-300 text-[10px] font-bold uppercase mr-2 border border-amber-800/30">
                          {f.type}
                        </span>
                        <span className="text-gray-300">{f.relative_path} (line {f.line_number})</span>
                      </div>
                      <span className="text-red-400 text-right font-semibold break-all">{f.masked}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </div>

      {/* PUBLIC APIS DIRECTORY */}
      <div className="glass-panel p-6 rounded-2xl border border-[#292d3f] bg-[#0d0f17] space-y-4 shadow-xl">
        <div className="flex items-center justify-between border-b border-white/5 pb-4">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-xl bg-purple-500/10 border border-purple-500/20 flex items-center justify-center text-purple-400">
              <Globe className="w-5 h-5" />
            </div>
            <div>
              <h3 className="text-base font-bold text-white">Alternative Provider Directory</h3>
              <p className="text-xs text-gray-400">Media API metadata resources discovered from Public APIs catalog</p>
            </div>
          </div>
          <span className="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-purple-950/80 text-purple-300 border border-purple-800/50 font-mono">
            {publicApis.length} PROVIDERS
          </span>
        </div>

        {publicApis.length === 0 ? (
          <div className="text-xs text-gray-400 py-2">No providers directory list loaded.</div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 max-h-96 overflow-y-auto pr-2">
            {publicApis.map((api: any, i: number) => (
              <div key={i} className="p-4 rounded-xl bg-[#131520] border border-[#212536] flex flex-col justify-between gap-3 text-xs">
                <div className="space-y-1">
                  <div className="flex items-center justify-between gap-2">
                    <h4 className="font-bold text-white text-sm">{api.name}</h4>
                    <span className="px-2 py-0.5 rounded bg-white/5 border border-white/10 text-gray-400 text-[10px] uppercase font-bold">
                      {api.category}
                    </span>
                  </div>
                  <p className="text-gray-400 leading-relaxed line-clamp-2">{api.description}</p>
                </div>
                <div className="flex items-center justify-between gap-2 pt-2 border-t border-white/5">
                  <div className="flex items-center gap-2 text-[10px] text-gray-400">
                    <span>Auth: <span className="font-semibold text-gray-200">{api.auth}</span></span>
                    <span>•</span>
                    <span>HTTPS: <span className={api.https ? "text-emerald-400" : "text-amber-400"}>{api.https ? "Yes" : "No"}</span></span>
                  </div>
                  <a
                    href={api.url}
                    target="_blank"
                    rel="noreferrer"
                    className="text-xs text-red-400 hover:text-red-300 font-semibold hover:underline"
                  >
                    Docs &rarr;
                  </a>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {lastRefreshed && (
        <p className="text-right text-xs text-gray-500 font-mono">
          Last updated: {lastRefreshed.toLocaleTimeString()}
        </p>
      )}
    </div>
  );
}
