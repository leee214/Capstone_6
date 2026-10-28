"""DCASE 2025 Challenge Task 2 개발 데이터 중 팬·기어박스를 받고 검증한다.

출처: Zenodo 10.5281/zenodo.15097779 (CC BY-NC-SA 4.0, 비상업 연구용)
  dev_fan.zip      355,989,145 B
  dev_gearbox.zip  336,590,832 B
Zenodo API가 제공하는 MD5와 대조하고, 맞을 때만 저장한다. 결과는 data/sound/dcase2025-manifest.json.

사용법(기본 위치 <홈>/fg-data/sound):
  python scripts/download_dcase2025.py [--dest 경로]
"""
import argparse
import hashlib
import json
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / 'data/sound/dcase2025-manifest.json'
RECORD = 'https://zenodo.org/api/records/15097779'
WANTED = ['dev_fan.zip', 'dev_gearbox.zip']


def md5_of(path):
    digest = hashlib.md5()
    with path.open('rb') as handle:
        while block := handle.read(8 * 1024 * 1024):
            digest.update(block)
    return digest.hexdigest()


def fetch(url, target, size, md5):
    """임시 파일로 받은 뒤 크기·MD5가 맞을 때만 이름을 바꾼다. 이미 맞는 파일이 있으면 건너뛴다."""
    if target.exists() and target.stat().st_size == size and md5_of(target) == md5:
        return 'skipped'
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_suffix(target.suffix + '.part')
    for attempt in range(1, 7):
        try:
            with urllib.request.urlopen(url, timeout=120) as response, part.open('wb') as output:
                while block := response.read(8 * 1024 * 1024):
                    output.write(block)
            if part.stat().st_size != size:
                raise IOError(f'size {part.stat().st_size} != {size}')
            if md5_of(part) != md5:
                raise IOError('md5 mismatch')
            part.replace(target)
            return 'downloaded'
        except Exception as error:
            print(f'  retry {attempt}/6 {target.name}: {error}', flush=True)
            time.sleep(15 * attempt)
    raise SystemExit(f'failed: {target.name}')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--dest', default=str(Path.home() / 'fg-data' / 'sound'))
    args = parser.parse_args()
    request = urllib.request.Request(RECORD, headers={'Accept': 'application/json'})
    with urllib.request.urlopen(request, timeout=60) as response:
        record = json.load(response)
    files = {f['key']: f for f in record['files']}
    records = []
    for name in WANTED:
        item = files[name]
        md5 = item['checksum'].split(':', 1)[1]
        target = Path(args.dest) / 'dcase2025-task2/raw' / name
        status = fetch(item['links']['self'], target, item['size'], md5)
        records.append(dict(name=name, bytes=item['size'], md5=md5, status=status, verified='size + md5 vs Zenodo'))
        print(f'{name} {status}', flush=True)
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps(dict(
        source=dict(doi=record['doi'], title=record['metadata']['title'],
                    license=record['metadata']['license']['id']),
        files=len(records), bytes=sum(r['bytes'] for r in records), records=records), indent=2) + '\n',
        encoding='utf-8')
    print('all files verified', flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
