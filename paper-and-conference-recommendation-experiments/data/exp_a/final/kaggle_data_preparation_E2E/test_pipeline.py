import json
from pathlib import Path
import tempfile
import unittest
from pipeline import read_inputs, export_results, restore_state, assign_workers


class PipelineTests(unittest.TestCase):
    def test_two_workers_have_disjoint_balanced_pending_work_and_shared_budget(self):
        papers = [{'paper_id': str(i)} for i in range(11)]
        assignment = assign_workers(papers, {'0': {}}, 2, 7)
        first, second = assignment
        self.assertFalse(set(first) & set(second))
        self.assertNotIn('0', first + second)
        self.assertEqual(first + second, ['1', '3', '5', '7', '2', '4', '6'])
        self.assertEqual(len(first) + len(second), 7)

    def test_completed_run_assigns_no_work(self):
        self.assertEqual(assign_workers([{'paper_id': 'x'}], {'x': {}}, 2, 100), [[], []])

    def test_inputs_deduplicate_shared_papers_and_reject_changed_abstract(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            q = root / 'q.jsonl'
            p = root / 'p.jsonl'
            row = dict(paper_id='P000001', title='Title', abstract='Source')
            q.write_text(json.dumps(row), encoding='utf-8')
            p.write_text(json.dumps(row), encoding='utf-8')
            queries, corpus, union = read_inputs(q, p)
            self.assertEqual((len(queries), len(corpus), len(union)), (1, 1, 1))
            p.write_text(json.dumps(dict(row, abstract='Changed')), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'Source differs'):
                read_inputs(q, p)

    def test_exports_report_partial_instead_of_filling_missing_papers(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            paper = dict(paper_id='P000001', title='Title', abstract='Source')
            result = export_results(root, [paper], [paper], {}, 'sig', 'Qwen4B')
            self.assertEqual(result['status'], 'partial')
            self.assertEqual(result['missing_ids'], ['P000001'])
            self.assertEqual((root / 'queries_facets.jsonl').read_text(), '')

    def test_resume_rejects_a_different_run(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            state = root / 'saved' / 'Qwen4B'
            state.mkdir(parents=True)
            (state / 'run.json').write_text(json.dumps({'signature': 'old'}))
            with self.assertRaisesRegex(ValueError, 'signature'):
                restore_state(root / 'saved', root / 'new', 'Qwen4B', 'new')


if __name__ == '__main__':
    unittest.main()
