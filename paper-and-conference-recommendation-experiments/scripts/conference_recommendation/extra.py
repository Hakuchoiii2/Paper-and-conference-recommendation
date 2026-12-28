"""Additional venue profiles. Archived paper-first runs remain read-only."""

import argparse
from time import perf_counter

import numpy as np
from sklearn.model_selection import StratifiedKFold
from sklearn.preprocessing import normalize

from data.exp_b.multifacet_v1.ranking import extra as paper

from .common import (
    FIELDS,
    MODELS,
    OUTPUT,
    Partition,
    dataset,
    expb,
    fingerprint,
    save,
    score,
)
from .stage1.run import methods, priority, tune, uses_facets

OLD = OUTPUT / "run_001/stage1"
OUT = OUTPUT / "extra_v1"
PAPER = ("sum_knn", "temp_softmax", "prior_norm", "per_venue_top_m")
PROFILE = ("centroid", "facet_first", "valid_only")


def top_m(matrix, groups, m):
    return np.column_stack([np.sort(matrix[:, g], axis=1)[:, -m:].mean(axis=1) for g in groups])


def profiles(fold, reference, papers, dense, m=3):
    """Build six scores per venue using only the reference partition."""
    ref = sorted(r["paper_id"] for r in reference)
    if dense is None:
        from sklearn.feature_extraction.text import TfidfVectorizer

        tf = TfidfVectorizer().fit([papers[p][f] for f in FIELDS for p in ref])

        def block(f, keys):
            x = tf.transform([papers[p][f] for p in keys])
            return x, np.diff(x.indptr) > 0
    else:
        ids, vectors, masks, _ = dense
        pos = {p: i for i, p in enumerate(ids)}

        def block(f, keys):
            ix = [pos[p] for p in keys]
            return vectors[f][ix], np.asarray(masks[f])[ix]

    result = {k: [] for k in PROFILE}
    coverage = {}
    for i, f in enumerate(FIELDS):
        x, valid_q = block(f, fold.ids)
        y, valid_d = block(f, ref)
        groups = [g[valid_d[g]] for g in fold.groups]
        valid = valid_q[:, None] & np.array([len(g) > 0 for g in groups])[None, :]
        # The scale of a non-empty sum cancels under L2 normalization.
        centers = normalize(np.vstack([np.asarray(y[g].sum(axis=0)).ravel() for g in groups]))
        centroid = np.asarray(x @ centers.T)
        matrix = fold.full if not i else fold.channels[i - 1]
        all_top = top_m(matrix, fold.groups, m)
        if i:
            coverage[f] = {
                "valid_pairs": int(valid.sum()),
                "total": int(valid.size),
                "fallback_pairs": int((~valid).sum()),
            }
            centroid = np.where(valid, centroid, result["centroid"][0])
            only = np.column_stack(
                [
                    np.sort(matrix[:, g], axis=1)[:, -m:].mean(axis=1)
                    if len(g)
                    else np.zeros(len(matrix))
                    for g in groups
                ]
            )
            only = np.where(valid, only, result["valid_only"][0])
        else:
            only = all_top
        for k, values in zip(PROFILE, (centroid, all_top, only)):
            result[k].append(values)
    fold.profiles = {k: np.stack(v) for k, v in result.items()}
    fold.coverage = coverage
    return fold


def evaluate(fold, cfg):
    if cfg["aggregation"] in PAPER:
        return fold.evaluate(cfg)
    blocks = fold.profiles[cfg["aggregation"]]
    ranks = np.argsort(-score(blocks[0], blocks[1:], cfg), axis=1, kind="stable")
    return {
        "config": cfg,
        "metrics": fold.metrics(ranks),
        "predictions": {p: [fold.catalog[i] for i in row] for p, row in zip(fold.ids, ranks)},
    }


def cv_profiles(train, catalog, papers, dense, smoke=False):
    folds = []
    for a, b in StratifiedKFold(5, shuffle=True, random_state=42).split(
        train, [x["conference_id"] for x in train]
    ):
        ref, val = [train[i] for i in a], [train[i] for i in b]
        folds.append(profiles(Partition(ref, val, catalog, papers, dense), ref, papers, dense))
    winners = {}
    for agg in PROFILE:
        for method in methods(smoke):
            if method["method"] == "BO1" and agg != "centroid":
                continue
            cfg = dict(**method, aggregation=agg)
            if agg != "centroid":
                cfg["m"] = 3
            metrics = []
            for fold in folds:
                block = fold.profiles[agg]
                votes = score(block[0], block[1:], cfg)
                metrics.append(fold.metrics(np.argsort(-votes, axis=1, kind="stable")))
            row = {
                "config": cfg,
                "cv": {k: sum(x[k] for x in metrics) / 5 for k in metrics[0]},
                "folds": metrics,
            }
            key = agg, cfg["method"]
            if key not in winners or priority(row) < priority(winners[key]):
                winners[key] = row
    return list(winners.values())


def pending(model):
    tasks = ["profiles"] if model in MODELS else ["profiles", "paper"]
    return [name for name in tasks if not (OUT / model / (name + ".json")).is_file()]


def run_model(model, train, test, catalog, papers, source, batch):
    todo = pending(model)
    if not todo:
        return
    dense = None if model == "tfidf" else paper.vectors(model, papers, batch)
    final = profiles(Partition(train, test, catalog, papers, dense), train, papers, dense)
    for name in todo:
        path = OUT / model / ("cv_" + name + ".json")
        if not path.exists():
            if name == "paper":
                winners, best = tune(train, catalog, papers, dense, False)
            else:
                winners = cv_profiles(train, catalog, papers, dense)
                best = min((r for r in winners if uses_facets(r["config"])), key=priority)
            save(path, {"winners": winners, "best_facet": best, "source": source})
        lock = expb._read_json(path)
        if lock["source"] != source:
            raise ValueError("Stale CV lock")
        results = []
        for row in lock["winners"]:
            start = perf_counter()
            result = evaluate(final, row["config"])
            results.append(dict(**result, cv=row["cv"], seconds=perf_counter() - start))
        save(
            OUT / model / (name + ".json"),
            {"model": model, "results": results, "coverage": final.coverage},
        )
        print(model, name, len(results), flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--models", nargs="+", choices=paper.ALL, default=paper.ALL)
    parser.add_argument("--batch", type=int, default=16)
    parser.add_argument("--plan", action="store_true")
    args = parser.parse_args()
    todo = {m: pending(m) for m in args.models if pending(m)}
    print(todo, flush=True)
    if args.plan or not todo:
        return
    source = fingerprint()
    train, test, catalog, papers = dataset()
    corpus = expb.load_papers(paper.PAPERS)
    expb.load_facets(paper.REFERENCE, corpus)
    for m in todo:
        run_model(m, train, test, catalog, corpus if m != "tfidf" else papers, source, args.batch)


if __name__ == "__main__":
    main()
