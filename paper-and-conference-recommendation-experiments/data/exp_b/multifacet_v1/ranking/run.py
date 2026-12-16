"""Ranking and evaluation for the Exp-B multifacet_v1 release."""

from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import math
import re
import sys
import time
from collections import defaultdict
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[4]
DEFAULT_DATASET = ROOT / "data" / "exp_b" / "multifacet_v1"
FACETS = ("problem", "task", "method", "dataset", "contribution")
TARGETS = ("overall",) + FACETS
SCHEMA_VERSION = "exp_b_multifacet_v1"
DEFAULT_SPECTER_BASE = "allenai/specter2_base"
DEFAULT_SPECTER_ADAPTER = "allenai/specter2"
DEFAULT_SBERT_MODEL = "sentence-transformers/all-mpnet-base-v2"


def _read_json(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as file:
        value = json.load(file)
    if not isinstance(value, dict):
        raise ValueError(f"Expected a JSON object in {path}")
    return value


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows = []
    with path.open(encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            if line.strip():
                value = json.loads(line)
                if not isinstance(value, dict):
                    raise ValueError(f"{path}:{line_number}: expected a JSON object")
                rows.append(value)
    return rows


def _write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as file:
        for row in rows:
            file.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _check_envelope(data: dict[str, Any], label: str) -> tuple[str, str]:
    if data.get("schema_version") != SCHEMA_VERSION:
        raise ValueError(f"{label}: schema_version must be {SCHEMA_VERSION!r}")
    dataset_id = data.get("dataset_id")
    snapshot_id = data.get("corpus_snapshot_id")
    if not isinstance(dataset_id, str) or not dataset_id:
        raise ValueError(f"{label}: dataset_id must be a non-empty string")
    if not isinstance(snapshot_id, str) or not snapshot_id:
        raise ValueError(f"{label}: corpus_snapshot_id must be a non-empty string")
    return dataset_id, snapshot_id


def load_release(dataset_dir: Path) -> dict[str, Any]:
    paths = {
        name: dataset_dir / f"{name}.json"
        for name in ("evaluation_queries", "ground_truth", "ideal_rankings_top100")
    }
    for path in paths.values():
        if not path.is_file():
            raise FileNotFoundError(f"Required multifacet release file is missing: {path}")

    queries_file = _read_json(paths["evaluation_queries"])
    truth_file = _read_json(paths["ground_truth"])
    ideal_file = _read_json(paths["ideal_rankings_top100"])
    envelopes = [
        _check_envelope(queries_file, "evaluation_queries"),
        _check_envelope(truth_file, "ground_truth"),
        _check_envelope(ideal_file, "ideal_rankings_top100"),
    ]
    if len(set(envelopes)) != 1:
        raise ValueError("The three release files must share dataset_id and corpus_snapshot_id")
    if ideal_file.get("source_ground_truth_sha256") != _sha256(paths["ground_truth"]):
        raise ValueError("ideal_rankings_top100.json is stale: ground_truth.json SHA-256 differs")
    if truth_file.get("criteria") != list(TARGETS):
        raise ValueError(f"ground_truth criteria must be {list(TARGETS)}")
    if truth_file.get("label_scale") != [0, 1, 2, 3]:
        raise ValueError("ground_truth label_scale must be [0, 1, 2, 3]")

    truth_queries: dict[str, dict[str, Any]] = {}
    truth_rows = truth_file.get("queries")
    if not isinstance(truth_rows, list):
        raise ValueError("ground_truth.queries must be an array")
    for query in truth_rows:
        if not isinstance(query, dict):
            raise ValueError("Each ground_truth query must be an object")
        qid = query.get("query_id")
        query_paper_id = query.get("query_paper_id")
        if (not isinstance(qid, str) or qid in truth_queries
                or not isinstance(query_paper_id, str)
                or not re.fullmatch(r"P[0-9]{6}", query_paper_id)):
            raise ValueError(f"ground_truth contains invalid or duplicate query_id: {qid!r}")
        candidates = query.get("candidates")
        if not isinstance(candidates, list) or not candidates:
            raise ValueError(f"{qid}: candidates must be an array")
        if query.get("candidate_count") != len(candidates):
            raise ValueError(f"{qid}: candidate_count does not match candidates length")
        seen: set[str] = set()
        for candidate in candidates:
            if not isinstance(candidate, dict):
                raise ValueError(f"{qid}: every candidate must be an object")
            pid = candidate.get("paper_id")
            relevance = candidate.get("relevance")
            if (not isinstance(pid, str) or not re.fullmatch(r"P[0-9]{6}", pid)
                    or pid == query_paper_id or pid in seen):
                raise ValueError(f"{qid}: invalid, duplicate, or self candidate {pid!r}")
            if not isinstance(relevance, dict) or set(relevance) != set(TARGETS):
                raise ValueError(f"{qid}/{pid}: relevance must contain all six target keys")
            for target, grade in relevance.items():
                if grade is not None and (type(grade) is not int or grade not in range(4)):
                    raise ValueError(f"{qid}/{pid}: invalid relevance for {target}: {grade!r}")
            seen.add(pid)
        truth_queries[qid] = query

    eval_queries = queries_file.get("queries")
    if not isinstance(eval_queries, list):
        raise ValueError("evaluation_queries.queries must be an array")
    eval_ids: set[str] = set()
    eval_keys: set[tuple[str, str]] = set()
    for item in eval_queries:
        if not isinstance(item, dict):
            raise ValueError("Each evaluation query must be an object")
        eval_id = item.get("eval_query_id")
        qid, pid = item.get("query_id"), item.get("query_paper_id")
        target, split = item.get("target_facet"), item.get("split")
        if not isinstance(eval_id, str) or eval_id in eval_ids:
            raise ValueError(f"Invalid or duplicate eval_query_id: {eval_id!r}")
        if target not in TARGETS or split not in ("dev", "test"):
            raise ValueError(f"{eval_id}: invalid target_facet or split")
        if qid not in truth_queries:
            raise ValueError(f"{eval_id}: query_id is missing from ground_truth")
        gt_query = truth_queries[qid]
        if pid != gt_query.get("query_paper_id") or split != gt_query.get("split"):
            raise ValueError(f"{eval_id}: anchor or split differs from ground_truth")
        if (qid, target) in eval_keys:
            raise ValueError(f"Duplicate query-target pair in evaluation_queries: {(qid, target)}")
        eval_ids.add(eval_id)
        eval_keys.add((qid, target))

    _validate_ideal(ideal_file, eval_queries, truth_queries)
    return {
        "dataset_id": envelopes[0][0],
        "corpus_snapshot_id": envelopes[0][1],
        "eval_queries": eval_queries,
        "truth_queries": truth_queries,
        "ideal_file": ideal_file,
        "ground_truth_path": paths["ground_truth"],
        "evaluation_queries_path": paths["evaluation_queries"],
        "ideal_rankings_path": paths["ideal_rankings_top100"],
    }


def _validate_ideal(
    ideal_file: dict[str, Any],
    eval_queries: list[dict[str, Any]],
    truth_queries: dict[str, dict[str, Any]],
) -> None:
    if (ideal_file.get("top_k") != 100 or ideal_file.get("null_policy") != "exclude_per_target"
            or ideal_file.get("tie_break") != "paper_id_ascending"):
        raise ValueError(
            "Ideal rankings must declare top_k=100, null_policy=exclude_per_target, "
            "and tie_break=paper_id_ascending"
        )
    actual = ideal_file.get("rankings")
    if not isinstance(actual, list):
        raise ValueError("ideal_rankings_top100.rankings must be an array")
    if len(actual) != len(eval_queries):
        raise ValueError("Ideal ranking count must match evaluation query count")
    if any(not isinstance(row, dict) for row in actual):
        raise ValueError("Each ideal ranking record must be an object")
    by_id = {row.get("eval_query_id"): row for row in actual}
    if len(by_id) != len(actual):
        raise ValueError("ideal_rankings_top100 contains duplicate eval_query_id")
    for query in eval_queries:
        eval_id = query["eval_query_id"]
        row = by_id.get(eval_id)
        if row is None:
            raise ValueError(f"Missing ideal ranking for {eval_id}")
        qid, target = query["query_id"], query["target_facet"]
        judged = [
            (candidate["paper_id"], candidate["relevance"][target])
            for candidate in truth_queries[qid]["candidates"]
            if candidate["relevance"][target] is not None
        ]
        expected = sorted(judged, key=lambda pair: (-pair[1], pair[0]))[:100]
        ranking = row.get("ranking")
        if not isinstance(ranking, list):
            raise ValueError(f"Invalid ideal ranking array for {eval_id}")
        if any(not isinstance(item, dict) for item in ranking):
            raise ValueError(f"Invalid ideal ranking item for {eval_id}")
        observed = [(item.get("paper_id"), item.get("relevance")) for item in ranking or []]
        if (row.get("query_id") != qid or row.get("target_facet") != target
                or row.get("judged_count") != len(judged)
                or row.get("returned_count") != len(expected)
                or observed != expected):
            raise ValueError(f"Ideal ranking does not match ground_truth for {eval_id}")
        if [item.get("rank") for item in ranking] != list(range(1, len(expected) + 1)):
            raise ValueError(f"Invalid rank sequence in ideal ranking for {eval_id}")


def _facet_text(value: Any) -> str:
    """Normalize strings, concept lists, and concept/evidence objects into source text."""
    parts: list[str] = []

    def collect(item: Any, key: str | None = None) -> None:
        if isinstance(item, str):
            text = " ".join(item.split())
            if text:
                parts.append(text)
        elif isinstance(item, list):
            for child in item:
                collect(child, key)
        elif isinstance(item, dict):
            if "concept" in item:
                collect(item["concept"], "concept")
            if "evidence" in item:
                collect(item["evidence"], "evidence")
            for key in ("quote", "quotation", "exact_quote", "evidence_text", "sentence", "text"):
                if key in item:
                    collect(item[key], key)
            if not {"concept", "evidence"}.intersection(item):
                known_text_keys = {"quote", "quotation", "exact_quote", "evidence_text", "sentence", "text"}
                if not known_text_keys.intersection(item):
                    for child in item.values():
                        collect(child, key)

    collect(value)
    return " ".join(dict.fromkeys(parts))


def load_papers(path: Path) -> dict[str, dict[str, str]]:
    papers: dict[str, dict[str, str]] = {}
    for row in _read_jsonl(path):
        pid = row.get("paper_id")
        if not isinstance(pid, str) or not re.fullmatch(r"P[0-9]{6}", pid) or pid in papers:
            raise ValueError(f"{path}: invalid or duplicate paper_id {pid!r}")
        title = row.get("title", "")
        abstract = row.get("abstract", "")
        if not isinstance(title, str) or not isinstance(abstract, str):
            raise ValueError(f"{pid}: title and abstract must be strings")
        title, abstract = " ".join(title.split()), " ".join(abstract.split())
        if not title and not abstract:
            raise ValueError(f"{pid}: both title and abstract are empty")
        papers[pid] = {"full": " ".join(part for part in (title, abstract) if part)}
    return papers


def _facet_evidence(row: dict[str, Any], facet: str) -> Any:
    evidence = row.get("evidence")
    if isinstance(evidence, dict):
        return evidence.get(facet)
    if isinstance(evidence, list):
        return [
            item for item in evidence
            if isinstance(item, dict) and item.get("facet", item.get("target_facet")) == facet
        ]
    return None


def load_facets(path: Path, papers: dict[str, dict[str, str]]) -> None:
    seen: set[str] = set()
    for row in _read_jsonl(path):
        pid = row.get("paper_id")
        if pid not in papers:
            raise ValueError(f"{path}: facet record has unknown paper_id {pid!r}")
        if pid in seen:
            raise ValueError(f"{path}: duplicate facet record for {pid}")
        seen.add(pid)
        facet_values = row.get("facets")
        if not isinstance(facet_values, dict):
            raise ValueError(f"{pid}: facets must be an object")
        if set(facet_values) != set(FACETS):
            raise ValueError(f"{pid}: facets must contain exactly {list(FACETS)}")
        for facet in FACETS:
            concept_text = _facet_text(facet_values[facet])
            evidence_text = _facet_text(_facet_evidence(row, facet))
            papers[pid][facet] = " ".join(dict.fromkeys(
                text for text in (concept_text, evidence_text) if text
            ))
    missing = set(papers) - seen
    if missing:
        raise ValueError(f"Facet source is missing {len(missing)} corpus papers; first IDs: {sorted(missing)[:5]}")


def _normalize_dense(vectors: Any):
    import numpy as np

    values = np.asarray(vectors, dtype=np.float32)
    norms = np.linalg.norm(values, axis=1, keepdims=True)
    return values / np.maximum(norms, 1e-12)


def encode_vectors(
    papers: dict[str, dict[str, str]],
    model_name: str,
    sbert_model: str,
    specter_adapter: str,
    batch_size: int,
    cache_dir: Path | None = None,
    sbert_revision: str | None = None,
):
    """Encode all representations in one shared feature space for the selected model."""
    ids = sorted(papers)
    fields = ("full",) + FACETS
    texts = [papers[pid].get(field, "") for field in fields for pid in ids]
    present = [bool(text.strip()) for text in texts]
    cache_key_hash = hashlib.sha256()
    cache_key_hash.update(json.dumps({
        "model": model_name,
        "sbert_model": sbert_model,
        "sbert_revision": sbert_revision,
        "specter_base": DEFAULT_SPECTER_BASE,
        "specter_adapter": specter_adapter,
        "vectorizer": "word_unigram_l2_v1" if model_name == "tfidf" else None,
    }, sort_keys=True).encode("utf-8"))
    for pid in ids:
        cache_key_hash.update(pid.encode("utf-8"))
        for field in fields:
            cache_key_hash.update(papers[pid].get(field, "").encode("utf-8"))
            cache_key_hash.update(b"\0")
    cache_key = cache_key_hash.hexdigest()
    cache_path = cache_dir / model_name / cache_key if cache_dir else None
    metadata_path = cache_path / "metadata.json" if cache_path else None

    if cache_path and metadata_path and metadata_path.is_file():
        cached_metadata = _read_json(metadata_path)
        if cached_metadata.get("cache_key") == cache_key and cached_metadata.get("paper_ids") == ids:
            vector_format = cached_metadata.get("vector_format")
            masks_path = cache_path / "masks.json"
            if masks_path.is_file():
                masks = _read_json(masks_path)
                expected_suffix = ".npz" if vector_format == "sparse" else ".npy"
                files = [cache_path / f"{field}{expected_suffix}" for field in fields]
                if all(path.is_file() for path in files):
                    if vector_format == "sparse":
                        from scipy.sparse import load_npz
                        vectors = {field: load_npz(cache_path / f"{field}.npz") for field in fields}
                    elif vector_format == "dense":
                        import numpy as np
                        vectors = {
                            field: np.load(cache_path / f"{field}.npy", mmap_mode="r", allow_pickle=False)
                            for field in fields
                        }
                    else:
                        raise ValueError(f"Unknown vector cache format: {vector_format!r}")
                    if set(masks) != set(fields) or any(len(masks[field]) != len(ids) for field in fields):
                        raise ValueError(f"Invalid cached masks in {masks_path}")
                    model_meta = cached_metadata.get("model_metadata", {})
                    model_meta["cache_key"] = cache_key
                    model_meta["cache_path"] = str(cache_path)
                    model_meta["cache_hit"] = True
                    return ids, vectors, masks, model_meta

    if model_name == "tfidf":
        try:
            from sklearn.feature_extraction.text import TfidfVectorizer
        except ImportError as exc:
            raise RuntimeError("TF-IDF requires scikit-learn; install the experiment dependencies") from exc
        vectorizer = TfidfVectorizer(
            lowercase=True, ngram_range=(1, 1), min_df=1, norm="l2",
            token_pattern=r"(?u)\b\w\w+\b",
        )
        usable = [text if text.strip() else " " for text in texts]
        matrix = vectorizer.fit_transform(usable)
        rows = {field: matrix[index * len(ids):(index + 1) * len(ids)] for index, field in enumerate(fields)}
        scorable = [bool(matrix.getrow(index).nnz) for index in range(matrix.shape[0])]
        masks = {field: scorable[index * len(ids):(index + 1) * len(ids)] for index, field in enumerate(fields)}
        metadata = {
            "model": "tfidf",
            "tokenization": "TfidfVectorizer word unigram, lowercase, token_pattern=(?u)\\b\\w\\w+\\b",
            "tf_formula": "1 + log((1 + n_documents) / (1 + document_frequency))",
            "fit_corpus_hash": cache_key,
            "fit_documents": len(texts),
            "vocabulary_size": len(vectorizer.vocabulary_),
            "oov_rate_by_representation": {
                field: (
                    sum(
                        present[index * len(ids) + offset]
                        and not scorable[index * len(ids) + offset]
                        for offset in range(len(ids))
                    ) / max(1, sum(present[index * len(ids) + offset] for offset in range(len(ids))))
                )
                for index, field in enumerate(fields)
            },
        }
        vector_format = "sparse"
        result = ids, rows, masks, metadata
    elif model_name == "sentence-bert":
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:
            raise RuntimeError("Sentence-BERT requires sentence-transformers; install the experiment dependencies") from exc
        model = SentenceTransformer(sbert_model, revision=sbert_revision)
        model.eval()
        vectors = model.encode(
            [text or " " for text in texts],
            batch_size=batch_size,
            show_progress_bar=True,
            normalize_embeddings=True,
            convert_to_numpy=True,
        )
        model_id = sbert_model
        import numpy as np
        vectors = _normalize_dense(vectors)
        rows = {
            field: vectors[index * len(ids):(index + 1) * len(ids)]
            for index, field in enumerate(fields)
        }
        masks = {
            field: present[index * len(ids):(index + 1) * len(ids)]
            for index, field in enumerate(fields)
        }
        resolved_revision = None
        for module in model._modules.values():
            config = getattr(getattr(module, "auto_model", None), "config", None)
            resolved_revision = getattr(config, "_commit_hash", None) or resolved_revision
        metadata = {
            "model": model_name,
            "checkpoint": f"{model_id}@{resolved_revision or sbert_revision or 'default'}",
            "embedding_dimension": int(vectors.shape[1]),
            "max_length": getattr(model, "max_seq_length", None),
            "normalized": True,
            "pooling_modules": [type(module).__name__ for module in model._modules.values()],
        }
        vector_format = "dense"
        result = ids, rows, masks, metadata
    elif model_name == "specter2":
        try:
            import torch
            from adapters import AutoAdapterModel
            from transformers import AutoTokenizer
        except ImportError as exc:
            raise RuntimeError(
                "SPECTER2 requires torch, transformers, and adapters; install the documented model dependencies"
            ) from exc
        tokenizer = AutoTokenizer.from_pretrained(DEFAULT_SPECTER_BASE)
        model = AutoAdapterModel.from_pretrained(DEFAULT_SPECTER_BASE)
        model.load_adapter(specter_adapter, source="hf", set_active=True)
        model.eval()
        device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        model.to(device)
        encoded_batches = []
        with torch.inference_mode():
            for start in range(0, len(texts), batch_size):
                batch = tokenizer(
                    [text or " " for text in texts[start:start + batch_size]],
                    padding=True, truncation=True, max_length=512, return_tensors="pt",
                )
                batch = {key: value.to(device) for key, value in batch.items()}
                outputs = model(**batch)
                encoded_batches.append(outputs.last_hidden_state[:, 0, :].float().cpu().numpy())
        import numpy as np
        vectors = _normalize_dense(np.concatenate(encoded_batches, axis=0))
        rows = {
            field: vectors[index * len(ids):(index + 1) * len(ids)]
            for index, field in enumerate(fields)
        }
        masks = {
            field: present[index * len(ids):(index + 1) * len(ids)]
            for index, field in enumerate(fields)
        }
        metadata = {
            "model": model_name,
            "checkpoint": f"{DEFAULT_SPECTER_BASE}+{specter_adapter}",
            "embedding_dimension": int(vectors.shape[1]),
            "max_length": 512,
            "pooling": "CLS",
            "normalized": True,
        }
        vector_format = "dense"
        result = ids, rows, masks, metadata
    else:
        raise ValueError(f"Unsupported representation model: {model_name}")

    if cache_path:
        cache_path.mkdir(parents=True, exist_ok=True)
        (cache_path / "metadata.json").unlink(missing_ok=True)
        if vector_format == "sparse":
            from scipy.sparse import save_npz
            for field in fields:
                save_npz(cache_path / f"{field}.npz", result[1][field])
        else:
            import numpy as np
            for field in fields:
                np.save(cache_path / f"{field}.npy", result[1][field], allow_pickle=False)
        _write_json(cache_path / "masks.json", result[2])
        _write_json(cache_path / "metadata.json", {
            "cache_key": cache_key,
            "paper_ids": ids,
            "vector_format": vector_format,
            "model_metadata": result[3],
        })
    result[3]["cache_key"] = cache_key
    result[3]["cache_path"] = str(cache_path) if cache_path else None
    result[3]["cache_hit"] = False
    return result


def _similarity(vector_rows: Any, ids: list[str], query_id: str, candidate_ids: list[str]):
    import numpy as np

    index = {pid: offset for offset, pid in enumerate(ids)}
    query = vector_rows[index[query_id]]
    candidates = vector_rows[[index[pid] for pid in candidate_ids]]
    scores = query.dot(candidates.T)
    if hasattr(scores, "toarray"):
        scores = scores.toarray()
    return np.asarray(scores, dtype=np.float64).reshape(-1)


def _cosine_cache(
    ids: list[str],
    vectors: dict[str, Any],
    masks: dict[str, list[bool]],
    query_id: str,
    candidate_ids: list[str],
) -> tuple[dict[str, list[float]], dict[str, list[bool]]]:
    sims = {}
    valid = {}
    for field in ("full",) + FACETS:
        sims[field] = _similarity(vectors[field], ids, query_id, candidate_ids).tolist()
        index = {pid: offset for offset, pid in enumerate(ids)}
        valid[field] = [bool(masks[field][index[query_id]] and masks[field][index[pid]]) for pid in candidate_ids]
    query_index = ids.index(query_id)
    candidate_indices = [ids.index(pid) for pid in candidate_ids]
    for facet in FACETS:
        query_vector = vectors[facet][query_index]
        candidate_vectors = vectors["full"][candidate_indices]
        query_present = bool(masks[facet][query_index])
        cross_scores = query_vector.dot(candidate_vectors.T)
        if hasattr(cross_scores, "toarray"):
            cross_scores = cross_scores.toarray()
        if hasattr(cross_scores, "reshape"):
            cross_scores = cross_scores.reshape(-1)
        sims[f"{facet}_to_full"] = cross_scores.tolist() if hasattr(cross_scores, "tolist") else list(cross_scores)
        valid[f"{facet}_to_full"] = [query_present] * len(candidate_ids)
    return sims, valid


def _facet_scores(
    sims: dict[str, list[float]],
    valid: dict[str, list[bool]],
    facet_weights: dict[str, float],
) -> tuple[list[float], int]:
    scores = [0.0] * len(sims["full"])
    fallback_count = 0
    for facet in FACETS:
        for index, score in enumerate(sims[facet]):
            if valid[facet][index]:
                scores[index] += facet_weights[facet] * score
            else:
                scores[index] += facet_weights[facet] * sims["full"][index]
                fallback_count += 1
    return scores, fallback_count


def score_method(
    method: str,
    target: str,
    sims: dict[str, list[float]],
    valid: dict[str, list[bool]],
    weights: dict[str, float],
    alpha: float,
    beta: float,
) -> tuple[list[float], int]:
    full = sims["full"]
    if method in ("BO1", "BF1"):
        return list(full), 0
    if method in ("BO2", "BO3", "BO4"):
        facet, fallbacks = _facet_scores(sims, valid, weights)
        if method in ("BO2", "BO3"):
            return facet, fallbacks
        return [alpha * f + (1 - alpha) * g for f, g in zip(full, facet)], fallbacks
    target_valid = valid.get(target, [False] * len(full))
    if method == "BF3":
        return [
            sims[target][index] if target_valid[index] else full[index]
            for index in range(len(full))
        ], sum(not is_valid for is_valid in target_valid)
    if method == "BF4":
        scores = [
            beta * full[index] + (1 - beta) * (sims[target][index] if target_valid[index] else full[index])
            for index in range(len(full))
        ]
        return scores, sum(not is_valid for is_valid in target_valid)
    if method == "BF5":
        # Query-only facet: if the target facet is absent in the query, use full text on both sides.
        query_has_facet = bool(valid[f"{target}_to_full"] and valid[f"{target}_to_full"][0])
        if not query_has_facet:
            return list(full), len(full)
        return list(sims[f"{target}_to_full"]), 0
    raise ValueError(f"Unknown multifacet method: {method}")


def _dcg(grades: list[int], k: int) -> float:
    return sum((2 ** grade - 1) / math.log2(rank + 1) for rank, grade in enumerate(grades[:k], 1))


def _masked_rank(
    candidate_ids: list[str],
    scores: list[float],
    qrels: dict[str, int],
) -> list[tuple[str, float]]:
    ranked = [
        (pid, float(score)) for pid, score in zip(candidate_ids, scores)
        if pid in qrels and math.isfinite(float(score))
    ]
    ranked.sort(key=lambda item: (-item[1], item[0]))
    return ranked


def query_metrics(ranked_ids: list[str], qrels: dict[str, int], cutoffs=(5, 10, 20, 100)) -> dict[str, Any]:
    positives = {pid for pid, grade in qrels.items() if grade >= 2}
    judged_ranking = [pid for pid in ranked_ids if pid in qrels]
    result: dict[str, Any] = {
        "judged_count": len(qrels),
        "positive_count": len(positives),
    }
    for k in cutoffs:
        retrieved = judged_ranking[:k]
        predicted_at_k = ranked_ids[:k]
        gains = [qrels[pid] for pid in retrieved]
        ideal = sorted(qrels.values(), reverse=True)
        ideal_dcg = _dcg(ideal, k)
        result[f"ndcg@{k}"] = _dcg(gains, k) / ideal_dcg if ideal_dcg > 0 else None
        relevant = sum(pid in positives for pid in retrieved)
        result[f"precision@{k}"] = relevant / k if k and positives else None
        result[f"recall@{k}"] = relevant / len(positives) if positives else None
        if k == 10:
            result["judged_coverage@10"] = (
                sum(pid in qrels for pid in predicted_at_k) / len(predicted_at_k)
                if predicted_at_k else 1.0
            )
        denominator = min(k, len(positives))
        result[f"map@{k}"] = (
            sum(
                sum(pid in positives for pid in retrieved[:rank]) / rank
                for rank, pid in enumerate(retrieved, 1) if pid in positives
            ) / denominator
            if denominator else None
        )
    first_positive = next((rank for rank, pid in enumerate(judged_ranking[:100], 1) if pid in positives), None)
    result["mrr@100"] = (1 / first_positive) if first_positive else (0.0 if positives else None)
    return result


def _mean_defined(values: list[float | None]) -> float | None:
    defined = [value for value in values if value is not None]
    return sum(defined) / len(defined) if defined else None


def aggregate_metrics(rows: list[dict[str, Any]]) -> dict[str, Any]:
    metrics = sorted({key for row in rows for key in row["metrics"]})
    result: dict[str, Any] = {"evaluated_queries": len(rows)}
    for metric in metrics:
        result[metric] = _mean_defined([row["metrics"].get(metric) for row in rows])
    return result


def paired_bootstrap(
    rows: list[dict[str, Any]],
    repetitions: int = 2000,
    seed: int = 42,
) -> list[dict[str, Any]]:
    """Paired anchor bootstrap for nDCG@10/@100 method differences."""
    import random

    grouped: dict[tuple[str, str, str], dict[str, dict[str, Any]]] = defaultdict(dict)
    for row in rows:
        key = (row["split"], row["model"], row["method"])
        grouped[key][row["eval_query_id"]] = row
    by_split_model: dict[tuple[str, str], dict[str, dict[str, dict[str, Any]]]] = defaultdict(dict)
    for (split, model, method), eval_rows in grouped.items():
        by_split_model[(split, model)][method] = eval_rows

    rng = random.Random(seed)
    comparisons: list[dict[str, Any]] = []
    for (split, model), methods in sorted(by_split_model.items()):
        method_names = sorted(methods)
        for left_index, left_method in enumerate(method_names):
            family = "overall" if left_method.startswith("BO") else "facet"
            for right_method in method_names[left_index + 1:]:
                if ("overall" if right_method.startswith("BO") else "facet") != family:
                    continue
                left_rows, right_rows = methods[left_method], methods[right_method]
                common = set(left_rows) & set(right_rows)
                target_groups = ["overall"] if family == "overall" else list(FACETS) + ["facet_macro"]
                for target_group in target_groups:
                    targets = FACETS if target_group == "facet_macro" else (target_group,)
                    differences: dict[str, dict[str, dict[str, float]]] = {
                        target: defaultdict(dict) for target in targets
                    }
                    for eval_id in common:
                        left, right = left_rows[eval_id], right_rows[eval_id]
                        target = left["target_facet"]
                        if target not in differences or target != right["target_facet"]:
                            continue
                        for metric in ("ndcg@10", "ndcg@100"):
                            a = left["metrics"].get(metric)
                            b = right["metrics"].get(metric)
                            if a is not None and b is not None:
                                differences[target][metric][left["query_id"]] = b - a
                    metric_results = {}
                    for metric in ("ndcg@10", "ndcg@100"):
                        per_target = {
                            target: values[metric]
                            for target, values in differences.items()
                            if values[metric]
                        }
                        if not per_target:
                            continue
                        anchor_ids = sorted({qid for target_values in per_target.values() for qid in target_values})

                        def statistic(sample: list[str]) -> float | None:
                            target_means = []
                            for target in targets:
                                values = per_target.get(target, {})
                                selected = [values[qid] for qid in sample if qid in values]
                                if selected:
                                    target_means.append(sum(selected) / len(selected))
                            return _mean_defined(target_means)

                        point = statistic(anchor_ids)
                        samples = []
                        for _ in range(repetitions):
                            sampled_anchors = [rng.choice(anchor_ids) for _ in anchor_ids]
                            value = statistic(sampled_anchors)
                            if value is not None:
                                samples.append(value)
                        samples.sort()
                        if not samples or point is None:
                            continue
                        metric_results[metric] = {
                            "difference_right_minus_left": point,
                            "ci95": [
                                samples[int(0.025 * (len(samples) - 1))],
                                samples[int(0.975 * (len(samples) - 1))],
                            ],
                            "anchors": len(anchor_ids),
                        }
                    if metric_results:
                        comparisons.append({
                            "split": split, "model": model,
                            "group": target_group, "left_method": left_method,
                            "right_method": right_method, "repetitions": repetitions,
                            "seed": seed, "metrics": metric_results,
                        })
    return comparisons


def _weight_grid(divisions: int = 10) -> list[dict[str, float]]:
    result = []
    for cuts in itertools.combinations(range(divisions + len(FACETS) - 1), len(FACETS) - 1):
        boundaries = (0,) + tuple(cut - index for index, cut in enumerate(cuts)) + (divisions,)
        result.append(dict(zip(FACETS, [(b - a) / divisions for a, b in zip(boundaries, boundaries[1:])])))
    return result


def _weights_tie_key(weights: dict[str, float]) -> tuple[Any, ...]:
    equal_distance = math.sqrt(sum((weights[f] - 0.2) ** 2 for f in FACETS))
    return (equal_distance, tuple(weights[f] for f in FACETS))


def tune_parameters(
    eval_queries: list[dict[str, Any]],
    truth_queries: dict[str, dict[str, Any]],
    prepared: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Select BO3, BO4 and BF4 parameters using DEV nDCG@10 only."""
    import numpy as np

    dev = [item for item in eval_queries if item["split"] == "dev"]
    if not dev:
        raise ValueError("Cannot tune Exp-B multifacet parameters without eligible DEV evaluation queries")
    weight_grid = _weight_grid(10)

    def prepare_tuning_query(item: dict[str, Any]) -> dict[str, Any]:
        data = prepared[item["eval_query_id"]]
        candidate_ids = data["candidate_ids"]
        qrels = data["qrels"]
        grades = np.asarray([qrels.get(pid, -1) for pid in candidate_ids], dtype=np.int16)
        judged_indices = np.flatnonzero(grades >= 0)
        ideal = sorted(qrels.values(), reverse=True)[:10]
        ideal_dcg = _dcg(ideal, 10)
        sims = data["sims"]
        valid = data["valid"]
        if item["target_facet"] == "overall":
            facet_matrix = np.column_stack([
                np.where(valid[facet], sims[facet], sims["full"]) for facet in FACETS
            ])
            return {
                "target": "overall", "candidate_ids": candidate_ids,
                "judged_indices": judged_indices, "grades": grades, "ideal_dcg": ideal_dcg,
                "full": np.asarray(sims["full"], dtype=np.float64),
                "facet_matrix": facet_matrix,
            }
        facet = item["target_facet"]
        target_scores = np.where(valid[facet], sims[facet], sims["full"])
        return {
            "target": facet, "candidate_ids": candidate_ids,
            "judged_indices": judged_indices, "grades": grades, "ideal_dcg": ideal_dcg,
            "full": np.asarray(sims["full"], dtype=np.float64),
            "target_scores": np.asarray(target_scores, dtype=np.float64),
        }

    overall_queries = [prepare_tuning_query(item) for item in dev if item["target_facet"] == "overall"]
    facet_queries = [prepare_tuning_query(item) for item in dev if item["target_facet"] in FACETS]
    log_discounts = 1.0 / np.log2(np.arange(2, 12, dtype=np.float64))

    def fast_ndcg10(query: dict[str, Any], scores: Any) -> float | None:
        judged = query["judged_indices"]
        ideal_dcg = query["ideal_dcg"]
        if ideal_dcg <= 0 or len(judged) == 0:
            return None
        judged_scores = scores[judged]
        cutoff_count = min(10, len(judged))
        if len(judged) > cutoff_count:
            threshold = np.partition(judged_scores, len(judged) - cutoff_count)[len(judged) - cutoff_count]
            above = judged[judged_scores > threshold]
            tied = judged[judged_scores == threshold]
            selected = np.concatenate((above, tied[:cutoff_count - len(above)]))
        else:
            selected = judged
        selected = selected[np.lexsort((selected, -scores[selected]))][:10]
        gains = np.power(2.0, query["grades"][selected]) - 1.0
        return float(np.dot(gains, log_discounts[:len(selected)]) / ideal_dcg)

    def mean_score(queries: list[dict[str, Any]], scorer) -> float | None:
        values = [fast_ndcg10(query, scorer(query)) for query in queries]
        return _mean_defined(values)

    weights = weight_grid
    best: dict[str, dict[str, Any]] = {}
    bo3_candidates = []
    for weight in weights:
        weight_vector = np.asarray([weight[facet] for facet in FACETS], dtype=np.float64)
        score = mean_score(overall_queries, lambda query: query["facet_matrix"].dot(weight_vector))
        if score is not None:
            bo3_candidates.append((score, _weights_tie_key(weight), weight))
    if not bo3_candidates:
        raise ValueError("No eligible overall DEV query can tune BO3")
    best_bo3_score = max(item[0] for item in bo3_candidates)
    chosen_bo3 = min(
        (item for item in bo3_candidates if abs(item[0] - best_bo3_score) <= 1e-12),
        key=lambda item: item[1],
    )
    best["BO3"] = {"weights": chosen_bo3[2], "dev_ndcg@10": best_bo3_score}

    bo4_candidates = []
    for weight in weights:
        weight_vector = np.asarray([weight[facet] for facet in FACETS], dtype=np.float64)
        facet_scores = [query["facet_matrix"].dot(weight_vector) for query in overall_queries]
        for alpha_step in range(11):
            alpha = alpha_step / 10
            score = _mean_defined([
                fast_ndcg10(query, alpha * query["full"] + (1 - alpha) * facet_score)
                for query, facet_score in zip(overall_queries, facet_scores)
            ])
            if score is not None:
                tie_key = _weights_tie_key(weight)
                tie = (tie_key[0], alpha, tie_key[1])
                bo4_candidates.append((score, tie, weight, alpha))
    if not bo4_candidates:
        raise ValueError("No eligible overall DEV query can tune BO4")
    best_bo4_score = max(item[0] for item in bo4_candidates)
    chosen_bo4 = min((item for item in bo4_candidates if abs(item[0] - best_bo4_score) <= 1e-12),
                     key=lambda item: item[1])
    best["BO4"] = {"weights": chosen_bo4[2], "alpha": chosen_bo4[3], "dev_ndcg@10": best_bo4_score}

    bf4_candidates = []
    for beta_step in range(11):
        beta = beta_step / 10
        facet_means = []
        for facet in FACETS:
            target_queries = [query for query in facet_queries if query["target"] == facet]
            facet_means.append(mean_score(
                target_queries,
                lambda query: beta * query["full"] + (1 - beta) * query["target_scores"],
            ))
        macro = _mean_defined(facet_means)
        if macro is not None:
            bf4_candidates.append((macro, beta))
    if not bf4_candidates:
        raise ValueError("No eligible facet DEV query can tune BF4")
    best_beta_score = max(item[0] for item in bf4_candidates)
    best["BF4"] = {
        "beta": min(beta for score, beta in bf4_candidates if abs(score - best_beta_score) <= 1e-12),
        "dev_facet_macro_ndcg@10": best_beta_score,
    }
    return {
        "search_space": {
            "weight_grid_step": 0.1,
            "weight_grid_size": len(weights),
            "alpha_values": [index / 10 for index in range(11)],
            "beta_values": [index / 10 for index in range(11)],
            "selection": "mean DEV nDCG@10; BF4 uses five-facet macro",
            "tie_break": "closest to equal weights (L2), then alpha/beta ascending, then facet-weight tuple",
        },
        "selected": best,
        "search_results": {
            "BO3": [
                {"weights": weight, "dev_ndcg@10": score}
                for score, _, weight in bo3_candidates
            ],
            "BO4": [
                {"weights": weight, "alpha": alpha, "dev_ndcg@10": score}
                for score, _, weight, alpha in bo4_candidates
            ],
            "BF4": [
                {"beta": beta, "dev_facet_macro_ndcg@10": score}
                for score, beta in bf4_candidates
            ],
        },
    }


def _ranking_row(
    item: dict[str, Any],
    method: str,
    candidate_ids: list[str],
    scores: list[float],
    fallback_count: int,
    model_name: str,
) -> dict[str, Any]:
    if len(candidate_ids) != len(scores) or any(not math.isfinite(float(score)) for score in scores):
        raise ValueError(f"{item['eval_query_id']}/{method}: ranking scores must be complete and finite")
    order = sorted(range(len(candidate_ids)), key=lambda index: (-scores[index], candidate_ids[index]))
    ranking = [
        {"paper_id": candidate_ids[index], "rank": rank, "score": float(scores[index])}
        for rank, index in enumerate(order, 1)
    ]
    return {
        "eval_query_id": item["eval_query_id"],
        "query_id": item["query_id"],
        "target_facet": item["target_facet"],
        "split": item["split"],
        "model": model_name,
        "method": method,
        "candidate_count": len(ranking),
        "facet_fallback_rate": (
            fallback_count / (
                len(candidate_ids) * (len(FACETS) if method in ("BO2", "BO3", "BO4") else 1)
            )
            if candidate_ids else 0.0
        ),
        "ranking": ranking,
    }


def _load_runtime_inputs(dataset_dir: Path, papers_path: Path, facets_path: Path):
    release = load_release(dataset_dir)
    papers = load_papers(papers_path)
    load_facets(facets_path, papers)
    for query in release["truth_queries"].values():
        required = {query["query_paper_id"]} | {candidate["paper_id"] for candidate in query["candidates"]}
        missing = required - set(papers)
        if missing:
            raise ValueError(f"{query['query_id']}: IDs missing from corpus/facets: {sorted(missing)[:5]}")
    for item in release["eval_queries"]:
        query = release["truth_queries"][item["query_id"]]
        grades = [
            candidate["relevance"][item["target_facet"]]
            for candidate in query["candidates"]
            if candidate["relevance"][item["target_facet"]] is not None
        ]
        if not grades or not any(grade > 0 for grade in grades):
            raise ValueError(
                f"{item['eval_query_id']}: eligible targets require judged candidates and a positive relevance"
            )
    return release, papers


def run(
    dataset_dir: Path,
    papers_path: Path,
    facets_path: Path,
    output_dir: Path,
    split: str,
    models: list[str],
    sbert_model: str,
    specter_adapter: str,
    batch_size: int,
    force_tune: bool = False,
    sbert_revision: str | None = None,
    overwrite: bool = False,
) -> dict[str, Any]:
    release, papers = _load_runtime_inputs(dataset_dir, papers_path, facets_path)
    all_queries = release["eval_queries"]
    requested_queries = [item for item in all_queries if split == "all" or item["split"] == split]
    if not requested_queries:
        raise ValueError(f"No evaluation queries found for split {split!r}")
    output_splits = ("dev", "test") if split == "all" else (split,)
    for model_name in models:
        for output_split in output_splits:
            target_dir = output_dir / model_name / output_split
            if target_dir.exists() and any(target_dir.glob("*_full.jsonl")) and not overwrite:
                raise FileExistsError(
                    f"Rankings already exist in {target_dir}; choose a new --output directory or pass --overwrite"
                )
    if split == "test" and not (output_dir / "locked_config.json").is_file() and not force_tune:
        raise FileNotFoundError(
            f"No locked_config.json at {output_dir}; run the DEV split first, or use --tune-on-dev explicitly"
        )

    output_dir.mkdir(parents=True, exist_ok=True)
    eligibility: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for item in all_queries:
        query = release["truth_queries"][item["query_id"]]
        grades = [
            candidate["relevance"][item["target_facet"]]
            for candidate in query["candidates"]
            if candidate["relevance"][item["target_facet"]] is not None
        ]
        eligibility[item["target_facet"]].append({
            "candidate_count": len(query["candidates"]),
            "judged_count": len(grades),
            "positive_count": sum(grade >= 2 for grade in grades),
        })
    manifest = {
        "schema_version": SCHEMA_VERSION,
        "dataset_id": release["dataset_id"],
        "corpus_snapshot_id": release["corpus_snapshot_id"],
        "ground_truth_sha256": _sha256(release["ground_truth_path"]),
        "evaluation_queries_sha256": _sha256(release["evaluation_queries_path"]),
        "ideal_rankings_sha256": _sha256(release["ideal_rankings_path"]),
        "papers_sha256": _sha256(papers_path),
        "facets_sha256": _sha256(facets_path),
        "split": split,
        "seed": 42,
        "top_k": 100,
        "null_policy": "exclude_per_target",
        "evaluation_eligibility": {
            target: {
                "evaluation_queries": len(rows),
                "candidate_count_mean": _mean_defined([row["candidate_count"] for row in rows]),
                "judged_count_mean": _mean_defined([row["judged_count"] for row in rows]),
                "judged_pair_coverage_mean": _mean_defined([
                    row["judged_count"] / row["candidate_count"] for row in rows
                ]),
                "zero_positive_queries": sum(row["positive_count"] == 0 for row in rows),
            }
            for target, rows in sorted(eligibility.items())
        },
        "representations": {},
        "runs": [],
    }
    locked_path = output_dir / "locked_config.json"
    locked = _read_json(locked_path) if locked_path.is_file() else None

    all_per_query: list[dict[str, Any]] = []
    config_summaries: dict[str, Any] = {}
    for model_name in models:
        encode_started = time.perf_counter()
        ids, vectors, masks, model_meta = encode_vectors(
            papers, model_name, sbert_model, specter_adapter, batch_size,
            output_dir / "cache", sbert_revision,
        )
        model_meta["encode_seconds"] = time.perf_counter() - encode_started
        manifest["representations"][model_name] = model_meta
        prepared: dict[str, dict[str, Any]] = {}
        for item in all_queries:
            gt = release["truth_queries"][item["query_id"]]
            candidate_ids = sorted(candidate["paper_id"] for candidate in gt["candidates"])
            sims, valid = _cosine_cache(ids, vectors, masks, item["query_paper_id"], candidate_ids)
            qrels = {
                candidate["paper_id"]: candidate["relevance"][item["target_facet"]]
                for candidate in gt["candidates"]
                if candidate["relevance"][item["target_facet"]] is not None
            }
            prepared[item["eval_query_id"]] = {
                "candidate_ids": candidate_ids, "sims": sims, "valid": valid, "qrels": qrels,
            }

        model_lock = locked.get("models", {}).get(model_name) if locked and not force_tune else None
        if split == "test" and model_lock is None and not force_tune:
            raise ValueError(f"No DEV-locked parameters for {model_name}; run DEV for this model first")
        input_fingerprints = {
            "dataset_id": release["dataset_id"],
            "ground_truth_sha256": _sha256(release["ground_truth_path"]),
            "evaluation_queries_sha256": _sha256(release["evaluation_queries_path"]),
            "ideal_rankings_sha256": _sha256(release["ideal_rankings_path"]),
            "papers_sha256": _sha256(papers_path),
            "facets_sha256": _sha256(facets_path),
        }
        if model_lock and model_lock.get("inputs") != input_fingerprints:
            raise ValueError(
                f"Locked config inputs for {model_name} differ from this run; retune on DEV before TEST"
            )
        if model_lock and model_lock.get("checkpoint") != model_meta.get("checkpoint", model_name):
            raise ValueError(f"Locked checkpoint for {model_name} differs from the requested checkpoint")
        if model_lock is None:
            tuning = tune_parameters(all_queries, release["truth_queries"], prepared)
            model_lock = {
                "checkpoint": model_meta.get("checkpoint", model_name),
                "inputs": input_fingerprints,
                "tuning": tuning,
                "fixed": {
                    "BO2": {"weights": dict.fromkeys(FACETS, 0.2)},
                    "BF4": tuning["selected"]["BF4"],
                },
            }
            if locked is None:
                locked = {"schema_version": SCHEMA_VERSION, "dataset_id": release["dataset_id"], "models": {}}
            locked.setdefault("models", {})[model_name] = model_lock
            _write_json(locked_path, locked)

        selected = model_lock["tuning"]["selected"]
        methods = [
            ("BO1", "overall", dict.fromkeys(FACETS, 0.2), 0.0, 0.0),
            ("BO2", "overall", model_lock.get("fixed", {}).get("BO2", {}).get("weights", dict.fromkeys(FACETS, 0.2)), 0.0, 0.0),
            ("BO3", "overall", selected["BO3"]["weights"], 0.0, 0.0),
            ("BO4", "overall", selected["BO4"]["weights"], selected["BO4"]["alpha"], 0.0),
        ]
        output_by_method: dict[str, list[dict[str, Any]]] = defaultdict(list)
        metric_rows: dict[str, list[dict[str, Any]]] = defaultdict(list)
        method_latencies: dict[str, list[float]] = defaultdict(list)
        for item in requested_queries:
            data = prepared[item["eval_query_id"]]
            qrels = data["qrels"]
            for method, target, weights, alpha, beta in methods:
                if item["target_facet"] != "overall":
                    continue
                score_started = time.perf_counter()
                scores, fallback = score_method(method, "overall", data["sims"], data["valid"], weights, alpha, beta)
                row = _ranking_row(item, method, data["candidate_ids"], scores, fallback, model_name)
                method_latencies[method].append(time.perf_counter() - score_started)
                output_by_method[method].append(row)
                metric_rows[method].append({
                    "eval_query_id": item["eval_query_id"], "query_id": item["query_id"],
                    "model": model_name, "method": method,
                    "target_facet": "overall", "split": item["split"],
                    "metrics": query_metrics([candidate["paper_id"] for candidate in row["ranking"]], qrels),
                })

            if item["target_facet"] == "overall":
                continue
            beta = selected["BF4"]["beta"]
            for method in ("BF1", "BF3", "BF4", "BF5"):
                score_started = time.perf_counter()
                scores, fallback = score_method(
                    method, item["target_facet"], data["sims"], data["valid"],
                    dict.fromkeys(FACETS, 0.2), 0.0, beta,
                )
                row = _ranking_row(item, method, data["candidate_ids"], scores, fallback, model_name)
                method_latencies[method].append(time.perf_counter() - score_started)
                output_by_method[method].append(row)
                metric_rows[method].append({
                    "eval_query_id": item["eval_query_id"], "query_id": item["query_id"],
                    "model": model_name, "method": method,
                    "target_facet": item["target_facet"], "split": item["split"],
                    "metrics": query_metrics([candidate["paper_id"] for candidate in row["ranking"]], qrels),
                })

        for method, rows in output_by_method.items():
            if not rows:
                continue
            artifacts_by_split = {}
            for output_split in output_splits:
                split_rows = [row for row in rows if row["split"] == output_split]
                if not split_rows:
                    continue
                model_dir = output_dir / model_name / output_split
                full_path = model_dir / f"{method.lower()}_full.jsonl"
                top_path = model_dir / f"{method.lower()}_top100.jsonl"
                per_query_path = model_dir / f"{method.lower()}_per_query_metrics.jsonl"
                _write_jsonl(full_path, split_rows)
                _write_jsonl(top_path, [
                    {**row, "ranking": row["ranking"][:100]} for row in split_rows
                ])
                _write_jsonl(per_query_path, [
                    row for row in metric_rows[method] if row["split"] == output_split
                ])
                artifacts_by_split[output_split] = {
                    "full_ranking": str(full_path.relative_to(output_dir)),
                    "top100": str(top_path.relative_to(output_dir)),
                    "per_query_file": str(per_query_path.relative_to(output_dir)),
                }
            all_per_query.extend(metric_rows[method])
            by_split_target = defaultdict(list)
            for metric_row in metric_rows[method]:
                by_split_target[(metric_row["split"], metric_row["target_facet"])].append(metric_row)
            split_summaries = {}
            for split_name in sorted({key[0] for key in by_split_target}):
                by_target = {
                    target: aggregate_metrics(target_rows)
                    for (row_split, target), target_rows in by_split_target.items()
                    if row_split == split_name
                }
                metric_names = {
                    metric for summary in by_target.values()
                    for metric in summary if metric != "evaluated_queries"
                }
                split_summaries[split_name] = {
                    "metrics_by_target": by_target,
                    "facet_macro": {
                        metric: _mean_defined([
                            by_target[facet].get(metric)
                            for facet in FACETS if facet in by_target
                        ])
                        for metric in sorted(metric_names)
                        if any(facet in by_target for facet in FACETS)
                    } or None,
                }
            config_summaries[f"{model_name}/{method}"] = {
                "metrics_by_split": split_summaries,
                "artifacts_by_split": artifacts_by_split,
                **({"per_query_file": artifacts_by_split[split]["per_query_file"]}
                   if split != "all" else {}),
            }
            manifest["runs"].append({
                "model": model_name, "method": method,
                "queries": len(rows), "artifacts_by_split": artifacts_by_split,
                **({key: artifacts_by_split[split][key] for key in ("full_ranking", "top100")}
                   if split != "all" else {}),
                "candidate_count_mean": sum(row["candidate_count"] for row in rows) / len(rows),
                "facet_fallback_rate_mean": (
                    sum(row["facet_fallback_rate"] for row in rows) / len(rows)
                ),
                "ranking_latency_seconds": {
                    "mean": sum(method_latencies[method]) / len(method_latencies[method]),
                    "median": sorted(method_latencies[method])[len(method_latencies[method]) // 2],
                    "p95": sorted(method_latencies[method])[
                        min(len(method_latencies[method]) - 1, math.ceil(0.95 * len(method_latencies[method])) - 1)
                    ],
                },
            })

        del vectors
        import gc
        gc.collect()

    suffix = "" if split == "all" else f"_{split}"
    _write_json(output_dir / f"aggregate_metrics{suffix}.json", config_summaries)
    _write_jsonl(output_dir / f"per_query_metrics{suffix}.jsonl", all_per_query)
    _write_json(output_dir / f"paired_bootstrap{suffix}.json", {
        "repetitions": 2000, "seed": 42,
        "unit": "query_paper_id with all target facets kept together",
        "comparisons": paired_bootstrap(all_per_query),
    })
    _write_json(output_dir / f"run_manifest{suffix}.json", manifest)
    return manifest


def _resolve_path(root: Path, value: str) -> Path:
    path = Path(value)
    return path if path.is_absolute() else root / path


def _find_default_facets() -> Path:
    candidates = (
        ROOT / "data" / "exp_a" / "generated" / "facets_silver.jsonl",
        ROOT / "data" / "exp_a" / "generated" / "facets_gold.jsonl",
    )
    for path in candidates:
        if path.is_file():
            return path
    return candidates[0]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Exp-B multifacet_v1 ranking and evaluation")
    parser.add_argument("--dataset-dir", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--papers", type=Path, default=None)
    parser.add_argument("--facets", type=Path, default=_find_default_facets())
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--split", choices=("dev", "test", "all"), default="all")
    parser.add_argument("--models", nargs="+", choices=("tfidf", "sentence-bert", "specter2"),
                        default=("tfidf", "sentence-bert", "specter2"))
    parser.add_argument("--sbert-model", default=DEFAULT_SBERT_MODEL)
    parser.add_argument("--sbert-revision", default=None,
                        help="Pin a Hugging Face revision/commit for the Sentence-BERT checkpoint")
    parser.add_argument("--specter-adapter", default=DEFAULT_SPECTER_ADAPTER)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--check-only", action="store_true")
    parser.add_argument("--overwrite", action="store_true",
                        help="Replace rankings for the requested split in this output directory")
    parser.add_argument("--tune-on-dev", action="store_true",
                        help="Re-tune parameters on DEV (never tune on TEST outcomes)")
    args = parser.parse_args(argv)
    if args.batch_size < 1:
        parser.error("--batch-size must be positive")

    args.dataset_dir = args.dataset_dir.resolve()
    if args.papers is None:
        snapshot = args.dataset_dir / "build" / "corpus_snapshot.jsonl"
        args.papers = snapshot if snapshot.is_file() else ROOT / "data" / "processed" / "papers.jsonl"
    args.papers = args.papers.resolve()
    args.facets = args.facets.resolve()
    try:
        if not args.dataset_dir.is_dir():
            raise FileNotFoundError(f"Multifacet dataset directory does not exist: {args.dataset_dir}")
        if not args.papers.is_file():
            raise FileNotFoundError(f"Paper corpus not found: {args.papers}")
        if not args.facets.is_file():
            raise FileNotFoundError(f"Facet source not found: {args.facets}")
        release = load_release(args.dataset_dir)
        if args.check_only:
            release, papers = _load_runtime_inputs(args.dataset_dir, args.papers, args.facets)
            candidate_ids = {
                candidate["paper_id"]
                for query in release["truth_queries"].values()
                for candidate in query["candidates"]
            }
            print(json.dumps({
                "ready": True,
                "dataset_id": release["dataset_id"],
                "corpus_snapshot_id": release["corpus_snapshot_id"],
                "evaluation_queries": len(release["eval_queries"]),
                "anchors": len(release["truth_queries"]),
                "candidate_pairs": sum(len(query["candidates"]) for query in release["truth_queries"].values()),
                "unique_candidate_ids": len(candidate_ids),
                "corpus_papers": len(papers),
                "facet_source": str(args.facets),
            }, indent=2))
            return 0
        output_dir = args.output.resolve() if args.output else (
            ROOT / "results" / "exp_b" / "multifacet_v1" / release["dataset_id"] / "run_001"
        )
        if args.split == "test" and not args.tune_on_dev and not (output_dir / "locked_config.json").is_file():
            raise FileNotFoundError("Run --split dev first to create locked_config.json before evaluating TEST")
        manifest = run(
            args.dataset_dir, args.papers, args.facets, output_dir, args.split,
            list(args.models), args.sbert_model, args.specter_adapter, args.batch_size,
            force_tune=args.tune_on_dev, sbert_revision=args.sbert_revision,
            overwrite=args.overwrite,
        )
        print(f"Completed {manifest['dataset_id']} ({args.split}) -> {output_dir}")
        print(f"Models: {', '.join(manifest['representations'])}; configurations: {len(manifest['runs'])}")
        return 0
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
