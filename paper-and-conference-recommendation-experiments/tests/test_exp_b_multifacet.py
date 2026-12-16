import importlib.util
import math
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


PROJECT = Path(__file__).resolve().parents[1]
MODULE_PATH = PROJECT / "data" / "exp_b" / "multifacet_v1" / "ranking" / "run.py"
SPEC = importlib.util.spec_from_file_location("multifacet_rank", MODULE_PATH)
multifacet = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = multifacet
SPEC.loader.exec_module(multifacet)


class MultifacetRankingChecks(unittest.TestCase):
    def test_equal_facet_scoring_uses_fulltext_only_as_missing_facet_fallback(self):
        sims = {"full": [0.8], **{facet: [0.2] for facet in multifacet.FACETS}}
        valid = {facet: [True] for facet in ("full",) + multifacet.FACETS}
        valid["dataset"] = [False]
        score, fallbacks = multifacet.score_method(
            "BO2", "overall", sims, valid, dict.fromkeys(multifacet.FACETS, 0.2), 0, 0,
        )
        self.assertAlmostEqual(score[0], 0.32)
        self.assertEqual(fallbacks, 1)

    def test_query_only_facet_compares_query_facet_to_candidate_fulltext(self):
        sims = {
            "full": [0.1],
            "method": [0.9],
            "method_to_full": [0.65],
        }
        valid = {"method": [False], "method_to_full": [True]}
        score, fallback_count = multifacet.score_method(
            "BF5", "method", sims, valid, dict.fromkeys(multifacet.FACETS, 0.2), 0, 0,
        )
        self.assertEqual(score, [0.65])
        self.assertEqual(fallback_count, 0)

    def test_query_facet_cross_similarity_uses_candidate_fulltext_vector(self):
        import numpy as np

        ids = ["P000001", "P000002"]
        vectors = {
            "full": np.array([[1.0, 0.0], [0.0, 1.0]], dtype=np.float32),
            "method": np.array([[0.0, 1.0], [1.0, 0.0]], dtype=np.float32),
        }
        for facet in multifacet.FACETS:
            vectors.setdefault(facet, np.zeros((2, 2), dtype=np.float32))
        masks = {
            "full": [True, True],
            "method": [True, True],
        }
        for facet in multifacet.FACETS:
            masks.setdefault(facet, [False, False])
        similarities, valid = multifacet._cosine_cache(ids, vectors, masks, "P000001", ["P000002"])
        self.assertEqual(similarities["method"], [0.0])
        self.assertEqual(similarities["method_to_full"], [1.0])
        self.assertEqual(valid["method_to_full"], [True])

    def test_facet_missing_on_query_falls_back_to_whole_text_for_bf5(self):
        sims = {"full": [0.3, 0.7], "method_to_full": [0.0, 0.0]}
        valid = {"method_to_full": [False, False]}
        score, fallback_count = multifacet.score_method(
            "BF5", "method", sims, valid, dict.fromkeys(multifacet.FACETS, 0.2), 0, 0,
        )
        self.assertEqual(score, sims["full"])
        self.assertEqual(fallback_count, 2)

    def test_masking_metrics_exclude_nulls_and_keep_zero_positive_undefined(self):
        qrels = {"a": 3, "b": 1, "d": 0}
        ranked = multifacet._masked_rank(["c", "a", "b", "d"], [10, 9, 8, 7], qrels)
        self.assertEqual([paper_id for paper_id, _ in ranked], ["a", "b", "d"])
        metrics = multifacet.query_metrics([paper_id for paper_id, _ in ranked], qrels, (3,))
        self.assertEqual(metrics["ndcg@3"], 1.0)
        self.assertAlmostEqual(metrics["recall@3"], 1.0)
        zero_positive = multifacet.query_metrics(["b", "d"], {"b": 1, "d": 0}, (3,))
        self.assertIsNone(zero_positive["recall@3"])
        self.assertIsNone(zero_positive["mrr@100"])
        self.assertIsNone(zero_positive["precision@3"])

    def test_mrr_masks_nulls_before_cutoff_and_position(self):
        metrics = multifacet.query_metrics(["unjudged"] * 101 + ["positive"], {"positive": 3})
        self.assertEqual(metrics["mrr@100"], 1.0)

    def test_weight_grid_matches_documented_simplex_size_and_sums(self):
        candidates = multifacet._weight_grid(10)
        self.assertEqual(len(candidates), 1001)
        self.assertTrue(all(math.isclose(sum(row.values()), 1) for row in candidates))
        self.assertTrue(all(0 <= value <= 1 for row in candidates for value in row.values()))

    def test_facet_loader_joins_concepts_and_source_evidence_but_rejects_missing_keys(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "facets.jsonl"
            row = {
                "paper_id": "P000001",
                "facets": {facet: [] for facet in multifacet.FACETS},
                "evidence": {"problem": [{"quote": "  graph   reasoning "} ]},
            }
            row["facets"]["problem"] = ["graph reasoning"]
            path.write_text(json.dumps(row) + "\n", encoding="utf-8")
            papers = {"P000001": {"full": "title abstract"}}
            multifacet.load_facets(path, papers)
            self.assertEqual(papers["P000001"]["problem"], "graph reasoning")

            del row["facets"]["dataset"]
            path.write_text(json.dumps(row) + "\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "exactly"):
                multifacet.load_facets(path, {"P000001": {"full": "title abstract"}})

    def test_idf_tie_breaks_are_not_used_and_paper_id_breaks_equal_scores(self):
        row = multifacet._ranking_row(
            {"eval_query_id": "Q1_OVERALL", "query_id": "Q1", "target_facet": "overall", "split": "dev"},
            "BO1", ["P000002", "P000001"], [0.5, 0.5], 0, "tfidf",
        )
        self.assertEqual([item["paper_id"] for item in row["ranking"]], ["P000001", "P000002"])

    def test_tfidf_dev_run_writes_full_and_top100_rankings_with_validated_release(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            dataset = root / "multifacet_v1"
            dataset.mkdir()
            papers_path = root / "papers.jsonl"
            facets_path = root / "facets.jsonl"
            papers = []
            facets = []
            for index, paper_id in enumerate(("P000001", "P000002", "P000003", "P000004")):
                papers.append({
                    "paper_id": paper_id, "title": f"Research paper {index}",
                    "abstract": f"graph neural networks dataset {index}",
                })
                facets.append({
                    "paper_id": paper_id,
                    "facets": {facet: f"{facet} research {index}" for facet in multifacet.FACETS},
                })
            papers_path.write_text(
                "".join(json.dumps(row) + "\n" for row in papers), encoding="utf-8"
            )
            facets_path.write_text(
                "".join(json.dumps(row) + "\n" for row in facets), encoding="utf-8"
            )
            grades = {
                "P000002": dict(overall=3, problem=3, task=2, method=1, dataset=2, contribution=2),
                "P000003": dict(overall=1, problem=1, task=1, method=3, dataset=0, contribution=1),
                "P000004": dict(overall=2, problem=2, task=3, method=2, dataset=None, contribution=3),
            }
            gt_query = {
                "query_id": "Q0001", "query_paper_id": "P000001", "split": "dev",
                "candidate_count": len(grades),
                "candidates": [
                    {"paper_id": pid, "relevance": relevance}
                    for pid, relevance in grades.items()
                ],
            }
            evaluation = [
                {"eval_query_id": f"Q0001_{target.upper()}", "query_id": "Q0001",
                 "query_paper_id": "P000001", "split": "dev", "target_facet": target}
                for target in multifacet.TARGETS
            ]
            gt = {
                "schema_version": multifacet.SCHEMA_VERSION, "dataset_id": "test_release",
                "corpus_snapshot_id": "test_snapshot", "label_scale": [0, 1, 2, 3],
                "criteria": list(multifacet.TARGETS), "queries": [gt_query],
            }
            gt_path = dataset / "ground_truth.json"
            gt_path.write_text(json.dumps(gt), encoding="utf-8")
            ideal_rankings = []
            for item in evaluation:
                target = item["target_facet"]
                ordered = sorted(
                    ((pid, values[target]) for pid, values in grades.items() if values[target] is not None),
                    key=lambda pair: (-pair[1], pair[0]),
                )
                ideal_rankings.append({
                    "eval_query_id": item["eval_query_id"], "query_id": "Q0001",
                    "target_facet": target, "judged_count": len(ordered),
                    "returned_count": len(ordered),
                    "ranking": [{"paper_id": pid, "rank": rank, "relevance": grade}
                                for rank, (pid, grade) in enumerate(ordered, 1)],
                })
            common = {
                "schema_version": multifacet.SCHEMA_VERSION, "dataset_id": "test_release",
                "corpus_snapshot_id": "test_snapshot",
            }
            (dataset / "evaluation_queries.json").write_text(
                json.dumps({**common, "queries": evaluation}), encoding="utf-8"
            )
            (dataset / "ideal_rankings_top100.json").write_text(json.dumps({
                **common, "source_ground_truth_sha256": hashlib.sha256(gt_path.read_bytes()).hexdigest(),
                "top_k": 100, "tie_break": "paper_id_ascending", "null_policy": "exclude_per_target",
                "rankings": ideal_rankings,
            }), encoding="utf-8")

            output = root / "results"
            result = multifacet.run(
                dataset, papers_path, facets_path, output, "dev", ["tfidf"],
                "unused-sbert", "unused-adapter", 4,
            )
            self.assertEqual(len(result["runs"]), 8)
            self.assertTrue((output / "tfidf" / "dev" / "bo1_full.jsonl").is_file())
            self.assertTrue((output / "tfidf" / "dev" / "bf5_top100.jsonl").is_file())
            self.assertTrue(list((output / "cache" / "tfidf").glob("*/metadata.json")))
            summaries = json.loads((output / "aggregate_metrics_dev.json").read_text(encoding="utf-8"))
            bf4 = summaries["tfidf/BF4"]["metrics_by_split"]["dev"]
            self.assertEqual(set(bf4["metrics_by_target"]), set(multifacet.FACETS))
            self.assertIn("ndcg@10", bf4["facet_macro"])
            bootstrap = json.loads((output / "paired_bootstrap_dev.json").read_text(encoding="utf-8"))
            self.assertEqual(bootstrap["repetitions"], 2000)
            self.assertTrue(any(row["group"] == "facet_macro" for row in bootstrap["comparisons"]))
            with self.assertRaisesRegex(FileExistsError, "already exist"):
                multifacet.run(
                    dataset, papers_path, facets_path, output, "dev", ["tfidf"],
                    "unused-sbert", "unused-adapter", 4,
                )
            with patch(
                "sklearn.feature_extraction.text.TfidfVectorizer",
                side_effect=AssertionError("cache should avoid re-fitting TF-IDF"),
            ):
                cached_result = multifacet.run(
                    dataset, papers_path, facets_path, output, "dev", ["tfidf"],
                    "unused-sbert", "unused-adapter", 4,
                    overwrite=True,
                )
            self.assertTrue(cached_result["representations"]["tfidf"]["cache_hit"])
            locked = json.loads((output / "locked_config.json").read_text(encoding="utf-8"))
            self.assertEqual(len(locked["models"]["tfidf"]["tuning"]["search_results"]["BO3"]), 1001)
            self.assertEqual(len(locked["models"]["tfidf"]["tuning"]["search_results"]["BO4"]), 11011)


if __name__ == "__main__":
    unittest.main()
