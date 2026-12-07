"""Kaggle entry point. run_config is inserted by kaggle.ps1 Prepare/Push."""
import json
import os
from pathlib import Path
import subprocess
import sys
import zipfile


def locate_dataset(slug, folder, input_root=Path('/kaggle/input'), extract_root=Path('/tmp/e2e_datasets')):
    roots = [p for p in input_root.rglob(slug) if p.is_dir()]
    if len(roots) != 1:
        raise ValueError('Missing or ambiguous dataset: ' + slug)
    root = roots[0]

    def is_content(path):
        if folder == 'payload':
            return (all((path / name).is_file() for name in
                        ('pipeline.py', 'requirements.txt', 'queries.jsonl', 'papers.jsonl'))
                    and all((path / name).is_dir() for name in ('runtime', 'adapter', 'prompts')))
        if folder == 'run_state':
            return any((path / key / 'run.json').is_file()
                       for key in ('Qwen4B', 'Qwen8B', 'Qwen14B', 'Llama8B', 'Gemma9B'))
        raise ValueError('Unknown dataset content type: ' + folder)

    def find_content(base):
        # Uploaded directory ZIPs can be expanded without the outer folder.
        for candidate in (base / folder, base):
            if is_content(candidate):
                return candidate
        # Also handle an extra wrapper directory produced during extraction.
        marker = 'pipeline.py' if folder == 'payload' else 'run.json'
        candidates = {p.parent if folder == 'payload' else p.parent.parent
                      for p in base.rglob(marker)}
        matches = [p for p in candidates if is_content(p)]
        if len(matches) > 1:
            raise ValueError('Ambiguous dataset content: ' + str(base))
        return matches[0] if matches else None

    found = find_content(root)
    if found is not None:
        print(f'Dataset {slug}: {folder} located at {found}', flush=True)
        return found
    archive = root / (folder + '.zip')
    if not archive.is_file():
        listing = ', '.join(p.name for p in sorted(root.iterdir())[:25])
        raise ValueError(f'Missing dataset content {folder} under {root}; visible entries: {listing}')
    target = extract_root / slug / folder
    target.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as stream:
        for info in stream.infolist():
            if not (target / info.filename).resolve().is_relative_to(target.resolve()):
                raise ValueError('Unsafe dataset archive path')
        stream.extractall(target)
    found = find_content(target)
    if found is None:
        raise ValueError('Archive extracted but required content is missing: ' + str(archive))
    print(f'Dataset {slug}: extracted {folder} at {found}', flush=True)
    return found

# RUN_CONFIG is replaced in the staged copy only.
RUN_CONFIG = None


def main():
    config = RUN_CONFIG
    payload = locate_dataset(config['input_slug'], 'payload')
    subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', '-r', str(payload / 'requirements.txt')], check=True)
    os.environ['USE_TF'] = '0'
    os.environ['TOKENIZERS_PARALLELISM'] = 'false'
    os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
    workers = config.get('gpu_workers', 2)
    subprocess.run([sys.executable, '-c',
                    'import torch; assert torch.cuda.device_count() >= ' + str(workers) +
                    ', "Not enough visible CUDA GPUs for configured workers"'], check=True)
    # Gated Llama/Gemma: grant this kernel access to the HF_TOKEN Kaggle secret.
    try:
        from kaggle_secrets import UserSecretsClient
        token = UserSecretsClient().get_secret('HF_TOKEN')
        if token:
            os.environ['HF_TOKEN'] = token
    except Exception:
        print('HF_TOKEN secret unavailable; public models or cached credentials only.', flush=True)
    command = [sys.executable, str(payload / 'pipeline.py'), '--payload', str(payload), '--model', config['model'],
               '--max-seconds', str(config['session_seconds']), '--safety-seconds', str(config['safety_seconds']),
               '--max-papers', str(config['max_papers_per_session']), '--workers', str(workers)]
    if config['use_resume']:
        command += ['--resume', str(locate_dataset(config['resume_slug'], 'run_state'))]
    subprocess.run(command, check=True)


if __name__ == '__main__':
    main()
