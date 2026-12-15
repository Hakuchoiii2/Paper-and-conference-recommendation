"""Controlled diagnostic experiments for the Conference Recommendation branch.

Runs three non-invasive diagnostics on top of the locked Exp B contract
(w* = (0.4, 0.2, 0.2, 0.1, 0.1), NO Validated Silver, clean temporal split 602/168):
  1. Concatenated-5-Facets vs Title+Abstract Full-text (Information-Loss vs Structure)
  2. Single-Facet Standalone & Intra/Inter-Venue Margin Diagnostic (Weight Mismatch)
  3. Head-Venue Subsampling Curve (Historical Pool Density N_v threshold)
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from .data_loader import get_repo_root, load_dataset
from .experiment_protocol import (
    DEFAULT_FACETS,
    DEFAULT_SPLIT,
    assert_not_validated_silver,
    digest,
    save_json,
)
from .feature_loader import FacetFeatureStore as FeatureLoader, TfidfEmbeddingBackend, format_dense_facet_text
from .metrics import classify_venue_tier, evaluate_predictions_detailed
from .ranking import (
    FACET_ORDER as FACET_FIELDS,
    LOCKED_EXP_B_WEIGHTS,
    compute_adaptive_fusion_scores,
    compute_facet_first_venue_scores,
    observed,
    rank_venues_from_score_matrix,
    rank_venues_per_venue_top_m,
    rank_venues_temp_softmax,
)


def _cosine_matrix(q_vecs: List[Any], r_vecs: List[Any], is_tfidf: bool) -> np.ndarray:
    """Compute [Q, R] cosine similarity matrix for dense or sparse vectors."""
    if not is_tfidf:
        sample = next((v for v in r_vecs + q_vecs if observed(v)), None)
        if sample is None:
            return np.zeros((len(q_vecs), len(r_vecs)), dtype=np.float64)
        dim = int(np.asarray(sample).shape[0])
        zero = np.zeros(dim, dtype=np.float32)
        q_mat = np.asarray([np.asarray(v, dtype=np.float32) if observed(v) else zero for v in q_vecs], dtype=np.float32)
        r_mat = np.asarray([np.asarray(v, dtype=np.float32) if observed(v) else zero for v in r_vecs], dtype=np.float32)
        return np.asarray(q_mat @ r_mat.T, dtype=np.float64)
    n_q, n_r = len(q_vecs), len(r_vecs)
    sims = np.zeros((n_q, n_r), dtype=np.float64)
    for i, qv in enumerate(q_vecs):
        if not observed(qv):
            continue
        for j, rv in enumerate(r_vecs):
            if not observed(rv):
                continue
            sims[i, j] = sum(qv[t] * rv[t] for t in qv if t in rv)
    return sims


def _extract_masks(loader: FeatureLoader, papers: Sequence[Dict]) -> Dict[str, List[bool]]:
    """Build boolean presence masks per facet for a list of papers."""
    masks: Dict[str, List[bool]] = {f: [] for f in FACET_FIELDS}
    for paper in papers:
        vecs = loader.get_vectors(paper["paper_id"])
        for f in FACET_FIELDS:
            masks[f].append(observed(vecs.get(f)))
    return masks


def _extract_facet_embeddings(loader: FeatureLoader, papers: Sequence[Dict]) -> Dict[str, List[Any]]:
    """Collect per-facet embeddings keyed by facet name."""
    return {
        f: [loader.get_vectors(p["paper_id"]).get(f) for p in papers]
        for f in FACET_FIELDS
    }


def _evaluate_rankings(
    ranked_predictions: Any,
    test_papers: Sequence[Dict],
    catalog: Sequence[str],
    train_counts: Dict[str, int],
) -> Dict[str, Any]:
    """Evaluate ranked venue predictions (list or {pid: ranked}) using conference metrics."""
    if isinstance(ranked_predictions, dict):
        preds_map = ranked_predictions
    else:
        preds_map = {p["paper_id"]: r for p, r in zip(test_papers, ranked_predictions)}
    gt_map = {p["paper_id"]: p["conference_id"] for p in test_papers}
    detailed = evaluate_predictions_detailed(
        predictions=preds_map,
        ground_truth=gt_map,
        candidate_venues=list(catalog),
        train_venue_counts=train_counts,
    )
    return detailed["metrics"]


def _concat_facet_text(paper: Dict) -> str:
    """Join all non-empty facet strings of a paper into a single flat text."""
    facets = paper.get("facets", {})
    parts = [format_dense_facet_text(facets.get(f, [])) for f in FACET_FIELDS]
    non_empty = [p for p in parts if p]
    return "; ".join(non_empty)


def run_concat_5facets_diagnostic(
    loader: FeatureLoader,
    train: Sequence[Dict],
    test: Sequence[Dict],
    catalog: Sequence[str],
    train_counts: Dict[str, int],
    full_temp_k: int = 30,
    full_temp_tau: float = 0.02,
    top_m: int = 3,
) -> Dict[str, Any]:
    """Diagnostic 1: Compare Title+Abstract Full-text vs Concatenated-5-Facets vs Facet-First."""
    ref_pids = [p["paper_id"] for p in train]
    ref_venues = [p["conference_id"] for p in train]
    is_tfidf = loader.use_tfidf_norm

    # 1. Title+Abstract Full-text
    q_full = [loader.get_vectors(p["paper_id"])["whole_text"] for p in test]
    r_full = [loader.get_vectors(p["paper_id"])["whole_text"] for p in train]
    full_sims = _cosine_matrix(q_full, r_full, is_tfidf)
    full_ranked = [
        rank_venues_temp_softmax(ref_pids, ref_venues, full_sims[i], catalog, k=full_temp_k, tau=full_temp_tau)
        for i in range(len(test))
    ]
    full_metrics = _evaluate_rankings(full_ranked, test, catalog, train_counts)

    # 2. Concatenated-5-Facets encoded as a single Full-text string
    r_concat_texts = [_concat_facet_text(p) for p in train]
    q_concat_texts = [_concat_facet_text(p) for p in test]
    if is_tfidf:
        concat_encoder = TfidfEmbeddingBackend(r_concat_texts)
        r_concat_vecs = concat_encoder.encode_batch(r_concat_texts)
        q_concat_vecs = concat_encoder.encode_batch(q_concat_texts)
    else:
        r_concat_vecs = loader.backend.encode_batch(r_concat_texts)
        q_concat_vecs = loader.backend.encode_batch(q_concat_texts)
    concat_sims = _cosine_matrix(q_concat_vecs, r_concat_vecs, is_tfidf)
    concat_temp_ranked = [
        rank_venues_temp_softmax(ref_pids, ref_venues, concat_sims[i], catalog, k=full_temp_k, tau=full_temp_tau)
        for i in range(len(test))
    ]
    concat_topm_ranked = [
        rank_venues_per_venue_top_m(ref_pids, ref_venues, concat_sims[i], catalog, m=top_m)
        for i in range(len(test))
    ]
    concat_temp_metrics = _evaluate_rankings(concat_temp_ranked, test, catalog, train_counts)
    concat_topm_metrics = _evaluate_rankings(concat_topm_ranked, test, catalog, train_counts)

    # 3. Facet-First (Locked w*_ExpB)
    q_emb = _extract_facet_embeddings(loader, test)
    r_emb = _extract_facet_embeddings(loader, train)
    q_masks = _extract_masks(loader, test)
    r_masks = _extract_masks(loader, train)
    ff_scores, _, _ = compute_facet_first_venue_scores(
        ref_venues=ref_venues,
        candidate_venues=catalog,
        weights=LOCKED_EXP_B_WEIGHTS,
        mode="top_m",
        top_m=top_m,
        query_masks=q_masks,
        ref_masks=r_masks,
        query_embeddings=q_emb,
        ref_embeddings=r_emb,
        ref_pids=ref_pids,
        facets=FACET_FIELDS,
    )
    ff_ranked = rank_venues_from_score_matrix(ff_scores, [p["paper_id"] for p in test], catalog)
    ff_metrics = _evaluate_rankings(ff_ranked, test, catalog, train_counts)

    return {
        "title_abstract_fulltext": {
            "agg": "temp_softmax",
            "k": full_temp_k,
            "tau": full_temp_tau,
            "metrics": full_metrics,
        },
        "concat_5facets_temp_softmax": {
            "agg": "temp_softmax",
            "k": full_temp_k,
            "tau": full_temp_tau,
            "metrics": concat_temp_metrics,
        },
        "concat_5facets_top_m": {
            "agg": "per_venue_top_m",
            "m": top_m,
            "metrics": concat_topm_metrics,
        },
        "facet_first_locked_w": {
            "agg": "per_facet_venue_top_m",
            "m": top_m,
            "weights": LOCKED_EXP_B_WEIGHTS,
            "metrics": ff_metrics,
        },
        "decomposition": {
            "info_loss_hit3_pp": (concat_temp_metrics["hit@3"] - full_metrics["hit@3"]) * 100.0,
            "info_loss_mrr": concat_temp_metrics["mrr"] - full_metrics["mrr"],
            "structure_gain_hit3_pp": (ff_metrics["hit@3"] - concat_temp_metrics["hit@3"]) * 100.0,
            "structure_gain_mrr": ff_metrics["mrr"] - concat_temp_metrics["mrr"],
        },
    }


def run_single_facet_diagnostic(
    loader: FeatureLoader,
    train: Sequence[Dict],
    test: Sequence[Dict],
    catalog: Sequence[str],
    train_counts: Dict[str, int],
    top_m: int = 3,
) -> Dict[str, Any]:
    """Diagnostic 2: Standalone performance and intra/inter-venue cosine margin per facet."""
    ref_pids = [p["paper_id"] for p in train]
    ref_venues = [p["conference_id"] for p in train]
    q_venues = [p["conference_id"] for p in test]
    is_tfidf = loader.use_tfidf_norm

    q_emb = _extract_facet_embeddings(loader, test)
    r_emb = _extract_facet_embeddings(loader, train)
    q_masks = _extract_masks(loader, test)
    r_masks = _extract_masks(loader, train)

    # Precompute same-venue boolean matrix [Q, R]
    same_venue = np.array([[qv == rv for rv in ref_venues] for qv in q_venues], dtype=bool)
    results: Dict[str, Any] = {}

    for facet in FACET_FIELDS:
        weights_single = {f: (1.0 if f == facet else 0.0) for f in FACET_FIELDS}
        scores, _, _ = compute_facet_first_venue_scores(
            ref_venues=ref_venues,
            candidate_venues=catalog,
            weights=weights_single,
            mode="top_m",
            top_m=top_m,
            query_masks=q_masks,
            ref_masks=r_masks,
            query_embeddings=q_emb,
            ref_embeddings=r_emb,
            ref_pids=ref_pids,
            facets=FACET_FIELDS,
        )
        ranked = rank_venues_from_score_matrix(scores, [p["paper_id"] for p in test], catalog)
        metrics = _evaluate_rankings(ranked, test, catalog, train_counts)

        # Intra-venue vs Inter-venue cosine margin over observed pairs
        sims = _cosine_matrix(q_emb[facet], r_emb[facet], is_tfidf)
        qm = np.asarray(q_masks[facet], dtype=bool)[:, None]
        rm = np.asarray(r_masks[facet], dtype=bool)[None, :]
        valid_pairs = qm & rm
        intra_vals = sims[valid_pairs & same_venue]
        inter_vals = sims[valid_pairs & (~same_venue)]
        intra_mean = float(np.mean(intra_vals)) if intra_vals.size else 0.0
        inter_mean = float(np.mean(inter_vals)) if inter_vals.size else 0.0

        results[facet] = {
            "locked_exp_b_weight": LOCKED_EXP_B_WEIGHTS[facet],
            "train_coverage_pct": float(np.mean(r_masks[facet])) * 100.0,
            "test_coverage_pct": float(np.mean(q_masks[facet])) * 100.0,
            "intra_venue_cosine": intra_mean,
            "inter_venue_cosine": inter_mean,
            "venue_cosine_margin": intra_mean - inter_mean,
            "metrics": metrics,
        }

    return results


def run_subsampling_diagnostic(
    loader: FeatureLoader,
    train: Sequence[Dict],
    test: Sequence[Dict],
    catalog: Sequence[str],
    train_counts: Dict[str, int],
    sample_sizes: Sequence[int] = (3, 5, 10, 15, 20),
    seeds: Sequence[int] = (42, 43, 44, 45, 46),
    full_temp_k: int = 30,
    full_temp_tau: float = 0.02,
    top_m: int = 3,
    beta: float = 0.3,
) -> Dict[str, Any]:
    """Diagnostic 3: Subsample Head venues (N_v >= 20) to {3, 5, 10, 15, 20} and evaluate on Head test subset."""
    head_venues = {v for v, c in train_counts.items() if classify_venue_tier(c) == "head"}
    head_test_indices = [i for i, p in enumerate(test) if p["conference_id"] in head_venues]
    head_test = [test[i] for i in head_test_indices]
    is_tfidf = loader.use_tfidf_norm

    # Group train indices by venue
    venue_to_indices: Dict[str, List[int]] = defaultdict(list)
    for idx, p in enumerate(train):
        venue_to_indices[p["conference_id"]].append(idx)

    # Precompute full similarities & facet vectors once
    q_full = [loader.get_vectors(p["paper_id"])["whole_text"] for p in head_test]
    r_full_all = [loader.get_vectors(p["paper_id"])["whole_text"] for p in train]
    full_sims_all = _cosine_matrix(q_full, r_full_all, is_tfidf)

    q_emb = _extract_facet_embeddings(loader, head_test)
    q_masks = _extract_masks(loader, head_test)
    r_emb_all = _extract_facet_embeddings(loader, train)
    r_masks_all = _extract_masks(loader, train)

    curve: List[Dict[str, Any]] = []
    for n_v in sample_sizes:
        per_seed: Dict[str, Dict[str, List[float]]] = {
            method: {"hit@3": [], "mrr": []}
            for method in ("fulltext", "facet_first", "adaptive_fusion")
        }
        for seed in seeds:
            rng = np.random.default_rng(seed)
            sub_indices: List[int] = []
            for v in sorted(venue_to_indices):
                idxs = venue_to_indices[v]
                if v in head_venues and len(idxs) > n_v:
                    chosen = sorted(rng.choice(idxs, size=n_v, replace=False).tolist())
                    sub_indices.extend(chosen)
                else:
                    sub_indices.extend(idxs)

            sub_train = [train[i] for i in sub_indices]
            sub_ref_pids = [p["paper_id"] for p in sub_train]
            sub_ref_venues = [p["conference_id"] for p in sub_train]
            sub_counts = dict(train_counts)
            for v in head_venues:
                sub_counts[v] = min(train_counts[v], n_v)

            # 1. Full-text
            sub_full_sims = full_sims_all[:, sub_indices]
            k_eff = min(full_temp_k, len(sub_train))
            full_scores = np.zeros((len(head_test), len(catalog)), dtype=np.float64)
            venue_to_col = {v: c for c, v in enumerate(catalog)}
            full_ranked = []
            for qi in range(len(head_test)):
                ranked = rank_venues_temp_softmax(
                    sub_ref_pids, sub_ref_venues, sub_full_sims[qi], catalog, k=k_eff, tau=full_temp_tau
                )
                full_ranked.append(ranked)
                for v, s in ranked:
                    full_scores[qi, venue_to_col[v]] = s
            full_m = _evaluate_rankings(full_ranked, head_test, catalog, sub_counts)
            per_seed["fulltext"]["hit@3"].append(full_m["hit@3"])
            per_seed["fulltext"]["mrr"].append(full_m["mrr"])

            # 2. Facet-First
            sub_r_emb = {f: [r_emb_all[f][i] for i in sub_indices] for f in FACET_FIELDS}
            sub_r_masks = {f: [r_masks_all[f][i] for i in sub_indices] for f in FACET_FIELDS}
            ff_scores, ff_valid, _ = compute_facet_first_venue_scores(
                ref_venues=sub_ref_venues,
                candidate_venues=catalog,
                weights=LOCKED_EXP_B_WEIGHTS,
                mode="top_m",
                top_m=top_m,
                query_masks=q_masks,
                ref_masks=sub_r_masks,
                query_embeddings=q_emb,
                ref_embeddings=sub_r_emb,
                ref_pids=sub_ref_pids,
                facets=FACET_FIELDS,
            )
            ff_ranked = rank_venues_from_score_matrix(ff_scores, [p["paper_id"] for p in head_test], catalog)
            ff_m = _evaluate_rankings(ff_ranked, head_test, catalog, sub_counts)
            per_seed["facet_first"]["hit@3"].append(ff_m["hit@3"])
            per_seed["facet_first"]["mrr"].append(ff_m["mrr"])

            # 3. Adaptive Fusion
            af_scores, _ = compute_adaptive_fusion_scores(
                full_scores, ff_scores, q_masks, beta=beta, facet_valid_mask=ff_valid,
                weights=LOCKED_EXP_B_WEIGHTS, facets=FACET_FIELDS,
            )
            af_ranked = rank_venues_from_score_matrix(af_scores, [p["paper_id"] for p in head_test], catalog)
            af_m = _evaluate_rankings(af_ranked, head_test, catalog, sub_counts)
            per_seed["adaptive_fusion"]["hit@3"].append(af_m["hit@3"])
            per_seed["adaptive_fusion"]["mrr"].append(af_m["mrr"])

        entry: Dict[str, Any] = {"n_v": n_v, "n_head_test": len(head_test), "n_seeds": len(seeds)}
        for method, vals in per_seed.items():
            entry[method] = {
                "hit@3_mean": float(np.mean(vals["hit@3"])),
                "hit@3_std": float(np.std(vals["hit@3"], ddof=1)) if len(vals["hit@3"]) > 1 else 0.0,
                "mrr_mean": float(np.mean(vals["mrr"])),
                "mrr_std": float(np.std(vals["mrr"], ddof=1)) if len(vals["mrr"]) > 1 else 0.0,
            }
        curve.append(entry)

    return {
        "head_venues": sorted(head_venues),
        "n_head_test": len(head_test),
        "sample_sizes": list(sample_sizes),
        "seeds": list(seeds),
        "curve": curve,
    }


def _load_frozen_params(output_dir: Path, backend: str) -> Tuple[int, float, int, float]:
    """Read frozen operating point from tuning/exp_d JSON if available."""
    tag = backend.replace("-", "_")
    full_k, full_tau, top_m, beta = 30, 0.02, 3, 0.3
    tuning_path = output_dir / f"tuning_{tag}.json"
    if tuning_path.exists():
        data = json.loads(tuning_path.read_text(encoding="utf-8"))
        ft_win = data.get("winners", {}).get("fulltext", {})
        if "k" in ft_win:
            full_k = int(ft_win["k"])
        if "agg_tau" in ft_win:
            full_tau = float(ft_win["agg_tau"])
    exp_d_path = output_dir / f"exp_d_{tag}.json"
    if exp_d_path.exists():
        data = json.loads(exp_d_path.read_text(encoding="utf-8"))
        cfg = data.get("frozen_config", {})
        if "adaptive_beta" in cfg:
            beta = float(cfg["adaptive_beta"])
        if "facet_first_top_m" in cfg:
            top_m = int(cfg["facet_first_top_m"])
    return full_k, full_tau, top_m, beta


def run_diagnostics_for_backend(
    backend: str,
    split_dir: str = DEFAULT_SPLIT,
    facets_path: str = DEFAULT_FACETS,
    output_dir: Path | str = "results/conference_recommendation_v2",
    batch_size: int = 16,
    device: Optional[str] = None,
    overwrite: bool = False,
) -> Path:
    """Run all 3 controlled diagnostics for a single embedding backend and save JSON."""
    assert_not_validated_silver(facets_path)
    root = get_repo_root()
    out_path = Path(output_dir) if Path(output_dir).is_absolute() else root / output_dir
    out_path.mkdir(parents=True, exist_ok=True)
    target = out_path / f"diagnostics_{backend.replace('-', '_')}.json"
    if target.exists() and not overwrite:
        print(f"Skipping existing {target} (pass --overwrite to regenerate)")
        return target

    train, test, catalog, _ = load_dataset(split_dir, facets_path, root, require_coverage=True)
    train_counts: Dict[str, int] = defaultdict(int)
    for p in train:
        train_counts[p["conference_id"]] += 1

    cfg: Dict[str, Any] = {"batch_size": batch_size}
    if backend != "tfidf":
        cfg["cache_dir"] = str(out_path / ".embedding_cache")
    if device:
        cfg["device"] = device

    loader = FeatureLoader(train, test, backend=backend, backend_config=cfg)
    full_k, full_tau, top_m, beta = _load_frozen_params(out_path, backend)

    payload = {
        "backend": backend,
        "locked_weights": LOCKED_EXP_B_WEIGHTS,
        "train_digest": digest(train),
        "test_digest": digest(test),
        "params": {"full_k": full_k, "full_tau": full_tau, "top_m": top_m, "beta": beta},
        "concat_5facets": run_concat_5facets_diagnostic(
            loader, train, test, catalog, train_counts, full_k, full_tau, top_m
        ),
        "single_facet": run_single_facet_diagnostic(
            loader, train, test, catalog, train_counts, top_m
        ),
        "subsampling": run_subsampling_diagnostic(
            loader, train, test, catalog, train_counts,
            full_temp_k=full_k, full_temp_tau=full_tau, top_m=top_m, beta=beta,
        ),
    }
    save_json(target, payload, overwrite=overwrite)
    print(f"Saved diagnostics to {target}")
    return target


def main(argv: Optional[Sequence[str]] = None) -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--embedding-backend", default="all", choices=("bert", "specter2", "tfidf", "all"))
    p.add_argument("--split-dir", default=DEFAULT_SPLIT)
    p.add_argument("--facets-path", default=DEFAULT_FACETS)
    p.add_argument("--output-dir", default="results/conference_recommendation_v2")
    p.add_argument("--batch-size", type=int, default=16)
    p.add_argument("--device", default=None)
    p.add_argument("--overwrite", action="store_true")
    args = p.parse_args(argv)

    backends = ("bert", "specter2") if args.embedding_backend == "all" else (args.embedding_backend,)
    for backend in backends:
        run_diagnostics_for_backend(
            backend=backend,
            split_dir=args.split_dir,
            facets_path=args.facets_path,
            output_dir=args.output_dir,
            batch_size=args.batch_size,
            device=args.device,
            overwrite=args.overwrite,
        )


if __name__ == "__main__":
    main()
