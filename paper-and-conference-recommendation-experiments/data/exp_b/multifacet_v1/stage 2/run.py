"""Evaluate frozen Exp B BO4 and BF4 on TEST with paired LLM facet sources."""
import argparse
import csv
import math
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[3]))
from data.exp_b.multifacet_v1.ranking import run as b

BASE = HERE.parent
SHARED = b.ROOT / "data/shared_facets"
CORPUS = BASE.parent / "data_preparation/input/papers.jsonl"
MODELS = ("sentence-bert", "tfidf", "specter2")
EXTRACTORS = ("Gemma9B", "Llama8B", "Qwen14B", "Qwen4B", "Qwen8B")


def load_lock(path, model, release, silver):
    lock = b._read_json(path)
    inputs = {
        "dataset_id": release["dataset_id"],
        "papers_sha256": b._sha256(CORPUS),
        "facets_sha256": b._sha256(silver),
        **{key + "_sha256": b._sha256(release[key + "_path"])
           for key in ("ground_truth", "evaluation_queries", "ideal_rankings")},
    }
    cfg = lock["models"][model]
    if (lock["schema_version"] != b.SCHEMA_VERSION or lock["dataset_id"] != release["dataset_id"]
            or cfg["inputs"] != inputs):
        raise ValueError("Stage 1 lock differs from release, corpus or silver source")
    selected = cfg["tuning"]["selected"]
    weights = selected["BO4"]["weights"]
    if (set(weights) != set(b.FACETS) or not math.isclose(sum(weights.values()), 1)
            or any(w < 0 for w in weights.values())
            or not 0 <= selected["BO4"]["alpha"] < 1 or not 0 <= selected["BF4"]["beta"] < 1):
        raise ValueError("Invalid or facet-independent BO4/BF4 lock")
    return cfg["checkpoint"], selected


def load_source(name, entry, corpus, anchors):
    folder = SHARED / entry["path"]
    source = folder / "papers_facets.jsonl"
    queries = folder / "queries_facets.jsonl"
    if (entry["status"] != "complete" or entry["count"] != len(corpus)
            or entry["queries"] != len(anchors) or b._sha256(source) != entry["sha256"]):
        raise ValueError(f"{name}: incomplete source or wrong checksum")
    papers = {pid: row.copy() for pid, row in corpus.items()}
    b.load_facets(source, papers)
    # Stage 1 encodes each paper once, even if it serves both roles.
    query_rows = {pid: {"full": papers[pid]["full"]} for pid in anchors}
    b.load_facets(queries, query_rows)
    for pid, row in query_rows.items():
        if any(row[f] != papers[pid][f] for f in b.FACETS):
            raise ValueError(f"{name}: query and candidate representations disagree for {pid}")
        papers[pid] = row
    return papers, {"papers_sha256": entry["sha256"], "queries_sha256": b._sha256(queries)}


def evaluate(release, encoded, model, selected):
    ids, vectors, masks, _ = encoded
    rankings, metrics = [], defaultdict(list)
    similarities = {}
    for item in release["eval_queries"]:
        if item["split"] != "test":
            continue
        qid, target = item["query_id"], item["target_facet"]
        candidates = release["truth_queries"][qid]["candidates"]
        if qid not in similarities:
            pids = sorted(c["paper_id"] for c in candidates)
            similarities[qid] = pids, *b._cosine_cache(ids, vectors, masks, item["query_paper_id"], pids)
        pids, sims, valid = similarities[qid]
        method = "BO4" if target == "overall" else "BF4"
        scores, fallback = b.score_method(method, target, sims, valid, selected["BO4"]["weights"],
                                          selected["BO4"]["alpha"], selected["BF4"]["beta"])
        row = b._ranking_row(item, method, pids, scores, fallback, model)
        qrels = {c["paper_id"]: c["relevance"][target] for c in candidates
                 if c["relevance"][target] is not None}
        row["metrics"] = b.query_metrics([r["paper_id"] for r in row["ranking"]], qrels)
        rankings.append(row)
        metrics[target].append(row)
    by_target = {target: b.aggregate_metrics(rows) for target, rows in metrics.items()}
    macro = {key: b._mean_defined([by_target[f][key] for f in b.FACETS])
             for key in by_target["overall"] if key != "evaluated_queries"}
    return rankings, by_target, macro


def run(args):
    registry = b._read_json(SHARED / "manifest.json")
    silver = SHARED / registry["reference"]["path"]
    release, corpus = b._load_runtime_inputs(args.dataset_dir, CORPUS, silver)
    anchors = {q["query_paper_id"] for q in release["truth_queries"].values()}
    lock = args.lock or BASE / "results" / release["dataset_id"] / "run_001" / args.model / "locked_config.json"
    checkpoint, selected = load_lock(lock, args.model, release, silver)
    sbert, _, revision = checkpoint.partition("@") if args.model == "sentence-bert" else (b.DEFAULT_SBERT_MODEL, "", "")
    output = args.output / args.model
    if not args.check_only and output.exists() and any(output.iterdir()):
        raise FileExistsError(f"Choose a fresh --output directory for {output}")
    summary = []
    for name in dict.fromkeys(args.extractors):
        if name == "silver":
            papers, hashes = corpus, {"papers_sha256": b._sha256(silver)}
        else:
            papers, hashes = load_source(name, registry["models"][name], corpus, anchors)
        print(name, len(papers), "papers,", len(anchors), "anchors", flush=True)
        if args.check_only:
            continue
        encoded = b.encode_vectors(papers, args.model, sbert, b.DEFAULT_SPECTER_ADAPTER,
                                   args.batch_size, sbert_revision=revision or None)
        if encoded[3].get("checkpoint", args.model) != checkpoint:
            raise ValueError("Encoder differs from Stage 1")
        rows, targets, macro = evaluate(release, encoded, args.model, selected)
        del encoded
        b._write_jsonl(output / f"{name}.jsonl", rows)
        del rows
        b._write_json(output / f"{name}.json", {
            "extractor": name, "model": args.model, "split": "test", "dataset_id": release["dataset_id"],
            "checkpoint": checkpoint, "lock_sha256": b._sha256(lock), "selected": selected,
            "source": hashes, "metrics_by_target": targets, "facet_macro": macro,
        })
        summary.append({"extractor": name, "BO4_ndcg@10": targets["overall"]["ndcg@10"],
                        "BF4_macro_ndcg@10": macro["ndcg@10"],
                        **{f: targets[f]["ndcg@10"] for f in b.FACETS}})
        print(summary[-1], flush=True)
        with (output / "summary.csv").open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(summary[0]))
            writer.writeheader()
            writer.writerows(summary)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset-dir", type=Path, default=BASE / "releases/reviewed_20261214")
    parser.add_argument("--model", choices=MODELS, default="sentence-bert")
    parser.add_argument("--extractors", nargs="+", choices=(*EXTRACTORS, "silver"), default=EXTRACTORS)
    parser.add_argument("--lock", type=Path)
    parser.add_argument("--output", type=Path, default=BASE / "results/stage2")
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--check-only", action="store_true")
    run(parser.parse_args())

