import json
from pathlib import Path
import tempfile
import unittest

import numpy as np

from scripts.conference_recommendation.common import (
    FACETS, Partition, aggregations, dataset, expb, fingerprint, score, similarities,
)
from scripts.conference_recommendation.legacy.ranking import aggregate_venue_scores
from scripts.conference_recommendation.stage1.run import methods, uses_facets
from scripts.conference_recommendation.stage2.run import load_lock, sources


class ConferenceMultifacetTests(unittest.TestCase):
    def test_scores_match_exp_b_with_missing_and_oov(self):
        papers = {
            "a": dict.fromkeys(("full", *FACETS), "ranking text"),
            "b": dict.fromkeys(("full", *FACETS), "text"),
            "q": dict.fromkeys(("full", *FACETS), "ranking"),
        }
        papers["a"].update(dict.fromkeys(FACETS, "ranking"))
        papers["q"]["dataset"] = "unseenword"
        papers["a"]["task"] = ""
        full, channels = similarities(papers, ["a", "b"], ["q"], None)
        sims = {"full": full[0].tolist(), **{f: [1., 0.] for f in FACETS}}
        valid = {f: [True, True] for f in FACETS}
        valid["task"][0] = False
        valid["dataset"] = [False, False]
        for cfg in methods(True):
            expected, _ = expb.score_method(cfg["method"], "overall", sims, valid,
                                            cfg.get("weights", {}), cfg.get("alpha", 0), 0.)
            np.testing.assert_allclose(score(full, channels, cfg)[0], expected)

    def test_all_venue_aggregations_match_prior_protocol(self):
        catalog = ["A", "B", "C", "D"]
        refs = [{"paper_id": f"r{i:02}", "conference_id": catalog[min(3, i//7)]} for i in range(36)]
        labels = [r["conference_id"] for r in refs]
        ids = [r["paper_id"] for r in refs]
        query = {"paper_id": "q", "conference_id": "A"}
        papers = {pid: dict.fromkeys(("full", *FACETS), "some words") for pid in ids + ["q"]}
        part = Partition(refs, [query], catalog, papers, None)
        matrix = np.random.default_rng(7).random((1, len(ids)))
        grid = list(aggregations())
        for cfg, ranking in zip(grid, part.rankings(matrix, grid), strict=True):
            legacy = dict(cfg, agg_tau=cfg.get("tau"), alpha=cfg.get("prior_power"))
            expected = aggregate_venue_scores(ids, labels, matrix[0], catalog, legacy)
            self.assertEqual([catalog[i] for i in ranking[0]], [v for v, _ in expected])

    def test_split_and_end_to_end(self):
        train, test, venues, papers = dataset()
        self.assertEqual((len(train), len(test), len(venues), len(papers)), (602, 168, 30, 770))
        raw = sources(["Gemma9B"])["Gemma9B"]
        t, q, _, extracted = dataset(raw)
        self.assertEqual(set(extracted), set(papers))
        for rows in (t, q):
            self.assertTrue(any(extracted[r["paper_id"]] != papers[r["paper_id"]] for r in rows))

    def test_grid_and_lock(self):
        self.assertEqual(sum(1 for _ in methods(False)), 12014)
        self.assertFalse(uses_facets({"method": "BO4", "alpha": 1.0}))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "lock.json"
            lock = dict(smoke=False, source=fingerprint(), config={"method": "BO2"})
            path.write_text(json.dumps(lock))
            self.assertEqual(load_lock(path), lock)
            for change in ({"smoke": True}, {"source": {}}, {"config": {"method": "BO1"}}):
                path.write_text(json.dumps({**lock, **change}))
                with self.assertRaises(ValueError):
                    load_lock(path)
