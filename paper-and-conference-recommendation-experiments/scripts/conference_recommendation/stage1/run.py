"""Tune on train only, lock the best facet configuration, then evaluate."""
import argparse
import csv
from pathlib import Path

import numpy as np
from sklearn.model_selection import StratifiedKFold

from ..common import (FACETS, MODELS, OUTPUT, Partition, aggregations, dataset,
                      encode, expb, fingerprint, save, score)


def methods(smoke):
    equal = dict.fromkeys(FACETS, 0.2)
    yield {"method": "BO1"}
    yield {"method": "BO2", "weights": equal}
    for w in ([equal, dict(zip(FACETS, [0.1, 0.4, 0.3, 0.1, 0.1]))] if smoke
              else expb._weight_grid(10)):
        yield {"method": "BO3", "weights": w}
        for step in ([0, 5, 10] if smoke else range(11)):
            yield {"method": "BO4", "weights": w, "alpha": step / 10}


def priority(row):
    cv, cfg = row["cv"], row["config"]
    distance, vector = expb._weights_tie_key(cfg.get("weights", dict.fromkeys(FACETS, 0.2)))
    return (-cv["hit@3"], -cv["mrr"], -cv["macro_hit@3"], distance,
            cfg.get("alpha", 0), vector, cfg.get("k", cfg.get("m")), cfg["method"])


def uses_facets(cfg):
    return cfg["method"] in ("BO2", "BO3") or (cfg["method"] == "BO4" and cfg["alpha"] < 1)


def tune(train, catalog, papers, dense, smoke):
    folds = []
    split = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    for ref, val in split.split(train, [r["conference_id"] for r in train]):
        folds.append(Partition([train[i] for i in ref], [train[i] for i in val],
                               catalog, papers, dense))
    grid = list(aggregations())
    winners = {}
    facet_best = None
    for index, method in enumerate(methods(smoke)):
        if index % 100 == 0:
            print(f"CV ranking {index}", flush=True)
        results = []
        for fold in folds:
            matrix = score(fold.full, fold.channels, method)
            results.append([fold.metrics(r) for r in fold.rankings(matrix, grid)])
        for agg, metrics in zip(grid, zip(*results)):
            cfg = {**method, **agg}
            avg = {k: sum(m[k] for m in metrics) / len(metrics) for k in metrics[0]}
            row = dict(config=cfg, cv=avg, folds=metrics,
                       hit3_std=float(np.std([m["hit@3"] for m in metrics], ddof=1)))
            key = (cfg["method"], cfg["aggregation"])
            if key not in winners or priority(row) < priority(winners[key]):
                winners[key] = row
            if uses_facets(cfg) and (facet_best is None or priority(row) < priority(facet_best)):
                facet_best = row
    return list(winners.values()), facet_best


def run(args):
    out = args.output / ("smoke" if args.smoke else "stage1")
    out.mkdir(parents=True, exist_ok=True)
    identity = fingerprint()
    train, test, catalog, papers = dataset()
    models = MODELS if args.model == "all" else (args.model,)
    tuned = {}
    for model in models:
        print("Tuning", model, flush=True)
        dense = encode(papers, model, args.batch_size, args.output / "cache")
        winners, best = tune(train, catalog, papers, dense, args.smoke)
        tuned[model] = dict(winners=winners, best_facet=best,
                            encoder=dense[3] if dense else {"model": "tfidf", "fit": "reference_only"})
        save(out / f"cv_{model}.json", tuned[model])
    chosen = min(models, key=lambda model: priority(tuned[model]["best_facet"]))
    lock = dict(source=identity, smoke=args.smoke, models=list(models), model=chosen,
                seed=42, n_splits=5, encoder=tuned[chosen]["encoder"], **tuned[chosen]["best_facet"])
    save(out / "lock.json", lock)
    print("Locked before test:", chosen, lock["config"], flush=True)

    summary = []
    for model in models:
        dense = encode(papers, model, args.batch_size, args.output / "cache")
        final = Partition(train, test, catalog, papers, dense)
        rows = []
        for winner in tuned[model]["winners"]:
            result = final.evaluate(winner["config"])
            rows.append(result)
            summary.append({"model": model, **winner["config"], "cv_hit@3": winner["cv"]["hit@3"],
                            **result["metrics"]})
        save(out / f"test_{model}.json", rows)
        if model == chosen:
            save(out / "reference.json", final.evaluate(lock["config"]))
    with (out / "summary.csv").open("w", newline="", encoding="utf8") as fp:
        writer = csv.DictWriter(fp, fieldnames=list(dict.fromkeys(k for row in summary for k in row)))
        writer.writeheader()
        writer.writerows(summary)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=(*MODELS, "all"), default="all")
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--smoke", action="store_true", help="Reduced weight grid for integration tests only")
    run(parser.parse_args())
