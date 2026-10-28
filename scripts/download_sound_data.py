"""IIT 칸푸르 공기압축기 소리 데이터를 받고 검증한다.

MathWorks 공식 배포 AirCompressorDataset.zip (171,115,842 B)
라이선스: 저작권 고지 유지 + Verma et al. 2016 인용 조건으로 사용·재배포 허용
이미 받은 파일은 크기가 맞으면 건너뛴다. 결과는 data/sound/download-manifest.json.

사용법(기본 위치 <홈>/fg-data/sound):
  python scripts/download_sound_data.py [--dest 경로]
"""
import argparse
import hashlib
import json
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / 'data/sound/download-manifest.json'
HEADERS = {'User-Agent': 'Mozilla/5.0 (research download script)'}
COMPRESSOR_URL = 'https://www.mathworks.com/supportfiles/audio/AirCompressorDataset/AirCompressorDataset.zip'
COMPRESSOR_SIZE = 171115842


def sha256_of(path):
    digest = hashlib.sha256()
    with path.open('rb') as handle:
        while block := handle.read(8 * 1024 * 1024):
            digest.update(block)
    return digest.hexdigest()


def fetch(url, target, size=None, sha256=None):
    """임시 파일로 받은 뒤 크기·해시가 맞을 때만 이름을 바꾼다. 이미 맞는 파일이 있으면 건너뛴다."""
    if target.exists() and (size is None or target.stat().st_size == size) \
            and (sha256 is None or sha256_of(target) == sha256):
        return 'skipped'
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_suffix(target.suffix + '.part')
    for attempt in range(1, 7):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=120) as response, \
                    part.open('wb') as output:
                while block := response.read(8 * 1024 * 1024):
                    output.write(block)
            if size is not None and part.stat().st_size != size:
                raise IOError(f'size {part.stat().st_size} != {size}')
            if sha256 is not None and sha256_of(part) != sha256:
                raise IOError('sha256 mismatch')
            part.replace(target)
            time.sleep(1)  # 서버 부하를 줄이기 위한 간격
            return 'downloaded'
        except Exception as error:
            print(f'  retry {attempt}/6 {target.name}: {error}', flush=True)
            time.sleep(15 * attempt)
    raise SystemExit(f'failed: {target.name}')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--dest', default=str(Path.home() / 'fg-data' / 'sound'))
    args = parser.parse_args()
    dest = Path(args.dest)
    records = []

    target = dest / 'air-compressor/raw/AirCompressorDataset.zip'
    status = fetch(COMPRESSOR_URL, target, size=COMPRESSOR_SIZE)
    records.append(dict(dataset='air-compressor', name=target.name, bytes=target.stat().st_size,
                        sha256=sha256_of(target), status=status, source=COMPRESSOR_URL,
                        verified='size vs server Content-Length; sha256 recorded'))
    print(f'air-compressor {status}', flush=True)

    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps(dict(
        sources={'air-compressor': dict(url=COMPRESSOR_URL, license='redistribution and use permitted; '
                                        'retain copyright notice; cite Verma et al., IEEE Trans. Reliability 65(1) 2016')},
        files=len(records), bytes=sum(r['bytes'] for r in records), records=records), indent=2) + '\n',
        encoding='utf-8')
    print('all files verified', flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
