"""Read-only merge of observed results. Running experiments never count as completed."""

import argparse
import csv
import json
from collections import Counter, defaultdict
from time import monotonic, sleep

import numpy as np

from .extra import MODELS, OLD, OUT, dataset, expb, paper
from .stage2.run import EXTRACTORS


def write(path, rows):
    if not rows:
        return
    path.parent.mkdir(exist_ok=True, parents=True)
    with path.open("w", encoding="utf-8-sig", newline="") as fp:
        writer = csv.DictWriter(fp, fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
        writer.writeheader()
        writer.writerows(rows)


def bootstrap(delta, reps=5000):
    """Resample whole anchors, retaining the five-facet macro weighting."""
    a = np.asarray(delta, dtype=float)
    draws = np.random.default_rng(42).integers(0, len(a), (reps, len(a)))
    samples = np.nanmean(a[draws], axis=1).mean(axis=1)
    low, high = np.quantile(samples, [0.025, 0.975])
    return {"delta": float(np.nanmean(a, axis=0).mean()), "low95": low, "high95": high}


def exp_b():
    rows, ci = [], []
    scores = defaultdict(dict)

    def record(model, method, items):
        for row in items:
            if row["split"] == "test":
                target = row.get("target_facet", row.get("target"))
                scores[model, method][row["query_id"], target] = row["metrics"]["ndcg@10"]

    for m in MODELS:
        for r in expb._read_jsonl(paper.OLD / m / "per_query_metrics.jsonl"):
            record(m, r["method"], [r])
    for m in (*paper.ALL, "cross"):
        for path in (paper.OUT / m).glob("*.json"):
            if path.stem == "lock":
                continue
            obj = expb._read_json(path)
            record(m, path.stem, obj["rows"])
            if "fixed_weights" in obj:
                record(m, path.stem + "_fixed", obj["fixed_weights"]["rows"])
    for (model, method), values in sorted(scores.items()):
        targets = ("overall",) if method.startswith("BO") or method == "CE1" else expb.FACETS
        if len(values) != (35 if targets == ("overall",) else 166):
            raise ValueError(f"Incomplete {model} {method}")
        by_target = {
            "target_" + f: np.mean([v for (_, t), v in values.items() if t == f]) for f in targets
        }
        rows.append(
            dict(model=model, method=method, ndcg10=np.mean(list(by_target.values())), **by_target)
        )
        ref = {"BO4": "BO1", "BO8": "BO4", "BF4": "BF1", "BF7": "BF4", "CE1": "BO4", "CE2": "BF4"}.get(
            method.split("_")[0]
        )
        if ref:
            base = scores["sentence-bert" if model == "cross" else model, ref]
            if values.keys() != base.keys():
                raise ValueError("Unpaired anchors")
            delta = [
                [values.get((q, f), np.nan) - base.get((q, f), np.nan) for f in targets]
                for q in sorted({q for q, f in values})
            ]
            ci.append(dict(model=model, method=method, reference=ref, **bootstrap(delta)))
    write(paper.OUT / "summary.csv", rows)
    write(paper.OUT / "bootstrap.csv", ci)
    print("Exp B", sum(not r["method"].endswith("_fixed") for r in rows), "/ 72")
    stage2 = []
    for r in paper.read_csv(paper.BASE / "results/stage2/summary.csv"):
        if r["encoder"] != "sentence-bert":
            continue
        name = r["extractor"]
        row = {"extractor": name, "BO4": r["BO4_ndcg@10"], "BF4": r["BF4_macro_ndcg@10"]}
        path = paper.OUT / "stage2" / (name + ".json")
        for method in ("BO8", "BF7"):
            if name == "silver" and (paper.OUT / "sentence-bert" / (method + ".json")).exists():
                row[method] = expb._read_json(paper.OUT / "sentence-bert" / (method + ".json"))[
                    "fixed_weights"
                ]["summary"]["test"]["ndcg@10"]
            elif path.exists():
                row[method] = expb._read_json(path)["results"][method]["summary"]["test"]["ndcg@10"]
        stage2.append(row)
    write(paper.OUT / "stage2.csv", stage2)


def conference():
    keys = ("hit@1", "hit@3", "hit@5", "mrr", "macro_hit@3")
    train, test, _, _ = dataset()
    size = Counter(r["conference_id"] for r in train)
    truth = {r["paper_id"]: r["conference_id"] for r in test}
    tiers = np.array(
        ["head" if size[v] >= 20 else "mid" if size[v] >= 5 else "tail" for v in truth.values()]
    )
    tier_rows = []
    ci = []
    for fixed in (False, True):
        name = "fixed_hparams_summary.csv" if fixed else "summary.csv"
        rows = paper.read_csv(OLD / name)
        for m in paper.ALL:
            results = []
            for group in ["fixed"] if fixed else ["profiles", "paper"]:
                path = OUT / m / (group + ".json")
                if path.exists():
                    results.extend(expb._read_json(path)["results"])
            for r in results:
                cfg = r["config"]
                row = dict(model=m, **cfg, **r["metrics"])
                if not fixed:
                    row["cv_hit@3"] = r["cv"]["hit@3"]
                rows.append(row)
            if not fixed and results:
                if m in MODELS:
                    results.extend(
                        json.loads((OLD / ("test_" + m + ".json")).read_text(encoding="utf8"))
                    )

                def ranks(agg, results=results):
                    for r in results:
                        if r["config"]["method"] == "BO4" and r["config"]["aggregation"] == agg:
                            return np.array([r["predictions"][p].index(t) + 1 for p, t in truth.items()])

                baseline = ranks("per_venue_top_m")
                for r in results:
                    cfg = r["config"]
                    hits = np.array([v in r["predictions"][p][:3] for p, v in truth.items()])
                    tier_rows.append(
                        dict(
                            model=m,
                            method=cfg["method"],
                            aggregation=cfg["aggregation"],
                            **{t: np.mean(hits[tiers == t]) for t in np.unique(tiers)},
                        )
                    )
                if baseline is not None:
                    for agg in ("centroid", "facet_first", "valid_only"):
                        current = ranks(agg)
                        for metric, delta in (
                            ("hit@3", (current <= 3).astype(float) - (baseline <= 3)),
                            ("mrr", 1 / current - 1 / baseline),
                        ):
                            ci.append(
                                dict(
                                    model=m, aggregation=agg, metric=metric, **bootstrap(delta[:, None])
                                )
                            )
        if len({(r["model"], r["method"], r["aggregation"]) for r in rows}) != len(rows):
            raise ValueError("Duplicate Conference row")
        write(OUT / name, rows)
        print("Conference", name, len(rows), "/ 130")
    write(OUT / "bootstrap.csv", ci)
    write(OUT / "tiers.csv", tier_rows)
    rows = []
    for name in EXTRACTORS:
        path = OUT / "stage2" / (name + ".json")
        if path.exists():
            obj = expb._read_json(path)
            metrics = {
                "paper_first": obj["paper_first"],
                **{a: r["metrics"] for a, r in obj["results"].items()},
            }
            for agg, values in metrics.items():
                rows.append(dict(extractor=name, aggregation=agg, **{k: values[k] for k in keys}))
    write(OUT / "stage2.csv", rows)


def downstream():
    from scipy.stats import spearmanr

    a = paper.read_csv(expb.ROOT / "data/exp_a/final/results/llm_experiment_metrics.csv")
    b = {r["extractor"]: r for r in paper.read_csv(paper.OUT / "stage2.csv")}
    c = paper.read_csv(OUT / "stage2.csv")
    rows = []
    for model in a:
        name = model["model"]
        row = {k: model[k] for k in ("model", "micro_f1", "macro_f1")}
        row.update({k: v for k, v in b[name].items() if k != "extractor"})
        for result in c:
            if result["extractor"] == name:
                for metric in ("hit@3", "mrr"):
                    row[result["aggregation"] + "_" + metric] = result[metric]
        rows.append(row)
    write(OUT / "downstream.csv", rows)
    correlations = []
    for metric in rows[0]:
        if metric in ("model", "micro_f1", "macro_f1") or any(not r.get(metric) for r in rows):
            continue
        for f1 in ("micro_f1", "macro_f1"):
            values = [float(r[metric]) for r in rows]
            if len(set(values)) > 1:
                rho, p = spearmanr([float(r[f1]) for r in rows], values)
                correlations.append(
                    {"metric": metric, "f1": f1, "rho": rho, "approx_p": p, "n": len(rows)}
                )
    write(OUT / "correlations.csv", correlations)


def update(watch=False):
    from .extra_fixed import main as fixed

    previous = None
    last = None
    changed = monotonic()
    while True:
        targets = [OUT / m / "paper.json" for m in paper.NEW]
        targets += [paper.OUT / "stage2" / (n + ".json") for n in EXTRACTORS]
        targets += [paper.OUT / "cross" / (m + ".json") for m in ("CE1", "CE2")]
        state = tuple(p.exists() for p in targets)
        if state != previous:
            fixed()
            exp_b()
            conference()
            if (OUT / "stage2.csv").exists():
                downstream()
            previous = state
        progress = sum(state) + len(list((paper.OUT / "cross").glob("*/*.json")))
        if not watch or all(state):
            break
        if progress != last:
            changed = monotonic()
        elif monotonic() - changed > 3600:
            raise RuntimeError("No new checkpoints in one hour. Check workers before resuming.")
        last = progress
        sleep(60)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--watch", action="store_true")
    update(parser.parse_args().watch)
