"""휴대폰 재녹음 시험용 재생 파일과 정답표를 만든다(공기압축기 시험 구간만 사용).

규칙(녹음 전에 고정)
 - 원본: 공기압축기 상태별 녹음 번호 마지막 15%(시험 구간, 상태당 34개). 학습·관리한계에 쓴 녹음은 쓰지 않는다.
 - 재생 파일 하나 = 같은 상태의 시험 녹음 5개(번호 순, 연속)를 이어 붙인 15.6초. 앱은 2초 예비 녹음 뒤 10초를
   녹음하므로, 재생을 먼저 시작하고 약 1초 뒤 녹음 버튼을 누르면 10초가 재생 파일 안에 들어간다.
 - 정상 6개(시험 정상 34개 중 앞 30개), 불량 7종 × 4개(시작 위치 0·9·18·27번째) = 34개.
 - 상태가 몰리지 않게 순서를 섞는다(시드 0). 원본 표본값은 바꾸지 않는다(음량 정규화 없음, 앱과 같음).
 - 00_sweep.wav: 스피커·휴대폰 주파수 특성 측정용 지수 스윕(50 Hz~7.9 kHz, 5초)을 3번 이어 15초.
   어느 10초 구간에도 스윕 한 주기가 통째로 들어가 모든 대역이 측정된다. 판정 대상이 아니다.

출력
 - <FG_DATA_SOUND>/rerecord/playlist/NN.wav, 00_sweep.wav, answer_key.csv, manifest.json (소리는 저장소 밖)
 - reports/b-sound/rerecord-answer-key.csv (정답표만 저장소에 둔다)
"""
import csv
import hashlib
import json
import sys
import wave
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import features as F  # noqa: E402
from run_experiments import block_split  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = F.DATA_ROOT / 'rerecord' / 'playlist'
KEY_COPY = ROOT / 'reports/b-sound/rerecord-answer-key.csv'
CLIPS_PER_ITEM = 5
NORMAL_STARTS = [0, 5, 10, 15, 20, 25]
FAULT_STARTS = [0, 9, 18, 27]
SEED = 0
SWEEP = dict(f0=50.0, f1=7900.0, seconds=5.0, repeats=3, dbfs=-12.0, fade_s=0.05)
NAMES = dict(Healthy='정상', Bearing='베어링 손상', Flywheel='플라이휠 이상', LIV='흡입 밸브 누설',
             LOV='토출 밸브 누설', NRV='역지 밸브 이상', Piston='피스톤 링 마모', Riderbelt='라이더 벨트 이상')


def write_wav(path, x):
    pcm = np.clip(np.round(x * 32768.0), -32768, 32767).astype('<i2')
    with wave.open(str(path), 'wb') as h:
        h.setnchannels(1)
        h.setsampwidth(2)
        h.setframerate(F.FS)
        h.writeframes(pcm.tobytes())


def sweep():
    """지수(로그) 스윕 한 주기(시작·끝 50 ms는 서서히 키우고 줄임)를 repeats번 이어 붙인다."""
    n = int(SWEEP['seconds'] * F.FS)
    t = np.arange(n) / F.FS
    k = np.log(SWEEP['f1'] / SWEEP['f0'])
    x = np.sin(2 * np.pi * SWEEP['f0'] * SWEEP['seconds'] / k * (np.exp(t / SWEEP['seconds'] * k) - 1))
    fade = int(SWEEP['fade_s'] * F.FS)
    ramp = np.linspace(0, 1, fade)
    x[:fade] *= ramp
    x[-fade:] *= ramp[::-1]
    return np.tile(x, SWEEP['repeats']) * 10 ** (SWEEP['dbfs'] / 20)


def main():
    waves, labels, index = F.load_compressor()
    _, _, te = block_split(labels, index)
    items = []
    for cls in sorted(np.unique(labels)):
        idx = te[labels[te] == cls]
        idx = idx[np.argsort(index[idx])]
        for s in (NORMAL_STARTS if cls == 'Healthy' else FAULT_STARTS):
            picks = idx[s:s + CLIPS_PER_ITEM]
            assert len(picks) == CLIPS_PER_ITEM
            items.append(dict(state=str(cls), picks=picks))
    order = np.random.default_rng(SEED).permutation(len(items))

    OUT.mkdir(parents=True, exist_ok=True)
    rows, manifest = [], dict(rule=__doc__.split('출력')[0].strip(), fs=F.FS, sweep=SWEEP, items=[])
    x = sweep()
    write_wav(OUT / '00_sweep.wav', x)
    manifest['items'].append(dict(item=0, file='00_sweep.wav', state='sweep', seconds=len(x) / F.FS,
                                  sha256=hashlib.sha256((OUT / '00_sweep.wav').read_bytes()).hexdigest()))
    for n, k in enumerate(order, start=1):
        it = items[k]
        name = f'{n:02d}.wav'
        x = np.concatenate([waves[i] for i in it['picks']])
        write_wav(OUT / name, x)
        readings = [int(index[i]) for i in it['picks']]
        rows.append(dict(item=n, file=name, state=it['state'], state_name=NAMES[it['state']],
                         kind='normal' if it['state'] == 'Healthy' else 'fault',
                         readings=' '.join(map(str, readings)), seconds=round(len(x) / F.FS, 3)))
        manifest['items'].append(dict(rows[-1], sha256=hashlib.sha256((OUT / name).read_bytes()).hexdigest()))
    for path in (OUT / 'answer_key.csv', KEY_COPY):
        with open(path, 'w', newline='', encoding='utf-8-sig') as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    (OUT / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding='utf-8')
    counts = {s: sum(r['state'] == s for r in rows) for s in NAMES}
    print('playlist', OUT, 'items', len(rows), counts)
    return 0


if __name__ == '__main__':
    sys.exit(main())
