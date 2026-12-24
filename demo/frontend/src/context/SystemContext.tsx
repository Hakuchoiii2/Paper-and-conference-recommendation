import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import {
  apiClient,
  getDefaultBaseUrl,
  getStoredBaseUrl,
  setStoredBaseUrl,
} from '../services/api';
import type { ApiClient } from '../services/api/client';
import type {
  ConferenceRankingMethod,
  FacetKey,
  ModelInfo,
  PaperRankingMethod,
  RuntimeStatus,
} from '../types/api';
import { FACET_ORDER } from '../constants/facets';
import { getExploreUserId, notifyProfileUpdated } from '../utils/userSession';

export type ExploreEmbeddingModel = 'sbert-mpnet' | 'specter2' | 'tfidf';

export interface BackgroundAnalysisJob {
  job_id: string;
  analysis_id: string;
  title: string;
  model_key: string;
  from: 'explore' | 'analyze';
  source?: string;
  status: 'queued' | 'running' | 'completed' | 'failed';
  stage_label: string;
  error_message?: string | null;
  started_at: string;
}

const BG_ANALYSES_STORAGE_KEY = 'facetrec_bg_analyses_v1';

function loadStoredBgAnalyses(): BackgroundAnalysisJob[] {
  try {
    const raw = sessionStorage.getItem(BG_ANALYSES_STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    if (!Array.isArray(parsed)) return [];
    return parsed.slice(0, 10);
  } catch {
    return [];
  }
}

interface SystemContextValue {
  baseUrl: string;
  apiClient: ApiClient;
  models: ModelInfo[];
  runtime: RuntimeStatus | null;
  isLoadingRuntime: boolean;
  isSwitchingModel: boolean;
  switchModelMessage: string | null;
  drawerOpen: boolean;
  exploreEmbedding: ExploreEmbeddingModel;
  setExploreEmbedding: (emb: ExploreEmbeddingModel) => void;
  explorePaperMethod: PaperRankingMethod;
  setExplorePaperMethod: (m: PaperRankingMethod) => void;
  exploreConfMethod: ConferenceRankingMethod;
  setExploreConfMethod: (m: ConferenceRankingMethod) => void;
  setDrawerOpen: (open: boolean) => void;
  setBaseUrl: (url: string) => void;
  resetBaseUrl: () => void;
  refreshRuntime: () => Promise<void>;
  triggerLoadModel: (modelKey: string) => Promise<void>;
  backgroundAnalyses: BackgroundAnalysisJob[];
  trackAnalysisJob: (job: {
    job_id: string;
    analysis_id: string;
    title: string;
    model_key: string;
    from: 'explore' | 'analyze';
    source?: string;
    stage_label?: string;
  }) => void;
  dismissBackgroundAnalysis: (jobId: string) => void;
}

const SystemContext = createContext<SystemContextValue | null>(null);

export function SystemProvider({ children }: { children: React.ReactNode }) {
  const [baseUrl, setBaseUrlState] = useState<string>(() => getStoredBaseUrl());
  const [models, setModels] = useState<ModelInfo[]>([]);
  const [runtime, setRuntime] = useState<RuntimeStatus | null>(null);
  const [isLoadingRuntime, setIsLoadingRuntime] = useState(false);
  const [isSwitchingModel, setIsSwitchingModel] = useState(false);
  const [switchModelMessage, setSwitchModelMessage] = useState<string | null>(null);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [backgroundAnalyses, setBackgroundAnalyses] = useState<BackgroundAnalysisJob[]>(() =>
    loadStoredBgAnalyses()
  );
  const bgAnalysesRef = useRef<BackgroundAnalysisJob[]>(backgroundAnalyses);
  bgAnalysesRef.current = backgroundAnalyses;
  const syncedBgIdsRef = useRef<Set<string>>(new Set());
  const [exploreEmbedding, setExploreEmbeddingState] = useState<ExploreEmbeddingModel>(() => {
    const saved = localStorage.getItem('facetrec_explore_embedding');
    return saved === 'sbert-mpnet' || saved === 'specter2' || saved === 'tfidf'
      ? saved
      : 'sbert-mpnet';
  });
  const [explorePaperMethod, setExplorePaperMethodState] = useState<PaperRankingMethod>(() => {
    const saved = localStorage.getItem('facetrec_explore_paper_method');
    return saved === 'whole_text' ||
      saved === 'equal_facets' ||
      saved === 'weighted_facets' ||
      saved === 'bo4_hybrid'
      ? saved
      : 'whole_text';
  });
  const [exploreConfMethod, setExploreConfMethodState] = useState<ConferenceRankingMethod>(() => {
    const saved = localStorage.getItem('facetrec_explore_conf_method');
    if (
      saved === 'fulltext_softmax' ||
      saved === 'fulltext_prior_norm' ||
      saved === 'paper_first_equal' ||
      saved === 'paper_first_knn' ||
      saved === 'facet_first_top_m' ||
      saved === 'facet_first_venue_aligned' ||
      saved === 'adaptive_fusion'
    ) {
      return saved;
    }
    return 'fulltext_softmax';
  });

  const setExploreEmbedding = useCallback((emb: ExploreEmbeddingModel) => {
    setExploreEmbeddingState(emb);
    localStorage.setItem('facetrec_explore_embedding', emb);
  }, []);

  const setExplorePaperMethod = useCallback((m: PaperRankingMethod) => {
    setExplorePaperMethodState(m);
    localStorage.setItem('facetrec_explore_paper_method', m);
  }, []);

  const setExploreConfMethod = useCallback((m: ConferenceRankingMethod) => {
    setExploreConfMethodState(m);
    localStorage.setItem('facetrec_explore_conf_method', m);
  }, []);

  const refreshRuntime = useCallback(async () => {
    setIsLoadingRuntime(true);
    try {
      const [modelsResp, runtimeResp] = await Promise.all([
        apiClient.getModels(),
        apiClient.getRuntime(),
      ]);
      setModels(modelsResp);
      setRuntime(runtimeResp);
    } catch (err) {
      setModels([]);
      setRuntime({
        connected: false,
        loaded_model_key: null,
        intended_model_key: null,
        worker_busy: false,
        current_task: null,
        ranking_ready: false,
        last_error: err instanceof Error ? err.message : String(err),
        limits: {
          max_title_chars: 400,
          max_abstract_chars: 4000,
          estimated_max_tokens: 1024,
        },
      });
    } finally {
      setIsLoadingRuntime(false);
    }
  }, []);

  useEffect(() => {
    refreshRuntime();
  }, [refreshRuntime, baseUrl]);

  useEffect(() => {
    try {
      sessionStorage.setItem(BG_ANALYSES_STORAGE_KEY, JSON.stringify(backgroundAnalyses));
    } catch {
      // ignore storage quota errors
    }
  }, [backgroundAnalyses]);

  const trackAnalysisJob = useCallback(
    (job: {
      job_id: string;
      analysis_id: string;
      title: string;
      model_key: string;
      from: 'explore' | 'analyze';
      source?: string;
      stage_label?: string;
    }) => {
      setBackgroundAnalyses((prev) => {
        const filtered = prev.filter(
          (item) => item.job_id !== job.job_id && item.analysis_id !== job.analysis_id
        );
        const nextItem: BackgroundAnalysisJob = {
          job_id: job.job_id,
          analysis_id: job.analysis_id,
          title: job.title,
          model_key: job.model_key,
          from: job.from,
          source: job.source,
          status: 'running',
          stage_label: job.stage_label || `Đang chạy ${job.model_key} trích xuất 5 facet...`,
          error_message: null,
          started_at: new Date().toISOString(),
        };
        return [nextItem, ...filtered].slice(0, 10);
      });
    },
    []
  );

  const dismissBackgroundAnalysis = useCallback((jobId: string) => {
    setBackgroundAnalyses((prev) => prev.filter((item) => item.job_id !== jobId));
  }, []);

  const hasActiveBgJobs = backgroundAnalyses.some(
    (j) => j.status === 'queued' || j.status === 'running'
  );

  useEffect(() => {
    if (!hasActiveBgJobs) return;
    let cancelled = false;
    let inFlight = false;

    const pollActive = async () => {
      if (inFlight || cancelled) return;
      const activeJobs = bgAnalysesRef.current.filter(
        (j) => j.status === 'queued' || j.status === 'running'
      );
      if (activeJobs.length === 0) return;

      inFlight = true;
      let anyFinished = false;
      const updates = new Map<string, Partial<BackgroundAnalysisJob>>();

      try {
        await Promise.all(
          activeJobs.map(async (job) => {
            try {
              const status = await apiClient.getJob(job.job_id);
              if (cancelled) return;
              const nextStage = status.stage_label || job.stage_label;
              const nextErr = status.error?.message || null;
              if (
                status.status !== job.status ||
                nextStage !== job.stage_label ||
                nextErr !== (job.error_message || null)
              ) {
                updates.set(job.job_id, {
                  status: status.status,
                  stage_label: nextStage,
                  error_message: nextErr,
                });
              }
              if (status.status === 'completed' || status.status === 'failed') {
                anyFinished = true;
              }
              if (
                status.status === 'completed' &&
                !syncedBgIdsRef.current.has(job.analysis_id)
              ) {
                syncedBgIdsRef.current.add(job.analysis_id);
                try {
                  const detail = await apiClient.getAnalysis(job.analysis_id);
                  const facetConcepts = {} as Record<FacetKey, string[]>;
                  for (const fk of FACET_ORDER) {
                    facetConcepts[fk] = (detail.facets[fk]?.items || []).map((it) => it.concept);
                  }
                  const prof = await apiClient.exploreSyncProfile({
                    user_id: getExploreUserId(),
                    analysis_id: detail.analysis_id,
                    title: detail.title,
                    abstract: detail.abstract,
                    source: job.source || (job.from === 'explore' ? 'explore_openalex' : 'manuscript'),
                    extraction_source: detail.provenance?.model_display_name || job.model_key,
                    facets: facetConcepts,
                  });
                  notifyProfileUpdated(prof.paper_count);
                } catch {
                  // best-effort profile sync
                }
              }
            } catch {
              // Job may no longer exist after backend restart
              if (!cancelled) {
                updates.set(job.job_id, {
                  status: 'failed',
                  stage_label: 'Không tìm thấy tác vụ (server có thể đã khởi động lại)',
                  error_message: 'Tác vụ không còn tồn tại trên server.',
                });
                anyFinished = true;
              }
            }
          })
        );

        if (!cancelled && updates.size > 0) {
          setBackgroundAnalyses((prev) =>
            prev.map((item) => {
              const patch = updates.get(item.job_id);
              return patch ? { ...item, ...patch } : item;
            })
          );
        }
        if (!cancelled && anyFinished) {
          refreshRuntime();
        }
      } finally {
        inFlight = false;
      }
    };

    const timer = window.setInterval(pollActive, 2000);
    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, [hasActiveBgJobs, refreshRuntime]);

  const setBaseUrl = useCallback((url: string) => {
    setStoredBaseUrl(url);
    setBaseUrlState(url);
  }, []);

  const resetBaseUrl = useCallback(() => {
    const def = getDefaultBaseUrl();
    setStoredBaseUrl(def);
    setBaseUrlState(def);
  }, []);

  const triggerLoadModel = useCallback(
    async (modelKey: string) => {
      setIsSwitchingModel(true);
      setSwitchModelMessage(`Đang gửi yêu cầu nạp ${modelKey}...`);
      try {
        const res = await apiClient.loadModel(modelKey);
        setSwitchModelMessage(`Đang nạp ${modelKey}...`);

        let done = false;
        while (!done) {
          await new Promise((r) => setTimeout(r, 500));
          const job = await apiClient.getJob(res.job_id);
          setSwitchModelMessage(job.stage_label);
          if (job.status === 'completed') {
            done = true;
          } else if (job.status === 'failed') {
            throw new Error(job.error?.message || 'Nạp model thất bại.');
          }
        }
        await refreshRuntime();
      } finally {
        setIsSwitchingModel(false);
        setSwitchModelMessage(null);
      }
    },
    [refreshRuntime]
  );

  return (
    <SystemContext.Provider
      value={{
        baseUrl,
        apiClient,
        models,
        runtime,
        isLoadingRuntime,
        isSwitchingModel,
        switchModelMessage,
        drawerOpen,
        exploreEmbedding,
        setExploreEmbedding,
        explorePaperMethod,
        setExplorePaperMethod,
        exploreConfMethod,
        setExploreConfMethod,
        setDrawerOpen,
        setBaseUrl,
        resetBaseUrl,
        refreshRuntime,
        triggerLoadModel,
        backgroundAnalyses,
        trackAnalysisJob,
        dismissBackgroundAnalysis,
      }}
    >
      {children}
    </SystemContext.Provider>
  );
}

export function useSystem(): SystemContextValue {
  const ctx = useContext(SystemContext);
  if (!ctx) {
    throw new Error('useSystem must be used inside SystemProvider');
  }
  return ctx;
}
