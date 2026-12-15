"""Follow-up improvement experiments for the Conference Recommendation branch.

Implements the four reviewer-hardening experiments strictly on top of the
clean temporal split (602 Train / 168 Test, NO Validated Silver):
  1. Task-Aligned Venue Weights (5-Fold Train CV tuned for task/method vs locked w*_ExpB)
  2. Density- & Ambiguity-Gated Hybrid Router (zero-leakage inference-time routing)
  3. Shuffle-Facet Ablation (proving semantic slot alignment over bag-of-keywords)
  4. SPECTER2 CLS-Pooling Robustness Check + Full Significance (McNemar & Permutation)
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from .data_loader import get_repo_root, load_dataset
from .diagnostics import _cosine_matrix, _extract_facet_embeddings, _extract_masks, _load_frozen_params
from .experiment_protocol import (
    DEFAULT_FACETS,
    DEFAULT_SPLIT,
    assert_not_validated_silver,
    digest,
    get_stratified_folds,
    save_json,
)
from .feature_loader import FacetFeatureStore
from .metrics import VENUE_DISCIPLINE_MAP, evaluate_predictions_detailed
from .ranking import (
    FACET_ORDER as FACET_FIELDS,
    LOCKED_EXP_B_WEIGHTS,
    compute_adaptive_fusion_scores,
    compute_facet_first_venue_scores,
    rank_venues_from_score_matrix,
    rank_venues_temp_softmax,
)
from .significance import mcnemar_exact_test, paired_permutation_test, win_tie_loss


VENUE_WEIGHT_CANDIDATES: Dict[str, Dict[str, float]] = {
    "task_method_35_35": {"problem": 0.10, "task": 0.35, "method": 0.35, "dataset": 0.10, "contribution": 0.10},
    "task_heavy_40_30": {"problem": 0.10, "task": 0.40, "method": 0.30, "dataset": 0.05, "contribution": 0.15},
    "task_method_40_35": {"problem": 0.05, "task": 0.40, "method": 0.35, "dataset": 0.10, "contribution": 0.10},
    "balanced_tm_30_30": {"problem": 0.15, "task": 0.30, "method": 0.30, "dataset": 0.10, "contribution": 0.15},
    "no_problem_40_40": {"problem": 0.00, "task": 0.40, "method": 0.40, "dataset": 0.10, "contribution": 0.10},
    "moderate_tm_30_30": {"problem": 0.20, "task": 0.30, "method": 0.30, "dataset": 0.05, "contribution": 0.15},
    "equal_weight": {"problem": 0.20, "task": 0.20, "method": 0.20, "dataset": 0.20, "contribution": 0.20},
}


def _eval_with_per_query(
    preds_map: Dict[str, List[Tuple[str, float]]],
    papers: Sequence[Dict],
    catalog: Sequence[str],
    train_counts: Dict[str, int],
) -> Dict[str, Any]:
    """Evaluate predictions and return full detailed dict (metrics + per_query)."""
    gt_map = {p["paper_id"]: p["conference_id"] for p in papers}
    return evaluate_predictions_detailed(
        predictions=preds_map,
        ground_truth=gt_map,
        candidate_venues=list(catalog),
        train_venue_counts=train_counts,
    )


def _compare_vs_baseline(
    eval_target: Dict[str, Any],
    eval_base: Dict[str, Any],
    papers: Sequence[Dict],
    n_resamples: int = 10000,
) -> Dict[str, Any]:
    """Compute McNemar (Hit@1, Hit@3), Paired Permutation (MRR), and Win/Tie/Loss."""
    pq_t = eval_target["per_query"]
    pq_b = eval_base["per_query"]
    idx_t = {pid: i for i, pid in enumerate(pq_t["paper_ids"])}
    idx_b = {pid: i for i, pid in enumerate(pq_b["paper_ids"])}
    pids = [p["paper_id"] for p in papers]
    h1_t = [pq_t["hit@1"][idx_t[pid]] for pid in pids]
    h1_b = [pq_b["hit@1"][idx_b[pid]] for pid in pids]
    h3_t = [pq_t["hit@3"][idx_t[pid]] for pid in pids]
    h3_b = [pq_b["hit@3"][idx_b[pid]] for pid in pids]
    mrr_t = [pq_t["rr"][idx_t[pid]] for pid in pids]
    mrr_b = [pq_b["rr"][idx_b[pid]] for pid in pids]
    rk_t = [pq_t["true_rank"][idx_t[pid]] for pid in pids]
    rk_b = [pq_b["true_rank"][idx_b[pid]] for pid in pids]
    return {
        "win_tie_loss": win_tie_loss(rk_t, rk_b),
        "mcnemar_hit@1": mcnemar_exact_test(h1_t, h1_b),
        "mcnemar_hit@3": mcnemar_exact_test(h3_t, h3_b),
        "perm_mrr": paired_permutation_test(mrr_t, mrr_b, n_resamples=n_resamples, seed=42),
    }


def _fulltext_scores_and_preds(
    loader: FacetFeatureStore,
    queries: Sequence[Dict],
    refs: Sequence[Dict],
    catalog: Sequence[str],
    k: int,
    tau: float,
) -> Tuple[np.ndarray, Dict[str, List[Tuple[str, float]]]]:
    """Compute Full-text Temp-Softmax venue score matrix and ranked predictions."""
    ref_pids = [p["paper_id"] for p in refs]
    ref_venues = [p["conference_id"] for p in refs]
    q_vecs = [loader.get_vectors(p["paper_id"])["whole_text"] for p in queries]
    r_vecs = [loader.get_vectors(p["paper_id"])["whole_text"] for p in refs]
    sims = _cosine_matrix(q_vecs, r_vecs, loader.use_tfidf_norm)
    venue_to_col = {v: c for c, v in enumerate(catalog)}
    scores = np.zeros((len(queries), len(catalog)), dtype=np.float64)
    preds: Dict[str, List[Tuple[str, float]]] = {}
    k_eff = min(k, len(refs))
    for qi, q_paper in enumerate(queries):
        ranked = rank_venues_temp_softmax(ref_pids, ref_venues, sims[qi], catalog, k=k_eff, tau=tau)
        preds[q_paper["paper_id"]] = ranked
        for v, s in ranked:
            scores[qi, venue_to_col[v]] = s
    return scores, preds


def _subset_eval(
    preds_map: Dict[str, List[Tuple[str, float]]],
    subset_papers: Sequence[Dict],
    catalog: Sequence[str],
    train_counts: Dict[str, int],
) -> Dict[str, Any]:
    """Evaluate predictions on a subset of test papers."""
    sub_preds = {p["paper_id"]: preds_map[p["paper_id"]] for p in subset_papers}
    return _eval_with_per_query(sub_preds, subset_papers, catalog, train_counts)


def run_task_aligned_weights_experiment(
    loader: FacetFeatureStore,
    train: Sequence[Dict],
    test: Sequence[Dict],
    catalog: Sequence[str],
    train_counts: Dict[str, int],
    full_k: int,
    full_tau: float,
    top_m: int,
    beta: float,
) -> Dict[str, Any]:
    """Exp 1: Tune Task/Method-prioritized venue weights on 5-Fold Train CV and evaluate on Test."""
    folds = get_stratified_folds(list(train), n_splits=5, seed=42)
    cv_results: List[Dict[str, Any]] = []

    for cand_name, weights in VENUE_WEIGHT_CANDIDATES.items():
        fold_h3, fold_mrr = [], []
        for val_idx in folds:
            val_set = set(val_idx)
            tr_sub = [train[i] for i in range(len(train)) if i not in val_set]
            va_sub = [train[i] for i in val_idx]
            ff_scores, _, _ = compute_facet_first_venue_scores(
                ref_venues=[p["conference_id"] for p in tr_sub],
                candidate_venues=catalog,
                weights=weights,
                mode="top_m",
                top_m=top_m,
                query_masks=_extract_masks(loader, va_sub),
                ref_masks=_extract_masks(loader, tr_sub),
                query_embeddings=_extract_facet_embeddings(loader, va_sub),
                ref_embeddings=_extract_facet_embeddings(loader, tr_sub),
                ref_pids=[p["paper_id"] for p in tr_sub],
                facets=FACET_FIELDS,
            )
            preds = rank_venues_from_score_matrix(ff_scores, [p["paper_id"] for p in va_sub], catalog)
            ev = _eval_with_per_query(preds, va_sub, catalog, train_counts)
            fold_h3.append(ev["metrics"]["hit@3"])
            fold_mrr.append(ev["metrics"]["mrr"])
        cv_results.append({
            "name": cand_name,
            "weights": weights,
            "cv_hit@3_mean": float(np.mean(fold_h3)),
            "cv_hit@3_std": float(np.std(fold_h3, ddof=1)),
            "cv_mrr_mean": float(np.mean(fold_mrr)),
        })

    cv_results.sort(key=lambda r: (-r["cv_hit@3_mean"], -r["cv_mrr_mean"], r["name"]))
    winner = cv_results[0]
    w_venue = winner["weights"]

    # Evaluate on Test (168): Full-text, Facet-First (w*_ExpB), Facet-First (w_venue*), Adaptive Fusion (w_venue*)
    ref_pids = [p["paper_id"] for p in train]
    ref_venues = [p["conference_id"] for p in train]
    test_pids = [p["paper_id"] for p in test]
    q_emb = _extract_facet_embeddings(loader, test)
    r_emb = _extract_facet_embeddings(loader, train)
    q_masks = _extract_masks(loader, test)
    r_masks = _extract_masks(loader, train)

    full_scores, full_preds = _fulltext_scores_and_preds(loader, test, train, catalog, full_k, full_tau)
    full_eval = _eval_with_per_query(full_preds, test, catalog, train_counts)

    # Identify Intra-Discipline vs Cross-Discipline subsets based on Full-text Top-3 predictions
    intra_papers, cross_papers = [], []
    for p in test:
        top3_v = [v for v, _ in full_preds[p["paper_id"]][:3]]
        discs = {VENUE_DISCIPLINE_MAP.get(v, "OTHER") for v in top3_v}
        if len(discs) == 1 and "OTHER" not in discs:
            intra_papers.append(p)
        else:
            cross_papers.append(p)

    def _eval_bundle(w: Dict[str, float]) -> Dict[str, Any]:
        ff_s, ff_v, _ = compute_facet_first_venue_scores(
            ref_venues=ref_venues, candidate_venues=catalog, weights=w,
            mode="top_m", top_m=top_m, query_masks=q_masks, ref_masks=r_masks,
            query_embeddings=q_emb, ref_embeddings=r_emb, ref_pids=ref_pids, facets=FACET_FIELDS,
        )
        ff_preds = rank_venues_from_score_matrix(ff_s, test_pids, catalog)
        ff_eval = _eval_with_per_query(ff_preds, test, catalog, train_counts)

        af_s, _ = compute_adaptive_fusion_scores(
            full_scores, ff_s, q_masks, beta=beta, facet_valid_mask=ff_v,
            weights=w, facets=FACET_FIELDS,
        )
        af_preds = rank_venues_from_score_matrix(af_s, test_pids, catalog)
        af_eval = _eval_with_per_query(af_preds, test, catalog, train_counts)

        intra_ft = _subset_eval(full_preds, intra_papers, catalog, train_counts)
        intra_ff = _subset_eval(ff_preds, intra_papers, catalog, train_counts)
        intra_af = _subset_eval(af_preds, intra_papers, catalog, train_counts)
        return {
            "facet_first": {
                "metrics": ff_eval["metrics"],
                "vs_fulltext": _compare_vs_baseline(ff_eval, full_eval, test),
                "intra_metrics": intra_ff["metrics"],
                "intra_vs_fulltext": _compare_vs_baseline(intra_ff, intra_ft, intra_papers),
            },
            "adaptive_fusion": {
                "metrics": af_eval["metrics"],
                "vs_fulltext": _compare_vs_baseline(af_eval, full_eval, test),
                "intra_metrics": intra_af["metrics"],
                "intra_vs_fulltext": _compare_vs_baseline(intra_af, intra_ft, intra_papers),
            },
        }

    return {
        "cv_candidates": cv_results,
        "selected_venue_weights": winner,
        "n_intra_pred": len(intra_papers),
        "n_cross_pred": len(cross_papers),
        "fulltext_metrics": full_eval["metrics"],
        "locked_exp_b": _eval_bundle(LOCKED_EXP_B_WEIGHTS),
        "venue_aligned": _eval_bundle(w_venue),
    }


def _apply_hybrid_router(
    full_preds: Dict[str, List[Tuple[str, float]]],
    af_preds: Dict[str, List[Tuple[str, float]]],
    queries: Sequence[Dict],
    train_counts: Dict[str, int],
    min_density: int,
) -> Tuple[Dict[str, List[Tuple[str, float]]], int]:
    """Zero-leakage router: use Adaptive Fusion iff Full-text Top-3 are same-discipline AND Top-1 has N_v >= min_density."""
    routed: Dict[str, List[Tuple[str, float]]] = {}
    n_routed_to_af = 0
    for p in queries:
        pid = p["paper_id"]
        top3_v = [v for v, _ in full_preds[pid][:3]]
        top1_v = top3_v[0]
        discs = {VENUE_DISCIPLINE_MAP.get(v, "OTHER") for v in top3_v}
        is_intra = len(discs) == 1 and "OTHER" not in discs
        is_dense = train_counts.get(top1_v, 0) >= min_density
        if is_intra and is_dense:
            routed[pid] = af_preds[pid]
            n_routed_to_af += 1
        else:
            routed[pid] = full_preds[pid]
    return routed, n_routed_to_af


def run_hybrid_router_experiment(
    loader: FacetFeatureStore,
    train: Sequence[Dict],
    test: Sequence[Dict],
    catalog: Sequence[str],
    train_counts: Dict[str, int],
    full_k: int,
    full_tau: float,
    top_m: int,
    venue_weights: Dict[str, float],
) -> Dict[str, Any]:
    """Exp 2: Tune and evaluate Density- & Ambiguity-Gated Hybrid Router (zero leakage)."""
    folds = get_stratified_folds(list(train), n_splits=5, seed=42)
    density_grid = (10, 15, 20)
    beta_grid = (0.2, 0.3, 0.4, 0.5)

    def _tune_and_eval(weights: Dict[str, float], label: str) -> Dict[str, Any]:
        # 5-Fold Train CV tuning of (min_density, beta)
        cv_grid: List[Dict[str, Any]] = []
        fold_cache = []
        for val_idx in folds:
            val_set = set(val_idx)
            tr_sub = [train[i] for i in range(len(train)) if i not in val_set]
            va_sub = [train[i] for i in val_idx]
            f_counts: Dict[str, int] = defaultdict(int)
            for p in tr_sub:
                f_counts[p["conference_id"]] += 1
            f_full_s, f_full_p = _fulltext_scores_and_preds(loader, va_sub, tr_sub, catalog, full_k, full_tau)
            q_m = _extract_masks(loader, va_sub)
            f_ff_s, f_ff_v, _ = compute_facet_first_venue_scores(
                ref_venues=[p["conference_id"] for p in tr_sub], candidate_venues=catalog,
                weights=weights, mode="top_m", top_m=top_m, query_masks=q_m,
                ref_masks=_extract_masks(loader, tr_sub),
                query_embeddings=_extract_facet_embeddings(loader, va_sub),
                ref_embeddings=_extract_facet_embeddings(loader, tr_sub),
                ref_pids=[p["paper_id"] for p in tr_sub], facets=FACET_FIELDS,
            )
            fold_cache.append((va_sub, f_counts, f_full_s, f_full_p, f_ff_s, f_ff_v, q_m))

        for min_d in density_grid:
            for beta in beta_grid:
                h3s, mrrs = [], []
                for va_sub, f_counts, f_full_s, f_full_p, f_ff_s, f_ff_v, q_m in fold_cache:
                    af_s, _ = compute_adaptive_fusion_scores(
                        f_full_s, f_ff_s, q_m, beta=beta, facet_valid_mask=f_ff_v,
                        weights=weights, facets=FACET_FIELDS,
                    )
                    af_p = rank_venues_from_score_matrix(af_s, [p["paper_id"] for p in va_sub], catalog)
                    routed_p, _ = _apply_hybrid_router(f_full_p, af_p, va_sub, f_counts, min_density=min_d)
                    ev = _eval_with_per_query(routed_p, va_sub, catalog, train_counts)
                    h3s.append(ev["metrics"]["hit@3"])
                    mrrs.append(ev["metrics"]["mrr"])
                cv_grid.append({
                    "min_density": min_d,
                    "beta": beta,
                    "cv_hit@3_mean": float(np.mean(h3s)),
                    "cv_mrr_mean": float(np.mean(mrrs)),
                })

        cv_grid.sort(key=lambda r: (-r["cv_hit@3_mean"], -r["cv_mrr_mean"], r["min_density"], r["beta"]))
        best = cv_grid[0]

        # Test evaluation
        full_s, full_p = _fulltext_scores_and_preds(loader, test, train, catalog, full_k, full_tau)
        full_eval = _eval_with_per_query(full_p, test, catalog, train_counts)
        q_m = _extract_masks(loader, test)
        ff_s, ff_v, _ = compute_facet_first_venue_scores(
            ref_venues=[p["conference_id"] for p in train], candidate_venues=catalog,
            weights=weights, mode="top_m", top_m=top_m, query_masks=q_m,
            ref_masks=_extract_masks(loader, train),
            query_embeddings=_extract_facet_embeddings(loader, test),
            ref_embeddings=_extract_facet_embeddings(loader, train),
            ref_pids=[p["paper_id"] for p in train], facets=FACET_FIELDS,
        )
        af_s, _ = compute_adaptive_fusion_scores(
            full_s, ff_s, q_m, beta=best["beta"], facet_valid_mask=ff_v,
            weights=weights, facets=FACET_FIELDS,
        )
        af_p = rank_venues_from_score_matrix(af_s, [p["paper_id"] for p in test], catalog)
        routed_p, n_routed = _apply_hybrid_router(full_p, af_p, test, train_counts, min_density=best["min_density"])
        routed_eval = _eval_with_per_query(routed_p, test, catalog, train_counts)
        return {
            "label": label,
            "weights": weights,
            "selected_config": best,
            "n_routed_to_af": n_routed,
            "n_total_test": len(test),
            "metrics": routed_eval["metrics"],
            "vs_fulltext": _compare_vs_baseline(routed_eval, full_eval, test),
        }

    return {
        "hybrid_with_locked_exp_b": _tune_and_eval(LOCKED_EXP_B_WEIGHTS, "Hybrid Router (Locked w*_ExpB)"),
        "hybrid_with_venue_weights": _tune_and_eval(venue_weights, "Hybrid Router (Task-Aligned w_venue*)"),
    }


def run_shuffle_facet_ablation(
    loader: FacetFeatureStore,
    train: Sequence[Dict],
    test: Sequence[Dict],
    catalog: Sequence[str],
    train_counts: Dict[str, int],
    top_m: int,
    venue_weights: Dict[str, float],
    seeds: Sequence[int] = (42, 43, 44, 45, 46),
) -> Dict[str, Any]:
    """Exp 3: Randomly permute the 5 facet slot labels per paper across 5 seeds."""
    ref_pids = [p["paper_id"] for p in train]
    ref_venues = [p["conference_id"] for p in train]
    test_pids = [p["paper_id"] for p in test]
    q_emb = _extract_facet_embeddings(loader, test)
    r_emb = _extract_facet_embeddings(loader, train)
    q_masks = _extract_masks(loader, test)
    r_masks = _extract_masks(loader, train)

    def _run_for_weights(w: Dict[str, float]) -> Dict[str, Any]:
        orig_s, _, _ = compute_facet_first_venue_scores(
            ref_venues=ref_venues, candidate_venues=catalog, weights=w,
            mode="top_m", top_m=top_m, query_masks=q_masks, ref_masks=r_masks,
            query_embeddings=q_emb, ref_embeddings=r_emb, ref_pids=ref_pids, facets=FACET_FIELDS,
        )
        orig_m = _eval_with_per_query(rank_venues_from_score_matrix(orig_s, test_pids, catalog), test, catalog, train_counts)["metrics"]

        h1s, h3s, mrrs = [], [], []
        for seed in seeds:
            rng = np.random.default_rng(seed)
            shuf_q_emb: Dict[str, List[Any]] = {f: [] for f in FACET_FIELDS}
            shuf_q_masks: Dict[str, List[bool]] = {f: [] for f in FACET_FIELDS}
            for qi in range(len(test)):
                perm = rng.permutation(len(FACET_FIELDS))
                for target_idx, src_idx in enumerate(perm):
                    tf, sf = FACET_FIELDS[target_idx], FACET_FIELDS[int(src_idx)]
                    shuf_q_emb[tf].append(q_emb[sf][qi])
                    shuf_q_masks[tf].append(q_masks[sf][qi])

            shuf_r_emb: Dict[str, List[Any]] = {f: [] for f in FACET_FIELDS}
            shuf_r_masks: Dict[str, List[bool]] = {f: [] for f in FACET_FIELDS}
            for ri in range(len(train)):
                perm = rng.permutation(len(FACET_FIELDS))
                for target_idx, src_idx in enumerate(perm):
                    tf, sf = FACET_FIELDS[target_idx], FACET_FIELDS[int(src_idx)]
                    shuf_r_emb[tf].append(r_emb[sf][ri])
                    shuf_r_masks[tf].append(r_masks[sf][ri])

            shuf_s, _, _ = compute_facet_first_venue_scores(
                ref_venues=ref_venues, candidate_venues=catalog, weights=w,
                mode="top_m", top_m=top_m, query_masks=shuf_q_masks, ref_masks=shuf_r_masks,
                query_embeddings=shuf_q_emb, ref_embeddings=shuf_r_emb, ref_pids=ref_pids, facets=FACET_FIELDS,
            )
            sm = _eval_with_per_query(rank_venues_from_score_matrix(shuf_s, test_pids, catalog), test, catalog, train_counts)["metrics"]
            h1s.append(sm["hit@1"])
            h3s.append(sm["hit@3"])
            mrrs.append(sm["mrr"])

        return {
            "original": {"hit@1": orig_m["hit@1"], "hit@3": orig_m["hit@3"], "mrr": orig_m["mrr"]},
            "shuffled_mean": {"hit@1": float(np.mean(h1s)), "hit@3": float(np.mean(h3s)), "mrr": float(np.mean(mrrs))},
            "shuffled_std": {"hit@1": float(np.std(h1s, ddof=1)), "hit@3": float(np.std(h3s, ddof=1)), "mrr": float(np.std(mrrs, ddof=1))},
            "delta_hit@3_pp": (float(np.mean(h3s)) - orig_m["hit@3"]) * 100.0,
            "delta_mrr": float(np.mean(mrrs)) - orig_m["mrr"],
        }

    return {
        "seeds": list(seeds),
        "locked_exp_b": _run_for_weights(LOCKED_EXP_B_WEIGHTS),
        "venue_aligned": _run_for_weights(venue_weights),
    }


def compute_table1_significance_for_backend(results_dir: Path, backend: str) -> Dict[str, Any]:
    """Extract McNemar and Paired Permutation p-values for Table 1 methods vs Full-text."""
    tag = backend.replace("-", "_")
    test_path = results_dir / f"test_{tag}.json"
    if not test_path.exists():
        return {}
    data = json.loads(test_path.read_text(encoding="utf-8"))
    out: Dict[str, Any] = {}
    for r in data.get("ieee_rows", []):
        im = r.get("ieee_method")
        if im in ("equal_weight_facet", "weighted_facet_a", "weighted_facet_b"):
            out[f"{im}__{r.get('aggregation')}"] = {
                "hit@1": r["metrics"]["hit@1"],
                "hit@3": r["metrics"]["hit@3"],
                "mrr": r["metrics"]["mrr"],
                "significance_vs_fulltext": r.get("significance_vs_fulltext", {}),
            }
    return out


def run_improvements(
    split_dir: str = DEFAULT_SPLIT,
    facets_path: str = DEFAULT_FACETS,
    output_dir: Path | str = "results/conference_recommendation_v2",
    batch_size: int = 16,
    device: Optional[str] = None,
    include_specter2_cls: bool = True,
    overwrite: bool = False,
) -> Path:
    """Run all follow-up improvement experiments for BERT, SPECTER2 (mean), and SPECTER2 (CLS)."""
    assert_not_validated_silver(facets_path)
    root = get_repo_root()
    out_path = Path(output_dir) if Path(output_dir).is_absolute() else root / output_dir
    out_path.mkdir(parents=True, exist_ok=True)
    target = out_path / "improvements_report.json"
    if target.exists() and not overwrite:
        print(f"Skipping existing {target} (pass --overwrite to regenerate)")
        return target

    train, test, catalog, _ = load_dataset(split_dir, facets_path, root, require_coverage=True)
    train_counts: Dict[str, int] = defaultdict(int)
    for p in train:
        train_counts[p["conference_id"]] += 1

    runs = [("bert", "mean", str(out_path / ".embedding_cache")), ("specter2", "mean", str(out_path / ".embedding_cache"))]
    if include_specter2_cls:
        runs.append(("specter2", "cls", str(out_path / ".embedding_cache_cls")))

    payload: Dict[str, Any] = {
        "train_digest": digest(train),
        "test_digest": digest(test),
        "locked_exp_b_weights": LOCKED_EXP_B_WEIGHTS,
        "table1_significance": {
            "bert": compute_table1_significance_for_backend(out_path, "bert"),
            "specter2": compute_table1_significance_for_backend(out_path, "specter2"),
        },
        "backends": {},
    }

    for backend, pooling, cache_dir in runs:
        run_key = f"{backend}_{pooling}" if backend == "specter2" else backend
        cfg: Dict[str, Any] = {"batch_size": batch_size, "cache_dir": cache_dir}
        if pooling == "cls":
            cfg["pooling"] = "cls"
        elif backend == "bert":
            cfg["pooling"] = "mean"
        if device:
            cfg["device"] = device

        print(f"[*] Running improvement experiments for {run_key}...")
        loader = FacetFeatureStore(train, test, backend=backend, backend_config=cfg)
        full_k, full_tau, top_m, beta = _load_frozen_params(out_path, backend)

        exp1 = run_task_aligned_weights_experiment(
            loader, train, test, catalog, train_counts, full_k, full_tau, top_m, beta
        )
        w_venue = exp1["selected_venue_weights"]["weights"]
        exp2 = run_hybrid_router_experiment(
            loader, train, test, catalog, train_counts, full_k, full_tau, top_m, w_venue
        )
        exp3 = run_shuffle_facet_ablation(
            loader, train, test, catalog, train_counts, top_m, w_venue
        )
        payload["backends"][run_key] = {
            "backend": backend,
            "pooling": pooling,
            "params": {"full_k": full_k, "full_tau": full_tau, "top_m": top_m, "beta": beta},
            "task_aligned_weights": exp1,
            "hybrid_router": exp2,
            "shuffle_facet_ablation": exp3,
        }

    save_json(target, payload, overwrite=overwrite)
    print(f"Saved improvement experiments to {target}")
    return target


def main(argv: Optional[Sequence[str]] = None) -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--split-dir", default=DEFAULT_SPLIT)
    p.add_argument("--facets-path", default=DEFAULT_FACETS)
    p.add_argument("--output-dir", default="results/conference_recommendation_v2")
    p.add_argument("--batch-size", type=int, default=16)
    p.add_argument("--device", default=None)
    p.add_argument("--no-cls", action="store_true", help="Skip SPECTER2 CLS-pooling robustness check")
    p.add_argument("--overwrite", action="store_true")
    args = p.parse_args(argv)
    run_improvements(
        split_dir=args.split_dir,
        facets_path=args.facets_path,
        output_dir=args.output_dir,
        batch_size=args.batch_size,
        device=args.device,
        include_specter2_cls=not args.no_cls,
        overwrite=args.overwrite,
    )


if __name__ == "__main__":
    main()
