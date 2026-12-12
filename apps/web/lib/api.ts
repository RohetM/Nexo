import { 
  HealthResponse, 
  SystemStatusResponse, 
  MediaRoot, 
  MediaRootListResponse, 
  ScanJob, 
  ScanListResponse, 
  MediaFile, 
  MediaFileListResponse,
  IdentificationResult,
  ParsedMedia,
  AIStatusSummary,
  AIJobResponse,
  IntelligenceResult,
} from "@/types";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "";

// Health & System
export async function fetchHealth(): Promise<HealthResponse> {
  const res = await fetch(`${API_BASE}/api/health`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Failed to fetch health: ${res.statusText}`);
  return res.json();
}

export async function fetchSystemStatus(): Promise<SystemStatusResponse> {
  const res = await fetch(`${API_BASE}/api/system/status`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Failed to fetch system status: ${res.statusText}`);
  return res.json();
}

// Media Roots
export async function fetchMediaRoots(): Promise<MediaRootListResponse> {
  const res = await fetch(`${API_BASE}/api/library/roots`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Failed to fetch media roots: ${res.statusText}`);
  return res.json();
}

export async function createMediaRoot(name: string, path: string): Promise<MediaRoot> {
  const res = await fetch(`${API_BASE}/api/library/roots`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name, path }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "Failed to register media root");
  }
  return res.json();
}

export async function deleteMediaRoot(id: number): Promise<void> {
  const res = await fetch(`${API_BASE}/api/library/roots/${id}`, {
    method: "DELETE",
  });
  if (!res.ok) {
    throw new Error(`Failed to delete media root: ${res.statusText}`);
  }
}

// Scans
export async function startScan(media_root_id: number): Promise<ScanJob> {
  const res = await fetch(`${API_BASE}/api/scans`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ media_root_id }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "Failed to start scan");
  }
  return res.json();
}

export async function fetchScans(): Promise<ScanListResponse> {
  const res = await fetch(`${API_BASE}/api/scans`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Failed to fetch scans: ${res.statusText}`);
  return res.json();
}

export async function fetchScan(scan_id: string): Promise<ScanJob> {
  const res = await fetch(`${API_BASE}/api/scans/${scan_id}`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Failed to fetch scan details: ${res.statusText}`);
  return res.json();
}

export async function cancelScan(scan_id: string): Promise<ScanJob> {
  const res = await fetch(`${API_BASE}/api/scans/${scan_id}/cancel`, {
    method: "POST",
  });
  if (!res.ok) throw new Error(`Failed to cancel scan: ${res.statusText}`);
  return res.json();
}

// Media Files
export async function fetchMediaFiles(params?: {
  media_root_id?: number;
  status?: string;
  probe_status?: string;
  page?: number;
  limit?: number;
}): Promise<MediaFileListResponse> {
  const searchParams = new URLSearchParams();
  if (params?.media_root_id) searchParams.set("media_root_id", params.media_root_id.toString());
  if (params?.status && params.status !== "ALL") searchParams.set("status", params.status);
  if (params?.probe_status && params.probe_status !== "ALL") searchParams.set("probe_status", params.probe_status);
  if (params?.page) searchParams.set("page", params.page.toString());
  if (params?.limit) searchParams.set("limit", params.limit.toString());

  const res = await fetch(`${API_BASE}/api/media?${searchParams.toString()}`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Failed to fetch media files: ${res.statusText}`);
  return res.json();
}

export async function fetchMediaFile(id: number): Promise<MediaFile> {
  const res = await fetch(`${API_BASE}/api/media/${id}`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Failed to fetch media file: ${res.statusText}`);
  return res.json();
}

// Identification
export async function parseFilenamePreview(filename: string): Promise<ParsedMedia> {
  const res = await fetch(`${API_BASE}/api/identification/parse?filename=${encodeURIComponent(filename)}`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Failed to parse filename: ${res.statusText}`);
  return res.json();
}

export async function identifyMediaFile(media_file_id: number): Promise<IdentificationResult> {
  const res = await fetch(`${API_BASE}/api/identification/${media_file_id}`, {
    method: "POST",
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "Failed to identify media file");
  }
  return res.json();
}

export async function fetchIdentificationResult(media_file_id: number): Promise<IdentificationResult> {
  const res = await fetch(`${API_BASE}/api/identification/${media_file_id}`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Failed to fetch identification result: ${res.statusText}`);
  return res.json();
}

export async function startBatchIdentification(params: {
  media_root_id?: number;
  media_file_ids?: number[];
}): Promise<{ job_id: string; status: string; total_files: number }> {
  const res = await fetch(`${API_BASE}/api/identification/batch`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(params),
  });
  if (!res.ok) throw new Error(`Failed to start batch identification: ${res.statusText}`);
  return res.json();
}

// Metadata
export async function fetchMetadataStatus(): Promise<any> {
  const res = await fetch(`${API_BASE}/api/metadata/status`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Failed to fetch metadata status: ${res.statusText}`);
  return res.json();
}

// AI Intelligence Subsystem
export async function fetchAIStatus(): Promise<AIStatusSummary> {
  const res = await fetch(`${API_BASE}/api/intelligence/status`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Failed to fetch AI status: ${res.statusText}`);
  return res.json();
}

export async function startAIAnalysis(mediaFileId: number, forceAI: boolean = false): Promise<AIJobResponse> {
  const res = await fetch(`${API_BASE}/api/intelligence/${mediaFileId}?force_ai=${forceAI}`, {
    method: "POST",
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "Failed to start AI analysis");
  }
  return res.json();
}

export async function fetchAIResult(mediaFileId: number): Promise<IntelligenceResult> {
  const res = await fetch(`${API_BASE}/api/intelligence/${mediaFileId}`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Failed to fetch AI result: ${res.statusText}`);
  return res.json();
}

export async function startBatchAI(params: {
  media_root_id?: number;
  media_file_ids?: number[];
  force_all?: boolean;
}): Promise<AIJobResponse> {
  const res = await fetch(`${API_BASE}/api/intelligence/batch`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(params),
  });
  if (!res.ok) throw new Error(`Failed to start batch AI analysis: ${res.statusText}`);
  return res.json();
}

export function getAIJobEventsUrl(jobId: string): string {
  return `${API_BASE}/api/intelligence/jobs/${jobId}/events`;
}

export async function fetchMovieDetails(movieId: number): Promise<any> {
  const res = await fetch(`${API_BASE}/api/metadata/movies/${movieId}`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Failed to fetch movie details: ${res.statusText}`);
  return res.json();
}

export async function fetchSeriesDetails(seriesId: number): Promise<any> {
  const res = await fetch(`${API_BASE}/api/metadata/series/${seriesId}`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Failed to fetch series details: ${res.statusText}`);
  return res.json();
}

export async function fetchEpisodeDetails(seriesId: number, seasonNumber: number, episodeNumber: number): Promise<any> {
  const res = await fetch(`${API_BASE}/api/metadata/series/${seriesId}/seasons/${seasonNumber}/episodes/${episodeNumber}`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Failed to fetch episode details: ${res.statusText}`);
  return res.json();
}

export async function searchMetadata(query: string, type: "movie" | "series" | "all" = "all"): Promise<any> {
  const res = await fetch(`${API_BASE}/api/metadata/search?q=${encodeURIComponent(query)}&type=${type}`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Failed to search metadata: ${res.statusText}`);
  return res.json();
}

// Human Review Subsystem
export async function fetchReviews(params?: {
  status?: string;
  priority?: string;
  min_confidence?: number;
  max_confidence?: number;
  has_conflicts?: boolean;
  media_root_id?: number;
  search?: string;
  sort_by?: string;
  page?: number;
  limit?: number;
}): Promise<any> {
  const searchParams = new URLSearchParams();
  if (params?.status && params.status !== "ALL") searchParams.set("status", params.status);
  if (params?.priority && params.priority !== "ALL") searchParams.set("priority", params.priority);
  if (params?.min_confidence !== undefined) searchParams.set("min_confidence", params.min_confidence.toString());
  if (params?.max_confidence !== undefined) searchParams.set("max_confidence", params.max_confidence.toString());
  if (params?.has_conflicts !== undefined) searchParams.set("has_conflicts", params.has_conflicts.toString());
  if (params?.media_root_id) searchParams.set("media_root_id", params.media_root_id.toString());
  if (params?.search) searchParams.set("search", params.search);
  if (params?.sort_by) searchParams.set("sort_by", params.sort_by);
  if (params?.page) searchParams.set("page", params.page.toString());
  if (params?.limit) searchParams.set("limit", params.limit.toString());

  const res = await fetch(`${API_BASE}/api/reviews?${searchParams.toString()}`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Failed to fetch reviews: ${res.statusText}`);
  return res.json();
}

export async function fetchReviewStats(): Promise<any> {
  const res = await fetch(`${API_BASE}/api/reviews/stats`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Failed to fetch review stats: ${res.statusText}`);
  return res.json();
}

export async function fetchReviewDetail(id: number): Promise<any> {
  const res = await fetch(`${API_BASE}/api/reviews/${id}`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Failed to fetch review detail: ${res.statusText}`);
  return res.json();
}

export async function acceptReview(id: number, expectedVersion?: number, notes?: string): Promise<any> {
  const res = await fetch(`${API_BASE}/api/reviews/${id}/accept`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ expected_version: expectedVersion, notes }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "Failed to accept review");
  }
  return res.json();
}

export async function overrideReview(
  id: number,
  params: {
    candidate_id?: string;
    candidate_data?: Record<string, any>;
    expected_version?: number;
    reason?: string;
    notes?: string;
  }
): Promise<any> {
  const res = await fetch(`${API_BASE}/api/reviews/${id}/override`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(params),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "Failed to override review");
  }
  return res.json();
}

export async function rejectReview(id: number, expectedVersion?: number, reason?: string, notes?: string): Promise<any> {
  const res = await fetch(`${API_BASE}/api/reviews/${id}/reject`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ expected_version: expectedVersion, reason, notes }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "Failed to reject review");
  }
  return res.json();
}

export async function deferReview(id: number, expectedVersion?: number, notes?: string): Promise<any> {
  const res = await fetch(`${API_BASE}/api/reviews/${id}/defer`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ expected_version: expectedVersion, notes }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "Failed to defer review");
  }
  return res.json();
}

export async function bulkAcceptReviews(reviewIds: number[], notes?: string): Promise<any> {
  const res = await fetch(`${API_BASE}/api/reviews/bulk/accept`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ review_ids: reviewIds, notes }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "Bulk accept failed");
  }
  return res.json();
}

export async function bulkDeferReviews(reviewIds: number[]): Promise<any> {
  const res = await fetch(`${API_BASE}/api/reviews/bulk/defer`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ review_ids: reviewIds }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "Bulk defer failed");
  }
  return res.json();
}

export async function fetchReviewHistory(id: number): Promise<any> {
  const res = await fetch(`${API_BASE}/api/reviews/${id}/history`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Failed to fetch review history: ${res.statusText}`);
  return res.json();
}

