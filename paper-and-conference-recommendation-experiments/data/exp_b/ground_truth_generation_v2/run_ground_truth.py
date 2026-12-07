"""Validate silver data and select up to 50 diverse, five-facet queries only."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import random

ROOT = Path(__file__).resolve().parent
FACETS = ("problem", "task", "method", "dataset", "contribution")
CORE_WEIGHTS = {"problem": 0.4, "task": 0.3, "method": 0.3}
MODEL = "sentence-transformers/all-MiniLM-L6-v2"
SEED = 42
LIMIT = 50
THRESHOLD = 0.75


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def write_rows(path, rows):
    with path.open("w", encoding="utf-8") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n")


def load_papers(path):
    """Exclude malformed records and all occurrences of duplicate normalized IDs."""
    loaded, invalid = [], []
    with path.open(encoding="utf-8-sig") as stream:
        for line_number, line in enumerate(stream, 1):
            try:
                row = json.loads(line)
                if not isinstance(row, dict):
                    raise ValueError("Expected a JSON object")
                pid, facets = row.get("paper_id"), row.get("facets")
                if not isinstance(pid, str) or not pid.strip():
                    raise ValueError("Missing or invalid paper_id")
                if not isinstance(facets, dict) or any(not isinstance(facets.get(f), str) for f in FACETS):
                    raise ValueError("Expected five string facets")
                if any(not isinstance(row.get(k, ""), str) for k in ("title", "abstract")):
                    raise ValueError("Invalid title or abstract")
                loaded.append((line_number, {
                    "paper_id": pid.strip(),
                    "title": row.get("title", "").strip(),
                    "abstract": row.get("abstract", "").strip(),
                    "facets": {f: " ".join(facets[f].split()) for f in FACETS},
                }))
            except (ValueError, TypeError) as error:
                invalid.append({"line": line_number, "reason": str(error)})
    counts = Counter(row["paper_id"] for _, row in loaded)
    papers = []
    for line_number, row in loaded:
        if counts[row["paper_id"]] == 1:
            papers.append(row)
        else:
            invalid.append({"line": line_number, "paper_id": row["paper_id"], "reason": "Duplicate ID"})
    papers.sort(key=lambda row: row["paper_id"])
    eligible = [row for row in papers if all(row["facets"][f] for f in FACETS)]
    return papers, eligible, invalid


def select_queries(eligible, similarity_row):
    """Greedy diversity; stop normally if fewer than 50 candidates satisfy constraints."""
    order = list(range(len(eligible)))
    random.Random(SEED).shuffle(order)
    maximum = [-1.0] * len(eligible)
    selected, used_titles, used_problems = [], set(), set()
    while len(selected) < LIMIT:
        available = [i for i in order if maximum[i] < THRESHOLD
                     and (not eligible[i]["title"] or eligible[i]["title"].casefold() not in used_titles)
                     and eligible[i]["facets"]["problem"].casefold() not in used_problems]
        if not available:
            break
        index = min(available, key=lambda i: maximum[i])
        selected.append(index)
        used_titles.add(eligible[index]["title"].casefold())
        used_problems.add(eligible[index]["facets"]["problem"].casefold())
        scores = similarity_row(index)
        maximum = [max(previous, float(score)) for previous, score in zip(maximum, scores)]
        maximum[index] = 1.0
    return selected


def split_queries(queries):
    ids = [row["paper_id"] for row in queries]
    random.Random(SEED).shuffle(ids)
    dev_count = int(len(ids) * 0.3)
    return {"dev": ids[:dev_count], "test": ids[dev_count:], "random_seed": SEED}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=ROOT.parent / "data_preparation/output/validated_silver.jsonl")
    parser.add_argument("--destination", type=Path, default=ROOT / "output",
                        help="New directory for selection outputs; existing nonempty directories are refused")
    parser.add_argument("--validate-only", action="store_true", help="Validate without loading MiniLM or selecting queries")
    args = parser.parse_args()
    if args.destination.exists() and any(args.destination.iterdir()):
        parser.error("Destination is not empty. Choose a new --destination to preserve previous query IDs.")
    papers, eligible, invalid = load_papers(args.input)
    args.destination.mkdir(parents=True, exist_ok=True)
    report = {
        "input": str(args.input.resolve()), "input_sha256": hashlib.sha256(args.input.read_bytes()).hexdigest(),
        "valid_records": len(papers), "invalid_records": len(invalid), "eligible_five_facet_records": len(eligible),
        "excluded_incomplete_facets": len(papers) - len(eligible),
        "blank_facets": {f: sum(not row["facets"][f] for row in papers) for f in FACETS},
        "missing_metadata": {k: sum(not row[k] for row in papers) for k in ("title", "abstract")},
        "facet_status_filter_used": False,
    }
    write_json(args.destination / "data_validation_report.json", report)
    write_rows(args.destination / "invalid_records.jsonl", invalid)
    if args.validate_only:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return

    selected, similarity_row, revision = [], None, None
    if eligible:
        import numpy as np
        from huggingface_hub import snapshot_download
        from sentence_transformers import SentenceTransformer

        # Local cached model only; selection never calls an LLM API.
        revision = Path(snapshot_download(MODEL, local_files_only=False)).name
        model = SentenceTransformer(MODEL, revision=revision, local_files_only=True)
        matrices = {f: model.encode([row["facets"][f] for row in eligible], batch_size=64,
                                   normalize_embeddings=True, show_progress_bar=True)
                    for f in CORE_WEIGHTS}

        def similarity_row(index):
            values = sum(weight * (matrices[f] @ matrices[f][index]) for f, weight in CORE_WEIGHTS.items())
            return np.clip(values, -1.0, 1.0)

        selected = select_queries(eligible, similarity_row)
    queries = [eligible[i] for i in selected]
    split = split_queries(queries)
    split_by_id = {pid: name for name in ("dev", "test") for pid in split[name]}
    write_rows(args.destination / "selected_queries.jsonl",
               (dict(row, split=split_by_id[row["paper_id"]]) for row in queries))
    write_json(args.destination / "query_split.json", split)
    max_similarity = None
    if len(selected) > 1:
        max_similarity = max(float(similarity_row(i)[j]) for pos, i in enumerate(selected) for j in selected[pos + 1:])
    write_json(args.destination / "query_selection_report.json", {
        "requested": LIMIT, "selected": len(queries), "shortfall": LIMIT - len(queries),
        "eligible_queries": len(eligible), "dev": len(split["dev"]), "test": len(split["test"]),
        "required_nonempty_facets": list(FACETS), "model": MODEL, "revision": revision,
        "seed": SEED, "similarity_weights": CORE_WEIGHTS, "threshold_exclusive": THRESHOLD,
        "max_selected_concept_similarity": max_similarity,
        "selection": "Greedy minimum maximum similarity, unique problem and nonempty title; no 4-facet fallback",
    })
    print(f"Selected {len(queries)}/{LIMIT} five-facet queries; DEV={len(split['dev'])}, TEST={len(split['test'])}.")


if __name__ == "__main__":
    main()
