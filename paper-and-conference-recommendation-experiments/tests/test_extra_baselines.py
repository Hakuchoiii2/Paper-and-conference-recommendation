import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from data.exp_b.multifacet_v1.ranking import extra as b
from scripts.conference_recommendation import extra as c
from scripts.conference_recommendation.extra_report import bootstrap


class AdditionalBaselines(unittest.TestCase):
    def test_plan_and_resume(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(b, "OUT", Path(tmp)),
            patch.object(c, "OUT", Path(tmp)),
        ):
            self.assertEqual(sum(len(b.pending(m)) for m in b.ALL), 46)
            self.assertEqual(
                sum(10 * ("profiles" in c.pending(m)) + 16 * ("paper" in c.pending(m)) for m in b.ALL),
                82,
            )
            self.assertEqual(b.pending("tfidf"), list(b.RRF))
            self.assertEqual(c.pending("specter2"), ["profiles"])
            (b.OUT / "tfidf").mkdir()
            (b.OUT / "tfidf/BO5.json").touch()
            (c.OUT / "tfidf/profiles.json").touch()
            self.assertNotIn("BO5", b.pending("tfidf"))
            self.assertFalse(c.pending("tfidf"))

    def test_rrf_ties_and_hybrid(self):
        ranks = b.reciprocal([0.2, 0.8, 0.8])
        np.testing.assert_allclose(ranks, [1 / 63, 1 / 61, 1 / 62])
        sims = dict.fromkeys(b.b.FACETS, ranks[::-1])
        sims["full"] = ranks
        selected = {"BO4": {"weights": dict.fromkeys(b.b.FACETS, 0.2), "alpha": 1.0}}
        np.testing.assert_allclose(b.fusion("BO8", "overall", sims, selected), ranks)
        np.testing.assert_allclose(
            b.fusion("BO7", "overall", sims, selected), (ranks + 5 * ranks[::-1]) / 6
        )
        np.testing.assert_allclose(b.fusion("BF6", "task", sims, {}), (ranks + ranks[::-1]) / 2)

    def test_masks_are_applied_before_rrf(self):
        ids = ["a", "b", "q"]
        vectors = {f: np.array([[1.0, 0], [0, 1], [1, 0]]) for f in b.FIELDS}
        masks = {f: [True] * 3 for f in b.FIELDS}
        masks["task"][0] = False
        vectors["task"][0] = [-1.0, 0]
        release = {
            "eval_queries": [
                {"query_paper_id": "q", "query_id": "q", "eval_query_id": "e", "target_facet": "task"}
            ],
            "truth_queries": {
                "q": {
                    "candidates": [
                        {"paper_id": p, "relevance": {"task": grade}} for p, grade in zip(ids, [None, 2])
                    ]
                }
            },
        }
        _, rr = b.prepare(release, (ids, vectors, masks, {}))
        self.assertAlmostEqual(rr["e"]["sims"]["task"][0], 1 / 61)
        self.assertAlmostEqual(rr["e"]["sims"]["task"][1], 1 / 62)
        self.assertEqual(rr["e"]["qrels"], {"b": 2})

    def test_centroid_and_valid_only(self):
        ref = [{"paper_id": p, "conference_id": "v"} for p in ("a", "b")]
        q = [{"paper_id": "q", "conference_id": "v"}]
        ids = ["a", "b", "q"]
        vectors = {f: np.array([[1.0, 0], [0, 1], [1, 0]]) for f in b.FIELDS}
        masks = {f: [True] * 3 for f in b.FIELDS}
        masks["problem"][0] = False
        masks["dataset"][2] = False
        dense = ids, vectors, masks, {}
        fold = c.profiles(c.Partition(ref, q, ["v"], {}, dense), ref, {}, dense)
        self.assertAlmostEqual(fold.profiles["centroid"][0, 0, 0], 1 / np.sqrt(2))
        self.assertEqual(fold.profiles["facet_first"][1, 0, 0], 0.5)
        self.assertEqual(fold.profiles["valid_only"][1, 0, 0], 0)
        for matrix in fold.profiles.values():
            self.assertEqual(matrix[4, 0, 0], matrix[0, 0, 0])

    def test_bootstrap(self):
        result = bootstrap([[1.0, 0.0], [1.0, 0.0]], 100)
        self.assertEqual(result, {"delta": 0.5, "low95": 0.5, "high95": 0.5})


if __name__ == "__main__":
    unittest.main()
