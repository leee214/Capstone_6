"""휴대폰 경로 원인 분류기 학습·검증용 고장 재생 파일을 만든다(RERECORD_TEST.md 1.3절).

규칙(녹음 전에 고정)
 - 고장 7종마다 학습 구간(녹음 번호 1~157)에서 15묶음, 검증 구간(158~191)에서 3묶음. 묶음 = 같은 상태 녹음 5개를
   번호 순으로 이어 붙인 15.6초(그대로 이어 붙임, 음량 정규화 없음). 묶음끼리 겹치지 않게 고르게 고른다.
 - 정상은 시연 설비 등록 녹음을 쓰므로 여기서 만들지 않는다. 시험 구간은 쓰지 않는다.

출력: <FG_DATA_SOUND>/demo_live/4_원인학습/<상태>_NN.wav, 5_원인검증/<상태>_NN.wav, manifest.json
"""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import features as F  # noqa: E402
from rerecord_playlist import write_wav, CLIPS_PER_ITEM  # noqa: E402
from run_experiments import block_split  # noqa: E402

OUT = F.DATA_ROOT / 'demo_live'
FAULTS = ['Bearing', 'Flywheel', 'LIV', 'LOV', 'NRV', 'Piston', 'Riderbelt']
N_TRAIN, N_VAL = 15, 3


def picks(idx, index, n):
    idx = idx[np.argsort(index[idx])]
    starts = np.linspace(0, len(idx) - CLIPS_PER_ITEM, n).round().astype(int)
    assert np.all(np.diff(starts) >= CLIPS_PER_ITEM), '묶음이 겹친다'
    return [idx[s:s + CLIPS_PER_ITEM] for s in starts]


def main():
    waves, labels, index = F.load_compressor()
    tr, va, _ = block_split(labels, index)
    items = []
    for folder, split, n in [('4_원인학습', tr, N_TRAIN), ('5_원인검증', va, N_VAL)]:
        (OUT / folder).mkdir(parents=True, exist_ok=True)
        for cls in FAULTS:
            for k, p in enumerate(picks(split[labels[split] == cls], index, n), 1):
                name = f'{cls}_{k:02d}.wav'
                write_wav(OUT / folder / name, np.concatenate([waves[i] for i in p]))
                items.append(dict(file=f'{folder}/{name}', state=cls, readings=[int(index[i]) for i in p],
                                  sha256=hashlib.sha256((OUT / folder / name).read_bytes()).hexdigest()))
    (OUT / 'fault_manifest.json').write_text(json.dumps(dict(rule=__doc__.split('출력')[0].strip(), items=items),
                                                        ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'학습 {len(FAULTS) * N_TRAIN}개, 검증 {len(FAULTS) * N_VAL}개 → {OUT}')


if __name__ == '__main__':
    main()
