import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  AlertCircle,
  AlertTriangle,
  BookMarked,
  CheckCircle2,
  Loader2,
  Trash2,
  UserCheck,
  X,
} from 'lucide-react';
import { useSystem, type BackgroundAnalysisJob } from '../context/SystemContext';
import type { ExploreProfileItem, ExploreProfileResponse } from '../types/api';
import { clearAnalysisHistory, removeAnalysisHistoryItem } from '../utils/history';
import {
  getExploreUserId,
  notifyProfileUpdated,
  PROFILE_UPDATED_EVENT,
} from '../utils/userSession';

function cleanVenue(venue?: string | null): string | null {
  if (!venue) return null;
  const v = venue.trim();
  if (!v || v.toUpperCase() === 'CSFCUBE') return null;
  return v;
}

function getSavedItemKind(item: ExploreProfileItem): {
  label: string;
  className: string;
  isExplore: boolean;
} {
  const src = (item.source || '').toLowerCase();
  const isKbAnalysis = Boolean(item.analysis_id?.startsWith('ana_kb_'));

  if (src === 'manuscript' || src === 'precomputed' || (src === 'live' && !isKbAnalysis)) {
    return {
      label: 'Manuscript',
      className: 'border-indigo-200 bg-indigo-50 text-indigo-700',
      isExplore: false,
    };
  }
  if (src === 'explore_openalex' || src === 'openalex') {
    return {
      label: 'Bài báo tra cứu (OpenAlex)',
      className: 'border-sky-200 bg-sky-50 text-sky-700',
      isExplore: true,
    };
  }
  return {
    label: 'Bài báo tra cứu',
    className: 'border-emerald-200 bg-emerald-50 text-emerald-700',
    isExplore: true,
  };
}

interface ProfileDrawerProps {
  open: boolean;
  onClose: () => void;
}

type ConfirmDeleteState =
  | { type: 'all' }
  | { type: 'single'; item: ExploreProfileItem }
  | null;

export function ProfileDrawer({ open, onClose }: ProfileDrawerProps) {
  const navigate = useNavigate();
  const { apiClient: api, backgroundAnalyses, dismissBackgroundAnalysis } = useSystem();
  const [profile, setProfile] = useState<ExploreProfileResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [busy, setBusy] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState<ConfirmDeleteState>(null);

  const loadProfile = async () => {
    setLoading(true);
    try {
      const data = await api.exploreGetProfile(getExploreUserId());
      setProfile(data);
    } catch {
      // ignore if offline
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (open) {
      loadProfile();
      setConfirmDelete(null);
    }
  }, [open]);

  useEffect(() => {
    const handler = () => {
      if (open) loadProfile();
    };
    window.addEventListener(PROFILE_UPDATED_EVENT, handler);
    return () => window.removeEventListener(PROFILE_UPDATED_EVENT, handler);
  }, [open]);

  useEffect(() => {
    if (!open) return;
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        if (confirmDelete) {
          setConfirmDelete(null);
        } else {
          onClose();
        }
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [open, confirmDelete, onClose]);

  if (!open) return null;

  const items = profile?.items || [];
  const savedAnalysisIds = new Set(
    items.map((it) => it.analysis_id).filter((id): id is string => Boolean(id))
  );
  // Hiển thị các tác vụ đang chạy / lỗi, hoặc vừa hoàn tất mà chưa nằm trong danh sách hồ sơ đã lưu
  const visibleBgJobs = backgroundAnalyses.filter(
    (job) =>
      job.status === 'queued' ||
      job.status === 'running' ||
      job.status === 'failed' ||
      !savedAnalysisIds.has(job.analysis_id)
  );

  const handleOpenBgJob = (job: BackgroundAnalysisJob) => {
    onClose();
    const params = new URLSearchParams();
    if (job.from === 'explore') params.set('from', 'explore');
    if (job.status === 'queued' || job.status === 'running') {
      params.set('job_id', job.job_id);
    }
    const qs = params.toString();
    navigate(`/analyses/${encodeURIComponent(job.analysis_id)}${qs ? `?${qs}` : ''}`);
  };

  const handleConfirmDelete = async () => {
    if (!confirmDelete) return;
    setBusy(true);
    try {
      const updated =
        confirmDelete.type === 'all'
          ? await api.exploreDeleteProfile(getExploreUserId())
          : await api.exploreDeleteProfile(getExploreUserId(), confirmDelete.item.paper_id);
      if (confirmDelete.type === 'all') {
        clearAnalysisHistory();
      } else if (confirmDelete.item.analysis_id) {
        removeAnalysisHistoryItem(confirmDelete.item.analysis_id);
      }
      setProfile(updated);
      notifyProfileUpdated(updated.paper_count);
      setConfirmDelete(null);
    } finally {
      setBusy(false);
    }
  };

  const handleSelect = (item: ExploreProfileItem) => {
    onClose();
    if (item.analysis_id) {
      const kind = getSavedItemKind(item);
      navigate(
        `/analyses/${encodeURIComponent(item.analysis_id)}${kind.isExplore ? '?from=explore' : ''}`
      );
      return;
    }
    navigate(`/explore/papers/${encodeURIComponent(item.paper_id)}`, {
      state: {
        paper: {
          paper_id: item.paper_id,
          title: item.title,
          year: item.year,
          venue: item.venue,
          source: item.source,
        },
      },
    });
  };

  return (
    <div
      onClick={onClose}
      className="fixed inset-0 z-50 flex justify-end bg-slate-900/40 backdrop-blur-xs transition-opacity"
    >
      <div
        onClick={(e) => e.stopPropagation()}
        className="relative w-full max-w-md bg-white shadow-2xl flex flex-col h-full animate-in slide-in-from-right duration-200"
      >
        {/* Header */}
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4">
          <div className="flex items-center gap-2">
            <UserCheck className="h-5 w-5 text-blue-600" />
            <h2 className="text-base font-bold text-slate-900">
              Hồ sơ & Lịch sử ({items.length})
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
            aria-label="Đóng"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Content */}
        <div className="flex-1 overflow-y-auto p-5 space-y-3">
          {/* Background running / recently finished analyses */}
          {visibleBgJobs.length > 0 && (
            <div className="space-y-2 pb-2 border-b border-slate-200">
              <div className="text-[11px] font-bold uppercase tracking-wider text-slate-500">
                Tiến trình phân tích ({visibleBgJobs.length})
              </div>
              {visibleBgJobs.map((job) => {
                const isRunning = job.status === 'queued' || job.status === 'running';
                const isFailed = job.status === 'failed';
                return (
                  <div
                    key={job.job_id}
                    onClick={() => {
                      if (!isFailed) handleOpenBgJob(job);
                    }}
                    className={`rounded-xl border p-3.5 transition space-y-1.5 ${
                      isRunning
                        ? 'cursor-pointer border-blue-200 bg-blue-50/70 hover:border-blue-400'
                        : isFailed
                          ? 'border-rose-200 bg-rose-50/70'
                          : 'cursor-pointer border-emerald-200 bg-emerald-50/70 hover:border-emerald-400'
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div className="flex items-start gap-2 min-w-0">
                        {isRunning ? (
                          <Loader2 className="h-4 w-4 shrink-0 animate-spin text-blue-600 mt-0.5" />
                        ) : isFailed ? (
                          <AlertCircle className="h-4 w-4 shrink-0 text-rose-600 mt-0.5" />
                        ) : (
                          <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-600 mt-0.5" />
                        )}
                        <h3 className="text-xs font-semibold text-slate-900 line-clamp-2 leading-snug">
                          {job.title}
                        </h3>
                      </div>
                      {!isRunning && (
                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation();
                            dismissBackgroundAnalysis(job.job_id);
                          }}
                          title="Ẩn thông báo này"
                          className="shrink-0 rounded p-0.5 text-slate-400 hover:bg-white/80 hover:text-slate-600"
                        >
                          <X className="h-3.5 w-3.5" />
                        </button>
                      )}
                    </div>
                    <div className="flex items-center justify-between gap-2 pl-6 text-[11px]">
                      <span
                        className={
                          isRunning
                            ? 'text-blue-700 font-medium'
                            : isFailed
                              ? 'text-rose-700'
                              : 'text-emerald-700 font-medium'
                        }
                      >
                        {isRunning
                          ? job.stage_label || 'Đang phân tích trên GPU...'
                          : isFailed
                            ? job.error_message || job.stage_label
                            : 'Hoàn tất — Bấm để xem kết quả 5-Facet'}
                      </span>
                      <span className="shrink-0 rounded border border-slate-200 bg-white/80 px-1.5 py-0.5 text-[10px] font-semibold text-slate-600">
                        {job.model_key}
                      </span>
                    </div>
                  </div>
                );
              })}
            </div>
          )}

          {loading && !profile ? (
            <div className="flex items-center justify-center h-48 text-xs text-slate-400">
              Đang tải hồ sơ đọc...
            </div>
          ) : items.length === 0 && visibleBgJobs.length === 0 ? (
            <div className="flex flex-col items-center justify-center h-48 text-center text-slate-400 text-xs space-y-2">
              <BookMarked className="h-8 w-8 text-slate-300 stroke-1" />
              <p>Chưa có bài báo nào trong hồ sơ đọc.</p>
              <p className="text-[11px] text-slate-400 max-w-xs">
                Tìm kiếm bài báo ở trang Tra cứu rồi bấm Phân tích để xây dựng hồ sơ gợi ý cá nhân.
              </p>
            </div>
          ) : (
            items.map((item) => {
              const venueLabel = cleanVenue(item.venue);
              const extraMeta = [item.year, venueLabel].filter(Boolean).join(' • ');
              const kind = getSavedItemKind(item);
              return (
                <div
                  key={item.paper_id}
                  onClick={() => handleSelect(item)}
                  className="group cursor-pointer rounded-xl border border-slate-200 p-3.5 hover:border-blue-400 hover:bg-blue-50/40 transition shadow-2xs space-y-2"
                >
                  <div className="flex items-start justify-between gap-2">
                    <h3 className="text-xs font-semibold text-slate-900 group-hover:text-blue-700 line-clamp-2 leading-snug">
                      {item.title}
                    </h3>
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        setConfirmDelete({ type: 'single', item });
                      }}
                      title="Xóa bài này khỏi hồ sơ"
                      aria-label="Xóa bài này khỏi hồ sơ"
                      className="shrink-0 rounded-lg p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600 transition"
                    >
                      <Trash2 className="h-4.5 w-4.5" />
                    </button>
                  </div>
                  <div className="flex flex-wrap items-center justify-between gap-1.5 text-[11px] text-slate-500 pt-1 border-t border-slate-100">
                    <div className="flex items-center gap-1.5 min-w-0">
                      <span
                        className={`inline-flex shrink-0 items-center rounded-md border px-1.5 py-0.5 text-[10px] font-semibold ${kind.className}`}
                      >
                        {kind.label}
                      </span>
                      {extraMeta && (
                        <span className="font-medium text-slate-600 truncate max-w-[140px]">
                          {extraMeta}
                        </span>
                      )}
                    </div>
                    <span className="shrink-0">
                      {new Date(item.created_at).toLocaleTimeString('vi-VN', {
                        hour: '2-digit',
                        minute: '2-digit',
                        second: '2-digit',
                      })}
                    </span>
                  </div>
                </div>
              );
            })
          )}
        </div>

        {/* Footer */}
        {items.length > 0 && (
          <div className="border-t border-slate-200 p-4 bg-slate-50 flex items-center justify-between">
            <span className="text-[11px] text-slate-500">
              Tạo vector trung bình gợi ý trên trang Tra cứu
            </span>
            <button
              type="button"
              onClick={() => setConfirmDelete({ type: 'all' })}
              className="inline-flex items-center gap-1.5 text-xs font-medium text-rose-600 hover:text-rose-800"
            >
              <Trash2 className="h-3.5 w-3.5" />
              Xóa tất cả
            </button>
          </div>
        )}

        {/* Confirmation Dialog */}
        {confirmDelete && (
          <div
            onClick={() => setConfirmDelete(null)}
            className="absolute inset-0 z-10 flex items-center justify-center bg-slate-900/45 p-5 backdrop-blur-[1px]"
          >
            <div
              onClick={(e) => e.stopPropagation()}
              className="w-full max-w-sm rounded-2xl border border-slate-200 bg-white p-5 shadow-xl space-y-4"
            >
              <div className="flex items-start gap-3">
                <div className="rounded-full bg-rose-50 p-2 text-rose-600 shrink-0">
                  <AlertTriangle className="h-5 w-5" />
                </div>
                <div className="space-y-1">
                  <h3 className="text-sm font-bold text-slate-900">
                    {confirmDelete.type === 'all'
                      ? 'Xóa toàn bộ hồ sơ đọc?'
                      : 'Xóa bài báo khỏi hồ sơ?'}
                  </h3>
                  <p className="text-xs text-slate-600 leading-relaxed">
                    {confirmDelete.type === 'all'
                      ? `Bạn có chắc chắn muốn xóa tất cả ${items.length} bài báo khỏi hồ sơ đọc không? Vector trung bình gợi ý sẽ được đặt lại về ban đầu.`
                      : `Bạn có chắc chắn muốn xóa "${confirmDelete.item.title}" khỏi hồ sơ đọc không?`}
                  </p>
                </div>
              </div>

              <div className="flex items-center justify-end gap-2 pt-1">
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => setConfirmDelete(null)}
                  className="rounded-lg border border-slate-300 bg-white px-3.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  Hủy
                </button>
                <button
                  type="button"
                  disabled={busy}
                  onClick={handleConfirmDelete}
                  className="rounded-lg bg-rose-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-rose-700 disabled:opacity-60"
                >
                  {confirmDelete.type === 'all' ? 'Xóa tất cả' : 'Xóa'}
                </button>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
