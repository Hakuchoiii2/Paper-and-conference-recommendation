"""Regression checks against the reviewed Stage 1 release."""
import unittest
from unittest.mock import patch

import run as stage2

b = stage2.b


class Stage2Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.silver = stage2.SHARED / "validated_silver/validated_silver.jsonl"
        cls.release, cls.papers = b._load_runtime_inputs(
            stage2.BASE / "releases/reviewed_20261214", stage2.CORPUS, cls.silver)
        cls.results = stage2.BASE / "results/exp_b_reviewed_20261214/run_001/tfidf"
        cls.lock = cls.results / "locked_config.json"

    def test_reject_different_release(self):
        with self.assertRaisesRegex(ValueError, "Stage 1 lock"):
            stage2.load_lock(self.lock, "tfidf", dict(self.release, dataset_id="wrong"), self.silver)

    def test_reject_inconsistent_query(self):
        entry = b._read_json(stage2.SHARED / "manifest.json")["models"]["Gemma9B"]
        anchors = {q["query_paper_id"] for q in self.release["truth_queries"].values()}
        original = b.load_facets

        def alter_query(path, papers):
            original(path, papers)
            if path.name == "queries_facets.jsonl":
                papers[next(iter(anchors))]["task"] += " changed"

        with patch.object(b, "load_facets", alter_query), self.assertRaisesRegex(ValueError, "disagree"):
            stage2.load_source("Gemma9B", entry, self.papers, anchors)

    def test_silver_reproduces_stage1_test_metrics(self):
        _, selected = stage2.load_lock(self.lock, "tfidf", self.release, self.silver)
        vectors = b.encode_vectors(self.papers, "tfidf", b.DEFAULT_SBERT_MODEL,
                                   b.DEFAULT_SPECTER_ADAPTER, 16)
        rows, _, macro = stage2.evaluate(self.release, vectors, "tfidf", selected)
        expected = {r["eval_query_id"]: r["metrics"]
                    for r in b._read_jsonl(self.results / "per_query_metrics.jsonl")
                    if r["split"] == "test" and r["method"] in ("BO4", "BF4")}
        self.assertEqual(len(rows), len(expected))
        self.assertEqual({r["eval_query_id"]: r["metrics"] for r in rows}, expected)
        reference = b._read_json(self.results / "aggregate_metrics.json")
        self.assertEqual(macro, reference["tfidf/BF4"]["metrics_by_split"]["test"]["facet_macro"])


if __name__ == "__main__":
    unittest.main()

