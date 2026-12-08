"""Regression tests for Kaggle's expanded directory archive layouts."""
from pathlib import Path
import tempfile
import unittest
import zipfile

from kernel import locate_dataset


def payload(root):
    root.mkdir(parents=True, exist_ok=True)
    for name in ('pipeline.py', 'requirements.txt', 'queries.jsonl', 'papers.jsonl'):
        (root / name).touch()
    for name in ('runtime', 'adapter', 'prompts'):
        (root / name).mkdir()
    return root


class DatasetLayoutTests(unittest.TestCase):
    def test_flattened_archive_contents_at_dataset_root(self):
        with tempfile.TemporaryDirectory() as temp:
            mount = Path(temp)
            expected = payload(mount / 'datasets' / 'owner' / 'input-slug')
            self.assertEqual(locate_dataset('input-slug', 'payload', mount), expected)

    def test_named_payload_directory(self):
        with tempfile.TemporaryDirectory() as temp:
            mount = Path(temp)
            expected = payload(mount / 'input-slug' / 'payload')
            self.assertEqual(locate_dataset('input-slug', 'payload', mount), expected)

    def test_unexpanded_zip(self):
        with tempfile.TemporaryDirectory() as temp:
            mount = Path(temp) / 'input'
            dataset = mount / 'input-slug'
            dataset.mkdir(parents=True)
            with zipfile.ZipFile(dataset / 'payload.zip', 'w') as archive:
                for name in ('pipeline.py', 'requirements.txt', 'queries.jsonl', 'papers.jsonl'):
                    archive.writestr(name, '')
                for name in ('runtime/', 'adapter/', 'prompts/'):
                    archive.writestr(name, '')
            found = locate_dataset('input-slug', 'payload', mount, Path(temp) / 'extract')
            self.assertTrue((found / 'pipeline.py').is_file())

    def test_flattened_resume_root(self):
        with tempfile.TemporaryDirectory() as temp:
            mount = Path(temp)
            model = mount / 'resume-slug' / 'Qwen4B'
            model.mkdir(parents=True)
            (model / 'run.json').write_text('{}')
            self.assertEqual(locate_dataset('resume-slug', 'run_state', mount), model.parent)

    def test_missing_payload_reports_visible_files(self):
        with tempfile.TemporaryDirectory() as temp:
            mount = Path(temp)
            dataset = mount / 'input-slug'
            dataset.mkdir()
            (dataset / 'unexpected.txt').touch()
            with self.assertRaisesRegex(ValueError, 'unexpected.txt'):
                locate_dataset('input-slug', 'payload', mount)

    def test_rejects_archive_path_escape(self):
        with tempfile.TemporaryDirectory() as temp:
            mount = Path(temp) / 'input'
            dataset = mount / 'input-slug'
            dataset.mkdir(parents=True)
            with zipfile.ZipFile(dataset / 'payload.zip', 'w') as archive:
                archive.writestr('../escape.txt', 'invalid')
            with self.assertRaisesRegex(ValueError, 'Unsafe'):
                locate_dataset('input-slug', 'payload', mount, Path(temp) / 'extract')


if __name__ == '__main__':
    unittest.main()
