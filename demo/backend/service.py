from __future__ import annotations

import asyncio
import json
import math
import os
import re
import time
import uuid
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np

from model_runner import MODEL_REGISTRY, ModelRunnerManager
from schemas import (
    AnalysisDetail,
    AnalysisProvenance,
    AnalysisTimings,
    ConferenceDetail,
    ConferenceExplanationResponse,
    ConferenceFacetScore,
    ConferenceRankingResponse,
    ConferenceRecommendationItem,
    CreateAnalysisRequest,
    CreateAnalysisResponse,
    EvidenceSpan,
    ExampleDetail,
    ExampleSummary,
    FacetAlignmentBreakdown,
    FacetConcept,
    FacetKey,
    FacetOutput,
    HealthResponse,
    JobError,
    JobResponse,
    LoadModelResponse,
    ModelInfo,
    PaperDetail,
    PaperExplanationResponse,
    PaperRankingResponse,
    PaperRecommendationItem,
    RepresentativePaperItem,
    RepresentativePapersResponse,
    RerankAnalysisRequest,
    RerankAnalysisResponse,
    RuntimeLimits,
    RuntimeStatus,
)

FACETS: List[FacetKey] = ["problem", "task", "method", "dataset", "contribution"]
FIELDS: List[str] = ["whole_text", *FACETS]
VALID_TARGET_FACETS = ("overall", *FACETS)

# Chuẩn Exp-B Multifacet v1 (BF4: beta * G + (1 - beta) * F_t, BO4: alpha * G + (1 - alpha) * W, fallback F_i -> G)
BF4_BETA_DENSE: float = 0.8
BF4_BETA_TFIDF: float = 0.7
BO4_CONFIG_BY_EMB: Dict[str, Tuple[float, Dict[FacetKey, float]]] = {
    "sbert-mpnet": (0.9, {"problem": 0.20, "task": 0.20, "method": 0.20, "dataset": 0.40, "contribution": 0.00}),
    "bert-base": (0.9, {"problem": 0.20, "task": 0.20, "method": 0.20, "dataset": 0.40, "contribution": 0.00}),
    "specter2": (0.8, {"problem": 0.00, "task": 0.40, "method": 0.00, "dataset": 0.30, "contribution": 0.30}),
    "tfidf": (0.7, {"problem": 0.70, "task": 0.30, "method": 0.00, "dataset": 0.00, "contribution": 0.00}),
}
FACET_DISPLAY_LABELS: Dict[FacetKey, str] = {
    "problem": "Problem",
    "task": "Task",
    "method": "Method",
    "dataset": "Dataset",
    "contribution": "Contribution",
}

# Chuẩn Exp B Grid-Search (data/exp_b/ranking/reports/bert_base_uncased/consensus_dev_test/grid_search/locked_weights.json)
FIXED_WEIGHTS: Dict[FacetKey, float] = {
    "problem": 0.45,
    "task": 0.20,
    "method": 0.05,
    "dataset": 0.25,
    "contribution": 0.05,
}

# Chuẩn Conference Recommendation (khớp docs/CONFERENCE_SLIDE_OUTLINE.md — 5-Fold Stratified CV)
CONF_SOFTMAX_K: int = 30
CONF_SOFTMAX_TAU: float = 0.02
CONF_SPECTER_SOFTMAX_K: int = 25
CONF_SPECTER_SOFTMAX_TAU: float = 0.05
CONF_PRIOR_NORM_K: int = 30
CONF_PRIOR_NORM_TAU: float = 0.20
CONF_PRIOR_NORM_ALPHA: float = 0.5
CONF_PAPER_FIRST_K: int = 25
CONF_FACET_FIRST_TOP_M: int = 3
CONF_SPECTER_FACET_FIRST_TOP_M: int = 2
CONF_ADAPTIVE_BETA: float = 0.3
CONF_LOCKED_WEIGHTS: Dict[FacetKey, float] = {
    "problem": 0.40,
    "task": 0.20,
    "method": 0.20,
    "dataset": 0.10,
    "contribution": 0.10,
}
CONF_VENUE_ALIGNED_WEIGHTS: Dict[FacetKey, float] = {
    "problem": 0.20,
    "task": 0.20,
    "method": 0.20,
    "dataset": 0.20,
    "contribution": 0.20,
}
CONF_METHOD_ALIASES: Dict[str, str] = {
    "whole_text_knn": "fulltext_softmax",
    "prior_norm": "fulltext_prior_norm",
    "flat_facet_knn": "facet_first_top_m",
    "gated_knn": "adaptive_fusion",
}
VALID_CONF_METHODS = (
    "fulltext_softmax",
    "fulltext_prior_norm",
    "paper_first_equal",
    "paper_first_knn",
    "facet_first_top_m",
    "facet_first_venue_aligned",
    "adaptive_fusion",
)

# Legacy constants kept for explore_engine compatibility
CONF_GATE_TAU: float = 0.45
CONF_GATE_KAPPA: float = 10.0
CONF_KNN_K: int = 10
CONF_SOLUTION_WEIGHTS: Dict[FacetKey, float] = {
    "task": 0.30,
    "method": 0.30,
    "dataset": 0.20,
    "contribution": 0.20,
}


def normalize_conf_method(raw: Optional[str]) -> str:
    val = (raw or "fulltext_softmax").strip()
    mapped = CONF_METHOD_ALIASES.get(val, val)
    return mapped if mapped in VALID_CONF_METHODS else "fulltext_softmax"


def normalize_target_facet(raw: Optional[str]) -> str:
    val = (raw or "overall").strip().lower()
    return val if val in VALID_TARGET_FACETS else "overall"


def normalize_embedding_model(raw: Optional[str]) -> str:
    low = (raw or "tfidf").strip().lower()
    if "sbert" in low or "mpnet" in low:
        return "sbert-mpnet"
    if "specter" in low:
        return "specter2"
    if "bert" in low or "dense" in low:
        return "bert-base"
    return "tfidf"


def load_dotenv_file(env_path: Path) -> Dict[str, str]:
    env: Dict[str, str] = {}
    if not env_path.exists():
        return env
    for raw in env_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def resolve_path(base_dir: Path, raw_path: str) -> Path:
    p = Path(raw_path)
    return p if p.is_absolute() else (base_dir / p).resolve()


def sigmoid(z: float) -> float:
    if z >= 20.0:
        return 1.0
    if z <= -20.0:
        return 0.0
    return 1.0 / (1.0 + math.exp(-z))


def python_idx_to_utf16_offset(text: str, py_idx: int) -> int:
    """Convert Python string index to JS UTF-16 code unit offset."""
    return len(text[:py_idx].encode("utf-16-le")) // 2


def make_evidence_span(text: str, quote: str, source_field: str) -> EvidenceSpan:
    idx = text.find(quote)
    if idx == -1 and quote:
        idx = text.lower().find(quote.lower())
    if idx == -1 or not quote:
        return EvidenceSpan(
            quote=quote,
            source_field=source_field,  # type: ignore[arg-type]
            start_offset=None,
            end_offset=None,
            verified=False,
        )
    actual_quote = text[idx : idx + len(quote)]
    start_u16 = python_idx_to_utf16_offset(text, idx)
    end_u16 = python_idx_to_utf16_offset(text, idx + len(actual_quote))
    return EvidenceSpan(
        quote=actual_quote,
        source_field=source_field,  # type: ignore[arg-type]
        start_offset=start_u16,
        end_offset=end_u16,
        verified=True,
    )


def tokenize(text: str) -> List[str]:
    return [t for t in re.findall(r"[a-z0-9]+", text.lower()) if len(t) >= 2]


def build_tfidf_vector(text: str, idf: Dict[str, float], default_idf: float) -> Dict[str, float]:
    toks = tokenize(text)
    if not toks:
        return {}
    counts = Counter(toks)
    vec = {t: c * idf.get(t, default_idf) for t, c in counts.items()}
    norm = math.sqrt(sum(v * v for v in vec.values()))
    if norm == 0.0:
        return {}
    return {t: v / norm for t, v in vec.items()}


def sparse_cosine(vec_a: Dict[str, float], vec_b: Dict[str, float]) -> float:
    if not vec_a or not vec_b:
        return 0.0
    if len(vec_a) > len(vec_b):
        vec_a, vec_b = vec_b, vec_a
    dot = sum(val * vec_b[t] for t, val in vec_a.items() if t in vec_b)
    return round(max(0.0, min(1.0, dot)), 4)


def tfidf_cosine(text_a: str, text_b: str) -> float:
    toks_a = tokenize(text_a)
    toks_b = tokenize(text_b)
    if not toks_a or not toks_b:
        return 0.0
    ca = Counter(toks_a)
    cb = Counter(toks_b)
    common = set(ca.keys()) & set(cb.keys())
    if not common:
        return 0.0
    dot = sum(ca[t] * cb[t] for t in common)
    norm_a = math.sqrt(sum(v * v for v in ca.values()))
    norm_b = math.sqrt(sum(v * v for v in cb.values()))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return round(dot / (norm_a * norm_b), 4)


class DemoBackendService:
    def __init__(self) -> None:
        self.session_id = f"sess_{uuid.uuid4().hex[:8]}"
        self.demo_dir = Path(__file__).resolve().parent.parent
        self.env = load_dotenv_file(self.demo_dir / ".env")
        self.model_runner = ModelRunnerManager()

        # Tự động phát hiện khả năng chạy trực tiếp của từng model dựa trên adapter thực tế + GPU VRAM
        self.models: List[ModelInfo] = []
        for spec in MODEL_REGISTRY.values():
            can_run, reason = self.model_runner.is_local_runnable(spec.model_key)
            self.models.append(
                ModelInfo(
                    model_key=spec.model_key,
                    display_name=spec.display_name,
                    family=spec.family,
                    parameter_size=spec.parameter_size,
                    supported=can_run,
                    precomputed_available=True,
                    ranking_artifacts_ready=True,
                    unavailable_reason=None if can_run else reason,
                )
            )

        supported_keys = [m.model_key for m in self.models if m.supported]
        default_model_key = (
            "Qwen3-4B"
            if "Qwen3-4B" in supported_keys
            else (supported_keys[0] if supported_keys else None)
        )

        self.runtime = RuntimeStatus(
            connected=True,
            loaded_model_key=default_model_key,
            intended_model_key=default_model_key,
            worker_busy=False,
            current_task=None,
            ranking_ready=True,
            device_summary=(
                f"GPU {self.model_runner.device.upper()} (Real 4-bit LoRA LLM + BERT-base-uncased)"
                if self.model_runner.enable_real_llm
                else "CPU Adapter (Heuristic Live + Real Precomputed 5 LLMs)"
            ),
            limits=RuntimeLimits(),
        )

        # Core data stores (strictly loaded from _local/demo_artifacts)
        self.papers: Dict[str, PaperDetail] = {}
        self.paper_facets: Dict[str, Dict[FacetKey, List[str]]] = {}
        self.corpus_pids: List[str] = []

        self.conferences: Dict[str, ConferenceDetail] = {}
        self.conf_cids: List[str] = []
        self.conf_top_keywords: Dict[str, Dict[FacetKey, List[str]]] = {}

        # Strictly 602 Train papers for Conference Recommendation (zero leakage)
        self.conf_train_pool: List[Dict] = []

        # Strictly 168 Clean Test papers as Demo Examples (all 5 real LLM outputs)
        self.examples: Dict[str, ExampleDetail] = {}
        self.example_precomputed_facets: Dict[str, Dict[str, Dict[str, List[Dict]]]] = {}
        self.example_ground_truth: Dict[str, Dict[str, str]] = {}

        # Runtime caches
        self.analyses: Dict[str, AnalysisDetail] = {}
        self.analysis_meta: Dict[str, Dict[str, str]] = {}
        self.jobs: Dict[str, JobResponse] = {}
        self.idempotency_map: Dict[str, CreateAnalysisResponse] = {}
        self.paper_rankings_cache: Dict[str, List[PaperRecommendationItem]] = {}
        self.paper_per_facet_sims: Dict[str, Dict[str, Dict[FacetKey, float]]] = {}
        self.conf_rankings_cache: Dict[str, List[ConferenceRecommendationItem]] = {}
        self.conf_venue_facet_scores: Dict[str, Dict[str, Dict[FacetKey, float]]] = {}
        self.conf_voting_neighbors: Dict[
            str, Dict[str, List[Tuple[float, Dict, List[FacetKey], Dict[FacetKey, float]]]]
        ] = {}

        # Sparse TF-IDF precomputed vectors (6 fields, per-field IDF matching Exp B)
        self.idf: Dict[str, float] = {}
        self.default_idf: float = 1.0
        self.field_idf: Dict[str, Dict[str, float]] = {}
        self.field_default_idf: Dict[str, float] = {}
        self.corpus_tfidf: Dict[str, List[Dict[str, float]]] = {}
        self.conf_train_tfidf: Dict[str, List[Dict[str, float]]] = {}

        # Dense precomputed vectors by encoder key ("bert-base", "specter2") — 6 fields + masks, 768d
        self.dense_corpus: Dict[str, Dict[str, np.ndarray]] = {}
        self.dense_corpus_mask: Dict[str, Dict[str, np.ndarray]] = {}
        self.dense_conf_train: Dict[str, Dict[str, np.ndarray]] = {}
        self.dense_conf_train_mask: Dict[str, Dict[str, np.ndarray]] = {}
        self.dense_conf_centroids: Dict[str, Dict[str, np.ndarray]] = {}
        self._dense_models: Dict[str, object] = {}

        # Backward-compatible aliases pointing to bert-base matrices (used by explore_engine)
        self.corpus_dense: Dict[str, np.ndarray] = {}
        self.corpus_dense_mask: Dict[str, np.ndarray] = {}
        self.conf_train_dense: Dict[str, np.ndarray] = {}
        self.conf_train_dense_mask: Dict[str, np.ndarray] = {}
        self.conf_centroids_dense: Dict[str, np.ndarray] = {}
        self._dense_model = None

        self._load_demo_artifacts()

    def _cfg_path(self, key: str, default: str) -> Path:
        val = os.environ.get(key) or self.env.get(key) or default
        return resolve_path(self.demo_dir, val)

    def _get_dense_model(self, emb_key: str = "bert-base"):
        emb_key = normalize_embedding_model(emb_key)
        if emb_key == "tfidf":
            emb_key = "bert-base"
        if emb_key not in self._dense_models:
            import torch
            from sentence_transformers import SentenceTransformer, models as st_models

            if emb_key == "sbert-mpnet":
                model_path = self._cfg_path("SBERT_MODEL_PATH", "../_local/models/all-mpnet-base-v2")
                hf_fallback = "sentence-transformers/all-mpnet-base-v2"
            elif emb_key == "specter2":
                model_path = self._cfg_path("SPECTER2_MODEL_PATH", "../_local/models/specter2_base")
                hf_fallback = "allenai/specter2_base"
            else:
                model_path = self._cfg_path("BERT_MODEL_PATH", "../_local/models/bert-base-uncased")
                hf_fallback = "google-bert/bert-base-uncased"

            # Nhường toàn bộ VRAM cho LLM 4-bit trên GPU <= 6GB để tránh tràn sang Shared RAM
            device = "cuda" if torch.cuda.is_available() else "cpu"
            if device == "cuda" and self.model_runner.enable_real_llm:
                try:
                    vram_gb = torch.cuda.get_device_properties(0).total_memory / (1024**3)
                    if vram_gb <= 6.5:
                        device = "cpu"
                except Exception:
                    device = "cpu"

            if model_path.exists() and (model_path / "modules.json").exists():
                loaded = SentenceTransformer(
                    str(model_path),
                    device=device,
                    local_files_only=True,
                    model_kwargs={"local_files_only": True, "low_cpu_mem_usage": False},
                )
            elif emb_key == "sbert-mpnet":
                loaded = SentenceTransformer(hf_fallback, device=device)
            else:
                src_name = str(model_path) if model_path.exists() else hf_fallback
                encoder = st_models.Transformer(
                    src_name,
                    model_args={"low_cpu_mem_usage": False},
                )
                pool = st_models.Pooling(encoder.get_word_embedding_dimension(), pooling_mode="mean")
                loaded = SentenceTransformer(modules=[encoder, pool], device=device)

            self._dense_models[emb_key] = loaded
            if emb_key == "bert-base":
                self._dense_model = loaded
        return self._dense_models[emb_key]

    def _load_demo_artifacts(self) -> None:
        artifacts_dir = self._cfg_path("DEMO_ARTIFACTS_DIR", "../_local/demo_artifacts")
        corpus_path = artifacts_dir / "paper_corpus.jsonl"
        conf_catalog_path = artifacts_dir / "conference_catalog.json"
        conf_train_path = artifacts_dir / "conference_train_pool.jsonl"
        examples_path = artifacts_dir / "demo_examples.json"

        if not corpus_path.exists() or not examples_path.exists():
            raise RuntimeError(
                f"Không tìm thấy bộ artifacts demo mới tại {artifacts_dir}. "
                "Vui lòng chạy: python demo/script/build_demo_artifacts.py"
            )

        # 1. Load paper_corpus.jsonl (4,210 papers + real 5 facets)
        with corpus_path.open("r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                p = json.loads(line)
                pid = p["paper_id"]
                self.corpus_pids.append(pid)
                self.papers[pid] = PaperDetail(
                    paper_id=pid,
                    title=p.get("title", ""),
                    abstract=p.get("abstract", ""),
                    authors=p.get("authors") or [],
                    year=p.get("year"),
                    venue=p.get("venue"),
                    source=p.get("source"),
                    in_corpus=True,
                )
                raw_f = p.get("facets") or {}
                self.paper_facets[pid] = {
                    f_key: [str(x).strip() for x in (raw_f.get(f_key) or []) if str(x).strip()]
                    for f_key in FACETS
                }

        # 2. Load conference_catalog.json (30 conferences)
        confs_data = json.loads(conf_catalog_path.read_text(encoding="utf-8"))
        for c in confs_data:
            cid = c["conference_id"]
            self.conf_cids.append(cid)
            raw_desc = (c.get("topic_profile_description") or "").strip()
            clean_desc = (
                raw_desc.replace("Hồ sơ chủ đề ", "Tập bài báo lịch sử ")
                .replace("hồ sơ chủ đề ", "tập bài báo lịch sử ")
            )
            raw_cutoff = (c.get("cutoff_note") or "").strip()
            clean_cutoff = (
                raw_cutoff.replace(
                    "Hồ sơ xây dựng hoàn toàn từ 602 bài Train",
                    "Xếp hạng k-NN đối chiếu trực tiếp trên 602 bài Train lịch sử",
                )
                if raw_cutoff
                else None
            )
            self.conferences[cid] = ConferenceDetail(
                conference_id=cid,
                name=c.get("canonical_name", ""),
                acronym=c.get("acronym", ""),
                url=c.get("url"),
                topic_profile_description=clean_desc,
                profile_built_from=f"Đối chiếu k-NN trên {int(c.get('historical_paper_count', 0))} bài Train lịch sử",
                historical_paper_count=int(c.get("historical_paper_count", 0)),
                year_range=c.get("year_range", "1982–2015"),
                cutoff_note=clean_cutoff,
                coverage_note=c.get("coverage_note"),
                sparse_profile_warning=c.get("sparse_profile_warning"),
            )
            kw_map = c.get("top_keywords_by_facet") or {}
            self.conf_top_keywords[cid] = {
                f_key: list(kw_map.get(f_key) or []) for f_key in FACETS
            }

        # 3. Load conference_train_pool.jsonl (602 train papers strictly)
        with conf_train_path.open("r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    self.conf_train_pool.append(json.loads(line))

        # 4. Load demo_examples.json (168 clean test papers × 5 real LLMs)
        examples_data = json.loads(examples_path.read_text(encoding="utf-8"))
        for ex in examples_data:
            ex_id = ex["example_id"]
            avail_models = list(ex.get("available_models") or [])
            pre_map = ex.get("precomputed_facets") or {}
            self.example_precomputed_facets[ex_id] = pre_map
            self.example_ground_truth[ex_id] = {
                "conference_id": ex.get("ground_truth_venue_id", ""),
                "acronym": ex.get("ground_truth_venue_acronym", ""),
                "name": ex.get("ground_truth_venue_name", ""),
            }
            self.examples[ex_id] = ExampleDetail(
                example_id=ex_id,
                title=ex.get("title", ""),
                short_label=ex.get("short_label", ""),
                domain=ex.get("domain", "Computer Science"),
                available_models=avail_models,
                abstract=ex.get("abstract", ""),
                default_model_key=ex.get("default_model_key", "Qwen3-4B"),
                precomputed_analyses={mk: f"ana_pre_{ex_id}_{mk}" for mk in avail_models},
            )

        # 5. Load precomputed 6-field dense matrices for BERT-base, SPECTER2, and Sentence-BERT (all-mpnet-base-v2)
        for emb_key, file_tag in (
            ("bert-base", "bert_base"),
            ("specter2", "specter2"),
            ("sbert-mpnet", "sbert_mpnet"),
        ):
            corpus_dense_path = artifacts_dir / f"corpus_{file_tag}_6fields.npz"
            train_dense_path = artifacts_dir / f"conf_train_{file_tag}_6fields.npz"
            centroids_dense_path = artifacts_dir / f"conf_centroids_{file_tag}.npz"

            if corpus_dense_path.exists():
                npz = np.load(corpus_dense_path)
                self.dense_corpus[emb_key] = {}
                self.dense_corpus_mask[emb_key] = {}
                for field in FIELDS:
                    self.dense_corpus[emb_key][field] = npz[field].astype(np.float32)
                    self.dense_corpus_mask[emb_key][field] = npz[f"mask_{field}"].astype(bool)

            if train_dense_path.exists():
                npz = np.load(train_dense_path)
                self.dense_conf_train[emb_key] = {}
                self.dense_conf_train_mask[emb_key] = {}
                for field in FIELDS:
                    self.dense_conf_train[emb_key][field] = npz[field].astype(np.float32)
                    self.dense_conf_train_mask[emb_key][field] = npz[f"mask_{field}"].astype(bool)

            if centroids_dense_path.exists():
                npz = np.load(centroids_dense_path)
                self.dense_conf_centroids[emb_key] = {}
                for field in FIELDS:
                    self.dense_conf_centroids[emb_key][field] = npz[field].astype(np.float32)

        # Keep backward-compatible aliases pointing to bert-base
        self.corpus_dense = self.dense_corpus.get("bert-base", {})
        self.corpus_dense_mask = self.dense_corpus_mask.get("bert-base", {})
        self.conf_train_dense = self.dense_conf_train.get("bert-base", {})
        self.conf_train_dense_mask = self.dense_conf_train_mask.get("bert-base", {})
        self.conf_centroids_dense = self.dense_conf_centroids.get("bert-base", {})

        # 6. Build shared IDF + sparse TF-IDF vectors for all 6 fields (fast in-memory)
        self._build_tfidf_indices()

    def _build_tfidf_indices(self) -> None:
        # Compute separate per-field vocabulary & IDF (matches Exp B run_dev_test.py:
        # whole_text has its own corpus IDF, and each facet has its own corpus IDF).
        field_docs: Dict[str, List[str]] = {field: [] for field in FIELDS}
        for pid in self.corpus_pids:
            p = self.papers[pid]
            field_docs["whole_text"].append(f"{p.title} {p.abstract}")
            f_map = self.paper_facets.get(pid, {})
            for f_key in FACETS:
                field_docs[f_key].append(" ".join(f_map.get(f_key, [])))

        self.field_idf = {}
        self.field_default_idf = {}
        for field in FIELDS:
            df: Counter = Counter()
            docs = field_docs[field]
            total_docs = len(docs)
            for doc in docs:
                for t in set(tokenize(doc)):
                    df[t] += 1
            self.field_default_idf[field] = math.log((1 + total_docs) / 1.0) + 1.0
            self.field_idf[field] = {
                t: math.log((1 + total_docs) / (1 + cnt)) + 1.0 for t, cnt in df.items()
            }

        # Keep whole_text aliases for backward compatibility
        self.idf = self.field_idf["whole_text"]
        self.default_idf = self.field_default_idf["whole_text"]

        self.corpus_tfidf = {field: [] for field in FIELDS}
        for pid in self.corpus_pids:
            p = self.papers[pid]
            f_map = self.paper_facets.get(pid, {})
            self.corpus_tfidf["whole_text"].append(
                build_tfidf_vector(
                    f"{p.title} {p.abstract}",
                    self.field_idf["whole_text"],
                    self.field_default_idf["whole_text"],
                )
            )
            for f_key in FACETS:
                txt = " ".join(f_map.get(f_key, []))
                self.corpus_tfidf[f_key].append(
                    build_tfidf_vector(
                        txt, self.field_idf[f_key], self.field_default_idf[f_key]
                    )
                    if txt
                    else {}
                )

        self.conf_train_tfidf = {field: [] for field in FIELDS}
        for r in self.conf_train_pool:
            f_map = r.get("facets") or {}
            self.conf_train_tfidf["whole_text"].append(
                build_tfidf_vector(
                    f"{r.get('title', '')} {r.get('abstract', '')}",
                    self.field_idf["whole_text"],
                    self.field_default_idf["whole_text"],
                )
            )
            for f_key in FACETS:
                txt = " ".join(f_map.get(f_key, []))
                self.conf_train_tfidf[f_key].append(
                    build_tfidf_vector(
                        txt, self.field_idf[f_key], self.field_default_idf[f_key]
                    )
                    if txt
                    else {}
                )

    def _hydrate_precomputed_facets(
        self, raw_model_facets: Dict[str, List[Dict]], title: str, abstract: str
    ) -> Dict[FacetKey, FacetOutput]:
        result: Dict[FacetKey, FacetOutput] = {}
        for f_key in FACETS:
            raw_items = raw_model_facets.get(f_key) or []
            concepts: List[FacetConcept] = []
            for entry in raw_items:
                concept_text = str(entry.get("concept", "")).strip()
                if not concept_text:
                    continue
                ev_spans: List[EvidenceSpan] = []
                for ev in entry.get("evidences") or []:
                    quote = str(ev.get("quote", "")).strip()
                    src = ev.get("source_field", "abstract")
                    if src not in ("title", "abstract"):
                        src = "abstract"
                    target_text = title if src == "title" else abstract
                    if quote:
                        ev_spans.append(make_evidence_span(target_text, quote, src))
                concepts.append(FacetConcept(concept=concept_text, evidences=ev_spans))
            result[f_key] = FacetOutput(
                status="ok" if concepts else "empty",
                items=concepts,
            )
        return result

    def _extract_heuristic_facets(self, title: str, abstract: str) -> Dict[FacetKey, FacetOutput]:
        """Fallback only for LIVE mode when GPU LLM worker is not enabled."""
        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", abstract) if s.strip()]
        s0 = sentences[0] if sentences else abstract[:140]
        s1 = sentences[1] if len(sentences) > 1 else ""
        s_last = sentences[-1] if len(sentences) > 2 else ""

        return {
            "problem": FacetOutput(
                status="ok",
                items=[
                    FacetConcept(
                        concept=f"Problem addressed in {title[:60]}",
                        evidences=[make_evidence_span(abstract, s0, "abstract")],
                    )
                ],
            ),
            "task": FacetOutput(
                status="ok",
                items=[
                    FacetConcept(
                        concept=title,
                        evidences=[make_evidence_span(title, title, "title")],
                    )
                ],
            ),
            "method": FacetOutput(
                status="ok" if s1 else "empty",
                items=(
                    [
                        FacetConcept(
                            concept="Methodology described in abstract",
                            evidences=[make_evidence_span(abstract, s1, "abstract")],
                        )
                    ]
                    if s1
                    else []
                ),
            ),
            "dataset": FacetOutput(status="empty", items=[]),
            "contribution": FacetOutput(
                status="ok" if s_last else "empty",
                items=(
                    [
                        FacetConcept(
                            concept="Primary findings and contributions",
                            evidences=[make_evidence_span(abstract, s_last, "abstract")],
                        )
                    ]
                    if s_last
                    else []
                ),
            ),
        }

    def _query_facet_texts(self, analysis: AnalysisDetail) -> Dict[str, str]:
        out: Dict[str, str] = {
            "whole_text": f"{analysis.title.strip()}. {analysis.abstract.strip()}".strip(". ")
        }
        for f_key in FACETS:
            f_out = analysis.facets.get(f_key)
            if f_out and f_out.items:
                out[f_key] = "; ".join(item.concept.strip() for item in f_out.items if item.concept.strip())
            else:
                out[f_key] = ""
        return out

    def _compute_rankings(
        self,
        analysis_id: str,
        embedding_model: str = "tfidf",
        paper_method: str = "whole_text",
        conf_method: str = "fulltext_softmax",
        target_facet: str = "overall",
    ) -> None:
        conf_method = normalize_conf_method(conf_method)
        target_facet = normalize_target_facet(target_facet)
        analysis = self.analyses[analysis_id]
        q_title_norm = analysis.title.strip().lower()
        q_texts = self._query_facet_texts(analysis)
        has_any_facet = any(bool(q_texts[f]) for f in FACETS)

        emb_key = normalize_embedding_model(embedding_model)
        use_dense = (
            emb_key in ("bert-base", "specter2", "sbert-mpnet")
            and bool(self.dense_corpus.get(emb_key))
            and bool(self.dense_conf_train.get(emb_key))
        )

        if use_dense:
            try:
                self._compute_rankings_dense(
                    analysis_id,
                    q_title_norm,
                    q_texts,
                    has_any_facet,
                    paper_method,
                    conf_method,
                    emb_key=emb_key,
                    target_facet=target_facet,
                )
                return
            except Exception:
                pass

        self._compute_rankings_tfidf(
            analysis_id,
            q_title_norm,
            q_texts,
            has_any_facet,
            paper_method,
            conf_method,
            target_facet=target_facet,
        )

    def _compute_rankings_dense(
        self,
        analysis_id: str,
        q_title_norm: str,
        q_texts: Dict[str, str],
        has_any_facet: bool,
        paper_method: str,
        conf_method: str,
        emb_key: str = "bert-base",
        target_facet: str = "overall",
    ) -> None:
        dense_model = self._get_dense_model(emb_key)
        corpus_mat = self.dense_corpus[emb_key]
        corpus_mask = self.dense_corpus_mask[emb_key]
        train_mat = self.dense_conf_train[emb_key]
        train_mask = self.dense_conf_train_mask[emb_key]
        emb_slug = "sbert_mpnet" if emb_key == "sbert-mpnet" else ("specter2" if emb_key == "specter2" else "bert")
        emb_scorer_tag = "sbert_mpnet" if emb_key == "sbert-mpnet" else ("specter2" if emb_key == "specter2" else "bert_base")

        q_vecs: Dict[str, Optional[np.ndarray]] = {}
        non_empty_fields = [f for f in FIELDS if q_texts.get(f)]
        if non_empty_fields:
            embs = dense_model.encode(
                [q_texts[f] for f in non_empty_fields],
                normalize_embeddings=True,
                show_progress_bar=False,
                convert_to_numpy=True,
            )
            for idx, f in enumerate(non_empty_fields):
                q_vecs[f] = embs[idx].astype(np.float32)
        for f in FIELDS:
            q_vecs.setdefault(f, None)

        # 1. Paper Recommendation (Overall BO or Facet-specific BF4 matching exp_b/multifacet_v1)
        n_papers = len(self.corpus_pids)
        qv_full = q_vecs.get("whole_text")
        full_sims = (
            np.clip(corpus_mat["whole_text"] @ qv_full, 0.0, 1.0)
            if qv_full is not None
            else np.zeros(n_papers, dtype=np.float32)
        )
        per_facet_sims: Dict[FacetKey, np.ndarray] = {}
        for f_key in FACETS:
            qv = q_vecs.get(f_key)
            if qv is not None:
                raw = np.clip(corpus_mat[f_key] @ qv, 0.0, 1.0)
                valid = corpus_mask[f_key]
                per_facet_sims[f_key] = np.where(valid, raw, 0.0)
            else:
                per_facet_sims[f_key] = np.zeros(n_papers, dtype=np.float32)

        if target_facet in FACETS:
            beta = BF4_BETA_DENSE
            qv_t = q_vecs.get(target_facet)
            if qv_t is not None:
                raw_t = np.clip(corpus_mat[target_facet] @ qv_t, 0.0, 1.0)
                valid_t = corpus_mask[target_facet]
                # Exp-B multifacet_v1 policy: fallback missing facet score to full-text similarity G
                facet_t_eff = np.where(valid_t, raw_t, full_sims)
            else:
                facet_t_eff = full_sims
            total_scores = beta * full_sims + (1.0 - beta) * facet_t_eff
            paper_score_unit = f"bf4_{target_facet}_{emb_slug}_cosine (0–1)"
        elif paper_method == "bo4_hybrid" and has_any_facet:
            bo4_alpha, bo4_weights = BO4_CONFIG_BY_EMB.get(emb_key, BO4_CONFIG_BY_EMB["sbert-mpnet"])
            w_scores = np.zeros(n_papers, dtype=np.float32)
            for f_key in FACETS:
                w_f = bo4_weights[f_key]
                if w_f <= 0.0:
                    continue
                qv = q_vecs.get(f_key)
                if qv is not None:
                    raw = np.clip(corpus_mat[f_key] @ qv, 0.0, 1.0)
                    valid = corpus_mask[f_key]
                    f_eff = np.where(valid, raw, full_sims)
                else:
                    f_eff = full_sims
                w_scores += w_f * f_eff
            total_scores = bo4_alpha * full_sims + (1.0 - bo4_alpha) * w_scores
            paper_score_unit = f"bo4_hybrid_{emb_slug}_cosine (0–1)"
        elif paper_method == "whole_text" or not has_any_facet:
            total_scores = full_sims
            paper_score_unit = f"whole_text_{emb_slug}_cosine (0–1)"
        else:
            weights = {f: 0.20 for f in FACETS} if paper_method == "equal_facets" else FIXED_WEIGHTS
            weighted_sum = np.zeros(n_papers, dtype=np.float32)
            weight_denom = np.zeros(n_papers, dtype=np.float32)
            for f_key in FACETS:
                qv = q_vecs.get(f_key)
                if qv is not None:
                    valid = corpus_mask[f_key]
                    raw = per_facet_sims[f_key]
                    weighted_sum += np.where(valid, weights[f_key] * raw, 0.0)
                    weight_denom += np.where(valid, weights[f_key], 0.0)
            total_scores = np.where(weight_denom > 0.0, weighted_sum / np.maximum(weight_denom, 1e-8), 0.0)
            paper_score_unit = (
                f"equal_5facet_{emb_slug}_cosine (0–1)"
                if paper_method == "equal_facets"
                else f"weighted_5facet_{emb_slug}_cosine (0–1)"
            )

        paper_items: List[Tuple[float, int, PaperRecommendationItem]] = []
        for i, pid in enumerate(self.corpus_pids):
            p = self.papers[pid]
            if p.title.strip().lower() == q_title_norm:
                continue
            sim = float(total_scores[i])
            supporting = sorted(
                [f for f in FACETS if per_facet_sims[f][i] > 0.15],
                key=lambda f: -float(per_facet_sims[f][i]),
            )[:3]
            if not supporting:
                supporting = ["problem", "task", "method"]
            paper_items.append(
                (
                    sim,
                    i,
                    PaperRecommendationItem(
                        rank=0,
                        paper_id=pid,
                        title=p.title,
                        authors=p.authors,
                        year=p.year,
                        venue=p.venue,
                        total_score=round(sim, 4),
                        score_unit=paper_score_unit,
                        supporting_facets=supporting,
                    ),
                )
            )
        paper_items.sort(key=lambda x: (-x[0], x[2].paper_id))
        ranked_papers: List[PaperRecommendationItem] = []
        top_facet_cache: Dict[str, Dict[FacetKey, float]] = {}
        for rank_idx, (_, corp_i, item) in enumerate(paper_items[:50], start=1):
            item.rank = rank_idx
            ranked_papers.append(item)
            top_facet_cache[item.paper_id] = {
                f_key: round(float(per_facet_sims[f_key][corp_i]), 4) for f_key in FACETS
            }
        self.paper_rankings_cache[analysis_id] = ranked_papers
        self.paper_per_facet_sims[analysis_id] = top_facet_cache

        # 2. Conference Recommendation on 602 Train papers
        n_train = len(self.conf_train_pool)
        train_whole_sims = (
            np.clip(train_mat["whole_text"] @ q_vecs["whole_text"], 0.0, 1.0)
            if q_vecs["whole_text"] is not None
            else np.zeros(n_train, dtype=np.float32)
        )
        train_facet_sims: Dict[FacetKey, np.ndarray] = {}
        for f_key in FACETS:
            qv = q_vecs.get(f_key)
            if qv is not None:
                raw = np.clip(train_mat[f_key] @ qv, 0.0, 1.0)
                train_facet_sims[f_key] = np.where(train_mask[f_key], raw, -1.0)
            else:
                train_facet_sims[f_key] = np.full(n_train, -1.0, dtype=np.float32)

        self._rank_conferences_knn(
            analysis_id,
            conf_method=conf_method,
            train_whole_sims=train_whole_sims,
            train_facet_sims=train_facet_sims,
            emb_label=emb_slug,
            q_title_norm=q_title_norm,
        )
        self.analysis_meta[analysis_id] = {
            "embedding": emb_key,
            "paper_method": paper_method,
            "conf_method": conf_method,
            "target_facet": target_facet,
            "paper_scorer": (
                f"paper_bf4_{target_facet}_{emb_scorer_tag}"
                if target_facet in FACETS
                else f"paper_{paper_method}_{emb_scorer_tag}"
            ),
            "conf_scorer": f"conf_{conf_method}_{emb_scorer_tag}",
        }

    def _compute_rankings_tfidf(
        self,
        analysis_id: str,
        q_title_norm: str,
        q_texts: Dict[str, str],
        has_any_facet: bool,
        paper_method: str,
        conf_method: str,
        target_facet: str = "overall",
    ) -> None:
        q_vecs: Dict[str, Dict[str, float]] = {
            field: build_tfidf_vector(
                q_texts.get(field, ""),
                self.field_idf.get(field, self.idf),
                self.field_default_idf.get(field, self.default_idf),
            )
            for field in FIELDS
        }

        # 1. Paper Recommendation (Overall BO or Facet-specific BF4 matching exp_b/multifacet_v1)
        use_bf4 = target_facet in FACETS
        use_bo4 = (not use_bf4) and paper_method == "bo4_hybrid" and has_any_facet
        use_whole = (not use_bf4) and (not use_bo4) and (paper_method == "whole_text" or not has_any_facet)
        weights = {f: 0.20 for f in FACETS} if paper_method == "equal_facets" else FIXED_WEIGHTS
        bo4_alpha, bo4_weights = BO4_CONFIG_BY_EMB["tfidf"]
        paper_score_unit = (
            f"bf4_{target_facet}_tfidf_cosine (0–1)"
            if use_bf4
            else (
                "bo4_hybrid_tfidf_cosine (0–1)"
                if use_bo4
                else (
                    "whole_text_tfidf_cosine (0–1)"
                    if use_whole
                    else (
                        "equal_5facet_tfidf_cosine (0–1)"
                        if paper_method == "equal_facets"
                        else "weighted_5facet_tfidf_cosine (0–1)"
                    )
                )
            )
        )

        paper_items: List[Tuple[float, PaperRecommendationItem]] = []
        for i, pid in enumerate(self.corpus_pids):
            p = self.papers[pid]
            if p.title.strip().lower() == q_title_norm:
                continue
            if use_bf4:
                g_score = sparse_cosine(q_vecs["whole_text"], self.corpus_tfidf["whole_text"][i])
                qv_t = q_vecs[target_facet]
                cv_t = self.corpus_tfidf[target_facet][i]
                f_t = sparse_cosine(qv_t, cv_t) if (qv_t and cv_t) else g_score
                score = BF4_BETA_TFIDF * g_score + (1.0 - BF4_BETA_TFIDF) * f_t
                supporting = [target_facet]  # type: ignore[list-item]
            elif use_bo4:
                g_score = sparse_cosine(q_vecs["whole_text"], self.corpus_tfidf["whole_text"][i])
                w_val = 0.0
                facet_scores_bo4: Dict[FacetKey, float] = {}
                for f_key in FACETS:
                    qv = q_vecs[f_key]
                    cv = self.corpus_tfidf[f_key][i]
                    s_f = sparse_cosine(qv, cv) if (qv and cv) else g_score
                    facet_scores_bo4[f_key] = s_f if (qv and cv) else 0.0
                    w_val += bo4_weights[f_key] * s_f
                score = bo4_alpha * g_score + (1.0 - bo4_alpha) * w_val
                supporting = sorted(
                    [f for f in FACETS if facet_scores_bo4[f] > 0.0],
                    key=lambda f: -facet_scores_bo4[f],
                )[:3] or ["problem", "task"]
            elif use_whole:
                score = sparse_cosine(q_vecs["whole_text"], self.corpus_tfidf["whole_text"][i])
                supporting = ["problem", "task", "method"]
            else:
                weighted_sum = 0.0
                weight_denom = 0.0
                facet_scores: Dict[FacetKey, float] = {}
                for f_key in FACETS:
                    qv = q_vecs[f_key]
                    cv = self.corpus_tfidf[f_key][i]
                    if qv and cv:
                        s_f = sparse_cosine(qv, cv)
                        facet_scores[f_key] = s_f
                        weighted_sum += weights[f_key] * s_f
                        weight_denom += weights[f_key]
                    else:
                        facet_scores[f_key] = 0.0
                score = (weighted_sum / weight_denom) if weight_denom > 0.0 else 0.0
                supporting = sorted(
                    [f for f in FACETS if facet_scores[f] > 0.0],
                    key=lambda f: -facet_scores[f],
                )[:3]

            paper_items.append(
                (
                    score,
                    PaperRecommendationItem(
                        rank=0,
                        paper_id=pid,
                        title=p.title,
                        authors=p.authors,
                        year=p.year,
                        venue=p.venue,
                        total_score=round(score, 4),
                        score_unit=paper_score_unit,
                        supporting_facets=supporting or ["problem", "task", "method"],
                    ),
                )
            )
        paper_items.sort(key=lambda x: (-x[0], x[1].paper_id))
        ranked_papers: List[PaperRecommendationItem] = []
        for i, (_, item) in enumerate(paper_items[:50], start=1):
            item.rank = i
            ranked_papers.append(item)
        self.paper_rankings_cache[analysis_id] = ranked_papers
        self.paper_per_facet_sims.pop(analysis_id, None)

        # 2. Conference Recommendation on 602 Train papers
        n_train = len(self.conf_train_pool)
        train_whole_sims = np.zeros(n_train, dtype=np.float32)
        if q_vecs["whole_text"]:
            for i in range(n_train):
                train_whole_sims[i] = sparse_cosine(q_vecs["whole_text"], self.conf_train_tfidf["whole_text"][i])

        train_facet_sims: Dict[FacetKey, np.ndarray] = {}
        for f_key in FACETS:
            qv = q_vecs[f_key]
            arr = np.full(n_train, -1.0, dtype=np.float32)
            if qv:
                for i in range(n_train):
                    pv = self.conf_train_tfidf[f_key][i]
                    if pv:
                        arr[i] = sparse_cosine(qv, pv)
            train_facet_sims[f_key] = arr

        self._rank_conferences_knn(
            analysis_id,
            conf_method=conf_method,
            train_whole_sims=train_whole_sims,
            train_facet_sims=train_facet_sims,
            emb_label="tfidf",
            q_title_norm=q_title_norm,
        )
        self.analysis_meta[analysis_id] = {
            "embedding": "tfidf",
            "paper_method": paper_method,
            "conf_method": conf_method,
            "target_facet": target_facet,
            "paper_scorer": (
                f"paper_bf4_{target_facet}_tfidf"
                if target_facet in FACETS
                else f"paper_{paper_method}_tfidf"
            ),
            "conf_scorer": f"conf_{conf_method}_tfidf",
        }

    def _rank_conferences_knn(
        self,
        analysis_id: str,
        conf_method: str,
        train_whole_sims: np.ndarray,
        train_facet_sims: Dict[FacetKey, np.ndarray],
        emb_label: str,
        q_title_norm: str = "",
    ) -> None:
        """Implements the locked feat/conf-v2 venue aggregation methods:
        1. fulltext_softmax: Temperature-scaled softmax voting over Top-30 whole-text neighbors (tau=0.02).
        2. paper_first_knn: Paper-First Sum-kNN (k=25) with Locked w*_ExpB (0.40/0.20/0.20/0.10/0.10) & dynamic renorm.
        3. facet_first_top_m: Per-Facet Venue Top-3 mean with Locked w*_ExpB (0.40/0.20/0.20/0.10/0.10) & dynamic renorm.
        4. facet_first_venue_aligned: Per-Facet Venue Top-3 mean with Venue-Aligned Equal weights (0.20×5) & dynamic renorm.
        5. adaptive_fusion: [Reference] Coverage-Aware Adaptive Fusion (beta=0.3) of z-scored fulltext_softmax + facet_first_top_m.
        """
        conf_method = normalize_conf_method(conf_method)
        n_train = len(self.conf_train_pool)
        score_unit = f"{conf_method}_{emb_label} (0–1)"

        # Filter out self-match (same title as manuscript)
        valid_indices: List[int] = []
        for i in range(n_train):
            row_title_norm = (self.conf_train_pool[i].get("title") or "").strip().lower()
            if q_title_norm and row_title_norm == q_title_norm:
                continue
            valid_indices.append(i)

        # Group valid train indices by venue
        venue_indices: Dict[str, List[int]] = defaultdict(list)
        for i in valid_indices:
            cid = self.conf_train_pool[i]["conference_id"]
            venue_indices[cid].append(i)

        # Encoder-specific CV-locked hyperparameters (CONFERENCE_SLIDE_OUTLINE.md — Slide Backup)
        is_specter = emb_label == "specter2"
        softmax_k = CONF_SPECTER_SOFTMAX_K if is_specter else CONF_SOFTMAX_K
        softmax_tau = CONF_SPECTER_SOFTMAX_TAU if is_specter else CONF_SOFTMAX_TAU
        facet_top_m = CONF_SPECTER_FACET_FIRST_TOP_M if is_specter else CONF_FACET_FIRST_TOP_M

        # ------------------------------------------------------------------
        # 1a. Full-text temp_softmax (BERT/TF-IDF: k=30, tau=0.02; SPECTER2: k=25, tau=0.05)
        # ------------------------------------------------------------------
        whole_rows: List[Tuple[float, str, int]] = [
            (float(train_whole_sims[i]), self.conf_train_pool[i]["paper_id"], i)
            for i in valid_indices
        ]
        whole_rows.sort(key=lambda x: (-x[0], x[1]))
        top_k_whole = whole_rows[:softmax_k]

        fulltext_scores: Dict[str, float] = {cid: 0.0 for cid in self.conf_cids}
        if top_k_whole:
            max_sim = top_k_whole[0][0]
            exps = [math.exp((sim - max_sim) / softmax_tau) for sim, _, _ in top_k_whole]
            total_exp = sum(exps)
            if total_exp > 0.0:
                for (_, _, idx), weight in zip(top_k_whole, exps):
                    cid = self.conf_train_pool[idx]["conference_id"]
                    if cid in fulltext_scores:
                        fulltext_scores[cid] += weight / total_exp

        # ------------------------------------------------------------------
        # 1b. Full-text Prior-Norm (k=30, tau=0.20, alpha=0.5 — rescues Tail venues)
        # ------------------------------------------------------------------
        top_k_prior = whole_rows[:CONF_PRIOR_NORM_K]
        prior_raw: Dict[str, float] = {cid: 0.0 for cid in self.conf_cids}
        if top_k_prior:
            max_sim_p = top_k_prior[0][0]
            exps_p = [math.exp((sim - max_sim_p) / CONF_PRIOR_NORM_TAU) for sim, _, _ in top_k_prior]
            total_exp_p = sum(exps_p)
            if total_exp_p > 0.0:
                for (_, _, idx), weight in zip(top_k_prior, exps_p):
                    cid = self.conf_train_pool[idx]["conference_id"]
                    if cid in prior_raw:
                        prior_raw[cid] += weight / total_exp_p
        prior_adjusted: Dict[str, float] = {}
        for cid in self.conf_cids:
            v_cnt = max(1, len(venue_indices.get(cid, [])))
            prior_adjusted[cid] = prior_raw[cid] / (v_cnt ** CONF_PRIOR_NORM_ALPHA)
        total_prior_adj = sum(prior_adjusted.values())
        prior_norm_scores: Dict[str, float] = {
            cid: (prior_adjusted[cid] / total_prior_adj if total_prior_adj > 0.0 else 0.0)
            for cid in self.conf_cids
        }

        # ------------------------------------------------------------------
        # 2a. Paper-First Equal-weight (0.20 x 5 + Dynamic Renorm)
        #     - BERT/TF-IDF: Temp-Softmax (k=25, tau=0.20)
        #     - SPECTER2: Sum-kNN (k=25)
        # ------------------------------------------------------------------
        paper_equal_rows: List[Tuple[float, str, int]] = []
        for i in valid_indices:
            num = 0.0
            den = 0.0
            for f_key in FACETS:
                s_f = float(train_facet_sims[f_key][i])
                if s_f >= 0.0:
                    num += 0.20 * s_f
                    den += 0.20
            if den > 0.0:
                paper_equal_rows.append((num / den, self.conf_train_pool[i]["paper_id"], i))
        paper_equal_rows.sort(key=lambda x: (-x[0], x[1]))
        top_k_pe = paper_equal_rows[:CONF_PAPER_FIRST_K]
        paper_equal_raw: Dict[str, float] = {cid: 0.0 for cid in self.conf_cids}
        if top_k_pe:
            if is_specter:
                total_pe = 0.0
                for sim, _, idx in top_k_pe:
                    cid = self.conf_train_pool[idx]["conference_id"]
                    if cid in paper_equal_raw:
                        paper_equal_raw[cid] += sim
                        total_pe += sim
                paper_equal_display: Dict[str, float] = {
                    cid: (paper_equal_raw[cid] / total_pe if total_pe > 0.0 else 0.0)
                    for cid in self.conf_cids
                }
            else:
                max_pe = top_k_pe[0][0]
                exps_pe = [math.exp((sim - max_pe) / 0.20) for sim, _, _ in top_k_pe]
                tot_exp_pe = sum(exps_pe)
                for (_, _, idx), wt in zip(top_k_pe, exps_pe):
                    cid = self.conf_train_pool[idx]["conference_id"]
                    if cid in paper_equal_raw and tot_exp_pe > 0.0:
                        paper_equal_raw[cid] += wt / tot_exp_pe
                paper_equal_display = dict(paper_equal_raw)
        else:
            paper_equal_display = {cid: 0.0 for cid in self.conf_cids}

        # ------------------------------------------------------------------
        # 2b. Paper-First Sum-kNN (k=25) with Locked w*_ExpB & Dynamic Renorm
        # ------------------------------------------------------------------
        paper_first_rows: List[Tuple[float, str, int]] = []
        for i in valid_indices:
            num = 0.0
            den = 0.0
            for f_key in FACETS:
                s_f = float(train_facet_sims[f_key][i])
                if s_f >= 0.0:
                    w_f = CONF_LOCKED_WEIGHTS[f_key]
                    num += w_f * s_f
                    den += w_f
            if den > 0.0:
                paper_first_rows.append((num / den, self.conf_train_pool[i]["paper_id"], i))
        paper_first_rows.sort(key=lambda x: (-x[0], x[1]))
        top_k_pf = paper_first_rows[:CONF_PAPER_FIRST_K]

        paper_first_raw: Dict[str, float] = {cid: 0.0 for cid in self.conf_cids}
        total_pf_sum = 0.0
        for sim, _, idx in top_k_pf:
            cid = self.conf_train_pool[idx]["conference_id"]
            if cid in paper_first_raw:
                paper_first_raw[cid] += sim
                total_pf_sum += sim
        paper_first_display: Dict[str, float] = {
            cid: (paper_first_raw[cid] / total_pf_sum if total_pf_sum > 0.0 else 0.0)
            for cid in self.conf_cids
        }

        # ------------------------------------------------------------------
        # 3 & 4. Facet-First: Per-Facet Venue Top-m (m=3)
        #        - Locked w*_ExpB (0.40/0.20/0.20/0.10/0.10)
        #        - Venue-Aligned (0.20 × 5)
        # ------------------------------------------------------------------
        query_facet_mask: Dict[FacetKey, bool] = {
            f_key: bool(any(float(train_facet_sims[f_key][i]) >= 0.0 for i in valid_indices))
            for f_key in FACETS
        }
        g_q = sum(CONF_LOCKED_WEIGHTS[f_key] for f_key in FACETS if query_facet_mask[f_key])

        facet_first_scores: Dict[str, float] = {}
        facet_first_valid: Dict[str, bool] = {}
        venue_aligned_scores: Dict[str, float] = {}
        venue_aligned_valid: Dict[str, bool] = {}
        venue_per_facet_top_m: Dict[str, Dict[FacetKey, float]] = {}

        for cid in self.conf_cids:
            v_idxs = venue_indices.get(cid, [])
            num_locked = 0.0
            den_locked = 0.0
            num_aligned = 0.0
            den_aligned = 0.0
            per_f_scores: Dict[FacetKey, float] = {}
            for f_key in FACETS:
                if not query_facet_mask[f_key]:
                    continue
                valid_f_sims = sorted(
                    [
                        (float(train_facet_sims[f_key][i]), self.conf_train_pool[i]["paper_id"])
                        for i in v_idxs
                        if float(train_facet_sims[f_key][i]) >= 0.0
                    ],
                    key=lambda x: (-x[0], x[1]),
                )
                if not valid_f_sims:
                    continue
                m_eff = min(facet_top_m, len(valid_f_sims))
                r_vf = sum(s for s, _ in valid_f_sims[:m_eff]) / m_eff
                per_f_scores[f_key] = r_vf

                w_l = CONF_LOCKED_WEIGHTS[f_key]
                num_locked += w_l * r_vf
                den_locked += w_l

                w_a = CONF_VENUE_ALIGNED_WEIGHTS[f_key]
                num_aligned += w_a * r_vf
                den_aligned += w_a

            venue_per_facet_top_m[cid] = per_f_scores
            if den_locked > 0.0:
                facet_first_scores[cid] = num_locked / den_locked
                facet_first_valid[cid] = True
            else:
                facet_first_scores[cid] = 0.0
                facet_first_valid[cid] = False

            if den_aligned > 0.0:
                venue_aligned_scores[cid] = num_aligned / den_aligned
                venue_aligned_valid[cid] = True
            else:
                venue_aligned_scores[cid] = 0.0
                venue_aligned_valid[cid] = False

        self.conf_venue_facet_scores[analysis_id] = venue_per_facet_top_m

        # ------------------------------------------------------------------
        # 5. Coverage-Aware Adaptive Fusion (beta=0.3) via per-query z-score
        # ------------------------------------------------------------------
        def _zscore_dict(score_map: Dict[str, float], valid_map: Optional[Dict[str, bool]] = None) -> Dict[str, float]:
            vals = [
                score_map[cid]
                for cid in self.conf_cids
                if (valid_map is None or valid_map.get(cid, False)) and math.isfinite(score_map[cid])
            ]
            if not vals:
                return {cid: 0.0 for cid in self.conf_cids}
            mean_v = float(np.mean(vals))
            std_v = float(np.std(vals))
            z_out: Dict[str, float] = {}
            valid_zs: List[float] = []
            for cid in self.conf_cids:
                is_ok = (valid_map is None or valid_map.get(cid, False)) and math.isfinite(score_map[cid])
                if is_ok:
                    z_val = 0.0 if std_v < 1e-12 else (score_map[cid] - mean_v) / (std_v + 1e-8)
                    z_out[cid] = z_val
                    valid_zs.append(z_val)
            fill_val = (min(valid_zs) - 1.0) if valid_zs else 0.0
            for cid in self.conf_cids:
                z_out.setdefault(cid, fill_val)
            return z_out

        z_full = _zscore_dict(fulltext_scores)
        z_facet = _zscore_dict(facet_first_scores, facet_first_valid)
        alpha_facet = CONF_ADAPTIVE_BETA * g_q
        adaptive_z: Dict[str, float] = {
            cid: (1.0 - alpha_facet) * z_full[cid] + alpha_facet * z_facet[cid]
            for cid in self.conf_cids
        }

        active_weights = (
            CONF_VENUE_ALIGNED_WEIGHTS
            if conf_method in ("facet_first_venue_aligned", "paper_first_equal")
            else CONF_LOCKED_WEIGHTS
        )

        # ------------------------------------------------------------------
        # Build representative historical neighbors per venue for explanation
        # ------------------------------------------------------------------
        self.conf_voting_neighbors[analysis_id] = {}
        for cid in self.conf_cids:
            v_idxs = venue_indices.get(cid, [])
            venue_neighbors: List[Tuple[float, Dict, List[FacetKey], Dict[FacetKey, float]]] = []
            for i in v_idxs:
                row = self.conf_train_pool[i]
                per_facet_row: Dict[FacetKey, float] = {
                    f_key: float(train_facet_sims[f_key][i]) for f_key in FACETS
                }
                if conf_method in ("fulltext_softmax", "fulltext_prior_norm"):
                    sim = float(train_whole_sims[i])
                    top_f: List[FacetKey] = []
                else:
                    w_num = 0.0
                    w_den = 0.0
                    contrib: List[Tuple[float, FacetKey]] = []
                    for f_key in FACETS:
                        s_f = per_facet_row[f_key]
                        if s_f >= 0.0:
                            w_f = active_weights[f_key]
                            w_num += w_f * s_f
                            w_den += w_f
                            if s_f > 0.0:
                                contrib.append((w_f * s_f, f_key))
                    facet_paper_sim = (w_num / w_den) if w_den > 0.0 else 0.0
                    if conf_method == "adaptive_fusion":
                        sim = (1.0 - alpha_facet) * float(train_whole_sims[i]) + alpha_facet * facet_paper_sim
                    else:
                        sim = facet_paper_sim
                    top_f = [f for _, f in sorted(contrib, key=lambda x: -x[0])[:3]]
                venue_neighbors.append((sim, row, top_f, per_facet_row))
            venue_neighbors.sort(key=lambda x: (-x[0], x[1]["paper_id"]))
            self.conf_voting_neighbors[analysis_id][cid] = venue_neighbors[:10]

        # ------------------------------------------------------------------
        # Final ranked conference list
        # ------------------------------------------------------------------
        c_items: List[Tuple[float, ConferenceRecommendationItem]] = []
        for cid in self.conf_cids:
            conf = self.conferences[cid]
            per_f = venue_per_facet_top_m.get(cid, {})
            if conf_method == "fulltext_softmax":
                sort_key = fulltext_scores[cid]
                display_score = fulltext_scores[cid]
                prominent: List[FacetKey] = []
            elif conf_method == "fulltext_prior_norm":
                sort_key = prior_norm_scores[cid]
                display_score = prior_norm_scores[cid]
                prominent = []
            elif conf_method == "paper_first_equal":
                sort_key = paper_equal_raw[cid]
                display_score = paper_equal_display[cid]
                prominent = [
                    f for f, _ in sorted(per_f.items(), key=lambda x: -x[1] * CONF_VENUE_ALIGNED_WEIGHTS[x[0]])[:3]
                ]
            elif conf_method == "paper_first_knn":
                sort_key = paper_first_raw[cid]
                display_score = paper_first_display[cid]
                prominent = [
                    f for f, _ in sorted(per_f.items(), key=lambda x: -x[1] * CONF_LOCKED_WEIGHTS[x[0]])[:3]
                ]
            elif conf_method == "facet_first_top_m":
                sort_key = facet_first_scores[cid] if facet_first_valid[cid] else -1.0
                display_score = facet_first_scores[cid] if facet_first_valid[cid] else 0.0
                prominent = [
                    f for f, _ in sorted(per_f.items(), key=lambda x: -x[1] * CONF_LOCKED_WEIGHTS[x[0]])[:3]
                ]
            elif conf_method == "facet_first_venue_aligned":
                sort_key = venue_aligned_scores[cid] if venue_aligned_valid[cid] else -1.0
                display_score = venue_aligned_scores[cid] if venue_aligned_valid[cid] else 0.0
                prominent = [
                    f for f, _ in sorted(per_f.items(), key=lambda x: -x[1] * CONF_VENUE_ALIGNED_WEIGHTS[x[0]])[:3]
                ]
            else:
                # adaptive_fusion: rank strictly by z-score, display monotonic sigmoid(z) in (0, 1)
                sort_key = adaptive_z[cid]
                display_score = sigmoid(adaptive_z[cid])
                prominent = [
                    f for f, _ in sorted(per_f.items(), key=lambda x: -x[1] * CONF_LOCKED_WEIGHTS[x[0]])[:3]
                ]

            c_items.append(
                (
                    sort_key,
                    ConferenceRecommendationItem(
                        rank=0,
                        conference_id=cid,
                        name=conf.name,
                        acronym=conf.acronym,
                        match_score=round(float(display_score), 4),
                        score_unit=score_unit,
                        prominent_facets=prominent,
                        historical_paper_count=conf.historical_paper_count,
                    ),
                )
            )
        c_items.sort(key=lambda x: (-x[0], x[1].conference_id))
        ranked_confs: List[ConferenceRecommendationItem] = []
        for i, (_, item) in enumerate(c_items, start=1):
            item.rank = i
            ranked_confs.append(item)
        self.conf_rankings_cache[analysis_id] = ranked_confs

    def get_health(self) -> HealthResponse:
        return HealthResponse(
            status="ok",
            api_version="v1",
            mode="fastapi-adapter",
            session_id=self.session_id,
        )

    def get_models(self) -> List[ModelInfo]:
        return self.models

    def get_runtime(self) -> RuntimeStatus:
        self.runtime.resident_models = self.model_runner.get_resident_models()
        if self.model_runner.enable_real_llm:
            self.runtime.loaded_model_key = self.model_runner.loaded_model_key
        return self.runtime

    async def start_load_model(self, model_key: str) -> LoadModelResponse:
        model = next((m for m in self.models if m.model_key == model_key), None)
        if not model:
            raise ValueError(f"Model không hợp lệ: {model_key}")
        if not model.supported:
            raise ValueError(model.unavailable_reason or f"Model {model_key} chưa được tải về máy cục bộ.")

        target_gpu = self.model_runner.get_model_gpu(model_key)
        gpu_busy_reason = self.model_runner.get_gpu_busy_reason(target_gpu)
        if gpu_busy_reason:
            raise ValueError(
                f"GPU {target_gpu} hiện {gpu_busy_reason}. Không thể nạp hoặc chuyển sang {model_key} trên GPU {target_gpu} lúc này — vui lòng đợi tác vụ hiện tại hoàn tất."
            )

        job_id = f"job_load_{uuid.uuid4().hex[:8]}"
        resident_map = self.model_runner.get_resident_models()
        is_pool_hit = model_key in resident_map
        self.runtime.intended_model_key = model_key
        self.runtime.worker_busy = True
        self.runtime.current_task = (
            f"Đang chuyển nhanh sang {model_key} (0s)"
            if is_pool_hit
            else f"Đang nạp {model_key} lên GPU {target_gpu}"
        )
        self.jobs[job_id] = JobResponse(
            job_id=job_id,
            job_type="load_model",
            status="running",
            stage="loading_model",
            stage_label=(
                f"Đang chuyển nhanh sang {model_key} (GPU {resident_map[model_key]})..."
                if is_pool_hit
                else f"Đang nạp {model_key} lên GPU {target_gpu}..."
            ),
            model_key=model_key,
        )

        async def _finish_load() -> None:
            try:
                await asyncio.to_thread(self.model_runner.load_model, model_key)
                self.runtime.loaded_model_key = model_key
                self.runtime.intended_model_key = model_key
                self.runtime.resident_models = self.model_runner.get_resident_models()
                self.runtime.last_error = None
                gid = self.runtime.resident_models.get(model_key, target_gpu)
                self.jobs[job_id] = JobResponse(
                    job_id=job_id,
                    job_type="load_model",
                    status="completed",
                    stage="completed",
                    stage_label=(
                        f"Đã chuyển nhanh sang {model_key} (0s • GPU {gid})"
                        if is_pool_hit
                        else f"Đã nạp {model_key} lên GPU {gid}"
                    ),
                    model_key=model_key,
                )
            except Exception as exc:
                self.runtime.resident_models = self.model_runner.get_resident_models()
                self.runtime.loaded_model_key = self.model_runner.loaded_model_key
                self.runtime.intended_model_key = self.model_runner.loaded_model_key
                self.runtime.last_error = str(exc)
                self.jobs[job_id] = JobResponse(
                    job_id=job_id,
                    job_type="load_model",
                    status="failed",
                    stage="failed",
                    stage_label=f"Lỗi nạp {model_key}",
                    model_key=model_key,
                    error=JobError(code="LOAD_MODEL_FAILED", message=str(exc), retryable=True),
                )
            finally:
                self.runtime.worker_busy = False
                self.runtime.current_task = None

        asyncio.create_task(_finish_load())
        return LoadModelResponse(job_id=job_id, intended_model_key=model_key, status="queued")

    def get_examples(self) -> List[ExampleSummary]:
        return [
            ExampleSummary(
                example_id=e.example_id,
                title=e.title,
                short_label=e.short_label,
                domain=e.domain,
                available_models=e.available_models,
            )
            for e in self.examples.values()
        ]

    def get_example(self, example_id: str) -> Optional[ExampleDetail]:
        if example_id in self.examples:
            return self.examples[example_id]
        alt_id = f"ex_{example_id.lower()}"
        if alt_id in self.examples:
            return self.examples[alt_id]
        return None

    async def create_analysis(self, req: CreateAnalysisRequest) -> CreateAnalysisResponse:
        if req.idempotency_key and req.idempotency_key in self.idempotency_map:
            return self.idempotency_map[req.idempotency_key]

        title = req.title.strip()
        abstract = req.abstract.strip()
        if not title or not abstract:
            raise ValueError("Title và Abstract đều bắt buộc.")

        embedding_model = getattr(req, "embedding_model", "tfidf") or "tfidf"
        paper_method = getattr(req, "paper_ranking_method", "whole_text") or "whole_text"
        conf_method = normalize_conf_method(getattr(req, "conference_ranking_method", "fulltext_softmax"))
        target_facet = normalize_target_facet(getattr(req, "target_facet", "overall"))
        needs_facets = not (
            paper_method == "whole_text"
            and conf_method in ("fulltext_softmax", "fulltext_prior_norm")
            and target_facet == "overall"
        )

        if req.mode == "precomputed":
            matched_ex = None
            for ex in self.examples.values():
                if ex.title.strip().lower() == title.lower() and ex.abstract.strip().lower() == abstract.lower():
                    matched_ex = ex
                    break
            if not matched_ex:
                raise ValueError(
                    "Chế độ Mẫu có sẵn chỉ áp dụng cho 168 bài mẫu Test khớp nguyên văn (không dùng dữ liệu giả lập)."
                )

            raw_model_facets = self.example_precomputed_facets.get(matched_ex.example_id, {}).get(req.model_key)
            if raw_model_facets is None:
                raise ValueError(
                    f"Chưa có kết quả tính trước từ LLM thật cho model {req.model_key} với bài mẫu này."
                )

            emb_tag = normalize_embedding_model(embedding_model)
            ana_id = f"ana_pre_{matched_ex.example_id}_{req.model_key}_{emb_tag}_{paper_method}_{conf_method}_{target_facet}"
            if ana_id not in self.analyses:
                t_r0 = time.perf_counter()
                facets = self._hydrate_precomputed_facets(raw_model_facets, title, abstract)
                model_info = next((m for m in self.models if m.model_key == req.model_key), None)
                self.analyses[ana_id] = AnalysisDetail(
                    analysis_id=ana_id,
                    title=title,
                    abstract=abstract,
                    extraction_status="completed",
                    paper_ranking_status="completed",
                    conference_ranking_status="completed",
                    facets=facets,
                    provenance=AnalysisProvenance(
                        model_key=req.model_key,
                        model_display_name=model_info.display_name if model_info else req.model_key,
                        source="precomputed",
                        prompt_version="exp_a_qlora_real",
                        adapter_version="ds300-demo-artifacts-2.0",
                        session_id=self.session_id,
                        created_at=datetime.now(timezone.utc).isoformat(),
                    ),
                    timings=AnalysisTimings(model_load_ms=0, extraction_ms=0, ranking_ms=0),
                )
                self._compute_rankings(
                    ana_id,
                    embedding_model=embedding_model,
                    paper_method=paper_method,
                    conf_method=conf_method,
                    target_facet=target_facet,
                )
                self.analyses[ana_id].timings.ranking_ms = max(1, int((time.perf_counter() - t_r0) * 1000))

            job_id = f"job_pre_{uuid.uuid4().hex[:8]}"
            self.jobs[job_id] = JobResponse(
                job_id=job_id,
                job_type="analysis",
                status="completed",
                stage="completed",
                stage_label=f"Hoàn tất (dữ liệu LLM thật: {req.model_key})",
                analysis_id=ana_id,
                model_key=req.model_key,
            )
            resp = CreateAnalysisResponse(
                analysis_id=ana_id,
                job_id=job_id,
                status="completed",
            )
            if req.idempotency_key:
                self.idempotency_map[req.idempotency_key] = resp
            return resp

        # Fast-path for Explore KB papers (when use_kb_cache=True and paper is already in 4,210 KB)
        if req.use_kb_cache:
            title_low = title.lower()
            matched_kb_pid = None
            for pid, p_obj in self.papers.items():
                if p_obj.title.strip().lower() == title_low:
                    matched_kb_pid = pid
                    break
            if matched_kb_pid and matched_kb_pid in self.paper_facets:
                emb_tag = normalize_embedding_model(embedding_model)
                ana_id = f"ana_kb_{matched_kb_pid.lower()}_{emb_tag}_{paper_method}_{conf_method}_{target_facet}"
                if ana_id not in self.analyses:
                    t_r0 = time.perf_counter()
                    raw_f = {
                        f: [{"concept": c, "evidences": []} for c in self.paper_facets[matched_kb_pid].get(f, [])]
                        for f in FACETS
                    }
                    facets = self._hydrate_precomputed_facets(raw_f, title, abstract)
                    self.analyses[ana_id] = AnalysisDetail(
                        analysis_id=ana_id,
                        title=title,
                        abstract=abstract,
                        extraction_status="completed",
                        paper_ranking_status="completed",
                        conference_ranking_status="completed",
                        facets=facets,
                        provenance=AnalysisProvenance(
                            model_key="Qwen3-4B",
                            model_display_name="Qwen3-4B-Instruct (KB)",
                            source="cache",
                            prompt_version="exp_a_qlora_real",
                            adapter_version="ds300-demo-artifacts-2.0",
                            session_id=self.session_id,
                            created_at=datetime.now(timezone.utc).isoformat(),
                        ),
                        timings=AnalysisTimings(model_load_ms=0, extraction_ms=0, ranking_ms=1),
                    )
                    self._compute_rankings(
                        ana_id,
                        embedding_model=embedding_model,
                        paper_method=paper_method,
                        conf_method=conf_method,
                        target_facet=target_facet,
                    )
                    self.analyses[ana_id].timings.ranking_ms = max(1, int((time.perf_counter() - t_r0) * 1000))
                job_id = f"job_kb_{uuid.uuid4().hex[:8]}"
                self.jobs[job_id] = JobResponse(
                    job_id=job_id,
                    job_type="analysis",
                    status="completed",
                    stage="completed",
                    stage_label="Hoàn tất (dữ liệu 5-Facet có sẵn trong kho)",
                    analysis_id=ana_id,
                    model_key="Qwen3-4B",
                )
                return CreateAnalysisResponse(
                    analysis_id=ana_id,
                    job_id=job_id,
                    status="completed",
                )

        # Live mode (quy tắc: chỉ suy luận trên model đã thực sự nằm trong VRAM và GPU đó KHÔNG đang nạp/bận)
        if needs_facets:
            target_gpu = self.model_runner.get_model_gpu(req.model_key)
            loading_mk = self.model_runner.get_loading_model_on_gpu(target_gpu)
            if loading_mk:
                raise ValueError(
                    f"GPU {target_gpu} đang bận nạp model {loading_mk}. Không được phép suy luận trên GPU {target_gpu} trong lúc đang nạp model — vui lòng đợi nạp xong hoặc chuyển sang model ở GPU khác."
                )
            gpu_busy_reason = self.model_runner.get_gpu_busy_reason(target_gpu)
            if gpu_busy_reason:
                raise ValueError(
                    f"GPU {target_gpu} hiện {gpu_busy_reason}. Vui lòng đợi hoàn tất rồi thử lại."
                )
            resident_map = self.model_runner.get_resident_models()
            if self.model_runner.enable_real_llm:
                if req.model_key not in resident_map:
                    raise ValueError(
                        f"Model {req.model_key} chưa được nạp trong VRAM (GPU {target_gpu}). Vui lòng mở nút 'Hệ thống' ở góc trên phải để nạp model trước khi phân tích."
                    )
            elif self.runtime.loaded_model_key != req.model_key:
                raise ValueError(
                    f"Model {req.model_key} chưa được nạp (hiện tại: {self.runtime.loaded_model_key})."
                )

        analysis_id = f"ana_{uuid.uuid4().hex[:10]}"
        job_id = f"job_{uuid.uuid4().hex[:10]}"

        model_info = next((m for m in self.models if m.model_key == req.model_key), None)
        self.analyses[analysis_id] = AnalysisDetail(
            analysis_id=analysis_id,
            title=title,
            abstract=abstract,
            extraction_status="running" if needs_facets else "completed",
            paper_ranking_status="pending",
            conference_ranking_status="pending",
            facets={f: FacetOutput(status="not_analyzed", items=[]) for f in FACETS},
            provenance=AnalysisProvenance(
                model_key=req.model_key if needs_facets else "Whole-Text (No LLM)",
                model_display_name=(
                    (model_info.display_name if model_info else req.model_key)
                    if needs_facets
                    else "Toàn văn (Không trích Facet)"
                ),
                source="live",
                prompt_version="v3.7-source-first" if needs_facets else "whole-text-direct",
                adapter_version="ds300-demo-artifacts-2.0",
                session_id=self.session_id,
                created_at=datetime.now(timezone.utc).isoformat(),
            ),
            timings=AnalysisTimings(),
        )

        self.jobs[job_id] = JobResponse(
            job_id=job_id,
            job_type="analysis",
            status="queued",
            stage="queued",
            stage_label="Đang chờ trong hàng đợi...",
            analysis_id=analysis_id,
            model_key=req.model_key,
        )

        async def _run_pipeline() -> None:
            ana = self.analyses[analysis_id]
            self.runtime.worker_busy = True
            self.runtime.current_task = f"Đang phân tích ({req.model_key})"
            try:
                if needs_facets:
                    t0 = time.perf_counter()
                    self.jobs[job_id] = JobResponse(
                        job_id=job_id,
                        job_type="analysis",
                        status="running",
                        stage="extracting",
                        stage_label=(
                            f"Đang chạy {req.model_key} trên GPU trích xuất 5 facet..."
                            if self.model_runner.enable_real_llm
                            else "Đang trích xuất 5 facet..."
                        ),
                        analysis_id=analysis_id,
                        model_key=req.model_key,
                    )
                    facets = await asyncio.to_thread(
                        self.model_runner.extract_facets, title, abstract, req.model_key
                    )
                    ana.facets = facets
                    ana.extraction_status = "completed"
                    ana.timings.extraction_ms = int((time.perf_counter() - t0) * 1000)
                else:
                    ana.timings.extraction_ms = 0

                self.jobs[job_id] = JobResponse(
                    job_id=job_id,
                    job_type="analysis",
                    status="running",
                    stage="ranking",
                    stage_label="Đang xếp hạng bài báo & hội nghị...",
                    analysis_id=analysis_id,
                    model_key=req.model_key,
                )
                t_r0 = time.perf_counter()
                await asyncio.to_thread(
                    self._compute_rankings,
                    analysis_id,
                    embedding_model,
                    paper_method,
                    conf_method,
                    target_facet,
                )
                ana.paper_ranking_status = "completed"
                ana.conference_ranking_status = "completed"
                ana.timings.ranking_ms = max(1, int((time.perf_counter() - t_r0) * 1000))

                self.jobs[job_id] = JobResponse(
                    job_id=job_id,
                    job_type="analysis",
                    status="completed",
                    stage="completed",
                    stage_label="Hoàn tất phân tích và xếp hạng",
                    analysis_id=analysis_id,
                    model_key=req.model_key,
                )
            except Exception as exc:
                import traceback
                traceback.print_exc()
                self.runtime.last_error = str(exc)
                ana.extraction_status = "failed"
                ana.extraction_error = str(exc)
                ana.paper_ranking_status = "failed"
                ana.conference_ranking_status = "failed"
                self.jobs[job_id] = JobResponse(
                    job_id=job_id,
                    job_type="analysis",
                    status="failed",
                    stage="failed",
                    stage_label=f"Lỗi xử lý: {exc}",
                    analysis_id=analysis_id,
                    model_key=req.model_key,
                    error=JobError(code="ANALYSIS_FAILED", message=str(exc), retryable=True),
                )
            finally:
                self.runtime.worker_busy = False
                self.runtime.current_task = None

        asyncio.create_task(_run_pipeline())
        resp = CreateAnalysisResponse(analysis_id=analysis_id, job_id=job_id, status="queued")
        if req.idempotency_key:
            self.idempotency_map[req.idempotency_key] = resp
        return resp

    def get_job(self, job_id: str) -> Optional[JobResponse]:
        return self.jobs.get(job_id)

    def get_analysis(self, analysis_id: str) -> Optional[AnalysisDetail]:
        return self.analyses.get(analysis_id)

    def rerank_analysis(
        self, analysis_id: str, req: RerankAnalysisRequest
    ) -> Optional[RerankAnalysisResponse]:
        ana = self.analyses.get(analysis_id)
        if not ana:
            return None

        meta = self.analysis_meta.get(analysis_id, {})
        emb = req.embedding_model or meta.get("embedding", "tfidf")
        p_method = req.paper_ranking_method or meta.get("paper_method", "whole_text")
        c_method = normalize_conf_method(
            req.conference_ranking_method or meta.get("conf_method", "fulltext_softmax")
        )
        t_facet = normalize_target_facet(
            req.target_facet if req.target_facet is not None else meta.get("target_facet", "overall")
        )

        t0 = time.perf_counter()
        self._compute_rankings(
            analysis_id,
            embedding_model=emb,
            paper_method=p_method,
            conf_method=c_method,
            target_facet=t_facet,
        )
        ranking_ms = int((time.perf_counter() - t0) * 1000)
        ana.timings.ranking_ms = ranking_ms
        ana.paper_ranking_status = "completed"
        ana.conference_ranking_status = "completed"

        p_res = self.get_paper_rankings(analysis_id, req.top_k)
        c_res = self.get_conference_rankings(analysis_id, req.top_k)
        assert p_res is not None and c_res is not None
        actual_emb = self.analysis_meta.get(analysis_id, {}).get("embedding", emb)
        return RerankAnalysisResponse(
            analysis_id=analysis_id,
            embedding_model=actual_emb,
            paper_ranking_method=p_method,  # type: ignore[arg-type]
            conference_ranking_method=c_method,  # type: ignore[arg-type]
            target_facet=t_facet,  # type: ignore[arg-type]
            ranking_ms=ranking_ms,
            paper_rankings=p_res,
            conference_rankings=c_res,
        )

    def get_paper_rankings(self, analysis_id: str, top_k: int) -> Optional[PaperRankingResponse]:
        if analysis_id not in self.analyses:
            return None
        items = self.paper_rankings_cache.get(analysis_id, [])
        meta = self.analysis_meta.get(analysis_id, {})
        emb = meta.get("embedding", "tfidf")
        p_method = meta.get("paper_method", "whole_text")
        t_facet = normalize_target_facet(meta.get("target_facet", "overall"))
        if t_facet in FACETS:
            beta = BF4_BETA_TFIDF if emb == "tfidf" else BF4_BETA_DENSE
            facet_label = FACET_DISPLAY_LABELS[t_facet]  # type: ignore[index]
            scorer_note = (
                f"BF4 theo khía cạnh {facet_label}: {beta:.1f} × Toàn văn + {1.0 - beta:.1f} × {facet_label} "
                f"(fallback sang Toàn văn nếu thiếu facet) trên 4,210 bài corpus ({emb})."
            )
            score_unit = f"bf4_{t_facet}_{emb}_cosine (0–1)"
        else:
            bo4_alpha, bo4_w = BO4_CONFIG_BY_EMB.get(emb, BO4_CONFIG_BY_EMB["sbert-mpnet"])
            bo4_w_str = "/".join(f"{int(round(bo4_w[f] * 100))}%" for f in FACETS)
            notes = {
                "whole_text": f"Tổng thể — Toàn văn (BO1): so sánh trực tiếp Title + Abstract trên 4,210 bài corpus ({emb}).",
                "equal_facets": f"Tổng thể — 5-Facet Trọng số đều (BO2: 0.2 × 5) trên 4,210 bài corpus ({emb}).",
                "weighted_facets": f"Tổng thể — 5-Facet Có trọng số (BO3: Problem 0.45, Task 0.20, Method 0.05, Dataset 0.25, Contribution 0.05) trên 4,210 bài corpus ({emb}).",
                "bo4_hybrid": f"Tổng thể — BO4 Lai ({bo4_alpha:.1f} × Toàn văn + {1.0 - bo4_alpha:.1f} × 5-Facet [{bo4_w_str}], fallback sang Toàn văn nếu thiếu facet) trên 4,210 bài corpus ({emb}).",
            }
            scorer_note = notes.get(p_method, notes["whole_text"])
            score_unit = f"{p_method}_{emb}_cosine (0–1)"
        return PaperRankingResponse(
            analysis_id=analysis_id,
            status=self.analyses[analysis_id].paper_ranking_status,
            scorer_name=meta.get("paper_scorer", f"paper_{p_method}_{emb}"),
            score_unit=score_unit,
            scorer_note=scorer_note,
            target_facet=t_facet,  # type: ignore[arg-type]
            top_k=top_k,
            total_available=len(items),
            items=items[:top_k],
        )

    def get_conference_rankings(
        self, analysis_id: str, top_k: int
    ) -> Optional[ConferenceRankingResponse]:
        if analysis_id not in self.analyses:
            return None
        items = self.conf_rankings_cache.get(analysis_id, [])
        meta = self.analysis_meta.get(analysis_id, {})
        emb = meta.get("embedding", "tfidf")
        c_method = normalize_conf_method(meta.get("conf_method", "fulltext_softmax"))
        is_specter = emb == "specter2"
        sm_k = CONF_SPECTER_SOFTMAX_K if is_specter else CONF_SOFTMAX_K
        sm_tau = CONF_SPECTER_SOFTMAX_TAU if is_specter else CONF_SOFTMAX_TAU
        ff_m = CONF_SPECTER_FACET_FIRST_TOP_M if is_specter else CONF_FACET_FIRST_TOP_M
        disclaimers = {
            "fulltext_softmax": f"Full-text Temp-Softmax (Top-{sm_k} láng giềng toàn văn, τ={sm_tau} trên 602 bài Train 1982–2015 · chuẩn 5-Fold CV). Điểm biểu diễn mức phù hợp nội dung, không phải xác suất nhận bài.",
            "fulltext_prior_norm": f"Full-text Prior-Norm (Top-{CONF_PRIOR_NORM_K}, τ={CONF_PRIOR_NORM_TAU}, α={CONF_PRIOR_NORM_ALPHA} — chia mật độ hội nghị giúp cứu nhóm hội nghị Tail & tăng Macro-Hit@3). Điểm biểu diễn mức phù hợp nội dung, không phải xác suất nhận bài.",
            "paper_first_equal": (
                f"Paper-First Equal-weight (0.20×5 + Dynamic Renorm · {'Sum-kNN k=25' if is_specter else 'Temp-Softmax k=25, τ=0.20'} trên 602 bài Train — chuẩn Slide 3). Điểm biểu diễn mức phù hợp nội dung, không phải xác suất nhận bài."
            ),
            "paper_first_knn": "Paper-First Sum-kNN (Top-25 bài giống nhất theo 5-Facet với trọng số khóa Exp B 0.40/0.20/0.20/0.10/0.10 + Dynamic Renormalization từ 602 bài Train). Điểm biểu diễn mức phù hợp nội dung, không phải xác suất nhận bài.",
            "facet_first_top_m": f"Facet-First Top-m (m={ff_m} bài gần nhất/hội nghị theo từng facet, trọng số khóa Exp B 0.40/0.20/0.20/0.10/0.10 + Dynamic Renormalization từ 602 bài Train). Điểm biểu diễn mức phù hợp nội dung, không phải xác suất nhận bài.",
            "facet_first_venue_aligned": f"Facet-First Top-m Venue-Aligned (m={ff_m} bài gần nhất/hội nghị theo từng facet, trọng số 0.20×5 — vượt trội Full-text ở vùng nhập nhằng nội ngành Intra-Discipline). Điểm biểu diễn mức phù hợp nội dung, không phải xác suất nhận bài.",
            "adaptive_fusion": f"[Tham chiếu lai] Coverage-Aware Adaptive Fusion (β=0.3 kết hợp Full-text Temp-Softmax + Facet-First Top-{ff_m} theo độ phủ facet). Điểm biểu diễn mức phù hợp nội dung, không phải xác suất nhận bài.",
        }
        return ConferenceRankingResponse(
            analysis_id=analysis_id,
            status=self.analyses[analysis_id].conference_ranking_status,
            scorer_name=meta.get("conf_scorer", f"conf_{c_method}_{emb}"),
            score_unit=f"{c_method}_{emb} (0–1)",
            disclaimer=disclaimers.get(c_method, disclaimers["fulltext_softmax"]),
            top_k=top_k,
            total_available=len(items),
            items=items[:top_k],
        )

    def get_paper(self, paper_id: str) -> Optional[PaperDetail]:
        return self.papers.get(paper_id)

    def get_paper_explanation(
        self, analysis_id: str, paper_id: str
    ) -> Optional[PaperExplanationResponse]:
        ana = self.analyses.get(analysis_id)
        paper = self.papers.get(paper_id)
        if not ana or not paper:
            return None

        ranked = self.paper_rankings_cache.get(analysis_id, [])
        rec = next((r for r in ranked if r.paper_id == paper_id), None)
        target_f_map = self.paper_facets.get(paper_id, {})
        meta = self.analysis_meta.get(analysis_id, {})

        p_method = meta.get("paper_method", "whole_text")
        active_weights = {f: 0.20 for f in FACETS} if p_method == "equal_facets" else FIXED_WEIGHTS
        cached_dense_sims = self.paper_per_facet_sims.get(analysis_id, {}).get(paper_id)
        breakdowns: List[FacetAlignmentBreakdown] = []
        weighted_sum = 0.0
        weight_denom = 0.0
        for f_key in FACETS:
            q_out = ana.facets[f_key]
            q_text = " ".join(c.concept for c in q_out.items)
            t_concepts_raw = target_f_map.get(f_key, [])
            t_text = " ".join(t_concepts_raw)
            has_pair = bool(q_text.strip() and t_text.strip())
            if cached_dense_sims is not None:
                sim = float(cached_dense_sims.get(f_key, 0.0)) if has_pair else 0.0
            else:
                f_idf = self.field_idf.get(f_key, self.idf)
                f_def = self.field_default_idf.get(f_key, self.default_idf)
                q_vec = build_tfidf_vector(q_text, f_idf, f_def) if q_text else {}
                t_vec = build_tfidf_vector(t_text, f_idf, f_def) if t_text else {}
                sim = sparse_cosine(q_vec, t_vec) if (q_vec and t_vec) else 0.0
                has_pair = bool(q_vec and t_vec)
            w = active_weights[f_key]
            if has_pair:
                weighted_sum += sim * w
                weight_denom += w
            contrib = round(sim * w, 4)

            target_concepts = [
                FacetConcept(concept=c, evidences=[])
                for c in t_concepts_raw[:5]
            ]
            breakdowns.append(
                FacetAlignmentBreakdown(
                    facet=f_key,
                    query_concepts=q_out.items,
                    target_concepts=target_concepts,
                    query_status=q_out.status,
                    target_status="ok" if target_concepts else "empty",
                    similarity_score=sim,
                    weight=w,
                    contribution_score=contrib,
                )
            )

        calc_total = (weighted_sum / weight_denom) if weight_denom > 0.0 else 0.0
        total = rec.total_score if rec else round(calc_total, 4)
        formula_map = {
            "whole_text": "Toàn văn (Full-Text): Cosine similarity trực tiếp trên Title + Abstract.",
            "equal_facets": "5-Facet Trọng số đều: Trung bình cosine trên các facet cùng có mặt (0.20 × 5).",
            "weighted_facets": "5-Facet Có trọng số: Tổng có trọng số chuẩn hóa theo facet chung (Problem 0.45, Task 0.20, Method 0.05, Dataset 0.25, Contribution 0.05).",
        }
        return PaperExplanationResponse(
            analysis_id=analysis_id,
            paper_id=paper_id,
            total_score=total,
            score_unit=rec.score_unit if rec else "whole_text_tfidf_cosine (0–1)",
            scorer_name=meta.get("paper_scorer", "paper_whole_text_tfidf"),
            formula_description=formula_map.get(p_method, formula_map["weighted_facets"]),
            summary_explanation=f'Bài báo "{paper.title}" đạt điểm tổng {total:.3f} (thang 0–1).',
            facet_breakdowns=breakdowns,
        )

    def get_conference(self, conference_id: str) -> Optional[ConferenceDetail]:
        return self.conferences.get(conference_id)

    def get_conference_explanation(
        self, analysis_id: str, conference_id: str
    ) -> Optional[ConferenceExplanationResponse]:
        ana = self.analyses.get(analysis_id)
        conf = self.conferences.get(conference_id)
        if not ana or not conf:
            return None

        ranked = self.conf_rankings_cache.get(analysis_id, [])
        rec = next((r for r in ranked if r.conference_id == conference_id), None)
        score = rec.match_score if rec else 0.0
        meta = self.analysis_meta.get(analysis_id, {})
        c_method = normalize_conf_method(meta.get("conf_method", "fulltext_softmax"))
        neighbors = self.conf_voting_neighbors.get(analysis_id, {}).get(conference_id, [])

        facet_scores: List[ConferenceFacetScore] = []
        active_conf_weights = (
            CONF_VENUE_ALIGNED_WEIGHTS
            if c_method == "facet_first_venue_aligned"
            else CONF_LOCKED_WEIGHTS
        )
        exact_venue_facet_scores = self.conf_venue_facet_scores.get(analysis_id, {}).get(conference_id, {})
        if c_method not in ("fulltext_softmax", "fulltext_prior_norm"):
            for f_key in FACETS:
                q_out = ana.facets[f_key]
                if f_key in exact_venue_facet_scores:
                    sim = float(exact_venue_facet_scores[f_key])
                else:
                    neighbor_sims = sorted(
                        [
                            per_f[f_key]
                            for _, _, _, per_f in neighbors
                            if per_f.get(f_key, -1.0) >= 0.0
                        ],
                        reverse=True,
                    )
                    top_m_sims = neighbor_sims[:CONF_FACET_FIRST_TOP_M]
                    sim = (sum(top_m_sims) / len(top_m_sims)) if top_m_sims else 0.0
                neighbor_concepts: List[str] = []
                seen_c: set[str] = set()
                for _, row, _, _ in neighbors[:5]:
                    for concept in (row.get("facets") or {}).get(f_key, []):
                        c_str = str(concept).strip()
                        if c_str and c_str.lower() not in seen_c:
                            seen_c.add(c_str.lower())
                            neighbor_concepts.append(c_str)
                        if len(neighbor_concepts) >= 6:
                            break
                    if len(neighbor_concepts) >= 6:
                        break
                w = active_conf_weights[f_key]
                facet_scores.append(
                    ConferenceFacetScore(
                        facet=f_key,
                        query_concepts=q_out.items,
                        profile_keywords=neighbor_concepts,
                        similarity_score=round(sim, 4),
                        weight=w,
                        contribution_score=round(sim * w, 4),
                    )
                )

        emb = meta.get("embedding", "tfidf")
        is_specter = emb == "specter2"
        sm_k = CONF_SPECTER_SOFTMAX_K if is_specter else CONF_SOFTMAX_K
        sm_tau = CONF_SPECTER_SOFTMAX_TAU if is_specter else CONF_SOFTMAX_TAU
        ff_m = CONF_SPECTER_FACET_FIRST_TOP_M if is_specter else CONF_FACET_FIRST_TOP_M
        formula_map = {
            "fulltext_softmax": f"Full-text Temp-Softmax: So sánh trực tiếp Title + Abstract với 602 bài Train (1982–2015), lấy Top-{sm_k} láng giềng bỏ phiếu softmax (τ = {sm_tau}).",
            "fulltext_prior_norm": f"Full-text Prior-Norm: Lấy Top-{CONF_PRIOR_NORM_K} láng giềng toàn văn (τ = {CONF_PRIOR_NORM_TAU}) rồi chia cho mật độ bài lịch sử của từng hội nghị (N_v^{CONF_PRIOR_NORM_ALPHA}) để cứu nhóm hội nghị Tail.",
            "paper_first_equal": f"Paper-First Equal-weight (0.20 × 5 + Dynamic Renormalization): Chấm điểm cặp bài báo theo trọng số đều 5 facets rồi tổng hợp {'Sum-kNN (k=25)' if is_specter else 'Temp-Softmax (k=25, τ=0.20)'} theo hội nghị.",
            "paper_first_knn": "Paper-First Sum-kNN (k = 25): Chấm điểm cặp bài báo trên 5 facets (trọng số khóa Exp B: Problem 0.40, Task 0.20, Method 0.20, Dataset 0.10, Contribution 0.10, tái chuẩn hóa mẫu số động) rồi cộng điểm Top-25 bài giống nhất theo hội nghị.",
            "facet_first_top_m": f"Facet-First Top-m (m = {ff_m}): Với từng facet, lấy trung bình Top-{ff_m} bài Train giống nhất thuộc hội nghị, tổng hợp theo trọng số khóa Exp B (Problem 0.40, Task 0.20, Method 0.20, Dataset 0.10, Contribution 0.10) + Dynamic Renormalization.",
            "facet_first_venue_aligned": f"Facet-First Top-m Venue-Aligned (m = {ff_m}): Với từng facet, lấy trung bình Top-{ff_m} bài Train giống nhất thuộc hội nghị, tổng hợp theo trọng số tối ưu 5-Fold CV (0.20 × 5 — thắng Full-text +6,79 điểm % trên SPECTER2 ở vùng Intra-Discipline).",
            "adaptive_fusion": f"[Tham chiếu lai] Coverage-Aware Adaptive Fusion (β = 0.3): Dung hợp z-score giữa Full-text Temp-Softmax (k = {sm_k}, τ = {sm_tau}) và Facet-First Top-{ff_m} theo độ phủ facet g(q) của bản thảo.",
        }
        method_label_map = {
            "fulltext_softmax": "Full-text Temp-Softmax",
            "fulltext_prior_norm": "Full-text Prior-Norm (Cứu nhóm Tail)",
            "paper_first_equal": "Paper-First Equal-weight (0.20 × 5)",
            "paper_first_knn": "Paper-First Sum-kNN (Locked Exp B)",
            "facet_first_top_m": "Facet-First Top-m (Locked Exp B)",
            "facet_first_venue_aligned": "Facet-First Top-m (Venue-Aligned)",
            "adaptive_fusion": "Coverage-Aware Adaptive Fusion [Tham chiếu lai]",
        }
        return ConferenceExplanationResponse(
            analysis_id=analysis_id,
            conference_id=conference_id,
            match_score=score,
            score_unit=rec.score_unit if rec else f"{c_method} (0–1)",
            scorer_name=meta.get("conf_scorer", f"conf_{c_method}_tfidf"),
            formula_description=formula_map.get(c_method, formula_map["fulltext_softmax"]),
            disclaimer="Điểm số biểu diễn mức phù hợp nội dung, KHÔNG phải xác suất nhận bài.",
            summary_explanation=f"Hội nghị {conf.acronym} đạt điểm phù hợp {score:.3f} theo phương pháp {method_label_map.get(c_method, c_method)} trên tập 602 bài Train lịch sử.",
            sparse_profile_warning=conf.sparse_profile_warning,
            facet_scores=facet_scores,
        )

    def get_representative_papers(
        self, analysis_id: str, conference_id: str, limit: int
    ) -> Optional[RepresentativePapersResponse]:
        if analysis_id not in self.analyses or conference_id not in self.conferences:
            return None

        meta = self.analysis_meta.get(analysis_id, {})
        c_method = normalize_conf_method(meta.get("conf_method", "fulltext_softmax"))
        rule_map = {
            "fulltext_softmax": (
                "top_fulltext_softmax_neighbors",
                "Các bài báo lịch sử dưới đây thuộc tập 602 bài Train (1982–2015) của hội nghị này, được chọn vì có độ tương đồng Toàn văn (Title + Abstract) cao nhất với manuscript.",
            ),
            "facet_first_top_m": (
                "top_facet_first_top_m_neighbors",
                "Các bài báo lịch sử dưới đây thuộc tập 602 bài Train (1982–2015) của hội nghị này, được chọn vì có độ tương đồng 5-Facet (Facet-First Top-m) cao nhất với manuscript.",
            ),
            "adaptive_fusion": (
                "top_adaptive_fusion_neighbors",
                "Các bài báo lịch sử dưới đây thuộc tập 602 bài Train (1982–2015) của hội nghị này, được chọn theo điểm kết hợp Toàn văn + 5-Facet (Adaptive Fusion) cao nhất với manuscript.",
            ),
        }
        selection_rule, note = rule_map.get(c_method, rule_map["fulltext_softmax"])

        neighbors = self.conf_voting_neighbors.get(analysis_id, {}).get(conference_id, [])
        items: List[RepresentativePaperItem] = []
        for sim, row, top_f, _ in neighbors[:limit]:
            pid = row["paper_id"]
            p = self.papers.get(pid)
            abstract = row.get("abstract") or (p.abstract if p else "")
            items.append(
                RepresentativePaperItem(
                    paper_id=pid,
                    in_corpus=pid in self.papers,
                    title=row.get("title") or (p.title if p else ""),
                    year=row.get("year") or (p.year if p else None),
                    authors=p.authors if p else [],
                    url=p.url if p else None,
                    abstract=abstract,
                    similarity_score=round(float(sim), 4),
                    supporting_facets=[] if c_method == "fulltext_softmax" else list(top_f),
                    evidences=[make_evidence_span(abstract, abstract[:160], "abstract")] if abstract else [],
                    selection_rule=f"{c_method}_neighbor (sim={sim:.3f})",
                )
            )

        return RepresentativePapersResponse(
            analysis_id=analysis_id,
            conference_id=conference_id,
            selection_rule=selection_rule,
            note=note,
            items=items,
        )
