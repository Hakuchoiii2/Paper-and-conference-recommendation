"""Evaluate end-to-end extractor substitution with a frozen stage 1 configuration."""
import argparse
from pathlib import Path

from ..common import (OUTPUT, SHARED, Partition, dataset, encode, expb,
                      fingerprint, save)

EXTRACTORS = ("Gemma9B", "Llama8B", "Qwen14B", "Qwen4B", "Qwen8B")


def load_lock(path):
    lock = expb._read_json(path)
    if lock["smoke"] or lock["source"] != fingerprint():
        raise ValueError("Require a non-smoke lock matching the current split and implementation")
    cfg = lock["config"]
    if cfg["method"] not in ("BO2", "BO3", "BO4") or not 0 <= cfg.get("alpha", 0) < 1:
        raise ValueError("Stage 2 requires a facet-dependent configuration")
    return lock


def sources(extractors):
    registry = expb._read_json(SHARED / "manifest.json")["models"]
    files = {}
    for name in extractors:
        entry = registry[name]
        if entry["status"] != "complete" or entry["count"] != 4210:
            raise ValueError(f"{name} incomplete ({entry['count']}/4210). Select complete models explicitly.")
        path = SHARED / entry["path"] / "papers_facets.jsonl"
        if expb._sha256(path) != entry["sha256"]:
            raise ValueError(f"{name}: source checksum mismatch")
        files[name] = path
    return files


def run(args):
    lock = load_lock(args.lock)
    for name, source in sources(args.extractors).items():
        train, test, catalog, papers = dataset(source)
        dense = encode(papers, lock["model"], args.batch_size, args.output / "cache")
        if dense and dense[3]["checkpoint"] != lock["encoder"]["checkpoint"]:
            raise ValueError("Encoder differs from stage 1")
        partition = Partition(train, test, catalog, papers, dense)
        result = partition.evaluate(lock["config"])
        result.update(extractor=name, model=lock["model"], source_sha256=expb._sha256(source),
                      lock_sha256=expb._sha256(args.lock))
        save(args.output / "stage2" / f"{name}.json", result)
        print(name, result["metrics"], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lock", type=Path, default=OUTPUT / "stage1/lock.json")
    parser.add_argument("--extractors", choices=EXTRACTORS, nargs="+", default=EXTRACTORS)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    run(parser.parse_args())
