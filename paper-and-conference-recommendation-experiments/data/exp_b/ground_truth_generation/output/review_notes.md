# Review notes

Reviewer: Claude Sonnet 5.5. Files: 50 x consensus_top100_<query_id>.json (100 candidates each, ranks 1-100).

## Inputs
- File A (model_A...) was treated as model A even though its `evaluator` field says "Model B"; file B as model B.
- Both files: same 50 queries, same 4,209 candidates per query, unique IDs, grades 0-3, ranks consecutive. Titles/abstracts were empty, so they were filled from papers.jsonl.
- DATA DEFECT: query P004061 ("Using cognates to align sentences in bilingual corpora") has an unrelated turbofan-patent abstract in papers.jsonl. Its query_excerpt is null; the title and evaluator facets were used instead. Its grades should be rechecked after fixing the abstract.

## How grades were reconciled (210,450 candidate pairs)
- Agreed grades carried forward: 206,451.
- Shared grade corrected: 1 (P002405/P001117, 2 -> 1: abstract only uses average precision as a metric).
- Manually reviewed from abstracts: 217 pairs (every pair with a gap of 2, every 1-vs-2 split, every 2-vs-3 split, and shared-2 pairs), plus a 48-pair random sample of 0-vs-1 splits used for calibration.
- 0-vs-1 splits: 3,781 pairs resolved by an automatic rule, not by reading each pair: final 1 if LSA cosine of title+abstract >= 0.29, else 0. For P004061 a translation/bilingual/alignment keyword rule was used. On the 48-pair sample the threshold gave 5 true positives and 3 false positives out of 6 relevant.
- Final grade counts over all pairs: {2: 73, 1: 2123, 0: 208249, 3: 5}.

## Caveats
- The 0-vs-1 rule is a heuristic; treat final 1s from it as lower confidence than manually reviewed ones.
- 431 pairs where both models graded 0 but LSA cosine >= 0.5 were kept at 0 and listed in flagged_agreed_zero_high_similarity.csv (many are deliberate lexical traps, some, such as logistic regression or Monte Carlo methods, may deserve 1).
- Justifications are template-based, filled with the facets and the reconciliation path. Evidence excerpts are verbatim sentences (max 35 words) chosen by term overlap.
- Queries P000288, P000656, P000237 and P000624 have no candidate above 0, so their Top 100 is ordered by mean input rank only.
