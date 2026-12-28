"""Freeze the same encoder and BO4 weights as run_001 and change aggregation only."""

from .common import Partition, dataset, encode, expb, save
from .extra import OLD, OUT, evaluate, profiles
from .stage2.run import EXTRACTORS, load_lock, sources


def main():
    lock = load_lock(OLD / "lock.json")
    cfg = lock["config"]
    if cfg["method"] != "BO4":
        raise ValueError("Expected the original BO4 lock")
    for name, source in sources(EXTRACTORS).items():
        dest = OUT / "stage2" / (name + ".json")
        if dest.exists():
            continue
        existing = expb._read_json(OLD.parent / "stage2" / (name + ".json"))
        if (
            existing["source_sha256"] != expb._sha256(source)
            or existing["model"] != lock["model"]
            or existing["config"] != cfg
        ):
            raise ValueError("Old Paper-First row is incompatible")
        train, test, catalog, papers = dataset(source)
        # Reuse the content-addressed extractor cache, never call the old evaluator.
        dense = encode(papers, lock["model"], 16, OLD.parent / "cache")
        if dense[3]["checkpoint"] != lock["encoder"]["checkpoint"]:
            raise ValueError("Wrong checkpoint")
        fold = profiles(Partition(train, test, catalog, papers, dense), train, papers, dense)
        results = {}
        for agg in ("centroid", "facet_first", "valid_only"):
            config = {k: cfg[k] for k in ("method", "weights", "alpha")}
            config["aggregation"] = agg
            if agg != "centroid":
                config["m"] = 3
            results[agg] = evaluate(fold, config)
        save(
            dest,
            {
                "model": lock["model"],
                "extractor": name,
                "coverage": fold.coverage,
                "source_sha256": existing["source_sha256"],
                "paper_first": existing["metrics"],
                "results": results,
            },
        )
        print(name, dense[3].get("cache_hit"), flush=True)


if __name__ == "__main__":
    main()
