"""Matched weights for the additional columns of Table 6.1."""

import ast

from .extra import (
    MODELS,
    OLD,
    OUT,
    PROFILE,
    Partition,
    dataset,
    evaluate,
    expb,
    paper,
    priority,
    profiles,
    save,
)

FIXED = [
    {"aggregation": "sum_knn", "k": 30},
    {"aggregation": "temp_softmax", "k": 30, "tau": 0.05},
    {"aggregation": "prior_norm", "k": 30, "tau": 0.05, "prior_power": 0.5},
    {"aggregation": "per_venue_top_m", "m": 3},
]


def weights(model):
    if model in MODELS:
        for row in paper.read_csv(OLD / "fixed_hparams_summary.csv"):
            if row["model"] == model and row["aggregation"] == "per_venue_top_m":
                cfg = {"method": row["method"]}
                if row["weights"]:
                    cfg["weights"] = ast.literal_eval(row["weights"])
                if row["alpha"]:
                    cfg["alpha"] = float(row["alpha"])
                yield cfg
    else:
        winners = expb._read_json(OUT / model / "cv_paper.json")["winners"]
        for method in ("BO1", "BO2", "BO3", "BO4"):
            cfg = min((r for r in winners if r["config"]["method"] == method), key=priority)["config"]
            yield {k: cfg[k] for k in ("method", "weights", "alpha") if k in cfg}


def main():
    train, test, catalog, papers = dataset()
    corpus = expb.load_papers(paper.PAPERS)
    expb.load_facets(paper.REFERENCE, corpus)
    for m in paper.ALL:
        path = OUT / m / "fixed.json"
        if path.exists() or not (OUT / m / "profiles.json").exists():
            continue
        if m not in MODELS and not (OUT / m / "paper.json").exists():
            print("Waiting for CV", m)
            continue
        dense = None if m == "tfidf" else paper.vectors(m, corpus, 16)
        fold = profiles(Partition(train, test, catalog, papers, dense), train, papers, dense)
        prior = expb._read_json(OUT / m / "profiles.json")["results"]
        if m not in MODELS:
            prior.extend(expb._read_json(OUT / m / "paper.json")["results"])
        results = []
        for base in weights(m):
            aggs = [] if m in MODELS else FIXED.copy()
            aggs.append({"aggregation": "centroid"})
            if base["method"] != "BO1":
                aggs.extend({"aggregation": a, "m": 3} for a in PROFILE[1:])
            for agg in aggs:
                cfg = {**base, **agg}
                match = next((r for r in prior if r["config"] == cfg), None)
                results.append(match or evaluate(fold, cfg))
        save(path, {"model": m, "results": results})
        print(m, len(results))


if __name__ == "__main__":
    main()
