"use client";

import { useState, useEffect, useCallback } from "react";
import Link from "next/link";
import {
  FolderSync,
  Plus,
  FileVideo,
  CheckCircle2,
  AlertTriangle,
  XCircle,
  Clock,
  ChevronRight,
  Loader2,
  Trash2,
  Play,
  RotateCcw,
  Settings,
  History,
  Info,
} from "lucide-react";
import { OrganizationPlan, OrganizationPlanStatus, CollisionPolicy, PlanListResponse, CreatePlanRequest } from "@/types";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

const DEFAULT_MOVIE_TEMPLATE = "Movies/{title} ({year})/{title} ({year}){ext}";
const DEFAULT_TV_TEMPLATE =
  "TV Shows/{show}/Season {season:02d}/{show} - S{season:02d}E{episode:02d} - {episode_title}{ext}";

function statusColor(status: OrganizationPlanStatus): string {
  switch (status) {
    case "ORGANIZED": return "text-emerald-400 bg-emerald-950/50 border-emerald-700/50";
    case "AWAITING_CONFIRMATION": return "text-amber-400 bg-amber-950/50 border-amber-700/50";
    case "EXECUTING": return "text-blue-400 bg-blue-950/50 border-blue-700/50";
    case "PLAN_GENERATED": return "text-purple-400 bg-purple-950/50 border-purple-700/50";
    case "PARTIALLY_COMPLETED": return "text-orange-400 bg-orange-950/50 border-orange-700/50";
    case "FAILED": return "text-red-400 bg-red-950/50 border-red-700/50";
    case "CANCELLED": return "text-gray-400 bg-gray-800/50 border-gray-700/50";
    case "ROLLED_BACK": return "text-sky-400 bg-sky-950/50 border-sky-700/50";
    case "NOT_READY": return "text-gray-500 bg-gray-900/50 border-gray-700/50";
    default: return "text-gray-400 bg-gray-800/50 border-gray-700/50";
  }
}

function statusIcon(status: OrganizationPlanStatus) {
  switch (status) {
    case "ORGANIZED": return <CheckCircle2 className="w-3.5 h-3.5" />;
    case "EXECUTING": return <Loader2 className="w-3.5 h-3.5 animate-spin" />;
    case "FAILED": return <XCircle className="w-3.5 h-3.5" />;
    case "AWAITING_CONFIRMATION": return <Clock className="w-3.5 h-3.5" />;
    case "PLAN_GENERATED": return <Info className="w-3.5 h-3.5" />;
    default: return <Info className="w-3.5 h-3.5" />;
  }
}

function StatusBadge({ status }: { status: OrganizationPlanStatus }) {
  return (
    <span className={`inline-flex items-center gap-1 text-xs font-semibold px-2 py-0.5 rounded-full border ${statusColor(status)}`}>
      {statusIcon(status)}
      {status.replace(/_/g, " ")}
    </span>
  );
}

function PlanCard({ plan, onDelete }: { plan: OrganizationPlan; onDelete: () => void }) {
  const [deleting, setDeleting] = useState(false);

  const handleDelete = async (e: React.MouseEvent) => {
    e.preventDefault();
    if (!confirm("Delete this organization plan?")) return;
    setDeleting(true);
    try {
      await fetch(`${API_BASE}/api/organization/plans/${plan.id}`, { method: "DELETE" });
      onDelete();
    } catch {
      setDeleting(false);
    }
  };

  const hasConflicts = plan.conflict_count > 0;
  const isExecutable = ["AWAITING_CONFIRMATION", "PLAN_GENERATED"].includes(plan.status);

  return (
    <div className="group relative bg-[#10121a] border border-[#1e2035] rounded-2xl p-5 hover:border-[#2a2e4a] hover:bg-[#111320] transition-all duration-200">
      {/* Header */}
      <div className="flex items-start justify-between mb-4">
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 mb-1">
            <FolderSync className="w-4 h-4 text-indigo-400 flex-shrink-0" />
            <span className="text-xs font-mono text-gray-500 truncate">
              {plan.organization_root.split(/[\\/]/).slice(-2).join("/")}
            </span>
          </div>
          <p className="text-sm text-gray-400 font-mono truncate mt-0.5">
            Plan #{plan.id}
          </p>
        </div>
        <StatusBadge status={plan.status} />
      </div>

      {/* Stats */}
      <div className="grid grid-cols-4 gap-2 mb-4">
        {[
          { label: "Total", value: plan.total_files, color: "text-gray-300" },
          { label: "Ready", value: plan.ready_count, color: "text-emerald-400" },
          { label: "Conflicts", value: plan.conflict_count, color: plan.conflict_count > 0 ? "text-red-400" : "text-gray-500" },
          { label: "Done", value: plan.completed_count, color: "text-blue-400" },
        ].map(({ label, value, color }) => (
          <div key={label} className="text-center py-2 rounded-lg bg-white/[0.02] border border-white/[0.04]">
            <div className={`text-xl font-bold ${color}`}>{value}</div>
            <div className="text-[10px] text-gray-600 uppercase tracking-wider">{label}</div>
          </div>
        ))}
      </div>

      {/* Conflict warning */}
      {hasConflicts && (
        <div className="flex items-center gap-2 mb-3 px-3 py-2 rounded-lg bg-red-950/30 border border-red-800/30 text-xs text-red-400">
          <AlertTriangle className="w-3.5 h-3.5 flex-shrink-0" />
          {plan.conflict_count} conflict{plan.conflict_count !== 1 ? "s" : ""} need resolution
        </div>
      )}

      {/* Actions */}
      <div className="flex items-center gap-2 mt-3">
        <Link
          href={`/organize/${plan.id}`}
          className="flex-1 flex items-center justify-center gap-1.5 px-3 py-2 rounded-lg bg-indigo-900/30 border border-indigo-700/40 text-indigo-300 text-xs font-medium hover:bg-indigo-800/40 hover:text-indigo-200 transition-all"
        >
          <FileVideo className="w-3.5 h-3.5" />
          Review Plan
          <ChevronRight className="w-3 h-3" />
        </Link>

        {isExecutable && (
          <Link
            href={`/organize/${plan.id}?execute=true`}
            className="flex items-center justify-center gap-1.5 px-3 py-2 rounded-lg bg-emerald-900/30 border border-emerald-700/40 text-emerald-400 text-xs font-medium hover:bg-emerald-800/40 transition-all"
          >
            <Play className="w-3.5 h-3.5" />
          </Link>
        )}

        {["ORGANIZED", "PARTIALLY_COMPLETED"].includes(plan.status) && (
          <Link
            href={`/organize/history?plan=${plan.id}`}
            className="flex items-center justify-center gap-1.5 px-3 py-2 rounded-lg bg-sky-900/30 border border-sky-700/40 text-sky-400 text-xs font-medium hover:bg-sky-800/40 transition-all"
          >
            <RotateCcw className="w-3.5 h-3.5" />
          </Link>
        )}

        <button
          onClick={handleDelete}
          disabled={deleting || plan.status === "EXECUTING"}
          className="flex items-center justify-center px-3 py-2 rounded-lg bg-red-950/20 border border-red-900/30 text-red-500 text-xs font-medium hover:bg-red-900/30 transition-all disabled:opacity-40 disabled:cursor-not-allowed"
        >
          {deleting ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Trash2 className="w-3.5 h-3.5" />}
        </button>
      </div>

      <p className="text-[10px] text-gray-700 mt-3 font-mono">
        {plan.created_at ? new Date(plan.created_at).toLocaleString() : "—"}
      </p>
    </div>
  );
}

function CreatePlanModal({
  onClose,
  onCreated,
}: {
  onClose: () => void;
  onCreated: () => void;
}) {
  const [form, setForm] = useState<CreatePlanRequest>({
    media_root_id: 0,
    organization_root: "",
    movie_template: DEFAULT_MOVIE_TEMPLATE,
    tv_template: DEFAULT_TV_TEMPLATE,
    collision_policy: "FAIL" as CollisionPolicy,
  });
  const [roots, setRoots] = useState<{ id: number; name: string; path: string }[]>([]);
  const [preview, setPreview] = useState<{ movie: string; tv: string } | null>(null);
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetch(`${API_BASE}/api/library/roots`)
      .then((r) => r.json())
      .then((data) => {
        setRoots(data.roots || []);
        if (data.roots?.length) {
          setForm((f) => ({ ...f, media_root_id: data.roots[0].id }));
        }
      })
      .catch(() => {});
  }, []);

  const updatePreview = useCallback(async () => {
    try {
      const resp = await fetch(`${API_BASE}/api/organization/templates/preview`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          movie_template: form.movie_template,
          tv_template: form.tv_template,
        }),
      });
      const data = await resp.json();
      setPreview({ movie: data.movie_preview, tv: data.tv_preview });
    } catch {}
  }, [form.movie_template, form.tv_template]);

  useEffect(() => {
    const t = setTimeout(updatePreview, 500);
    return () => clearTimeout(t);
  }, [updatePreview]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!form.media_root_id) return setError("Select a media root");
    if (!form.organization_root.trim()) return setError("Enter an organization root path");

    setCreating(true);
    setError(null);
    try {
      const resp = await fetch(`${API_BASE}/api/organization/plans`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(form),
      });
      if (!resp.ok) {
        const err = await resp.json();
        throw new Error(err.detail || "Failed to create plan");
      }
      onCreated();
      onClose();
    } catch (e: any) {
      setError(e.message);
    } finally {
      setCreating(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/70 backdrop-blur-sm">
      <div className="w-full max-w-2xl bg-[#0d0f1a] border border-[#1e2035] rounded-2xl shadow-2xl overflow-hidden">
        <div className="px-6 py-4 border-b border-[#1e2035] flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 rounded-lg bg-indigo-900/50 border border-indigo-700/50 flex items-center justify-center">
              <Plus className="w-4 h-4 text-indigo-400" />
            </div>
            <div>
              <h2 className="text-white font-semibold text-sm">Create Organization Plan</h2>
              <p className="text-gray-500 text-xs">Generate a safe, reviewed file organization plan</p>
            </div>
          </div>
          <button onClick={onClose} className="text-gray-600 hover:text-white text-lg leading-none">×</button>
        </div>

        <form onSubmit={handleSubmit} className="p-6 space-y-5 overflow-y-auto max-h-[80vh]">
          {/* Media Root */}
          <div>
            <label className="block text-xs font-semibold text-gray-400 mb-1.5 uppercase tracking-wider">Media Root</label>
            <select
              value={form.media_root_id}
              onChange={(e) => setForm((f) => ({ ...f, media_root_id: Number(e.target.value) }))}
              className="w-full bg-[#161822] border border-[#2a2d44] rounded-lg px-3 py-2 text-white text-sm focus:outline-none focus:border-indigo-500"
            >
              {roots.map((r) => (
                <option key={r.id} value={r.id}>{r.name} — {r.path}</option>
              ))}
            </select>
          </div>

          {/* Organization Root */}
          <div>
            <label className="block text-xs font-semibold text-gray-400 mb-1.5 uppercase tracking-wider">Organization Root (Output Directory)</label>
            <input
              type="text"
              placeholder="e.g. C:\Media\Organized  or  /media/organized"
              value={form.organization_root}
              onChange={(e) => setForm((f) => ({ ...f, organization_root: e.target.value }))}
              className="w-full bg-[#161822] border border-[#2a2d44] rounded-lg px-3 py-2 text-white text-sm font-mono focus:outline-none focus:border-indigo-500 placeholder-gray-700"
            />
          </div>

          {/* Movie Template */}
          <div>
            <label className="block text-xs font-semibold text-gray-400 mb-1.5 uppercase tracking-wider">Movie Template</label>
            <input
              type="text"
              value={form.movie_template}
              onChange={(e) => setForm((f) => ({ ...f, movie_template: e.target.value }))}
              className="w-full bg-[#161822] border border-[#2a2d44] rounded-lg px-3 py-2 text-white text-xs font-mono focus:outline-none focus:border-indigo-500"
            />
            {preview && (
              <p className="mt-1.5 text-[11px] text-indigo-400 font-mono bg-indigo-950/20 rounded px-2 py-1">
                → {preview.movie}
              </p>
            )}
          </div>

          {/* TV Template */}
          <div>
            <label className="block text-xs font-semibold text-gray-400 mb-1.5 uppercase tracking-wider">TV Show Template</label>
            <input
              type="text"
              value={form.tv_template}
              onChange={(e) => setForm((f) => ({ ...f, tv_template: e.target.value }))}
              className="w-full bg-[#161822] border border-[#2a2d44] rounded-lg px-3 py-2 text-white text-xs font-mono focus:outline-none focus:border-indigo-500"
            />
            {preview && (
              <p className="mt-1.5 text-[11px] text-indigo-400 font-mono bg-indigo-950/20 rounded px-2 py-1">
                → {preview.tv}
              </p>
            )}
          </div>

          {/* Collision Policy */}
          <div>
            <label className="block text-xs font-semibold text-gray-400 mb-1.5 uppercase tracking-wider">When Destination Exists</label>
            <div className="grid grid-cols-3 gap-2">
              {(["FAIL", "SKIP", "RENAME"] as CollisionPolicy[]).map((p) => (
                <button
                  type="button"
                  key={p}
                  onClick={() => setForm((f) => ({ ...f, collision_policy: p }))}
                  className={`py-2 rounded-lg border text-xs font-semibold transition-all ${
                    form.collision_policy === p
                      ? "bg-indigo-900/50 border-indigo-500 text-indigo-300"
                      : "bg-[#161822] border-[#2a2d44] text-gray-500 hover:border-gray-500"
                  }`}
                >
                  {p}
                </button>
              ))}
            </div>
            <p className="mt-1.5 text-[11px] text-gray-600">
              {form.collision_policy === "FAIL" && "Mark as conflict — file will be excluded from the plan."}
              {form.collision_policy === "SKIP" && "Skip silently — source file remains untouched."}
              {form.collision_policy === "RENAME" && "Auto-rename: file (2), file (3), etc."}
            </p>
          </div>

          {error && (
            <div className="p-3 rounded-lg bg-red-950/40 border border-red-700/50 text-red-400 text-xs">
              {error}
            </div>
          )}

          <div className="flex gap-3 pt-2">
            <button
              type="button"
              onClick={onClose}
              className="flex-1 py-2.5 rounded-xl bg-white/5 border border-white/10 text-gray-400 text-sm font-medium hover:bg-white/10 transition-all"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={creating}
              className="flex-1 py-2.5 rounded-xl bg-gradient-to-r from-indigo-600 to-indigo-700 text-white text-sm font-semibold hover:from-indigo-500 hover:to-indigo-600 transition-all disabled:opacity-50 disabled:cursor-not-allowed flex items-center justify-center gap-2"
            >
              {creating ? (
                <><Loader2 className="w-4 h-4 animate-spin" /> Generating...</>
              ) : (
                <><FolderSync className="w-4 h-4" /> Generate Plan</>
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

export default function OrganizePage() {
  const [data, setData] = useState<PlanListResponse>({ plans: [], total: 0 });
  const [loading, setLoading] = useState(true);
  const [showCreate, setShowCreate] = useState(false);

  const fetchPlans = useCallback(async () => {
    try {
      const resp = await fetch(`${API_BASE}/api/organization/plans?limit=50`);
      const d = await resp.json();
      setData(d);
    } catch {}
    setLoading(false);
  }, []);

  useEffect(() => {
    fetchPlans();
    const iv = setInterval(fetchPlans, 10000);
    return () => clearInterval(iv);
  }, [fetchPlans]);

  return (
    <div className="min-h-screen bg-[#090A0E] text-white">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-10">
        {/* Header */}
        <div className="flex items-start justify-between mb-8">
          <div>
            <div className="flex items-center gap-3 mb-2">
              <div className="w-10 h-10 rounded-xl bg-indigo-900/50 border border-indigo-700/50 flex items-center justify-center">
                <FolderSync className="w-5 h-5 text-indigo-400" />
              </div>
              <div>
                <h1 className="text-2xl font-bold text-white">Organization Center</h1>
                <p className="text-gray-500 text-sm">Safe, reviewed media organization with full rollback support</p>
              </div>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <Link
              href="/organize/history"
              className="flex items-center gap-2 px-3 py-2 rounded-lg bg-[#161822] border border-[#2a2d44] text-gray-400 text-sm hover:text-white hover:border-gray-500 transition-all"
            >
              <History className="w-4 h-4" />
              History
            </Link>
            <Link
              href="/organize/settings"
              className="flex items-center gap-2 px-3 py-2 rounded-lg bg-[#161822] border border-[#2a2d44] text-gray-400 text-sm hover:text-white hover:border-gray-500 transition-all"
            >
              <Settings className="w-4 h-4" />
              Settings
            </Link>
            <button
              onClick={() => setShowCreate(true)}
              className="flex items-center gap-2 px-4 py-2 rounded-lg bg-gradient-to-r from-indigo-600 to-indigo-700 text-white text-sm font-semibold hover:from-indigo-500 hover:to-indigo-600 transition-all shadow-lg shadow-indigo-900/30"
            >
              <Plus className="w-4 h-4" />
              New Plan
            </button>
          </div>
        </div>

        {/* Safety banner */}
        <div className="mb-6 p-4 rounded-xl bg-amber-950/20 border border-amber-800/30 flex items-start gap-3">
          <AlertTriangle className="w-5 h-5 text-amber-500 flex-shrink-0 mt-0.5" />
          <div>
            <p className="text-amber-400 text-sm font-semibold">Safety First</p>
            <p className="text-amber-200/60 text-xs mt-0.5">
              No files are moved without your explicit confirmation. Every plan must be reviewed before execution. All operations are reversible.
            </p>
          </div>
        </div>

        {/* Plans Grid */}
        {loading ? (
          <div className="flex items-center justify-center h-64">
            <Loader2 className="w-8 h-8 text-indigo-500 animate-spin" />
          </div>
        ) : data.plans.length === 0 ? (
          <div className="flex flex-col items-center justify-center h-64 text-center">
            <FolderSync className="w-12 h-12 text-gray-700 mb-4" />
            <p className="text-gray-400 font-medium">No organization plans yet</p>
            <p className="text-gray-600 text-sm mt-1">
              Create a plan to organize your approved media files
            </p>
            <button
              onClick={() => setShowCreate(true)}
              className="mt-4 flex items-center gap-2 px-4 py-2 rounded-lg bg-indigo-900/50 border border-indigo-700/50 text-indigo-300 text-sm hover:bg-indigo-800/50 transition-all"
            >
              <Plus className="w-4 h-4" />
              Create First Plan
            </button>
          </div>
        ) : (
          <>
            <div className="flex items-center justify-between mb-4">
              <p className="text-sm text-gray-500">{data.total} plan{data.total !== 1 ? "s" : ""}</p>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
              {data.plans.map((plan) => (
                <PlanCard key={plan.id} plan={plan} onDelete={fetchPlans} />
              ))}
            </div>
          </>
        )}
      </div>

      {showCreate && (
        <CreatePlanModal
          onClose={() => setShowCreate(false)}
          onCreated={fetchPlans}
        />
      )}
    </div>
  );
}
