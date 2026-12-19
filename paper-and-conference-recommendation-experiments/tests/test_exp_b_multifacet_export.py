import copy
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


DIRECTORY = Path(__file__).resolve().parents[1] / "data/exp_b/multifacet_v1"
sys.path.insert(0, str(DIRECTORY))
import export_reviewed as exporter

SPEC = importlib.util.spec_from_file_location("export_test_rank", DIRECTORY / "ranking/run.py")
ranking = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ranking)


class ReviewedReleaseChecks(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.output = self.root / "release"
        self.papers = self.root / "papers.jsonl"
        self.silver = self.root / "validated_silver.jsonl"
        self.selected = self.root / "selected_queries.jsonl"
        self.reviewed = self.root / "reviewed_pairs.json"
        self.ids = [f"P{index:06d}" for index in range(1, 5)]
        self.write_jsonl(self.papers, [{"paper_id": pid, "title": f"Research {pid}",
                                        "abstract": f"Abstract of {pid}"} for pid in self.ids])
        self.write_jsonl(self.silver, [{"paper_id": pid, "facets": {
            facet: "" if facet == "dataset" else f"{facet} of {pid}"
            for facet in ranking.FACETS}} for pid in self.ids])
        self.queries = [{"query_id": "QDEV", "paper_id": self.ids[0], "split": "dev"},
                        {"query_id": "QTEST", "paper_id": self.ids[1], "split": "test"}]
        self.write_jsonl(self.selected, self.queries)

        def evidence(pid, target):
            if target == "dataset":
                return None
            return {"source": self.papers.name if target == "overall" else self.silver.name,
                    "field": "abstract" if target == "overall" else f"facets.{target}",
                    "excerpt": f"Abstract of {pid}" if target == "overall" else f"{target} of {pid}"}

        self.data = {"schema_version": ranking.SCHEMA_VERSION, "label_source": "llm_assisted_reviewed",
                     "anchor_target_evidence": [], "pairs": [], "source_issues": []}
        for query in self.queries:
            pid, qid = query["paper_id"], query["query_id"]
            self.data["anchor_target_evidence"].append({
                "query_id": qid, "query_paper_id": pid, "targets": {
                    target: {"assessable": target != "dataset", "reason": "Source availability checked",
                             "query_evidence": evidence(pid, target)} for target in ranking.TARGETS}})
            for candidate in self.ids:
                if candidate == pid:
                    continue
                grades = {target: (None if target == "dataset" else 0 if target == "contribution"
                                   else 1 if target == "method" else 3) for target in ranking.TARGETS}
                self.data["pairs"].append({
                    "query_id": qid, "query_paper_id": pid, "paper_id": candidate, "split": query["split"],
                    "relevance": grades, "judge_a_relevance": dict(grades), "judge_b_relevance": dict(grades),
                    "assessments": {target: {"decision": "agreement_retained", "reason": "Compared both sources",
                                             "query_evidence": evidence(pid, target),
                                             "candidate_evidence": evidence(candidate, target)}
                                    for target in ranking.TARGETS}})
        self.save_reviewed()

    @staticmethod
    def write_jsonl(path, rows):
        path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")

    def save_reviewed(self):
        self.reviewed.write_text(json.dumps(self.data), encoding="utf-8")

    def export(self, **kwargs):
        return exporter.export_release(self.reviewed, self.selected, self.papers, self.silver,
                                       self.output, "fixture_release", **kwargs)

    def test_exports_full_truth_only_eligible_targets_and_hash_valid_ideal(self):
        summary = self.export()
        self.assertEqual(summary["candidate_pairs"], 6)
        self.assertEqual(summary["evaluation_queries"], 8)
        self.assertEqual(summary["excluded_targets"], 4)
        release = ranking.load_release(self.output)
        self.assertEqual(len(release["truth_queries"]["QDEV"]["candidates"]), 3)
        self.assertTrue(all(row["target_facet"] not in ("dataset", "contribution")
                            for row in release["eval_queries"]))
        method = next(row for row in release["ideal_file"]["rankings"] if row["eval_query_id"] == "QDEV_METHOD")
        self.assertEqual([row["paper_id"] for row in method["ranking"]], self.ids[1:])
        eligibility = json.loads((self.output / "evaluation_queries.json").read_text())["eligibility"]
        self.assertTrue(any(row["target_facet"] == "method" and row["eligible"]
                            and row["positive_count"] == 0 for row in eligibility))
        ground_truth_before = (self.output / "ground_truth.json").read_bytes()
        with self.assertRaises(FileExistsError):
            self.export()
        self.export(overwrite=True)
        self.assertEqual((self.output / "ground_truth.json").read_bytes(), ground_truth_before)

    def test_rejects_partial_duplicate_and_unknown_pairs_without_publishing(self):
        original = copy.deepcopy(self.data)
        cases = [original["pairs"][:-1], original["pairs"] + [original["pairs"][0]],
                 [{**original["pairs"][0], "paper_id": "P999999"}] + original["pairs"][1:]]
        for pairs in cases:
            with self.subTest(pairs=len(pairs)):
                self.data["pairs"] = pairs
                self.save_reviewed()
                with self.assertRaises(ValueError):
                    self.export()
                self.assertFalse(self.output.exists())

    def test_rejects_invalid_labels_decisions_and_anchor_claims(self):
        original = copy.deepcopy(self.data)
        for case in ("bool_label", "bad_decision", "anchor_false", "split", "anchor_missing"):
            with self.subTest(case=case):
                self.data = copy.deepcopy(original)
                pair = self.data["pairs"][0]
                if case == "bool_label":
                    pair["relevance"]["overall"] = True
                elif case == "bad_decision":
                    pair["assessments"]["overall"]["decision"] = "disagreement_resolved"
                elif case == "anchor_false":
                    self.data["anchor_target_evidence"][0]["targets"]["overall"]["assessable"] = False
                elif case == "split":
                    pair["split"] = "test"
                else:
                    self.data["anchor_target_evidence"].pop()
                self.save_reviewed()
                with self.assertRaises(ValueError):
                    self.export()


    def test_reviewer_evidence_is_not_an_export_input(self):
        self.export()
        original_truth = json.loads((self.output / "ground_truth.json").read_text())
        original_eval = (self.output / "evaluation_queries.json").read_bytes()
        del self.data["pairs"][0]["assessments"]["overall"]["query_evidence"]
        self.data["pairs"][0]["assessments"]["overall"]["candidate_evidence"] = {
            "excerpt": "A paraphrase, not a verbatim quotation", "source": "unmatched", "field": "prose"
        }
        self.data["anchor_target_evidence"][0]["targets"]["overall"].pop("query_evidence")
        self.save_reviewed()
        self.export(overwrite=True)
        converted = json.loads((self.output / "ground_truth.json").read_text())
        self.assertEqual(converted["queries"], original_truth["queries"])
        self.assertEqual((self.output / "evaluation_queries.json").read_bytes(), original_eval)
        self.assertEqual(converted["annotation"]["reviewer_evidence_policy"], "audit_only_not_validated")

    def test_anchor_evidence_records_are_optional(self):
        self.data.pop("anchor_target_evidence")
        self.save_reviewed()
        self.assertEqual(self.export()["evaluation_queries"], 8)
        release = ranking.load_release(self.output)
        candidates = release["truth_queries"]["QDEV"]["candidates"]
        self.assertTrue(all(row["relevance"]["dataset"] is None for row in candidates))
        self.assertTrue(all(row["relevance"]["contribution"] == 0 for row in candidates))



    def test_accepts_disagreement_worker_output_and_preserves_grades(self):
        self.data["schema_version"] = "exp_b_disagreements_v2"
        self.data["label_source"] = "agreement_rule_or_api"
        self.data.pop("anchor_target_evidence")
        for pair in self.data["pairs"]:
            for target in ranking.TARGETS:
                pair["assessments"][target] = {
                    "decision": "agreement_retained", "origin": "automatic"
                }
        pair = self.data["pairs"][0]
        pair["judge_b_relevance"]["overall"] = 0
        pair["assessments"]["overall"] = {
            "decision": "disagreement_resolved", "origin": "api",
            "score": 3, "reason": "Compared both sources"
        }
        pair["judge_b_relevance"]["dataset"] = 0
        pair["assessments"]["dataset"] = {
            "decision": "disagreement_resolved", "origin": "missing_silver",
            "reason": "No audited dataset facet"
        }
        self.save_reviewed()
        self.export()
        truth = ranking.load_release(self.output)["truth_queries"]["QDEV"]["candidates"][0]
        self.assertEqual(truth["relevance"], pair["relevance"])
        annotation = json.loads((self.output / "ground_truth.json").read_text())["annotation"]
        self.assertEqual(annotation["label_source"], "agreement_rule_or_api")
        self.assertEqual(annotation["reviewed_schema_version"], "exp_b_disagreements_v2")
        for side in ("relevance", "judge_a_relevance", "judge_b_relevance"):
            pair[side]["dataset"] = 0
        pair["assessments"]["dataset"] = {"decision": "agreement_retained", "origin": "automatic"}
        self.save_reviewed()
        result = self.export(overwrite=True)
        self.assertEqual(result["retained_automatic_labels_without_facet"], {"anchor": 1, "candidate": 1})
        release = ranking.load_release(self.output)
        self.assertEqual(release["truth_queries"]["QDEV"]["candidates"][0]["relevance"]["dataset"], 0)
        self.assertTrue(all(q["target_facet"] != "dataset" for q in release["eval_queries"]))


    def test_explicit_duplicate_exclusions_define_candidate_universe(self):
        self.data["pairs"] = [pair for pair in self.data["pairs"]
                              if not (pair["query_id"] == "QDEV" and pair["paper_id"] == self.ids[-1])]
        self.save_reviewed()
        exclusions = self.root / "exclusions.json"
        exclusions.write_text(json.dumps({"QDEV": [self.ids[-1]]}), encoding="utf-8")
        self.assertEqual(self.export(exclusions_path=exclusions)["candidate_pairs"], 5)

    def test_cli_export_is_accepted_by_ranking_check_only(self):
        exported = subprocess.run([
            sys.executable, "-B", str(DIRECTORY / "export_reviewed.py"),
            "--reviewed", str(self.reviewed), "--selected-queries", str(self.selected),
            "--papers", str(self.papers), "--silver", str(self.silver),
            "--output", str(self.output), "--dataset-id", "cli_fixture",
        ], capture_output=True, text=True)
        self.assertEqual(exported.returncode, 0, exported.stderr)
        self.assertEqual(json.loads(exported.stdout)["candidate_pairs"], 6)
        checked = subprocess.run([
            sys.executable, "-B", str(DIRECTORY / "ranking/run.py"),
            "--check-only", "--dataset-dir", str(self.output),
            "--papers", str(self.papers), "--facets", str(self.silver),
        ], capture_output=True, text=True)
        self.assertEqual(checked.returncode, 0, checked.stderr)
        self.assertTrue(json.loads(checked.stdout)["ready"])

    def test_invalid_overwrite_preserves_existing_release(self):
        self.export()
        before = {name: (self.output / name).read_bytes() for name in exporter.RELEASE_FILES}
        self.data["pairs"].pop()
        self.save_reviewed()
        with self.assertRaises(ValueError):
            self.export(overwrite=True)
        self.assertEqual(before, {name: (self.output / name).read_bytes() for name in exporter.RELEASE_FILES})

    def test_ideal_is_top100_but_truth_and_recall_keep_all_candidates(self):
        more_papers, more_facets = [], []
        for index in range(5, 108):
            pid = f"P{index:06d}"
            more_papers.append({"paper_id": pid, "title": "Research", "abstract": f"Abstract of {pid}"})
            more_facets.append({"paper_id": pid, "facets": {
                facet: "" if facet == "dataset" else f"{facet} of {pid}" for facet in ranking.FACETS}})
            for query in self.queries:
                pair = copy.deepcopy(next(row for row in self.data["pairs"] if row["query_id"] == query["query_id"]))
                pair["paper_id"] = pid
                for target in ranking.TARGETS:
                    item = pair["assessments"][target]["candidate_evidence"]
                    if item:
                        item["excerpt"] = f"Abstract of {pid}" if target == "overall" else f"{target} of {pid}"
                self.data["pairs"].append(pair)
        for path, rows in ((self.papers, more_papers), (self.silver, more_facets)):
            with path.open("a", encoding="utf-8") as file:
                for row in rows:
                    file.write(json.dumps(row) + "\n")
        self.save_reviewed()
        self.export()
        release = ranking.load_release(self.output)
        ideal = next(row for row in release["ideal_file"]["rankings"] if row["eval_query_id"] == "QDEV_OVERALL")
        self.assertEqual(ideal["returned_count"], 100)
        self.assertEqual(ideal["judged_count"], 106)
        self.assertEqual(len(release["truth_queries"]["QDEV"]["candidates"]), 106)

    def test_split_all_writes_separate_splits_and_rejects_repeat_without_overwrite(self):
        self.export()
        output = self.root / "results"
        result = ranking.run(self.output, self.papers, self.silver, output, "all", ["tfidf"],
                             "unused", "unused", 4)
        self.assertEqual(len(result["runs"]), 8)
        for split in ("dev", "test"):
            path = output / "tfidf" / split / "bo1_full.jsonl"
            rows = [json.loads(line) for line in path.read_text().splitlines()]
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["split"], split)
            self.assertTrue((output / "tfidf" / split / "bf5_top100.jsonl").is_file())
        self.assertFalse((output / "tfidf" / "all").exists())
        self.assertEqual(set(result["runs"][0]["artifacts_by_split"]), {"dev", "test"})
        before = (output / "tfidf/dev/bo1_full.jsonl").read_bytes()
        with self.assertRaises(FileExistsError):
            ranking.run(self.output, self.papers, self.silver, output, "all", ["tfidf"], "unused", "unused", 4)
        self.assertEqual((output / "tfidf/dev/bo1_full.jsonl").read_bytes(), before)
        ranking.run(self.output, self.papers, self.silver, output, "all", ["tfidf"],
                    "unused", "unused", 4, overwrite=True)
        self.assertEqual((output / "tfidf/dev/bo1_full.jsonl").read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
