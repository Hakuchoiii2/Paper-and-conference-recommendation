export type FacetKey = 'problem' | 'task' | 'method' | 'dataset' | 'contribution';
export type TargetFacet = 'overall' | FacetKey;

export type AnalysisMode = 'live' | 'precomputed';

export type AnalysisSource = 'live' | 'cache' | 'precomputed';

export type JobStatusType =
  | 'queued'
  | 'running'
  | 'completed'
  | 'failed';

export type JobStage =
  | 'queued'
  | 'loading_model'
  | 'extracting'
  | 'verifying_evidence'
  | 'extraction_complete'
  | 'ranking'
  | 'completed'
  | 'failed';

export interface HealthResponse {
  status: 'ok' | 'degraded';
  api_version: string;
  mode: string;
  session_id: string;
}

export interface ModelInfo {
  model_key: string;
  display_name: string;
  family: string;
  parameter_size: string;
  supported: boolean;
  precomputed_available: boolean;
  ranking_artifacts_ready: boolean;
  unavailable_reason?: string | null;
}

export interface RuntimeStatus {
  connected: boolean;
  loaded_model_key: string | null;
  intended_model_key: string | null;
  resident_models?: Record<string, number>;
  worker_busy: boolean;
  current_task: string | null;
  ranking_ready: boolean;
  device_summary?: string | null;
  last_error?: string | null;
  limits: {
    max_title_chars: number;
    max_abstract_chars: number;
    estimated_max_tokens: number;
  };
}

export interface LoadModelResponse {
  job_id: string;
  intended_model_key: string;
  status: JobStatusType;
}

export interface ExampleSummary {
  example_id: string;
  title: string;
  short_label: string;
  domain: string;
  available_models: string[];
}

export interface ExampleDetail extends ExampleSummary {
  abstract: string;
  default_model_key: string;
  precomputed_analyses: Record<string, string>; // model_key -> analysis_id
}

export interface EvidenceSpan {
  quote: string;
  source_field: 'title' | 'abstract';
  start_offset?: number | null;
  end_offset?: number | null;
  verified: boolean;
}

export interface FacetConcept {
  concept: string;
  evidences: EvidenceSpan[];
}

export type FacetStatus = 'ok' | 'empty' | 'not_analyzed' | 'error';

export interface FacetOutput {
  status: FacetStatus;
  items: FacetConcept[];
  error_message?: string | null;
}

export interface AnalysisTimings {
  model_load_ms?: number | null;
  extraction_ms?: number | null;
  ranking_ms?: number | null;
}

export interface AnalysisProvenance {
  model_key: string;
  model_display_name: string;
  source: AnalysisSource;
  prompt_version: string;
  adapter_version: string;
  session_id: string;
  created_at: string;
}

export interface AnalysisDetail {
  analysis_id: string;
  title: string;
  abstract: string;
  extraction_status: 'pending' | 'running' | 'completed' | 'failed';
  extraction_error?: string | null;
  paper_ranking_status: 'pending' | 'running' | 'completed' | 'unavailable' | 'failed';
  conference_ranking_status: 'pending' | 'running' | 'completed' | 'unavailable' | 'failed';
  facets: Record<FacetKey, FacetOutput>;
  provenance: AnalysisProvenance;
  timings: AnalysisTimings;
}

export type EmbeddingModel = 'tfidf' | 'bert-base' | 'specter2' | 'sbert-mpnet';
export type PaperRankingMethod = 'whole_text' | 'equal_facets' | 'weighted_facets' | 'bo4_hybrid';
export type ConferenceRankingMethod =
  | 'fulltext_softmax'
  | 'fulltext_prior_norm'
  | 'paper_first_equal'
  | 'paper_first_knn'
  | 'facet_first_top_m'
  | 'facet_first_venue_aligned'
  | 'adaptive_fusion';

export interface CreateAnalysisRequest {
  title: string;
  abstract: string;
  model_key: string;
  mode: AnalysisMode;
  embedding_model?: string;
  paper_ranking_method?: PaperRankingMethod;
  conference_ranking_method?: ConferenceRankingMethod;
  target_facet?: TargetFacet;
  use_kb_cache?: boolean;
  idempotency_key?: string;
}

export interface CreateAnalysisResponse {
  analysis_id: string;
  job_id: string;
  status: JobStatusType;
}

export interface RerankAnalysisRequest {
  embedding_model?: EmbeddingModel;
  paper_ranking_method?: PaperRankingMethod;
  conference_ranking_method?: ConferenceRankingMethod;
  target_facet?: TargetFacet;
  top_k?: number;
}

export interface RerankAnalysisResponse {
  analysis_id: string;
  embedding_model: EmbeddingModel;
  paper_ranking_method: PaperRankingMethod;
  conference_ranking_method: ConferenceRankingMethod;
  target_facet?: TargetFacet;
  ranking_ms: number;
  paper_rankings: PaperRankingResponse;
  conference_rankings: ConferenceRankingResponse;
}

export interface JobResponse {
  job_id: string;
  job_type: 'load_model' | 'analysis';
  status: JobStatusType;
  stage: JobStage;
  stage_label: string;
  analysis_id?: string | null;
  model_key?: string | null;
  error?: {
    code: string;
    message: string;
    retryable: boolean;
  } | null;
}

export interface PaperRecommendationItem {
  rank: number;
  paper_id: string;
  title: string;
  authors?: string[] | null;
  year?: number | null;
  venue?: string | null;
  total_score: number;
  score_unit: string;
  supporting_facets: FacetKey[];
}

export interface PaperRankingResponse {
  analysis_id: string;
  status: 'pending' | 'running' | 'completed' | 'unavailable' | 'failed';
  scorer_name: string;
  score_unit: string;
  scorer_note: string;
  target_facet?: TargetFacet;
  top_k: number;
  total_available: number;
  items: PaperRecommendationItem[];
  error_message?: string | null;
}

export interface ConferenceRecommendationItem {
  rank: number;
  conference_id: string;
  name: string;
  acronym: string;
  match_score: number;
  score_unit: string;
  prominent_facets: FacetKey[];
  historical_paper_count?: number | null;
}

export interface ConferenceRankingResponse {
  analysis_id: string;
  status: 'pending' | 'running' | 'completed' | 'unavailable' | 'failed';
  scorer_name: string;
  score_unit: string;
  disclaimer: string;
  top_k: number;
  total_available: number;
  items: ConferenceRecommendationItem[];
  error_message?: string | null;
}

export interface PaperDetail {
  paper_id: string;
  title: string;
  abstract: string;
  authors?: string[] | null;
  year?: number | null;
  venue?: string | null;
  doi?: string | null;
  url?: string | null;
  source?: string | null;
  in_corpus: boolean;
}

export interface FacetAlignmentBreakdown {
  facet: FacetKey;
  query_concepts: FacetConcept[];
  target_concepts: FacetConcept[];
  query_status: FacetStatus;
  target_status: FacetStatus;
  similarity_score: number | null;
  weight: number | null;
  contribution_score: number | null;
  note?: string | null;
}

export interface PaperExplanationResponse {
  analysis_id: string;
  paper_id: string;
  total_score: number;
  score_unit: string;
  scorer_name: string;
  formula_description: string;
  summary_explanation: string;
  facet_breakdowns: FacetAlignmentBreakdown[];
}

export interface ConferenceDetail {
  conference_id: string;
  name: string;
  acronym: string;
  url?: string | null;
  topic_profile_description: string;
  profile_built_from: string;
  historical_paper_count: number;
  year_range?: string | null;
  cutoff_note?: string | null;
  coverage_note?: string | null;
  sparse_profile_warning?: string | null;
}

export interface ConferenceFacetScore {
  facet: FacetKey;
  query_concepts: FacetConcept[];
  profile_keywords: string[];
  similarity_score: number | null;
  weight: number | null;
  contribution_score: number | null;
}

export interface ConferenceExplanationResponse {
  analysis_id: string;
  conference_id: string;
  match_score: number;
  score_unit: string;
  scorer_name: string;
  formula_description: string;
  disclaimer: string;
  summary_explanation: string;
  sparse_profile_warning?: string | null;
  facet_scores: ConferenceFacetScore[];
}

export interface RepresentativePaperItem {
  paper_id: string;
  in_corpus: boolean;
  title: string;
  year?: number | null;
  authors?: string[] | null;
  url?: string | null;
  abstract?: string | null;
  similarity_score?: number | null;
  supporting_facets: FacetKey[];
  evidences: EvidenceSpan[];
  selection_rule: string;
}

export interface RepresentativePapersResponse {
  analysis_id: string;
  conference_id: string;
  selection_rule: string;
  note: string;
  items: RepresentativePaperItem[];
}

// ============================================================================
// Shopee-style Explore Search & 5-Facet Mean-Vector User Profile Types
// ============================================================================
export type ExplorePaperSource = 'local' | 'cached' | 'openalex';

export interface ExplorePaperItem {
  paper_id: string;
  title: string;
  abstract: string;
  abstract_snippet: string;
  authors: string[];
  year?: number | null;
  venue?: string | null;
  url?: string | null;
  cited_by_count?: number | null;
  source: ExplorePaperSource;
  has_facets: boolean;
}

export interface ExploreSearchResponse {
  query: string;
  total: number;
  local_count: number;
  external_count: number;
  external_warning?: string | null;
  latency_ms: number;
  items: ExplorePaperItem[];
}

export interface ExploreSearchIntentResponse {
  query: string;
  target_facet: TargetFacet;
  confidence: number;
  reason: string;
  provider: string;
  model: string;
  source: 'llm_api' | 'cache' | 'fallback';
  rate_limited?: boolean;
  warning?: string | null;
  latency_ms: number;
}

export interface IntentProviderOption {
  id: string;
  label: string;
  model: string;
  configured: boolean;
}

export interface ExploreSearchIntentProvidersResponse {
  default_provider: string;
  active_chain: string[];
  prompt_file: string;
  providers: IntentProviderOption[];
}

export interface ExploreOpenPaperRequest {
  user_id: string;
  paper_id: string;
  title?: string;
  abstract?: string;
  authors?: string[];
  year?: number | null;
  venue?: string | null;
  url?: string | null;
  cited_by_count?: number | null;
  source?: ExplorePaperSource;
  add_to_profile?: boolean;
  use_llm?: boolean;
  method?: 'whole_text' | 'equal_facets' | 'weighted_facets';
  top_k?: number;
}

export interface ExploreRecommendationItem {
  rank: number;
  paper_id: string;
  title: string;
  abstract_snippet: string;
  authors: string[];
  year?: number | null;
  venue?: string | null;
  url?: string | null;
  source: ExplorePaperSource;
  total_score: number;
  per_facet_scores: Record<FacetKey, number>;
  supporting_facets: FacetKey[];
  facets: Record<FacetKey, string[]>;
}

export interface ExploreConferenceItem {
  rank: number;
  conference_id: string;
  acronym: string;
  canonical_name: string;
  match_score: number;
  vote_count: number;
  homepage_url?: string | null;
  supporting_facets: FacetKey[];
}

export interface ExploreOpenPaperResponse {
  paper: ExplorePaperItem;
  facets: Record<FacetKey, string[]>;
  facet_masks: Record<FacetKey, boolean>;
  extraction_source: string;
  added_to_profile: boolean;
  profile_count: number;
  latency_ms: number;
  related_papers: ExploreRecommendationItem[];
  related_conferences: ExploreConferenceItem[];
}

export interface ExploreProfileItem {
  paper_id: string;
  analysis_id?: string | null;
  title: string;
  year?: number | null;
  venue?: string | null;
  source: string;
  extraction_source: string;
  facets: Record<FacetKey, string[]>;
  created_at: string;
}

export interface ExploreProfileSyncRequest {
  user_id: string;
  analysis_id: string;
  paper_id?: string;
  title: string;
  abstract?: string;
  year?: number | null;
  venue?: string | null;
  source?: string;
  extraction_source?: string;
  facets: Record<FacetKey, string[]>;
}

export interface ExploreProfileResponse {
  user_id: string;
  paper_count: number;
  facet_coverage: Record<FacetKey, number>;
  top_concepts: Record<FacetKey, string[]>;
  items: ExploreProfileItem[];
}

export interface ExploreRecommendationsResponse {
  user_id: string;
  mode: 'personalized' | 'cold_start';
  embedding: string;
  method: string;
  profile_size: number;
  corpus_size: number;
  offset?: number;
  has_more?: boolean;
  latency_ms: number;
  items: ExploreRecommendationItem[];
}
