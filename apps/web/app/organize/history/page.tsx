"use client";

import { useState, useEffect, useCallback, Suspense } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import {
  History,
  ArrowLeft,
  CheckCircle2,
  XCircle,
  RotateCcw,
  Loader2,
  AlertTriangle,
  ArrowRight,
  Shield,
} from "lucide-react";
import { OrgOperation, OrgOperationStatus } from "@/types";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

function statusColor(status: OrgOperationStatus) {
  switch (status) {
    case "COMPLETED": return "text-emerald-400";
    case "FAILED": return "text-red-400";
    case "ROLLED_BACK": return "text-sky-400";
    case "ROLLBACK_BLOCKED": return "text-amber-400";
    case "RUNNING": return "text-blue-400";
    default: return "text-gray-400";
  }
}

function statusIcon(status: OrgOperationStatus) {
  switch (status) {
    case "COMPLETED": return <CheckCircle2 className="w-4 h-4 text-emerald-400" />;
    case "FAILED": return <XCircle className="w-4 h-4 text-red-400" />;
    case "ROLLED_BACK": return <RotateCcw className="w-4 h-4 text-sky-400" />;
    case "ROLLBACK_BLOCKED": return <Shield className="w-4 h-4 text-amber-400" />;
    case "RUNNING": return <Loader2 className="w-4 h-4 text-blue-400 animate-spin" />;
    default: return <AlertTriangle className="w-4 h-4 text-gray-500" />;
  }
}

function OperationRow({ op, onRollback }: { op: OrgOperation; onRollback: () => void }) {
  const [rolling, setRolling] = useState(false);
  const [rollResult, setRollResult] = useState<{ success: boolean; blocked: boolean; reason?: string } | null>(null);

  const handleRollback = async () => {
    if (!confirm("Roll back this specific operation?")) return;
    setRolling(true);
    try {
      const resp = await fetch(`${API_BASE}/api/organization/operations/${op.id}/rollback`, {
        method: "POST",
      });
      const data = await resp.json();
      setRollResult(data);
      if (data.success) onRollback();
    } catch {
      setRollResult({ success: false, blocked: false, reason: "Network error" });
    } finally {
      setRolling(false);
    }
  };

  return (
    <div className="bg-[#0e1018] border border-[#1a1d2e] rounded-xl p-4 hover:border-[#252840] transition-all">
      <div className="flex items-start justify-between gap-3 mb-3">
        <div className="flex items-center gap-2.5 min-w-0">
          {statusIcon(op.status)}
          <div className="min-w-0">
            <p className={`text-xs font-semibold ${statusColor(op.status)}`}>
              {op.status.replace(/_/g, " ")} · Plan #{op.plan_id} · Op #{op.id}
            </p>
          </div>
        </div>
        <div className="flex items-center gap-2 flex-shrink-0 text-[10px] text-gray-600">
          {op.is_cross_filesystem && (
            <span className="px-1.5 py-0.5 rounded bg-yellow-950/50 border border-yellow-800/40 text-yellow-600">
              Cross-FS
            </span>
          )}
          {op.copy_verified && (
            <span className="px-1.5 py-0.5 rounded bg-emerald-950/50 border border-emerald-800/40 text-emerald-600">
              Verified
            </span>
          )}
        </div>
      </div>

      {/* Path diff */}
      <div className="space-y-1 mb-3">
        <div className="flex items-start gap-2 font-mono text-[11px]">
          <span className="text-red-500 font-bold mt-0.5 w-8 flex-shrink-0">FROM</span>
          <span className="text-gray-500 break-all">{op.source_path}</span>
        </div>
        <div className="flex items-center gap-2 text-[11px]">
          <span className="w-8 flex-shrink-0" />
          <ArrowRight className="w-3 h-3 text-gray-700" />
        </div>
        <div className="flex items-start gap-2 font-mono text-[11px]">
          <span className="text-emerald-500 font-bold mt-0.5 w-8 flex-shrink-0">TO</span>
          <span className="text-emerald-400/80 break-all">{op.destination_path}</span>
        </div>
      </div>

      {/* Error message */}
      {op.error_message && (
        <div className="mb-3 text-xs text-red-400 bg-red-950/20 border border-red-800/30 rounded-lg px-3 py-2">
          {op.error_message}
        </div>
      )}

      {/* Rollback blocked reason */}
      {op.rollback_blocked_reason && (
        <div className="mb-3 text-xs text-amber-400 bg-amber-950/20 border border-amber-800/30 rounded-lg px-3 py-2 flex items-start gap-2">
          <Shield className="w-3.5 h-3.5 flex-shrink-0 mt-0.5" />
          {op.rollback_blocked_reason}
        </div>
      )}

      {rollResult && (
        <div className={`mb-3 text-xs px-3 py-2 rounded-lg border ${
          rollResult.success
            ? "bg-emerald-950/20 border-emerald-800/30 text-emerald-400"
            : rollResult.blocked
            ? "bg-amber-950/20 border-amber-800/30 text-amber-400"
            : "bg-red-950/20 border-red-800/30 text-red-400"
        }`}>
          {rollResult.success ? "✓ Rolled back successfully" : rollResult.reason || "Rollback failed"}
        </div>
      )}

      {/* Actions */}
      <div className="flex items-center justify-between mt-3">
        <p className="text-[10px] text-gray-700 font-mono">
          {op.completed_at ? new Date(op.completed_at).toLocaleString() : "—"}
        </p>
        {op.status === "COMPLETED" && !rollResult?.success && (
          <button
            onClick={handleRollback}
            disabled={rolling}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-sky-900/30 border border-sky-700/40 text-sky-400 text-xs font-medium hover:bg-sky-800/40 transition-all disabled:opacity-50"
          >
            {rolling ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <RotateCcw className="w-3.5 h-3.5" />}
            Rollback
          </button>
        )}
      </div>
    </div>
  );
}

function OrganizeHistoryContent() {
  const searchParams = useSearchParams();
  const planIdFilter = searchParams.get("plan");

  const [operations, setOperations] = useState<OrgOperation[]>([]);
  const [loading, setLoading] = useState(true);
  const [statusFilter, setStatusFilter] = useState<string>("ALL");

  const fetchOps = useCallback(async () => {
    const qs = planIdFilter ? `?plan_id=${planIdFilter}&limit=100` : "?limit=100";
    try {
      const resp = await fetch(`${API_BASE}/api/organization/operations${qs}`);
      const d = await resp.json();
      setOperations(d);
    } catch {}
    setLoading(false);
  }, [planIdFilter]);

  useEffect(() => {
    fetchOps();
  }, [fetchOps]);

  const filtered = statusFilter === "ALL"
    ? operations
    : operations.filter((op) => op.status === statusFilter);

  return (
    <div className="min-h-screen bg-[#090A0E] text-white">
      <div className="max-w-5xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        {/* Header */}
        <div className="flex items-center gap-3 mb-6">
          <Link href="/organize" className="text-gray-500 hover:text-white transition-colors">
            <ArrowLeft className="w-5 h-5" />
          </Link>
          <History className="w-5 h-5 text-sky-400" />
          <h1 className="text-xl font-bold">Organization History</h1>
          {planIdFilter && (
            <span className="text-xs text-gray-500 bg-[#161822] border border-[#2a2d44] px-2 py-0.5 rounded">
              Plan #{planIdFilter}
            </span>
          )}
        </div>

        {/* Stats */}
        <div className="grid grid-cols-4 gap-3 mb-6">
          {[
            { label: "Total", value: operations.length, color: "text-white" },
            { label: "Completed", value: operations.filter((o) => o.status === "COMPLETED").length, color: "text-emerald-400" },
            { label: "Failed", value: operations.filter((o) => o.status === "FAILED").length, color: "text-red-400" },
            { label: "Rolled Back", value: operations.filter((o) => o.status === "ROLLED_BACK").length, color: "text-sky-400" },
          ].map(({ label, value, color }) => (
            <div key={label} className="rounded-xl bg-white/[0.03] border border-white/[0.06] p-3 text-center">
              <div className={`text-2xl font-bold ${color}`}>{value}</div>
              <div className="text-xs text-gray-600 mt-0.5">{label}</div>
            </div>
          ))}
        </div>

        {/* Filters */}
        <div className="flex items-center gap-2 mb-4 overflow-x-auto pb-1">
          {["ALL", "COMPLETED", "FAILED", "ROLLED_BACK", "ROLLBACK_BLOCKED"].map((f) => (
            <button
              key={f}
              onClick={() => setStatusFilter(f)}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold whitespace-nowrap transition-all border ${
                statusFilter === f
                  ? "bg-sky-900/50 border-sky-600 text-sky-300"
                  : "bg-white/[0.02] border-white/[0.05] text-gray-500 hover:text-gray-300"
              }`}
            >
              {f.replace(/_/g, " ")}
            </button>
          ))}
        </div>

        {/* Operations list */}
        {loading ? (
          <div className="flex items-center justify-center h-48">
            <Loader2 className="w-8 h-8 text-sky-500 animate-spin" />
          </div>
        ) : filtered.length === 0 ? (
          <div className="flex flex-col items-center justify-center h-48 text-gray-600">
            <History className="w-10 h-10 mb-3" />
            <p>No operations found</p>
            {planIdFilter && (
              <Link href="/organize/history" className="mt-2 text-sky-400 text-sm hover:text-sky-300">
                View all operations
              </Link>
            )}
          </div>
        ) : (
          <div className="space-y-3">
            {filtered.map((op) => (
              <OperationRow key={op.id} op={op} onRollback={fetchOps} />
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

export default function OrganizeHistoryPage() {
  return (
    <Suspense fallback={
      <div className="min-h-screen bg-[#090A0E] flex items-center justify-center">
        <Loader2 className="w-8 h-8 text-sky-500 animate-spin" />
      </div>
    }>
      <OrganizeHistoryContent />
    </Suspense>
  );
}

