"""Incremental paper retrieval. Keep run_001 and the original evaluator read-only."""

import argparse
import csv
from collections import defaultdict
from time import perf_counter

import numpy as np

from scripts.conference_recommendation.common import DATA, MODELS, REFERENCE, save

from . import run as b

BASE = b.DEFAULT_DATASET
RELEASE = BASE / "releases/reviewed_20261214"
PAPERS = DATA / "exp_b/data_preparation/input/papers.jsonl"
OLD = BASE / "results/exp_b_reviewed_20261214/run_001"
OUT = BASE / "results/extra_v1"
NEW = {"bge": "BAAI/bge-base-en-v1.5", "e5": "intfloat/e5-base-v2"}
ALL = (*MODELS, *NEW)
SCORE = ("BO1", "BO2", "BO3", "BO4", "BF1", "BF3", "BF4", "BF5")
RRF = ("BO5", "BO6", "BO7", "BO8", "BF6", "BF7")
CE = "BAAI/bge-reranker-v2-m3"
FIELDS = ("full", *b.FACETS)


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as fp:
        return list(csv.DictReader(fp))


def historical(model):
    lock = b._read_json(OLD / model / "locked_config.json")["models"][model]
    for field, path in (
        ("papers", PAPERS),
        ("facets", REFERENCE),
        ("ground_truth", RELEASE / "ground_truth.json"),
        ("evaluation_queries", RELEASE / "evaluation_queries.json"),
    ):
        if lock["inputs"][field + "_sha256"] != b._sha256(path):
            raise ValueError(f"{field} differs from run_001")
    return lock["tuning"]["selected"]


def vectors(model, papers, batch, silver=True):
    # Never write to the archived cache. Its keys include the complete 4210-paper snapshot.
    if silver and model in MODELS:
        historical(model)
        root = OLD / model / "cache" / model
        if root.exists():
            from scipy.sparse import load_npz

            key = b._read_json(OLD / model / "run_manifest.json")["representations"][model]["cache_key"]
            for meta in root.glob(key + "/metadata.json"):
                info = b._read_json(meta)
                if info["paper_ids"] != sorted(papers):
                    continue
                sparse = info["vector_format"] == "sparse"
                files = {f: meta.parent / (f + (".npz" if sparse else ".npy")) for f in FIELDS}
                if all(p.is_file() for p in files.values()) and (meta.parent / "masks.json").exists():
                    rows = {
                        f: load_npz(p) if sparse else np.load(p, mmap_mode="r") for f, p in files.items()
                    }
                    return (
                        info["paper_ids"],
                        rows,
                        b._read_json(meta.parent / "masks.json"),
                        info["model_metadata"],
                    )
    if model == "e5":
        papers = {
            pid: {f: "query: " + row[f] if row[f].strip() else "" for f in FIELDS}
            for pid, row in papers.items()
        }
    return b.encode_vectors(
        papers,
        "sentence-bert" if model in NEW else model,
        NEW.get(model, b.DEFAULT_SBERT_MODEL),
        b.DEFAULT_SPECTER_ADAPTER,
        batch,
        OUT / "cache",
    )


def reciprocal(scores):
    order = np.argsort(-np.asarray(scores), kind="stable")
    values = np.empty(len(order))
    values[order] = 1.0 / (61 + np.arange(len(order)))
    return values


def prepare(release, encoded):
    ids, rows, masks, _ = encoded
    index = {pid: i for i, pid in enumerate(ids)}
    by_anchor = {}
    raw, ranks = {}, {}
    for item in release["eval_queries"]:
        q, f = item["query_paper_id"], item["target_facet"]
        candidates = release["truth_queries"][item["query_id"]]["candidates"]
        if q not in by_anchor:
            names = sorted(c["paper_id"] for c in candidates)
            ix = [index[x] for x in names]
            sims, valid, rr = {}, {}, {}
            for field in FIELDS:
                sims[field] = b._similarity(rows[field], ids, q, names).tolist()
                valid[field] = np.asarray(masks[field])[ix] & masks[field][index[q]]
                rr[field] = reciprocal(np.where(valid[field], sims[field], sims["full"]))
                if field != "full":
                    cross = rows[field][index[q]].dot(rows["full"][ix].T)
                    sims[field + "_to_full"] = (
                        np.asarray(cross.toarray() if hasattr(cross, "toarray") else cross)
                        .ravel()
                        .tolist()
                    )
                    valid[field + "_to_full"] = [masks[field][index[q]]]
            by_anchor[q] = names, sims, valid, rr
        names, sims, valid, rr = by_anchor[q]
        labels = {c["paper_id"]: c["relevance"][f] for c in candidates if c["relevance"][f] is not None}
        key = item["eval_query_id"]
        raw[key] = {"candidate_ids": names, "sims": sims, "valid": valid, "qrels": labels}
        # Pairwise fallback was applied before ranking. Avoid a second substitution afterwards.
        ranks[key] = {
            "candidate_ids": names,
            "sims": rr,
            "valid": dict.fromkeys(FIELDS, True),
            "qrels": labels,
        }
    return raw, ranks


def fusion(method, target, sims, selected):
    if target != "overall":
        beta = 0.5 if method == "BF6" else selected["BF4"]["beta"]
        return beta * sims["full"] + (1 - beta) * sims[target]
    if method in ("BO5", "BO7"):
        weights = dict.fromkeys(b.FACETS, 0.2)
    else:
        weights = selected["BO3" if method == "BO6" else "BO4"]["weights"]
    alpha = {"BO7": 1 / 6, "BO8": selected["BO4"]["alpha"]}.get(method, 0.0)
    return alpha * sims["full"] + (1 - alpha) * sum(weights[f] * sims[f] for f in b.FACETS)


def metric(item, data, scores):
    if not np.isfinite(scores).all():
        raise ValueError("Invalid score")
    ids = data["candidate_ids"]
    ordered = [ids[i] for i in np.argsort(-np.asarray(scores), kind="stable")]
    return {
        "query_id": item["query_id"],
        "target": item["target_facet"],
        "split": item["split"],
        "top100": ordered[:100],
        "metrics": b.query_metrics(ordered, data["qrels"]),
    }


def report(rows):
    grouped = defaultdict(list)
    for row in rows:
        grouped[row["split"], row["target"]].append(row["metrics"]["ndcg@10"])
    return {
        s: {
            **{f: float(np.mean(grouped[s, f])) for split, f in grouped if split == s},
            "ndcg@10": float(np.mean([np.mean(v) for (split, f), v in grouped.items() if split == s])),
        }
        for s in sorted({s for s, f in grouped})
    }


def evaluate(method, items, prepared, selected):
    rows = []
    for item in items:
        f = item["target_facet"]
        if (f == "overall") != method.startswith("BO"):
            continue
        data = prepared[item["eval_query_id"]]
        if method in RRF:
            scores = fusion(method, f, data["sims"], selected)
        else:
            w = (
                dict.fromkeys(b.FACETS, 0.2)
                if method == "BO2"
                else selected.get(method, {}).get("weights", {})
            )
            scores, _ = b.score_method(
                method,
                f,
                data["sims"],
                data["valid"],
                w,
                selected["BO4"]["alpha"],
                selected["BF4"]["beta"],
            )
        rows.append(metric(item, data, scores))
    return {"summary": report(rows), "rows": rows}


def pending(model):
    methods = RRF if model in MODELS else SCORE + RRF
    return [m for m in methods if not (OUT / model / (m + ".json")).is_file()]


def run_model(model, release, papers, batch):
    todo = pending(model)
    if not todo:
        return
    start = perf_counter()
    encoded = vectors(model, papers, batch)
    elapsed = perf_counter() - start
    raw, ranks = prepare(release, encoded)
    items = release["eval_queries"]
    path = OUT / model / "lock.json"
    if not path.exists():

        def tune(data):
            return b.tune_parameters(items, release["truth_queries"], data)["selected"]

        save(
            path,
            {
                "score": historical(model) if model in MODELS else tune(raw),
                "rank": tune(ranks),
                "k": 60,
                "encoder": encoded[3],
                "load_or_encode_s": elapsed,
            },
        )
    lock = b._read_json(path)
    for m in todo:
        start = perf_counter()
        result = evaluate(m, items, ranks if m in RRF else raw, lock["rank" if m in RRF else "score"])
        if m in ("BO8", "BF7"):
            result["fixed_weights"] = evaluate(m, items, ranks, lock["score"])
        save(
            OUT / model / (m + ".json"),
            dict(model=model, method=m, seconds=perf_counter() - start, **result),
        )
        print(model, m, result["summary"]["test"]["ndcg@10"], flush=True)


def cross_encoder(methods, release, papers, batch):
    import torch
    from sentence_transformers import CrossEncoder

    model = CrossEncoder(CE, max_length=512)
    if model.device.type == "cuda":
        model.model.half()
    for m in methods:
        rows = []
        for item in release["eval_queries"]:
            f = item["target_facet"]
            if item["split"] != "test" or (f == "overall") != (m == "CE1"):
                continue
            path = OUT / "cross" / m / (item["eval_query_id"] + ".json")
            if not path.exists():
                q = papers[item["query_paper_id"]]
                candidates = release["truth_queries"][item["query_id"]]["candidates"]
                ids = sorted(c["paper_id"] for c in candidates)
                labels = {
                    c["paper_id"]: c["relevance"][f] for c in candidates if c["relevance"][f] is not None
                }

                def pair(d, m=m, q=q, f=f):
                    if m == "CE1" or not q[f] or (m == "CE3" and not d[f]):
                        return (q["full"], d["full"])
                    return q[f], d["full" if m == "CE2" else f]

                start = perf_counter()
                scores = model.predict(
                    [pair(papers[i]) for i in ids],
                    batch_size=batch,
                    activation_fn=torch.nn.Identity(),
                    show_progress_bar=False,
                )
                row = metric(
                    item, {"candidate_ids": ids, "qrels": labels}, np.asarray(scores).reshape(-1)
                )
                save(path, dict(seconds=perf_counter() - start, **row))
                print(m, item["eval_query_id"], flush=True)
            rows.append(b._read_json(path))
        save(
            OUT / "cross" / (m + ".json"),
            {"model": CE, "method": m, "rows": rows, "summary": report(rows)},
        )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--models", nargs="+", choices=ALL, default=ALL)
    parser.add_argument("--cross", nargs="+", choices=("CE1", "CE2", "CE3"), default=[])
    parser.add_argument("--cross-only", action="store_true")
    parser.add_argument("--batch", type=int, default=16)
    parser.add_argument("--plan", action="store_true")
    args = parser.parse_args()
    models = [] if args.cross_only else [m for m in args.models if pending(m)]
    ce = [m for m in args.cross if not (OUT / "cross" / (m + ".json")).exists()]
    print({m: pending(m) for m in models}, ce, flush=True)
    if args.plan or not (models or ce):
        return
    release, papers = b._load_runtime_inputs(RELEASE, PAPERS, REFERENCE)
    for model in models:
        run_model(model, release, papers, args.batch)
    if ce:
        cross_encoder(ce, release, papers, args.batch)


if __name__ == "__main__":
    main()
