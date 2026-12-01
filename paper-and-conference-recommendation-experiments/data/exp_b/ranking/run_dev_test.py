"""Tune facet weights on DEV and evaluate the locked methods on TEST."""

import argparse
import importlib.util
from itertools import combinations
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
RANKING = ROOT / "ranking"
CONFIG = RANKING / "config/ranking_config.json"
CONSENSUS = ROOT / "ground_truth_generation/output/consensus_top100_all_queries.json"
FACETS = ("problem", "task", "method", "dataset", "contribution")
WEIGHTS = {
    "equal_weight": dict.fromkeys(FACETS, 0.2),
    "weighted_a": dict(zip(FACETS, (0.4, 0.2, 0.2, 0.1, 0.1))),
    "weighted_b": dict(zip(FACETS, (0.3, 0.25, 0.25, 0.1, 0.1))),
}


def load_module(path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def read_rows(path):
    with path.open(encoding="utf-8") as file:
        yield from map(json.loads, file)


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def run_rankers(split, folder, config, variants):
    scripts = RANKING / "scripts"
    config["paths"].update({
        "output_fulltext": str(folder / "fulltext.jsonl"),
        "output_equal_weight": str(folder / "equal_weight.jsonl"),
        "output_final": str(folder / "combined.jsonl"),
    })
    jobs = [
        ("fulltext", "03_fulltext_ranking.py"),
        ("equal_weight", "04_equal_weight_ranking.py"),
        *((name, "05_weighted_ranking.py") for name in variants),
    ]
    rankings = {}
    previous_argv = sys.argv
    try:
        for name, script in jobs:
            ranker = load_module(scripts / script)
            ranker.load_config = lambda: config
            if name in variants:
                config["paths"]["output_weighted"] = str(folder / f"{name}.jsonl")
                config["weight_configurations"]["method_3_weighted"]["weights"] = variants[name]
            (folder / f"{name}.jsonl").unlink(missing_ok=True)
            sys.argv = [script, "--split", split, "--top-k", "0"]
            ranker.main()
            rankings[name] = {
                row["query_id"]: row["ranking"]
                for row in read_rows(folder / f"{name}.jsonl")
            }
    finally:
        sys.argv = previous_argv
    return rankings


def run_tfidf(config, query_ids, paper_ids, folder, split, *, use_facets=False):
    # Reuse the repository baseline's tokenization, IDF and cosine scoring.
    sys.path.insert(0, str(ROOT.parents[1] / "scripts"))
    try:
        from baseline_common import dot, tfidf
    finally:
        sys.path.pop(0)

    source = "validated_silver" if use_facets else "papers"
    method = "tfidf_facets" if use_facets else "tfidf"
    rows = {
        row["paper_id"]: row for row in read_rows(ROOT / config["paths"][source])
        if row["paper_id"] in paper_ids
    }
    if rows.keys() != paper_ids:
        raise ValueError(f"Missing records in {source} for the TF-IDF corpus")
    if use_facets:
        vector_spaces = [
            tfidf({pid: row["facets"].get(facet, "") for pid, row in rows.items()})
            for facet in FACETS
        ]
    else:
        vector_spaces = [
            tfidf({pid: row["title"] + " " + row["abstract"] for pid, row in rows.items()})
        ]
    ids = sorted(paper_ids)
    rankings = {}
    with (folder / f"{method}.jsonl").open("w", encoding="utf-8") as file:
        for qid in query_ids:
            query_vectors = [(vectors[qid], vectors) for vectors in vector_spaces if vectors[qid]]
            scores = []
            for cid in ids:
                if cid == qid:
                    continue
                if use_facets:
                    parts = [dot(query, vectors[cid]) for query, vectors in query_vectors if vectors[cid]]
                    score = sum(parts) / len(parts) if parts else -2.0
                else:
                    vectors = vector_spaces[0]
                    score = dot(vectors[qid], vectors[cid])
                scores.append((cid, score))
            scores.sort(key=lambda item: item[1], reverse=True)
            ranking = [
                {"candidate_id": cid, "rank": rank, "score": score}
                for rank, (cid, score) in enumerate(scores, start=1)
            ]
            rankings[qid] = ranking
            file.write(json.dumps({
                "query_id": qid,
                "method": method,
                "split": split,
                "candidate_count": len(ranking),
                "ranking": ranking,
            }) + "\n")
    return rankings


def evaluate(evaluator, query_ids, rankings, qrels, folder, paper_ids, threshold):
    for name, ranks in rankings.items():
        if set(ranks) != set(query_ids):
            raise ValueError(f"Incomplete query set for {name}")
        for qid, items in ranks.items():
            candidates = {item["candidate_id"] for item in items}
            if len(items) != len(candidates) or candidates != paper_ids - {qid}:
                raise ValueError(f"Incomplete corpus ranking for {name}: {qid}")
    metrics = {
        name: evaluator.evaluate_method_for_split(ranks, qrels, query_ids, rel_threshold=threshold)
        for name, ranks in rankings.items()
    }
    write_json(folder / "metrics.json", metrics)
    print(json.dumps(metrics, indent=2))
    return metrics


def weight_grid(divisions):
    """Enumerate positive weights that sum to one."""
    candidates = []
    for cuts in combinations(range(1, divisions), len(FACETS) - 1):
        boundaries = (0, *cuts, divisions)
        weights = [(end - start) / divisions for start, end in zip(boundaries, boundaries[1:])]
        candidates.append(dict(zip(FACETS, weights)))
    return candidates


def tune_weights(config, evaluator, queries, qrels, corpus_ids, output, divisions):
    import numpy as np

    ranker = load_module(RANKING / "scripts/05_weighted_ranking.py")
    cache = ROOT / config["paths"]["intermediate_facet_emb"]
    paper_ids = json.loads((cache / "paper_ids.json").read_text(encoding="utf-8"))
    if len(paper_ids) != len(corpus_ids) or set(paper_ids) != corpus_ids:
        raise ValueError("Facet cache does not match the ranking corpus")
    index_by_id = {pid: index for index, pid in enumerate(paper_ids)}
    embeddings = {facet: np.load(cache / f"facet_{facet}_embeddings.npy") for facet in FACETS}
    masks = {facet: np.load(cache / f"facet_{facet}_mask.npy") for facet in FACETS}
    components = {
        qid: ranker.facet_components(embeddings, masks, index_by_id[qid])
        for qid in queries
    }
    candidates = weight_grid(divisions)
    for weights in WEIGHTS.values():
        if weights not in candidates:
            candidates.append(weights)
    # Keep the equal-weight baseline separate from the tuned weighted method.
    candidates.remove(WEIGHTS["equal_weight"])

    results = []
    for weights in candidates:
        ndcg = []
        coverage = []
        for qid in queries:
            indices, _ = ranker.rank_weighted(
                *components[qid], index_by_id[qid], weights, 10, include_unscored=True,
            )
            top = [{"candidate_id": paper_ids[index]} for index in indices]
            score, judged = evaluator.compute_ndcg(top, qrels[qid], 10)
            ndcg.append(score)
            coverage.append(judged)
        results.append({
            "weights": weights,
            "nDCG@10": sum(ndcg) / len(queries),
            "Judged_Coverage@10": sum(coverage) / len(queries),
        })
    results.sort(key=lambda row: row["nDCG@10"], reverse=True)
    winner = results[0]
    output.mkdir(parents=True, exist_ok=True)
    write_json(output / "grid_search.json", {
        "split": "dev", "queries": len(queries), "step": 1 / divisions,
        "configurations": len(results), "results": results,
    })
    write_json(output / "locked_weights.json", {
        "selected": "grid_search", "selection_metric": "DEV nDCG@10", **winner,
    })
    print(f"Tried {len(results)} configurations on DEV")
    print(json.dumps(winner, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("split", choices=("dev", "test", "tune"))
    parser.add_argument("--grid-search", action="store_true", help="Use the grid-search lock for TEST")
    parser.add_argument("--grid-step", choices=("0.10", "0.05"), default="0.10", help="Grid spacing for DEV tuning")
    parser.add_argument("--tfidf", action="store_true", help="Include the title/abstract TF-IDF baseline")
    parser.add_argument("--tfidf-facets", action="store_true", help="Include TF-IDF over validated silver facet text")
    args = parser.parse_args()
    if (args.tfidf or args.tfidf_facets) and args.split == "tune":
        parser.error("--tfidf and --tfidf-facets are available for dev and test")
    if args.grid_search and args.split != "test":
        parser.error("--grid-search is only used with test")
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    split = json.loads((ROOT / config["paths"]["query_split"]).read_text(encoding="utf-8"))
    if len(set(split["dev"])) != 15 or len(set(split["test"])) != 35 or set(split["dev"]) & set(split["test"]):
        raise ValueError("Expected disjoint splits with 15 DEV and 35 TEST queries")
    evaluator = load_module(RANKING / "scripts/06_evaluate_ranking.py")
    qrels = evaluator.load_consensus_qrels(CONSENSUS, split["dev"] + split["test"])
    paper_ids = {row["paper_id"] for row in read_rows(ROOT / config["paths"]["validated_silver"])}
    if any(({qid} | grades.keys()) - paper_ids for qid, grades in qrels.items()):
        raise ValueError("Consensus contains IDs outside the ranking corpus")
    output = ROOT / config["paths"]["consensus_dev_test_reports"]
    if args.split == "tune" or args.grid_search:
        output = output / "grid_search"
    if args.split == "tune":
        tune_weights(
            config, evaluator, split["dev"], qrels, paper_ids, output,
            divisions=10 if args.grid_step == "0.10" else 20,
        )
        return
    folder = output / args.split
    folder.mkdir(parents=True, exist_ok=True)
    lock_path = output / "locked_weights.json"
    if args.split == "dev":
        variants = {name: WEIGHTS[name] for name in ("weighted_a", "weighted_b")}
    else:
        lock = json.loads(lock_path.read_text(encoding="utf-8"))
        variants = {"weighted": lock["weights"]}
    rankings = run_rankers(args.split, folder, config, variants)
    if args.tfidf:
        rankings["tfidf"] = run_tfidf(config, split[args.split], paper_ids, folder, args.split)
    if args.tfidf_facets:
        rankings["tfidf_facets"] = run_tfidf(
            config, split[args.split], paper_ids, folder, args.split, use_facets=True,
        )
    metrics = evaluate(
        evaluator, split[args.split], rankings, qrels, folder, paper_ids,
        config["evaluation"]["binary_relevance_threshold"],
    )
    if args.split == "dev":
        # Keep the equal-weight baseline as a separate TEST method.
        winner = max(variants, key=lambda name: metrics[name]["nDCG@10"])
        write_json(lock_path, {
            "selected": winner, "weights": variants[winner],
            "selection_metric": "DEV nDCG@10",
            "dev_scores": {name: metrics[name]["nDCG@10"] for name in WEIGHTS},
        })
        print(f"Locked {winner} for TEST")


if __name__ == "__main__":
    main()
