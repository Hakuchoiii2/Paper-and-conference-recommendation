"""Run with: python -m unittest discover -s <this directory> -v."""
import json
from pathlib import Path
import tempfile
import unittest

from run_ground_truth import load_papers, select_queries, split_queries


class SelectionTests(unittest.TestCase):
    def test_validation_excludes_duplicate_ids_and_requires_five_nonblank_facets(self):
        facets = dict.fromkeys(("problem", "task", "method", "dataset", "contribution"), "text")
        rows = [
            {"paper_id": "full", "facets": facets},
            {"paper_id": "partial", "facets": dict(facets, dataset="  ")},
            {"paper_id": "duplicate", "facets": facets},
            {"paper_id": "duplicate", "facets": facets},
            [],
        ]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "input.jsonl"
            path.write_text("\n".join(map(json.dumps, rows)), encoding="utf-8")
            papers, eligible, invalid = load_papers(path)
        self.assertEqual([r["paper_id"] for r in papers], ["full", "partial"])
        self.assertEqual([r["paper_id"] for r in eligible], ["full"])
        self.assertEqual(len(invalid), 3)

    def test_selection_stops_early_when_remaining_papers_are_too_similar(self):
        papers = [{"paper_id": str(i), "title": "", "facets": {"problem": str(i)}} for i in range(3)]
        selected = select_queries(papers, lambda i: [1.0] * 3)
        self.assertEqual(len(selected), 1)
        self.assertEqual(selected, select_queries(papers, lambda i: [1.0] * 3))

    def test_selection_accepts_empty_input_and_split_has_no_overlap(self):
        self.assertEqual(select_queries([], lambda i: []), [])
        papers = [{"paper_id": str(i)} for i in range(50)]
        split = split_queries(papers)
        self.assertEqual(len(split["dev"]), 15)
        self.assertEqual(len(split["test"]), 35)
        self.assertFalse(set(split["dev"]) & set(split["test"]))


if __name__ == "__main__":
    unittest.main()
