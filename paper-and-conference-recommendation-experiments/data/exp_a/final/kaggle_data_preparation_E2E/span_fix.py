"""E2E-only repair: evidence offsets must use the active normalizer's token rules."""
from functools import partial
import re
import unicodedata

VERSION = 'evidence_symbol_offsets_v1'
NUMBER = r'\d+(?:[.,]\d+)*'


def matching_span(concept, evidence, base):
    tokens = [base.word_forms(w) for w in base.normalize(concept).split()]
    words = base.normalize(evidence).split()
    forms = [base.word_forms(w) for w in words]
    spans = []
    for start, form in enumerate(forms):
        if not tokens or not form & tokens[0]:
            continue
        end = start
        try:
            for token in tokens[1:]:
                end = next(i for i in range(end + 1, len(forms)) if forms[i] & token)
        except StopIteration:
            continue
        spans.append((start, end))
    if not spans:
        missing = [word for word in base.normalize(concept).split()
                   if not any(base.word_forms(word) & form for form in forms)]
        split = next(((words[i], words[i+1], word) for word in missing for i in range(len(words)-1)
                      if word.isalpha() and len(word) >= 5 and words[i]+words[i+1] == word), None)
        hint = f'; possible split source word: {split[0]} {split[1]} -> {split[2]}; preserve raw evidence' if split else ''
        raise ValueError('concept must use source words in their original order; no invented synonyms' + hint)
    start, end = min(spans, key=lambda span: span[1] - span[0])
    raw = unicodedata.normalize('NFKC', evidence).casefold()
    # Gold policy preserves C++, C#, and standalone +/#. The older offset
    # tokenizer used only \w+ and therefore had fewer/different positions.
    for pattern in (r'\w+', r'\w+(?:[+#]+)?|[+#]+'):
        offsets = list(re.finditer(pattern, raw))
        if [match.group() for match in offsets] == words:
            break
    else:
        raise ValueError('Evidence token offsets do not match the active normalizer')
    left, right = offsets[start].start(), offsets[end].end()
    for number in re.finditer(NUMBER, raw):
        if number.start() < right and number.end() > left:
            left, right = min(left, number.start()), max(right, number.end())
    return words[start:end+1], words[max(0, start-3):start], raw[left:right], raw[right:]


def install(shared):
    shared.v3.matching_span = partial(matching_span, base=shared.base)
