export interface HealthResponse {
  status: string;
  version: string;
  environment: string;
}

export interface ComponentStatus {
  status: string;
  message?: string;
  details?: Record<string, any>;
}

export interface SystemStatusResponse {
  status: string;
  version: string;
  environment: string;
  database: ComponentStatus;
  redis: ComponentStatus;
  ffmpeg: ComponentStatus;
  ai_provider: ComponentStatus;
  metadata_provider: ComponentStatus;
  job_engine: ComponentStatus;
  storage?: ComponentStatus;
}

export interface MetadataStatusResponse {
  provider: string;
  is_available: boolean;
  status: string;
  cache_hit_rate_pct: number;
  total_requests: number;
  cache_hits: number;
  cache_misses: number;
  provider_errors: number;
  rate_limited_count: number;
  last_request_at?: string;
}

export interface MovieMetadata {
  id: number;
  title: string;
  original_title?: string;
  overview?: string;
  release_date?: string;
  year?: number;
  runtime_minutes?: number;
  vote_average?: number;
  poster_path?: string;
  backdrop_path?: string;
  genres: string[];
  cast: string[];
  directors: string[];
}

export interface EpisodeMetadata {
  id: number;
  episode_number: number;
  season_number: number;
  title: string;
  overview?: string;
  still_path?: string;
  air_date?: string;
  vote_average?: number;
  runtime_minutes?: number;
}

export interface SeasonMetadata {
  id: number;
  season_number: number;
  title?: string;
  overview?: string;
  poster_path?: string;
  episodes: EpisodeMetadata[];
}

export interface SeriesMetadata {
  id: number;
  title: string;
  original_title?: string;
  overview?: string;
  first_air_date?: string;
  year?: number;
  vote_average?: number;
  poster_path?: string;
  backdrop_path?: string;
  genres: string[];
  cast: string[];
  seasons: SeasonMetadata[];
}

export interface MediaRoot {
  id: number;
  name: string;
  path: string;
  is_active: boolean;
  last_scanned_at?: string;
  last_scan_id?: string;
  file_count: number;
  total_size_bytes: number;
  created_at: string;
  updated_at: string;
}

export interface MediaRootListResponse {
  roots: MediaRoot[];
  total: number;
}

export interface ScanJob {
  scan_id: string;
  media_root_id: number;
  status: "PENDING" | "RUNNING" | "COMPLETED" | "FAILED" | "CANCELLED";
  total_files: number;
  processed_files: number;
  new_files: number;
  unchanged_files: number;
  modified_files: number;
  missing_files: number;
  failed_files: number;
  current_file?: string;
  error_message?: string;
  started_at?: string;
  completed_at?: string;
  created_at: string;
}

export interface ScanListResponse {
  scans: ScanJob[];
  total: number;
}

export interface ScanProgressEvent {
  type: "scan.started" | "scan.progress" | "scan.completed" | "scan.failed" | "scan.cancelled" | "ping";
  processed?: number;
  total?: number;
  percentage?: number;
  current_file?: string;
  new?: number;
  unchanged?: number;
  modified?: number;
  missing?: number;
  failed?: number;
  message?: string;
  summary?: Record<string, any>;
}

export interface Candidate {
  tmdb_id?: number;
  title: string;
  media_type: string;
  season?: number;
  episode?: number;
  year?: number;
  overview?: string;
  poster_path?: string;
  backdrop_path?: string;
  score: number;
  evidence: string[];
  warnings: string[];
}

export interface ParsedMedia {
  raw_filename: string;
  media_type: string;
  title: string;
  normalized_title: string;
  year?: number;
  season?: number;
  episode?: number;
  episode_end?: number;
  is_multi_episode: boolean;
  part?: number;
  resolution?: string;
  quality?: string;
  video_codec?: string;
  audio_codec?: string;
  source?: string;
  release_group?: string;
  parser_confidence: number;
  parser_flags: string[];
}

export interface IdentificationResult {
  id: number;
  media_file_id: number;
  media_type: string;
  title: string;
  year?: number;
  season?: number;
  episode?: number;
  tmdb_id?: number;
  confidence: number;
  evidence: string[];
  method: string;
  is_accepted: boolean;
  is_reviewed: boolean;
  candidates: Candidate[];
  created_at: string;
}

export interface MediaFile {
  id: number;
  media_root_id: number;
  filename: string;
  file_path: string;
  relative_path: string;
  extension: string;
  file_size: number;
  modified_at: number;
  fingerprint: string;
  scan_status: "UNSCANNED" | "SCANNED" | "NEW" | "UNCHANGED" | "MODIFIED" | "MISSING" | "IDENTIFIED" | "NEEDS_REVIEW" | "FAILED";
  probe_status: "PENDING" | "SUCCESS" | "UNAVAILABLE" | "FAILED";
  probe_error?: string;
  
  duration?: number;
  width?: number;
  height?: number;
  video_codec?: string;
  audio_codec?: string;
  container?: string;
  bitrate?: number;
  frame_rate?: number;
  audio_channels?: number;
  audio_language?: string;
  has_subtitles: boolean;
  subtitle_languages?: string[];
  created_at: string;
}

export interface MediaFileListResponse {
  items: MediaFile[];
  total: number;
  page: number;
  limit: number;
  total_pages: number;
}

export interface EvidenceItem {
  type: "FILENAME" | "METADATA" | "SUBTITLE" | "TRANSCRIPT" | "VISION" | "LLM" | "RUNTIME" | "TECHNICAL";
  source: string;
  value: string;
  confidence: number;
  timestamp?: number;
  candidate_id?: string;
  details?: Record<string, any>;
}

export interface IntelligenceResult {
  media_file_id: number;
  pipeline_version: number;
  provider: string;
  model: string;
  status: "IDENTIFIED" | "NEEDS_REVIEW";
  deterministic_confidence: number;
  ai_confidence?: number;
  final_confidence: number;
  selected_candidate?: {
    candidate_id?: string;
    title: string;
    media_type: string;
    season?: number;
    episode?: number;
    year?: number;
    tmdb_id?: number;
    score: number;
  };
  evidence: EvidenceItem[];
  warnings: string[];
  stages_executed: string[];
  skipped_ai: boolean;
  estimated_cost_usd: number;
  duration_ms: number;
}

export interface AIStatusSummary {
  provider: string;
  status: string;
  total_analyses: number;
  successful_count: number;
  failed_count: number;
  estimated_cost_usd: number;
  cache_hit_rate_pct: number;
  active_jobs: number;
  pipeline_version: number;
}

export interface AIJobResponse {
  job_id: string;
  media_file_id?: number;
  status: string;
  total_files?: number;
  message?: string;
}

export type ReviewStatus = "NEEDS_REVIEW" | "APPROVED" | "REJECTED" | "DEFERRED";
export type ReviewPriority = "HIGH" | "MEDIUM" | "LOW";
export type DecisionType = "ACCEPT" | "OVERRIDE" | "REJECT" | "DEFER";

export interface ReviewItemSummary {
  id: number;
  media_file_id: number;
  filename: string;
  relative_path: string;
  file_size: number;
  duration?: number;
  video_codec?: string;
  status: ReviewStatus;
  priority: ReviewPriority;
  confidence: number;
  has_conflicts: boolean;
  suggested_candidate?: {
    candidate_id?: string;
    title: string;
    media_type: string;
    season?: number;
    episode?: number;
    year?: number;
    tmdb_id?: number;
    poster_path?: string;
    backdrop_path?: string;
    overview?: string;
    score: number;
  };
  candidate_count: number;
  defer_count: number;
  version: number;
  created_at: string;
  updated_at?: string;
}

export interface ReviewItemDetail {
  id: number;
  media_file_id: number;
  filename: string;
  file_path: string;
  relative_path: string;
  file_size: number;
  duration?: number;
  width?: number;
  height?: number;
  video_codec?: string;
  audio_codec?: string;
  container?: string;
  has_subtitles: boolean;

  status: ReviewStatus;
  priority: ReviewPriority;
  confidence: number;
  has_conflicts: boolean;
  conflict_details?: {
    conflicts: Array<{
      type: string;
      severity: string;
      message: string;
      details?: Record<string, any>;
    }>;
    count: number;
  };

  suggested_candidate?: {
    candidate_id?: string;
    title: string;
    media_type: string;
    season?: number;
    episode?: number;
    year?: number;
    tmdb_id?: number;
    poster_path?: string;
    backdrop_path?: string;
    overview?: string;
    score: number;
  };
  candidates: Array<{
    id?: string;
    candidate_id?: string;
    title: string;
    media_type: string;
    season?: number;
    episode?: number;
    year?: number;
    tmdb_id?: number;
    poster_path?: string;
    backdrop_path?: string;
    overview?: string;
    score: number;
    runtime_minutes?: number;
  }>;
  evidence: EvidenceItem[];

  defer_count: number;
  last_deferred_at?: string;
  version: number;
  created_at: string;
  updated_at?: string;
}

export interface ReviewQueueListResponse {
  items: ReviewItemSummary[];
  total: number;
  page: number;
  limit: number;
  total_pages: number;
}

export interface ReviewDecision {
  id: number;
  review_item_id: number;
  media_file_id: number;
  previous_status: string;
  new_status: string;
  decision: DecisionType;
  previous_candidate?: Record<string, any>;
  selected_candidate?: Record<string, any>;
  reason?: string;
  notes?: string;
  reviewed_by: string;
  pipeline_version: number;
  created_at: string;
}

export interface ReviewHistoryResponse {
  review_item_id: number;
  history: ReviewDecision[];
}

export interface ReviewStats {
  total_reviewed: number;
  needs_review_count: number;
  high_risk_count: number;
  approved_count: number;
  rejected_count: number;
  deferred_count: number;
  avg_confidence_before: number;
  avg_confidence_after: number;
  ai_agreement_rate_pct: number;
  human_correction_rate_pct: number;
}

// =====================================================================
// Phase 7: Organization Types
// =====================================================================

export type OrganizationPlanStatus =
  | "NOT_READY"
  | "READY_TO_ORGANIZE"
  | "PLAN_GENERATED"
  | "AWAITING_CONFIRMATION"
  | "EXECUTING"
  | "PARTIALLY_COMPLETED"
  | "ORGANIZED"
  | "FAILED"
  | "CANCELLED"
  | "ROLLED_BACK";

export type PlanItemStatus =
  | "PENDING"
  | "READY"
  | "CONFLICT"
  | "WARNING"
  | "SKIPPED"
  | "COMPLETED"
  | "FAILED"
  | "ROLLED_BACK";

export type PlanItemAction = "MOVE" | "RENAME" | "SKIP";

export type ConflictType =
  | "DESTINATION_EXISTS"
  | "DUPLICATE_DESTINATION"
  | "SOURCE_MISSING"
  | "SOURCE_CHANGED"
  | "FINGERPRINT_MISMATCH"
  | "SECURITY_VIOLATION"
  | "DUPLICATE_FINGERPRINT"
  | "TEMPLATE_RENDER_ERROR";

export type CollisionPolicy = "FAIL" | "SKIP" | "RENAME";

export type OrgOperationStatus =
  | "PENDING"
  | "RUNNING"
  | "COMPLETED"
  | "FAILED"
  | "ROLLED_BACK"
  | "SKIPPED"
  | "ROLLBACK_BLOCKED";

export interface OrganizationPlan {
  id: number;
  media_root_id?: number;
  organization_root: string;
  movie_template: string;
  tv_template: string;
  collision_policy: CollisionPolicy;
  status: OrganizationPlanStatus;
  total_files: number;
  total_size_bytes: number;
  ready_count: number;
  conflict_count: number;
  warning_count: number;
  skipped_count: number;
  completed_count: number;
  failed_count: number;
  created_by: string;
  cancel_requested: boolean;
  created_at?: string;
  confirmed_at?: string;
  started_at?: string;
  completed_at?: string;
  cancelled_at?: string;
}

export interface OrganizationPlanItem {
  id: number;
  plan_id: number;
  media_file_id: number;
  source_path: string;
  destination_path: string;
  action: PlanItemAction;
  status: PlanItemStatus;
  conflict_type?: ConflictType;
  conflict_message?: string;
  warning_message?: string;
  source_fingerprint?: string;
  source_size_bytes?: number;
  media_title?: string;
  media_type?: string;
  media_year?: number;
  media_season?: number;
  media_episode?: number;
  media_episode_title?: string;
  validation_checks?: Record<string, boolean>;
  created_at?: string;
}

export interface OrganizationPlanDetail extends OrganizationPlan {
  items: OrganizationPlanItem[];
}

export interface OrgOperation {
  id: number;
  plan_id: number;
  plan_item_id: number;
  media_file_id: number;
  source_path: string;
  destination_path: string;
  action: string;
  status: OrgOperationStatus;
  source_fingerprint?: string;
  destination_fingerprint?: string;
  copy_verified: boolean;
  is_cross_filesystem: boolean;
  error_message?: string;
  rollback_blocked_reason?: string;
  started_at?: string;
  completed_at?: string;
  rolled_back_at?: string;
  created_at?: string;
}

export interface CreatePlanRequest {
  media_root_id: number;
  organization_root: string;
  movie_template: string;
  tv_template: string;
  collision_policy: CollisionPolicy;
}

export interface ExecutePlanRequest {
  dry_run: boolean;
  confirmed: boolean;
}

export interface ExecutionSummary {
  plan_id: number;
  dry_run: boolean;
  total: number;
  completed: number;
  failed: number;
  skipped: number;
  cancelled: boolean;
  status: string;
}

export interface RollbackSummary {
  plan_id: number;
  total_operations: number;
  succeeded: number;
  failed: number;
  blocked: number;
  blocked_reasons: string[];
  new_plan_status: string;
}

export interface TemplatePreviewResponse {
  movie_preview: string;
  tv_preview: string;
  movie_template_valid: boolean;
  tv_template_valid: boolean;
  movie_template_error?: string;
  tv_template_error?: string;
}

export interface PlanListResponse {
  plans: OrganizationPlan[];
  total: number;
}

// =====================================================================
// Phase 8: Netflix-Style Media Library & Discovery Types
// =====================================================================

export interface GenreBadge {
  id: number;
  name: string;
}

export interface MediaTechnicalInfo {
  duration?: number;
  width?: number;
  height?: number;
  resolution_label?: string;
  video_codec?: string;
  audio_codec?: string;
  container?: string;
  bitrate?: number;
  frame_rate?: number;
  audio_channels?: number;
  audio_language?: string;
  has_subtitles: boolean;
  subtitle_languages?: string[];
  file_size?: number;
  file_path?: string;
}

export interface NexoIntelligenceInfo {
  confidence: number;
  method: string;
  is_accepted: boolean;
  is_reviewed: boolean;
  evidence: string[];
  confidence_label: string;
}

export interface MovieBrowseItem {
  id: number;
  media_file_id?: number;
  title: string;
  original_title?: string;
  year?: number;
  poster_path?: string;
  backdrop_path?: string;
  vote_average?: number;
  runtime_minutes?: number;
  is_watched: boolean;
  last_position_seconds: number;
  progress_percent: number;
  resolution?: string;
  genres: GenreBadge[];
  created_at: string;
}

export interface MovieDetail {
  id: number;
  media_file_id?: number;
  tmdb_id?: number;
  title: string;
  original_title?: string;
  year?: number;
  overview?: string;
  poster_path?: string;
  backdrop_path?: string;
  vote_average?: number;
  runtime_minutes?: number;
  release_date?: string;
  is_watched: boolean;
  last_position_seconds: number;
  progress_percent: number;
  last_watched_at?: string;
  genres: GenreBadge[];
  cast: string[];
  directors: string[];
  technical_info?: MediaTechnicalInfo;
  intelligence?: NexoIntelligenceInfo;
  created_at: string;
}

export interface SeriesBrowseItem {
  id: number;
  title: string;
  original_title?: string;
  year?: number;
  poster_path?: string;
  backdrop_path?: string;
  vote_average?: number;
  season_count: number;
  total_episodes: number;
  is_watched: boolean;
  watched_episode_count: number;
  genres: GenreBadge[];
  created_at: string;
}

export interface EpisodeItem {
  id: number;
  season_id: number;
  season_number: number;
  episode_number: number;
  title: string;
  overview?: string;
  still_path?: string;
  air_date?: string;
  runtime_minutes?: number;
  vote_average?: number;
  is_watched: boolean;
  last_position_seconds: number;
  progress_percent: number;
  last_watched_at?: string;
  media_file_id?: number;
  technical_info?: MediaTechnicalInfo;
}

export interface SeasonDetail {
  id: number;
  series_id: number;
  season_number: number;
  title?: string;
  overview?: string;
  poster_path?: string;
  air_date?: string;
  episode_count: number;
  episodes: EpisodeItem[];
}

export interface SeriesDetail {
  id: number;
  tmdb_id?: number;
  title: string;
  original_title?: string;
  year?: number;
  overview?: string;
  poster_path?: string;
  backdrop_path?: string;
  vote_average?: number;
  first_air_date?: string;
  genres: GenreBadge[];
  cast: string[];
  season_count: number;
  total_episodes: number;
  watched_episodes: number;
  seasons: SeasonDetail[];
  intelligence?: NexoIntelligenceInfo;
  created_at: string;
}

export interface PaginatedMovies {
  items: MovieBrowseItem[];
  total: number;
  page: number;
  limit: number;
  total_pages: number;
}

export interface PaginatedSeries {
  items: SeriesBrowseItem[];
  total: number;
  page: number;
  limit: number;
  total_pages: number;
}

export interface ContinueWatchingItem {
  id: number;
  entity_type: "MOVIE" | "EPISODE";
  title: string;
  subtitle?: string;
  poster_path?: string;
  backdrop_path?: string;
  position_seconds: number;
  duration_seconds: number;
  progress_percent: number;
  last_watched_at?: string;
  movie_id?: number;
  series_id?: number;
  season_number?: number;
  episode_number?: number;
}

export interface RecentlyWatchedItem {
  id: number;
  entity_type: "MOVIE" | "EPISODE";
  title: string;
  subtitle?: string;
  poster_path?: string;
  backdrop_path?: string;
  watched_at: string;
  completed: boolean;
  movie_id?: number;
  series_id?: number;
  season_number?: number;
  episode_number?: number;
}

export interface SearchResponse {
  query: string;
  movies: MovieBrowseItem[];
  series: SeriesBrowseItem[];
  episodes: EpisodeItem[];
  total_results: number;
}

export interface HomeHero {
  id: number;
  entity_type: "MOVIE" | "SERIES";
  title: string;
  original_title?: string;
  year?: number;
  backdrop_path?: string;
  poster_path?: string;
  vote_average?: number;
  runtime_minutes?: number;
  season_count?: number;
  genres: string[];
  overview?: string;
  is_watched: boolean;
  progress_percent: number;
}

export interface HomeResponse {
  hero?: HomeHero;
  continue_watching: ContinueWatchingItem[];
  recently_watched: RecentlyWatchedItem[];
  recently_added_movies: MovieBrowseItem[];
  recently_added_series: SeriesBrowseItem[];
  popular_movies: MovieBrowseItem[];
  popular_series: SeriesBrowseItem[];
  needs_review_count: number;
}

export interface WatchStateResponse {
  entity_type: string;
  entity_id: number;
  is_watched: boolean;
  last_position_seconds: number;
  last_watched_at?: string;
  completed: boolean;
}

