"""Recompute similarities once, then rerank at fixed full-text weights."""
import csv
import json
import sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import run as stage

b = stage.b
ROOT = stage.BASE / 'results/stage2'
OUT = ROOT / 'sensitivity'
GRID = (0., .25, .5, .75, 1.)


def sweep(model, name, release, papers, checkpoint, selected):
    sbert, _, revision = checkpoint.partition('@') if model == 'sentence-bert' else (b.DEFAULT_SBERT_MODEL, '', '')
    ids, vectors, masks, meta = b.encode_vectors(papers, model, sbert, b.DEFAULT_SPECTER_ADAPTER,
                                                 16 if model == 'tfidf' else 32, sbert_revision=revision or None)
    assert meta.get('checkpoint', model) == checkpoint
    with (ROOT/model/f'{name}.jsonl').open(encoding='utf8') as src:
        original = {r['eval_query_id']: r['metrics']['ndcg@10'] for r in map(json.loads, src)}
    bo = selected['BO4']
    cache = {}
    results = []
    for item in release['eval_queries']:
        if item['split'] != 'test':
            continue
        q, f = item['query_id'], item['target_facet']
        candidates = release['truth_queries'][q]['candidates']
        if q not in cache:
            pids = sorted(c['paper_id'] for c in candidates)
            cache[q] = pids, *b._cosine_cache(ids, vectors, masks, item['query_paper_id'], pids)
        pids, sims, valid = cache[q]
        grades = {c['paper_id']: c['relevance'][f] for c in candidates}
        judged = np.array([j for j, pid in enumerate(pids) if grades[pid] is not None])
        labels = [grades[pids[j]] for j in judged]
        ideal = b._dcg(sorted(labels, reverse=True), 10)
        overall = f == 'overall'
        locked = bo['alpha'] if overall else selected['BF4']['beta']
        for key, w in [('grid', x) for x in GRID] + [('locked', locked)]:
            scores, _ = b.score_method('BO4' if overall else 'BF4', f, sims, valid, bo['weights'], w, w)
            order = np.argsort(-np.asarray(scores)[judged], kind='stable')[:10]
            score = b._dcg([labels[j] for j in order], 10)/ideal
            error = abs(score-original[item['eval_query_id']]) if key == 'locked' else ''
            results.append(dict(encoder=model, extractor=name, query=q, facet=f, mode=key,
                                weight=w, ndcg=score, locked_error=error))
    assert len(results) == 201*6 and len(cache) == 35
    path = OUT/model/f'{name}.csv'
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', newline='') as file:
        writer = csv.DictWriter(file, fieldnames=results[0])
        writer.writeheader()
        writer.writerows(results)
    print(model, name, 'max error', max(r['locked_error'] for r in results if r['mode']=='locked'), flush=True)


def main():
    registry = b._read_json(stage.SHARED/'manifest.json')
    silver = stage.SHARED/registry['reference']['path']
    release, corpus = b._load_runtime_inputs(stage.BASE/'releases/reviewed_20261214', stage.CORPUS, silver)
    anchors = {q['query_paper_id'] for q in release['truth_queries'].values()}
    for model in sys.argv[1:] or stage.MODELS:
        lock = stage.BASE/'results'/release['dataset_id']/'run_001'/model/'locked_config.json'
        checkpoint, selected = stage.load_lock(lock, model, release, silver)
        for name in stage.EXTRACTORS:
            papers, hashes = stage.load_source(name, registry['models'][name], corpus, anchors)
            prior = b._read_json(ROOT/model/f'{name}.json')
            assert hashes == prior['source'] and prior['lock_sha256'] == b._sha256(lock)
            sweep(model, name, release, papers, checkpoint, selected)


if __name__ == '__main__':
    main()

