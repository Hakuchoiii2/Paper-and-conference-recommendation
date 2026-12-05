"""Source-only ExpA inference with durable per-paper records and two exports/model."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

FACETS = ('problem', 'task', 'method', 'dataset', 'contribution')
LEGACY_PIPELINE_SHA256 = '2297f8a509db235b4358a1551bd45da346da18f48fe72ed943764a7afd6c8e00'
DUAL_PIPELINE_SHA256 = 'a0adf9637547a5b12e7573f18e4d8091c9ea011c74414bdc8fbae60f14fd858a'


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + '.tmp')
    with temp.open('w', encoding='utf-8') as stream:
        stream.write(json.dumps(value, ensure_ascii=False, indent=2) + '\n')
        stream.flush()
        os.fsync(stream.fileno())
    temp.replace(path)


def read_inputs(query_path, corpus_path):
    def read(path):
        rows, seen = [], set()
        for number, line in enumerate(path.read_text(encoding='utf-8-sig').splitlines(), 1):
            if not line.strip():
                continue
            row = json.loads(line)
            if not isinstance(row, dict) or set(row) != {'paper_id', 'title', 'abstract'}:
                raise ValueError(f'{path}:{number}: expected only paper_id/title/abstract')
            pid = row['paper_id']
            if not isinstance(pid, str) or not re.fullmatch(r'P\d{6}', pid) or pid in seen:
                raise ValueError(f'{path}:{number}: invalid or duplicate ID')
            if any(not isinstance(row[k], str) or not row[k].strip() for k in ('title', 'abstract')):
                raise ValueError(f'{pid}: missing title/abstract; repair source before running')
            seen.add(pid)
            rows.append(row)
        if not rows:
            raise ValueError(f'Empty input: {path}')
        return rows
    queries, corpus = read(query_path), read(corpus_path)
    catalog = {row['paper_id']: row for row in corpus}
    for row in queries:
        if row['paper_id'] not in catalog:
            raise ValueError('Query absent from corpus: ' + row['paper_id'])
        if row != catalog[row['paper_id']]:
            raise ValueError('Source differs between inputs: ' + row['paper_id'])
    # Queries first, but each shared ID is inferred once.
    query_ids = {row['paper_id'] for row in queries}
    return queries, corpus, queries + [row for row in corpus if row['paper_id'] not in query_ids]


def restore_state(saved, output, key, signature):
    source = saved / key if saved else None
    if source and source.exists():
        identity = json.loads((source / 'run.json').read_text())
        if identity['signature'] != signature:
            raise ValueError('Resume signature differs; preserve old state and use a new run')
        if not output.exists():
            shutil.copytree(source, output)
    output.mkdir(parents=True, exist_ok=True)
    if (output / 'run.json').exists():
        if json.loads((output / 'run.json').read_text())['signature'] != signature:
            raise ValueError('Local signature differs')
    write(output / 'run.json', dict(signature=signature, model_key=key))


def export_results(output, queries, corpus, records, signature, key):
    for name, papers in (('queries', queries), ('papers', corpus)):
        path = output / f'{name}_facets.jsonl'
        temp = path.with_suffix('.tmp')
        with temp.open('w', encoding='utf-8') as stream:
            for paper in papers:
                record = records.get(paper['paper_id'])
                if record is None:
                    continue
                values = record['facets']
                row = dict(paper, facets={f: '; '.join(values[f]) if isinstance(values[f], list) else values[f] for f in FACETS},
                           facet_status={f: 'PRESENT' if values[f] else 'NOT_MENTIONED' for f in FACETS},
                           fallback_used=record['fallback_used'],
                           validation_errors=record['audit']['validation_errors'],
                           provenance=dict(model_key=key, signature=signature, human_verified=False))
                stream.write(json.dumps(row, ensure_ascii=False) + '\n')
            stream.flush()
            os.fsync(stream.fileno())
        temp.replace(path)
    missing = [p['paper_id'] for p in corpus if p['paper_id'] not in records]
    report = dict(status='partial' if missing else 'complete', model_key=key, signature=signature,
                  corpus_count=len(corpus), query_count=len(queries), completed=len(records), missing_ids=missing,
                  fallback_ids=[pid for pid, r in records.items() if r['fallback_used']])
    write(output / 'manifest.json', report)
    return report


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def assign_workers(papers, records, workers, max_papers):
    if workers not in (1, 2) or max_papers < 1:
        raise ValueError('Expected one or two workers and a positive shared paper budget')
    pending = [p['paper_id'] for p in papers if p['paper_id'] not in records][:max_papers]
    return [pending[index::workers] for index in range(workers)]


def run(payload, key, output_root, saved=None, max_seconds=18000, safety_seconds=1800,
        max_papers=100, workers=2, worker_index=None):
    started = time.monotonic()
    if max_seconds <= safety_seconds or safety_seconds < 0 or max_papers < 1:
        raise ValueError('Invalid session budget')
    queries, corpus, papers = read_inputs(payload / 'queries.jsonl', payload / 'papers.jsonl')
    config = json.loads((payload / 'config.json').read_text())
    metadata = json.loads((payload / 'adapter' / key / 'training_metadata.json').read_text())
    generation = dict(config['generation'], model=metadata['base_model'], revision=metadata['base_revision'],
                      adapter_path=str(payload / 'adapter' / key))
    instruction = '\n\n'.join((payload / 'prompts' / name).read_text(encoding='utf-8')
                               for name in ('guideline_gold_v1.md', 'extraction_gold_v1.md'))
    hashes = {}
    for folder in ('runtime', 'prompts', 'adapter/' + key):
        for path in sorted((payload / folder).rglob('*')):
            if path.is_file() and '__pycache__' not in path.parts:
                with path.open('rb') as stream:
                    hashes[path.relative_to(payload).as_posix()] = hashlib.file_digest(stream, 'sha256').hexdigest()
    # The runner/decoder also belong to the resume identity.
    for name in ('pipeline.py', 'decoder.py', 'span_fix.py'):
        hashes[name] = hashlib.sha256((payload / name).read_bytes()).hexdigest()
    identity_config = {k: v for k, v in generation.items() if k not in ('adapter_path', 'cache_dir')}
    signature = digest(dict(queries=queries, corpus=corpus, generation=identity_config, files=hashes))
    output = output_root / key
    # Only the scheduler changed. Accept the exact previous runner's signature
    # when every source/prompt/adapter/decoder/runtime hash is otherwise identical.
    compatible_signatures = set()
    for old_pipeline in (LEGACY_PIPELINE_SHA256, DUAL_PIPELINE_SHA256):
        old_hashes = {k: v for k, v in hashes.items() if k != 'span_fix.py'}
        old_hashes['pipeline.py'] = old_pipeline
        compatible_signatures.add(digest(dict(queries=queries, corpus=corpus, generation=identity_config, files=old_hashes)))
    for candidate in (output / 'run.json', saved / key / 'run.json' if saved else None):
        if candidate and candidate.exists():
            existing = json.loads(candidate.read_text())['signature']
            if existing in compatible_signatures:
                signature = existing
                print('Reusing compatible pre-fix checkpoint identity.', flush=True)
    if worker_index is None:
        restore_state(saved, output, key, signature)
        write(output / 'scheduler.json', dict(workers=workers, pipeline_sha256=hashes['pipeline.py'],
                                             span_fix_sha256=hashes['span_fix.py']))
    elif worker_index not in range(workers):
        raise ValueError('Invalid worker index')
    policy = load_module('e2e_policy', payload / 'runtime/gold_policy.py')
    shared = policy.load_shared(payload / 'runtime')
    span_fix = load_module('e2e_span_fix', payload / 'span_fix.py')
    span_fix.install(shared)
    records = {}

    def refresh():
        for paper in papers:
            if paper['paper_id'] in records:
                continue
            path = output / 'records' / f'{paper["paper_id"]}.json'
            if path.exists():
                record = shared.load_record(path, signature)
                if record['paper_id'] != paper['paper_id'] or record['source_sha256'] != digest(paper):
                    raise ValueError('Checkpoint source mismatch')
                records[paper['paper_id']] = record

    refresh()
    if worker_index is not None:
        assignment = json.loads((output / 'assignments.json').read_text())
        if assignment['signature'] != signature:
            raise ValueError('Worker assignment signature differs')
        assigned = set(assignment['shards'][worker_index])
        work = output / 'workers' / str(worker_index)
        work.mkdir(parents=True, exist_ok=True)
        # Legacy draft filenames remain valid; copy only this worker's unfinished drafts.
        for pid in assigned:
            target = work / 'drafts' / f'{pid}.json'
            sources = [output / 'drafts' / f'{pid}.json']
            sources += sorted((output / 'workers').glob(f'*/drafts/{pid}.json'))
            if not target.exists():
                for source in sources:
                    if source.exists():
                        shared.load_record(source, signature)
                        target.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(source, target)
                        break
        decoder, runtime = None, None
        for paper in papers:
            if paper['paper_id'] not in assigned or paper['paper_id'] in records:
                continue
            if time.monotonic() - started >= max_seconds - safety_seconds:
                print(f'GPU worker {worker_index}: budget reached.', flush=True)
                break
            if decoder is None:
                decoder, runtime = load_module('e2e_decoder', payload / 'decoder.py').load_generator(generation)
                runtime['validator_bugfix'] = span_fix.VERSION
            record = policy.annotate_fresh(shared, paper, instruction, generation, runtime, decoder, work, signature=signature)
            shared.save_record(output / 'records' / f'{paper["paper_id"]}.json', record, signature)
            print(f'{key} GPU{worker_index}: {paper["paper_id"]}; fallback={record["fallback_used"]}', flush=True)
        return

    export_results(output, queries, corpus, records, signature, key)
    shards = assign_workers(papers, records, workers, max_papers)
    write(output / 'assignments.json', dict(signature=signature, shards=shards))
    processes = []
    try:
        for index, shard in enumerate(shards):
            if not shard:
                continue
            command = [sys.executable, str(payload / 'pipeline.py'), '--payload', str(payload), '--model', key,
                       '--max-seconds', str(max_seconds), '--safety-seconds', str(safety_seconds),
                       '--max-papers', str(max_papers), '--workers', str(workers), '--worker-index', str(index)]
            env = dict(os.environ, CUDA_VISIBLE_DEVICES=str(index), PYTHONUNBUFFERED='1')
            print(f'Start GPU{index}: {len(shard)} assigned papers', flush=True)
            processes.append(subprocess.Popen(command, env=env))
        while any(p.poll() is None for p in processes):
            if any(p.poll() not in (None, 0) for p in processes):
                raise RuntimeError('A GPU worker failed; retaining completed records for resume')
            refresh()
            export_results(output, queries, corpus, records, signature, key)
            time.sleep(5)
        if any(p.returncode != 0 for p in processes):
            raise RuntimeError('GPU worker failed; see worker log')
    finally:
        for process in processes:
            if process.poll() is None:
                process.terminate()
        for process in processes:
            try:
                process.wait(timeout=30)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
        refresh()
        export_results(output, queries, corpus, records, signature, key)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--payload', type=Path, required=True)
    parser.add_argument('--model', required=True)
    parser.add_argument('--resume', type=Path)
    parser.add_argument('--max-seconds', type=int, default=18000)
    parser.add_argument('--safety-seconds', type=int, default=1800)
    parser.add_argument('--max-papers', type=int, default=100)
    parser.add_argument('--workers', type=int, choices=(1, 2), default=2)
    parser.add_argument('--worker-index', type=int)
    args = parser.parse_args()
    run(args.payload, args.model, Path('/kaggle/working/run_state'), args.resume,
        args.max_seconds, args.safety_seconds, args.max_papers, args.workers, args.worker_index)
