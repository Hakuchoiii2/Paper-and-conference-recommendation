"""Kaggle entry point. run_config is inserted by kaggle.ps1 Prepare/Push."""
import json
import os
from pathlib import Path
import subprocess
import sys
import zipfile


def locate_dataset(slug, folder):
    roots = [p for p in Path('/kaggle/input').rglob(slug) if p.is_dir()]
    if len(roots) != 1:
        raise ValueError('Missing or ambiguous dataset: ' + slug)
    root = roots[0]
    if (root / folder).is_dir():
        return root / folder
    archive = root / (folder + '.zip')
    if not archive.is_file():
        raise ValueError('Missing dataset folder/archive: ' + folder)
    target = Path('/tmp/e2e_datasets') / slug / folder
    target.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as stream:
        for info in stream.infolist():
            if not (target / info.filename).resolve().is_relative_to(target.resolve()):
                raise ValueError('Unsafe dataset archive path')
        stream.extractall(target)
    # Kaggle directory archives may include the enclosing directory.
    return target / folder if (target / folder).is_dir() else target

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
