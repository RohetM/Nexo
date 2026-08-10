"use client";

import { useState, useEffect, useCallback, useRef } from "react";
import Link from "next/link";
import { useParams, useSearchParams } from "next/navigation";
import {
  ArrowLeft,
  ArrowRight,
  FolderSync,
  AlertTriangle,
  CheckCircle2,
  XCircle,
  SkipForward,
  Loader2,
  Play,
  RotateCcw,
  ChevronRight,
  FileVideo,
  Film,
  Tv,
} from "lucide-react";
import {
  OrganizationPlanDetail,
  OrganizationPlanItem,
  PlanItemStatus,
} from "@/types";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

function itemStatusColor(status: PlanItemStatus) {
  switch (status) {
    case "READY": return "border-l-emerald-500 bg-emerald-950/10";
    case "CONFLICT": return "border-l-red-500 bg-red-950/10";
    case "WARNING": return "border-l-amber-500 bg-amber-950/10";
    case "SKIPPED": return "border-l-gray-600 bg-gray-900/30";
    case "COMPLETED": return "border-l-blue-500 bg-blue-950/10";
    case "FAILED": return "border-l-red-600 bg-red-950/20";
    case "ROLLED_BACK": return "border-l-sky-500 bg-sky-950/10";
    default: return "border-l-gray-700 bg-gray-900/20";
  }
}

function itemStatusIcon(status: PlanItemStatus) {
  switch (status) {
    case "READY": return <CheckCircle2 className="w-4 h-4 text-emerald-400" />;
    case "CONFLICT": return <XCircle className="w-4 h-4 text-red-400" />;
    case "WARNING": return <AlertTriangle className="w-4 h-4 text-amber-400" />;
    case "SKIPPED": return <SkipForward className="w-4 h-4 text-gray-500" />;
    case "COMPLETED": return <CheckCircle2 className="w-4 h-4 text-blue-400" />;
    case "FAILED": return <XCircle className="w-4 h-4 text-red-500" />;
    default: return <FileVideo className="w-4 h-4 text-gray-500" />;
  }
}

function PathDiff({ source, dest }: { source: string; dest: string }) {
  const srcParts = source.replace(/\\/g, "/").split("/");
  const destParts = dest.replace(/\\/g, "/").split("/");

  return (
    <div className="mt-2 space-y-1">
      <div className="flex items-start gap-2 font-mono text-xs">
        <span className="text-red-500 font-bold mt-0.5">FROM</span>
        <span className="text-gray-400 break-all">{source}</span>
      </div>
      <div className="flex items-center gap-2 font-mono text-xs">
        <span className="text-gray-700">────</span>
        <ArrowRight className="w-3 h-3 text-gray-600 flex-shrink-0" />
      </div>
      <div className="flex items-start gap-2 font-mono text-xs">
        <span className="text-emerald-500 font-bold mt-0.5">TO</span>
        <span className="text-emerald-400 break-all">{dest}</span>
      </div>
    </div>
  );
}

function PlanItemCard({ item }: { item: OrganizationPlanItem }) {
  const hasConflict = item.status === "CONFLICT";
  const hasWarning = item.status === "WARNING";

  return (
    <div className={`border-l-2 rounded-r-xl p-4 ${itemStatusColor(item.status)}`}>
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-center gap-2 min-w-0">
          {item.media_type === "MOVIE" ? (
            <Film className="w-4 h-4 text-purple-400 flex-shrink-0" />
          ) : (
            <Tv className="w-4 h-4 text-blue-400 flex-shrink-0" />
          )}
          <div className="min-w-0">
            <p className="text-sm font-semibold text-white truncate">
              {item.media_title || "Unknown"}
              {item.media_year && <span className="text-gray-500 font-normal ml-1">({item.media_year})</span>}
              {item.media_season && item.media_episode && (
                <span className="text-gray-500 font-normal ml-1">
                  S{String(item.media_season).padStart(2, "0")}E{String(item.media_episode).padStart(2, "0")}
                </span>
              )}
            </p>
          </div>
        </div>
        <div className="flex items-center gap-1.5 flex-shrink-0">
          {itemStatusIcon(item.status)}
          <span className="text-xs font-semibold text-gray-400">{item.status}</span>
        </div>
      </div>

      {item.destination_path && item.status !== "CONFLICT" ? (
        <PathDiff source={item.source_path} dest={item.destination_path} />
      ) : (
        <p className="mt-2 font-mono text-xs text-gray-500 break-all">{item.source_path}</p>
      )}

      {(hasConflict || hasWarning) && (
        <div className={`mt-3 flex items-start gap-2 text-xs px-3 py-2 rounded-lg border ${
          hasConflict
            ? "bg-red-950/30 border-red-800/40 text-red-400"
            : "bg-amber-950/30 border-amber-800/40 text-amber-400"
        }`}>
          <AlertTriangle className="w-3.5 h-3.5 flex-shrink-0 mt-0.5" />
          <span>{item.conflict_message || item.warning_message || item.conflict_type}</span>
        </div>
      )}

      {item.source_size_bytes && (
        <p className="text-[10px] text-gray-700 mt-2">
          {(item.source_size_bytes / 1024 / 1024).toFixed(1)} MB
        </p>
      )}
    </div>
  );
}

export default function PlanDetailPage() {
  const params = useParams();
  const searchParams = useSearchParams();
  const planId = params.id as string;
  const showExecute = searchParams.get("execute") === "true";

  const [plan, setPlan] = useState<OrganizationPlanDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [executing, setExecuting] = useState(false);
  const [execResult, setExecResult] = useState<any>(null);
  const [execError, setExecError] = useState<string | null>(null);
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [dryRunDone, setDryRunDone] = useState(false);
  const [progress, setProgress] = useState<{ current: number; total: number } | null>(null);
  const [filter, setFilter] = useState<string>("ALL");
  const eventSourceRef = useRef<EventSource | null>(null);

  const fetchPlan = useCallback(async () => {
    try {
      const resp = await fetch(`${API_BASE}/api/organization/plans/${planId}/detail`);
      const d = await resp.json();
      setPlan(d);
    } catch {}
    setLoading(false);
  }, [planId]);

  useEffect(() => {
    fetchPlan();
  }, [fetchPlan]);

  const connectSSE = useCallback(() => {
    if (eventSourceRef.current) eventSourceRef.current.close();
    const es = new EventSource(`${API_BASE}/api/organization/plans/${planId}/events`);
    es.onmessage = (e) => {
      const data = JSON.parse(e.data);
      if (data.type === "progress") {
        setProgress({ current: data.current, total: data.total });
      } else if (data.type === "complete") {
        setExecResult(data);
        setExecuting(false);
        fetchPlan();
        es.close();
      }
    };
    eventSourceRef.current = es;
  }, [planId, fetchPlan]);

  const handleDryRun = async () => {
    setExecuting(true);
    setExecError(null);
    connectSSE();
    try {
      const resp = await fetch(`${API_BASE}/api/organization/plans/${planId}/execute`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ dry_run: true, confirmed: false }),
      });
      const data = await resp.json();
      setExecResult(data);
      setDryRunDone(true);
    } catch (e: any) {
      setExecError(e.message);
    } finally {
      setExecuting(false);
    }
  };

  const handleConfirmExecute = async () => {
    setConfirmOpen(false);
    setExecuting(true);
    setExecError(null);
    setProgress(null);
    connectSSE();
    try {
      const resp = await fetch(`${API_BASE}/api/organization/plans/${planId}/execute`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ dry_run: false, confirmed: true }),
      });
      const data = await resp.json();
      setExecResult(data);
    } catch (e: any) {
      setExecError(e.message);
    } finally {
      setExecuting(false);
    }
  };

  const handleCancel = async () => {
    await fetch(`${API_BASE}/api/organization/plans/${planId}/cancel`, { method: "POST" });
    fetchPlan();
  };

  const handleRollback = async () => {
    if (!confirm("Roll back all completed operations for this plan? Files will be moved back to their original locations.")) return;
    const resp = await fetch(`${API_BASE}/api/organization/plans/${planId}/rollback`, { method: "POST" });
    const data = await resp.json();
    alert(`Rollback complete: ${data.succeeded} succeeded, ${data.blocked} blocked, ${data.failed} failed.`);
    fetchPlan();
  };

  if (loading) {
    return (
      <div className="min-h-screen bg-[#090A0E] flex items-center justify-center">
        <Loader2 className="w-8 h-8 text-indigo-500 animate-spin" />
      </div>
    );
  }

  if (!plan) {
    return (
      <div className="min-h-screen bg-[#090A0E] flex flex-col items-center justify-center gap-3">
        <XCircle className="w-12 h-12 text-red-500" />
        <p className="text-white font-semibold">Plan not found</p>
        <Link href="/organize" className="text-indigo-400 hover:text-indigo-300 text-sm">Back to Organization</Link>
      </div>
    );
  }

  const filteredItems = filter === "ALL"
    ? plan.items
    : plan.items.filter((i) => i.status === filter);

  const canExecute = ["AWAITING_CONFIRMATION", "PLAN_GENERATED"].includes(plan.status) && plan.conflict_count === 0;
  const canRollback = ["ORGANIZED", "PARTIALLY_COMPLETED"].includes(plan.status);

  return (
    <div className="min-h-screen bg-[#090A0E] text-white">
      <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        {/* Header */}
        <div className="flex items-center gap-3 mb-6">
          <Link href="/organize" className="text-gray-500 hover:text-white transition-colors">
            <ArrowLeft className="w-5 h-5" />
          </Link>
          <div className="flex items-center gap-2">
            <FolderSync className="w-5 h-5 text-indigo-400" />
            <h1 className="text-xl font-bold">Plan #{plan.id}</h1>
          </div>
          <span className={`text-xs font-semibold px-2.5 py-1 rounded-full border ${
            plan.status === "ORGANIZED" ? "text-emerald-400 border-emerald-700/50 bg-emerald-950/40" :
            plan.status === "AWAITING_CONFIRMATION" ? "text-amber-400 border-amber-700/50 bg-amber-950/40" :
            plan.status === "EXECUTING" ? "text-blue-400 border-blue-700/50 bg-blue-950/40" :
            "text-gray-400 border-gray-700/50 bg-gray-900/40"
          }`}>
            {plan.status.replace(/_/g, " ")}
          </span>
        </div>

        {/* Summary Stats */}
        <div className="grid grid-cols-2 md:grid-cols-5 gap-3 mb-6">
          {[
            { label: "Total Files", value: plan.total_files, color: "text-white" },
            { label: "Ready", value: plan.ready_count, color: "text-emerald-400" },
            { label: "Conflicts", value: plan.conflict_count, color: plan.conflict_count > 0 ? "text-red-400" : "text-gray-500" },
            { label: "Warnings", value: plan.warning_count, color: "text-amber-400" },
            { label: "Completed", value: plan.completed_count, color: "text-blue-400" },
          ].map(({ label, value, color }) => (
            <div key={label} className="rounded-xl bg-white/[0.03] border border-white/[0.06] p-3 text-center">
              <div className={`text-2xl font-bold ${color}`}>{value}</div>
              <div className="text-xs text-gray-600 mt-0.5">{label}</div>
            </div>
          ))}
        </div>

        {/* Progress bar (executing) */}
        {executing && progress && (
          <div className="mb-6 p-4 rounded-xl bg-blue-950/20 border border-blue-800/30">
            <div className="flex items-center justify-between mb-2">
              <span className="text-blue-400 text-sm font-semibold flex items-center gap-2">
                <Loader2 className="w-4 h-4 animate-spin" />
                Executing...
              </span>
              <span className="text-blue-400 text-sm">{progress.current}/{progress.total}</span>
            </div>
            <div className="w-full bg-blue-950/50 rounded-full h-2">
              <div
                className="bg-gradient-to-r from-blue-600 to-indigo-600 h-2 rounded-full transition-all duration-300"
                style={{ width: `${(progress.current / progress.total) * 100}%` }}
              />
            </div>
          </div>
        )}

        {/* Execution result */}
        {execResult && (
          <div className={`mb-6 p-4 rounded-xl border ${execResult.dry_run ? "bg-indigo-950/20 border-indigo-800/30" : "bg-emerald-950/20 border-emerald-800/30"}`}>
            <p className={`font-semibold text-sm ${execResult.dry_run ? "text-indigo-400" : "text-emerald-400"}`}>
              {execResult.dry_run ? "Dry-Run Complete" : "Organization Complete"}
            </p>
            <p className="text-xs text-gray-400 mt-1">
              {execResult.completed} completed · {execResult.failed} failed · {execResult.skipped} skipped
            </p>
          </div>
        )}

        {execError && (
          <div className="mb-6 p-4 rounded-xl bg-red-950/20 border border-red-800/30 text-red-400 text-sm">
            {execError}
          </div>
        )}

        {/* Conflict warning */}
        {plan.conflict_count > 0 && plan.status !== "ORGANIZED" && (
          <div className="mb-6 p-4 rounded-xl bg-red-950/20 border border-red-800/30 flex items-start gap-3">
            <AlertTriangle className="w-5 h-5 text-red-500 flex-shrink-0 mt-0.5" />
            <div>
              <p className="text-red-400 font-semibold text-sm">
                {plan.conflict_count} conflict{plan.conflict_count !== 1 ? "s" : ""} detected
              </p>
              <p className="text-red-300/60 text-xs mt-0.5">
                Resolve conflicts below before executing this plan. Conflicted items will be excluded automatically.
              </p>
            </div>
          </div>
        )}

        {/* Action buttons */}
        <div className="flex flex-wrap items-center gap-3 mb-6">
          {canExecute && !executing && (
            <>
              <button
                onClick={handleDryRun}
                className="flex items-center gap-2 px-4 py-2 rounded-lg bg-indigo-900/30 border border-indigo-700/40 text-indigo-300 text-sm font-medium hover:bg-indigo-800/40 transition-all"
              >
                <Play className="w-4 h-4" />
                Dry Run (Preview)
              </button>
              {dryRunDone && (
                <button
                  onClick={() => setConfirmOpen(true)}
                  className="flex items-center gap-2 px-4 py-2 rounded-lg bg-gradient-to-r from-emerald-600 to-emerald-700 text-white text-sm font-semibold hover:from-emerald-500 hover:to-emerald-600 transition-all"
                >
                  <Play className="w-4 h-4" />
                  Execute Organization
                </button>
              )}
            </>
          )}

          {executing && (
            <button
              onClick={handleCancel}
              className="flex items-center gap-2 px-4 py-2 rounded-lg bg-red-900/30 border border-red-700/40 text-red-400 text-sm font-medium hover:bg-red-800/40 transition-all"
            >
              <XCircle className="w-4 h-4" />
              Cancel
            </button>
          )}

          {canRollback && !executing && (
            <button
              onClick={handleRollback}
              className="flex items-center gap-2 px-4 py-2 rounded-lg bg-sky-900/30 border border-sky-700/40 text-sky-400 text-sm font-medium hover:bg-sky-800/40 transition-all"
            >
              <RotateCcw className="w-4 h-4" />
              Rollback All
            </button>
          )}
        </div>

        {/* Items filter */}
        <div className="flex items-center gap-2 mb-4 overflow-x-auto pb-1">
          {["ALL", "READY", "CONFLICT", "WARNING", "SKIPPED", "COMPLETED", "FAILED"].map((f) => (
            <button
              key={f}
              onClick={() => setFilter(f)}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold whitespace-nowrap transition-all border ${
                filter === f
                  ? "bg-indigo-900/50 border-indigo-600 text-indigo-300"
                  : "bg-white/[0.02] border-white/[0.05] text-gray-500 hover:text-gray-300"
              }`}
            >
              {f}
              {f === "ALL" && ` (${plan.items.length})`}
              {f !== "ALL" && ` (${plan.items.filter((i) => i.status === f).length})`}
            </button>
          ))}
        </div>

        {/* Items list */}
        <div className="space-y-3">
          {filteredItems.length === 0 ? (
            <div className="text-center py-12 text-gray-600">
              No items with status: {filter}
            </div>
          ) : (
            filteredItems.map((item) => (
              <PlanItemCard key={item.id} item={item} />
            ))
          )}
        </div>
      </div>

      {/* Confirmation Modal */}
      {confirmOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm">
          <div className="w-full max-w-md bg-[#0d0f1a] border border-[#1e2035] rounded-2xl shadow-2xl p-6">
            <div className="flex items-center gap-3 mb-4">
              <div className="w-10 h-10 rounded-xl bg-amber-900/50 border border-amber-700/50 flex items-center justify-center">
                <AlertTriangle className="w-5 h-5 text-amber-400" />
              </div>
              <div>
                <h2 className="text-white font-bold">Confirm Organization</h2>
                <p className="text-gray-500 text-xs">This will move {plan.ready_count} files</p>
              </div>
            </div>

            <div className="space-y-2 mb-6 text-xs text-gray-400">
              <p>• <strong className="text-white">{plan.ready_count}</strong> files will be moved to their new destinations</p>
              <p>• <strong className="text-white">{plan.conflict_count}</strong> conflicts will be automatically excluded</p>
              <p>• <strong className="text-white">Dry-run confirmed</strong> — no destructive operations detected</p>
              <p>• All operations can be <strong className="text-white">rolled back</strong> from the history page</p>
            </div>

            <div className="flex gap-3">
              <button
                onClick={() => setConfirmOpen(false)}
                className="flex-1 py-2.5 rounded-xl bg-white/5 border border-white/10 text-gray-400 text-sm hover:bg-white/10 transition-all"
              >
                Cancel
              </button>
              <button
                onClick={handleConfirmExecute}
                className="flex-1 py-2.5 rounded-xl bg-gradient-to-r from-emerald-600 to-emerald-700 text-white text-sm font-semibold hover:from-emerald-500 hover:to-emerald-600 transition-all"
              >
                Confirm & Execute
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
