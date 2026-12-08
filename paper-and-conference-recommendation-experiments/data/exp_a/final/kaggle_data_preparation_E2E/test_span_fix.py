import ast
from pathlib import Path
import re
from types import SimpleNamespace
import unicodedata
import unittest

from span_fix import matching_span


def normalize(text):
    return ' '.join(re.findall(r'\w+(?:[+#]+)?|[+#]+', unicodedata.normalize('NFKC', text).casefold()))


BASE = SimpleNamespace(normalize=normalize, word_forms=lambda word: {word})


class SpanFixTests(unittest.TestCase):
    def test_reproduces_old_runtime_crash_on_symbol_only_evidence_tokens(self):
        path = Path(__file__).resolve().parent.parent / 'runtime/data/exp_a/extraction_v3.py'
        tree = ast.parse(path.read_text(encoding='utf-8'))
        node = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'matching_span')
        namespace = dict(base=BASE, re=re, unicodedata=unicodedata, NUMBER=r'\d+(?:[.,]\d+)*')
        exec(compile(ast.Module(body=[node], type_ignores=[]), str(path), 'exec'), namespace)
        with self.assertRaises(IndexError):
            namespace['matching_span']('#', 'We use C++ + #.')

    def test_symbol_offsets_match_normalized_tokens(self):
        words, prefix, raw, suffix = matching_span('#', 'We use C++ + #.', BASE)
        self.assertEqual(words, ['#'])
        self.assertEqual(raw, '#')
        self.assertEqual(suffix, '.')

    def test_preserves_cpp_and_csharp_in_source_span(self):
        self.assertEqual(matching_span('C++', 'We use C++ and C#.', BASE)[2], 'c++')
        self.assertEqual(matching_span('C#', 'We use C++ and C#.', BASE)[2], 'c#')

    def test_plain_source_still_matches_and_unsupported_concept_is_rejected(self):
        self.assertEqual(matching_span('neural models', 'We use neural models.', BASE)[2], 'neural models')
        with self.assertRaisesRegex(ValueError, 'source words'):
            matching_span('invented', 'We use neural models.', BASE)


if __name__ == '__main__':
    unittest.main()
