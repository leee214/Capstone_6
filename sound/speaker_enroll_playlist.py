"""스피커 재녹음 시험·시연의 정상 기준 등록용 재생 파일을 만든다(공기압축기 학습 구간 정상만 사용).

규칙(녹음 전에 고정)
 - 원본: 공기압축기 정상 녹음 번호 앞 70%(학습 구간, 1~157). 검증·시험 구간은 쓰지 않는다.
 - 재생 파일 하나 = 학습 정상 녹음 5개(번호 순, 연속)를 이어 붙인 15.6초. rerecord_playlist.py의 시험 재생 파일과
   같은 방식(그대로 이어 붙임, 음량 정규화 없음)이라 녹음 경로·이음새 조건이 같다.
 - 시작 위치는 학습 정상 전체에 고르게 퍼지게 정한다(묶음끼리 겹치지 않음).
 - 기본(--n 12, enroll/): 운전 조건 추가용(앱 최소 10개 + 예비 2개).
 - 시연(--n 22 --dir enroll_demo): 새 설비 등록용(앱 최소 20개 + 예비 2개).
 - 앱에서 파일마다 재생을 먼저 시작하고 약 1초 뒤 녹음을 누른다(2초 예비 + 10초 녹음이 재생 안에 들어감).

출력: <FG_DATA_SOUND>/rerecord/<dir>/E01.wav~, manifest.json (소리는 저장소 밖)
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import features as F  # noqa: E402
from rerecord_playlist import write_wav, CLIPS_PER_ITEM  # noqa: E402
from run_experiments import block_split  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--n', type=int, default=12, help='재생 파일 수')
    ap.add_argument('--dir', default='enroll', help='<FG_DATA_SOUND>/rerecord 아래 폴더 이름')
    a = ap.parse_args()
    out = F.DATA_ROOT / 'rerecord' / a.dir
    waves, labels, index = F.load_compressor()
    tr, _, _ = block_split(labels, index)
    idx = tr[labels[tr] == 'Healthy']
    idx = idx[np.argsort(index[idx])]
    starts = np.linspace(0, len(idx) - CLIPS_PER_ITEM, a.n).round().astype(int)
    assert np.all(np.diff(starts) >= CLIPS_PER_ITEM), '묶음이 겹친다'
    out.mkdir(parents=True, exist_ok=True)
    manifest = dict(rule=__doc__.split('출력')[0].strip(), fs=F.FS, n_train_normal=len(idx), items=[])
    for n, s in enumerate(starts, start=1):
        picks = idx[s:s + CLIPS_PER_ITEM]
        name = f'E{n:02d}.wav'
        x = np.concatenate([waves[i] for i in picks])
        write_wav(out / name, x)
        manifest['items'].append(dict(file=name, state='Healthy', split='train',
                                      readings=[int(index[i]) for i in picks], seconds=round(len(x) / F.FS, 3),
                                      sha256=hashlib.sha256((out / name).read_bytes()).hexdigest()))
    (out / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'{out}: {a.n}개, 학습 정상 {len(idx)}개 중 녹음 번호',
          ', '.join(f"{m['readings'][0]}~{m['readings'][-1]}" for m in manifest['items']))


if __name__ == '__main__':
    main()
