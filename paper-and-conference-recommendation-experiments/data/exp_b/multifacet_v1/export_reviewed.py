"""Validate reviewer output and export the three multifacet ranking inputs."""

from __future__ import annotations

import argparse
import json
import re
import tempfile
from pathlib import Path

from ranking.run import FACETS, TARGETS, SCHEMA_VERSION, _read_json, _read_jsonl, _sha256, _write_json, load_release


HERE = Path(__file__).resolve().parent
EXP_B = HERE.parent
RELEASE_FILES = ("evaluation_queries.json", "ground_truth.json", "ideal_rankings_top100.json")


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def _index(path: Path) -> dict[str, dict]:
    result = {}
    for row in _read_jsonl(path):
        pid = row.get("paper_id")
        _require(isinstance(pid, str) and re.fullmatch(r"P[0-9]{6}", pid) is not None,
                 f"{path}: invalid paper_id {pid!r}")
        _require(pid not in result, f"{path}: duplicate paper_id {pid}")
        result[pid] = row
    _require(bool(result), f"{path}: no records")
    return result


def _labels(value, context: str) -> None:
    _require(isinstance(value, dict) and set(value) == set(TARGETS),
             f"{context}: expected all six relevance keys")
    for target, grade in value.items():
        _require(grade is None or (type(grade) is int and 0 <= grade <= 3),
                 f"{context}/{target}: label must be integer 0..3 or null")


def export_release(reviewed_path: Path, selected_path: Path, papers_path: Path,
                   silver_path: Path, output_dir: Path, dataset_id: str,
                   snapshot_id: str | None = None, exclusions_path: Path | None = None,
                   overwrite: bool = False) -> dict:
    _require(isinstance(dataset_id, str) and bool(dataset_id.strip()), "dataset_id is required")
    sources = {"reviewed": reviewed_path, "selected_queries": selected_path,
               "papers": papers_path, "validated_silver": silver_path}
    if exclusions_path is not None:
        sources["exclusions"] = exclusions_path
    destinations = [output_dir / name for name in RELEASE_FILES]
    for destination in destinations:
        _require(all(destination.resolve() != path.resolve() for path in sources.values()),
                 f"Output would overwrite source {destination}")
        if destination.exists() and not overwrite:
            raise FileExistsError(f"Release already exists: {destination}; use a new output or --overwrite")

    selected, papers, silver = _index(selected_path), _index(papers_path), _index(silver_path)
    for pid, paper in papers.items():
        _require(all(field in paper and (paper[field] is None or isinstance(paper[field], str))
                     for field in ("title", "abstract")), f"{pid}: invalid title/abstract")
    for pid, row in silver.items():
        _require(pid in papers, f"Silver ID absent from corpus: {pid}")
        facets = row.get("facets")
        _require(isinstance(facets, dict) and all(
            facets.get(facet) is None or isinstance(facets[facet], str) for facet in FACETS
        ), f"{pid}: audited silver facets must be strings or null")

    queries = {}
    for pid, row in selected.items():
        qid = row.get("query_id", pid)
        _require(isinstance(qid, str) and bool(qid.strip()) and qid not in queries,
                 f"Invalid or duplicate query_id: {qid!r}")
        _require(pid in papers and row.get("split") in ("dev", "test"),
                 f"{qid}: selected anchor missing from corpus or invalid split")
        queries[qid] = {"query_id": qid, "query_paper_id": pid, "split": row["split"]}

    exclusions = _read_json(exclusions_path) if exclusions_path else {}
    _require(set(exclusions) <= set(queries), "Exclusions contain unknown query IDs")
    for qid, ids in exclusions.items():
        _require(isinstance(ids, list) and all(isinstance(pid, str) for pid in ids),
                 f"{qid}: exclusions must be an array of paper IDs")
        _require(len(set(ids)) == len(ids) and set(ids) <= set(papers)
                 and queries[qid]["query_paper_id"] not in ids,
                 f"{qid}: invalid or duplicate excluded IDs")

    reviewed = _read_json(reviewed_path)
    reviewed_schema = reviewed.get("schema_version")
    label_source = reviewed.get("label_source")
    worker_format = (reviewed_schema, label_source) == ("exp_b_disagreements_v2", "agreement_rule_or_api")
    _require(worker_format or (reviewed_schema, label_source) == (SCHEMA_VERSION, "llm_assisted_reviewed"),
             "Reviewer schema_version/label_source does not match a supported reviewer contract")
    anchor_records = reviewed.get("anchor_target_evidence", [])
    _require(isinstance(reviewed.get("pairs"), list)
             and isinstance(anchor_records, list)
             and isinstance(reviewed.get("source_issues", []), list),
             "Reviewer must contain pairs; optional anchor_target_evidence/source_issues must be arrays")

    # Reviewer excerpts are audit metadata, not inputs to ranking.
    # Keep explicit assessability decisions when provided.
    anchors = {}
    for anchor in anchor_records:
        _require(isinstance(anchor, dict), "Anchor evidence record must be an object")
        qid = anchor.get("query_id")
        _require(isinstance(qid, str) and qid in queries and qid not in anchors,
                 f"Unknown or duplicate anchor evidence: {qid!r}")
        pid = queries[qid]["query_paper_id"]
        _require(anchor.get("query_paper_id") == pid, f"{qid}: anchor paper ID mismatch")
        targets = anchor.get("targets")
        _require(isinstance(targets, dict) and set(targets) == set(TARGETS),
                 f"{qid}: anchor targets must contain all six keys")
        for target, info in targets.items():
            _require(isinstance(info, dict) and type(info.get("assessable")) is bool
                     and isinstance(info.get("reason"), str) and bool(info["reason"].strip()),
                     f"{qid}/{target}: invalid assessable/reason")
            if target in FACETS and info["assessable"]:
                _require(bool((silver.get(pid, {}).get("facets", {}).get(target) or "").strip()),
                         f"{qid}/{target}: assessable anchor has no audited facet")
        anchors[qid] = targets
    if anchor_records:
        _require(set(anchors) == set(queries), "Incomplete anchor assessability records for selected queries")
    else:
        for qid, query in queries.items():
            pid = query["query_paper_id"]
            facets = silver.get(pid, {}).get("facets", {})
            anchors[qid] = {
                target: {
                    "assessable": bool((facets.get(target) or "").strip()) if target in FACETS
                    else any((papers[pid][field] or "").strip() for field in ("title", "abstract")),
                    "reason": "Derived from frozen corpus and audited facets; no reviewer anchor records.",
                }
                for target in TARGETS
            }

    pairs = {qid: {} for qid in queries}
    retained_without_facet = {"anchor": 0, "candidate": 0}
    for pair in reviewed["pairs"]:
        _require(isinstance(pair, dict), "Reviewer pair must be an object")
        qid, pid = pair.get("query_id"), pair.get("paper_id")
        _require(isinstance(qid, str) and qid in queries and isinstance(pid, str) and pid in papers,
                 f"Unknown query/candidate pair: {qid!r}/{pid!r}")
        query = queries[qid]
        _require(pair.get("query_paper_id") == query["query_paper_id"]
                 and pair.get("split") == query["split"], f"{qid}/{pid}: anchor/split mismatch")
        _require(pid != query["query_paper_id"] and pid not in exclusions.get(qid, [])
                 and pid not in pairs[qid], f"{qid}/{pid}: self, excluded or duplicate pair")
        for field in ("relevance", "judge_a_relevance", "judge_b_relevance"):
            _labels(pair.get(field), f"{qid}/{pid}/{field}")
        assessments = pair.get("assessments")
        _require(isinstance(assessments, dict) and set(assessments) == set(TARGETS),
                 f"{qid}/{pid}: expected six assessments")
        for target, grade in pair["relevance"].items():
            a, b = pair["judge_a_relevance"][target], pair["judge_b_relevance"][target]
            decision = ("disagreement_resolved" if a != b else
                        "agreement_retained" if a == grade else "agreement_corrected")
            info = assessments[target]
            _require(isinstance(info, dict) and info.get("decision") == decision,
                     f"{qid}/{pid}/{target}: invalid decision")
            if worker_format and decision == "agreement_retained":
                _require(info.get("origin") == "automatic",
                         f"{qid}/{pid}/{target}: retained worker agreement must be automatic")
            else:
                _require(isinstance(info.get("reason"), str) and bool(info["reason"].strip()),
                         f"{qid}/{pid}/{target}: invalid reason")
                if worker_format:
                    origin = info.get("origin")
                    _require(decision == "disagreement_resolved",
                             f"{qid}/{pid}/{target}: worker cannot change an agreement")
                    if origin == "missing_silver":
                        _require(target in FACETS and grade is None
                                 and (not anchors[qid][target]["assessable"]
                                      or not (silver.get(pid, {}).get("facets", {}).get(target) or "").strip()),
                                 f"{qid}/{pid}/{target}: invalid missing-silver decision")
                    else:
                        _require(origin == "api" and "score" in info
                                 and type(info["score"]) is type(grade) and info["score"] == grade,
                                 f"{qid}/{pid}/{target}: invalid API result or score mismatch")
            if grade is not None:
                # The worker copies judge agreements before checking facet availability.
                # Keep those labels in ground truth without making an unassessable anchor eligible.
                retained = worker_format and decision == "agreement_retained"
                if not anchors[qid][target]["assessable"]:
                    _require(retained, f"{qid}/{pid}/{target}: unassessable anchor requires null relevance")
                    retained_without_facet["anchor"] += 1
                if target in FACETS and not (silver.get(pid, {}).get("facets", {}).get(target) or "").strip():
                    _require(retained, f"{qid}/{pid}/{target}: candidate lacks audited facet; expected null")
                    retained_without_facet["candidate"] += 1
        pairs[qid][pid] = pair["relevance"]

    truth_queries, evaluations, rankings, eligibility = [], [], [], []
    for qid, query in queries.items():
        expected = set(papers) - {query["query_paper_id"]} - set(exclusions.get(qid, []))
        missing = expected - set(pairs[qid])
        _require(not missing, f"{qid}: missing {len(missing)} reviewed pairs; first IDs: {sorted(missing)[:5]}")
        _require(bool(expected), f"{qid}: empty candidate universe")
        candidates = [{"paper_id": pid, "relevance": pairs[qid][pid]} for pid in sorted(expected)]
        truth_queries.append({**query, "candidate_count": len(candidates), "candidates": candidates})
        for target in TARGETS:
            judged = [(pid, pairs[qid][pid][target]) for pid in expected
                      if pairs[qid][pid][target] is not None]
            reasons = []
            if not anchors[qid][target]["assessable"]:
                reasons.append("anchor_unassessable")
            if not judged:
                reasons.append("no_judged_candidates")
            if not any(grade > 0 for _, grade in judged):
                reasons.append("no_positive_gain")
            eligibility.append({**query, "target_facet": target, "eligible": not reasons,
                                "reasons": reasons, "anchor_reason": anchors[qid][target]["reason"],
                                "judged_count": len(judged),
                                "positive_count": sum(grade >= 2 for _, grade in judged)})
            if reasons:
                continue
            eval_id = f"{qid}_{target.upper()}"
            evaluations.append({**query, "eval_query_id": eval_id, "target_facet": target})
            ordered = sorted(judged, key=lambda item: (-item[1], item[0]))[:100]
            rankings.append({"eval_query_id": eval_id, "query_id": qid, "target_facet": target,
                             "judged_count": len(judged), "returned_count": len(ordered),
                             "ranking": [{"paper_id": pid, "rank": rank, "relevance": grade}
                                         for rank, (pid, grade) in enumerate(ordered, 1)]})

    source_metadata = {key: {"path": str(path.resolve()), "sha256": _sha256(path)}
                       for key, path in sources.items()}
    snapshot_id = snapshot_id or f"corpus_sha256_{source_metadata['papers']['sha256']}"
    common = {"schema_version": SCHEMA_VERSION, "dataset_id": dataset_id,
              "corpus_snapshot_id": snapshot_id}
    output_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".export-", dir=output_dir) as temporary:
        stage = Path(temporary)
        _write_json(stage / "ground_truth.json", {
            **common, "criteria": list(TARGETS), "label_scale": [0, 1, 2, 3],
            "annotation": {"label_source": label_source,
                           "reviewed_schema_version": reviewed_schema,
                           "guideline_version": "exp_b_disagreements_v2" if worker_format
                           else "exp_b_v2_reviewer_silver_primary",
                           "reviewer_evidence_policy": "audit_only_not_validated",
                           "retained_automatic_labels_without_facet": retained_without_facet,
                           "provenance_file": str(reviewed_path.resolve()), "sources": source_metadata},
            "queries": truth_queries,
        })
        _write_json(stage / "evaluation_queries.json", {**common, "queries": evaluations,
                                                        "eligibility": eligibility})
        _write_json(stage / "ideal_rankings_top100.json", {
            **common, "source_ground_truth_sha256": _sha256(stage / "ground_truth.json"),
            "top_k": 100, "null_policy": "exclude_per_target", "tie_break": "paper_id_ascending",
            "rankings": rankings,
        })
        load_release(stage)
        for name in RELEASE_FILES:
            (stage / name).replace(output_dir / name)
    return {"dataset_id": dataset_id, "anchors": len(queries),
            "candidate_pairs": sum(len(rows) for rows in pairs.values()),
            "evaluation_queries": len(evaluations),
            "retained_automatic_labels_without_facet": retained_without_facet,
            "excluded_targets": sum(not row["eligible"] for row in eligibility)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reviewed", type=Path, required=True, help="reviewed_pairs.json from the reviewer prompt")
    parser.add_argument("--selected-queries", type=Path,
                        default=EXP_B / "ground_truth_generation_v2/output/selected_queries.jsonl")
    parser.add_argument("--papers", type=Path, default=EXP_B / "data_preparation/input/papers.jsonl")
    parser.add_argument("--silver", type=Path, default=EXP_B / "data_preparation/output/validated_silver.jsonl")
    parser.add_argument("--output", type=Path, default=HERE)
    parser.add_argument("--dataset-id", required=True)
    parser.add_argument("--snapshot-id", default=None)
    parser.add_argument("--exclusions", type=Path, help="JSON object: query_id -> excluded duplicate paper IDs")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args(argv)
    try:
        result = export_release(args.reviewed, args.selected_queries, args.papers, args.silver,
                                args.output, args.dataset_id, args.snapshot_id, args.exclusions, args.overwrite)
    except (OSError, ValueError) as exc:
        parser.exit(2, f"ERROR: {exc}\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
