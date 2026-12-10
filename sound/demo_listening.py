"""시연용 음원: 사람도 구분되는 고장(역지 밸브) vs 사람은 헷갈리는 고장(베어링), 그리고 사람 블라인드 청취 시험 세트.

규칙(실행 전에 고정)
 - 원본: 공기압축기 시험 구간(상태별 녹음 번호 192~225)만. 학습·관리한계에 쓴 녹음은 쓰지 않는다.
 - 고장 고르기: 시험 구간에서 정상 평균과의 스펙트럼 차이(Welch, 200 Hz~4 kHz, dB RMS)의 중앙값이
   가장 큰 고장 = '쉬운 음원', 가장 작은 고장 = '어려운 음원'(engine 검출률 100%인 고장 중에서).
 - 시연 재생 파일(10초): 같은 상태 시험 녹음 4개를 30 ms 겹쳐 이어 붙임(이음 소리 없음). 원래 음량 그대로.
   쉬운 음원은 스펙트럼 차이가 중앙값에 가장 가까운 녹음부터, 어려운 음원은 차이가 가장 작은 녹음부터 고른다(그렇게 골랐다고 밝힌다).
 - 청취 시험: 조건마다 정상 5개 + 고장 5개(시연 파일에 쓰지 않은 녹음), 순서 섞음(시드 0), A 가중 음량을 정상 평균에 맞춤
   (크기 차이만으로 맞히지 않도록). 들려줄 기준 소리(정상 1개·고장 1개)는 따로 준다.
 - 시스템 정답: 같은 녹음(음량 맞추기 전 원본)을 앱 엔진(T² + 랜덤 포레스트, 앱 assets 기준 파일)으로 판정.
출력
 - <FG_DATA_SOUND>/demo_listening/  재생 파일·청취 시험 파일(소리는 저장소 밖)
 - reports/b-sound/demo_listening.json  고른 근거, 파일별 정답, 시스템 판정
 - docs/DEMO_LISTENING_SHEET.md  청취 시험 답안지(정답 없음)
"""
import json
import sys
import wave
from pathlib import Path

import numpy as np
from scipy.signal import welch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import features as F  # noqa: E402
from rerecord_compare import AppEngine  # noqa: E402
from run_experiments import block_split  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = F.DATA_ROOT / 'demo_listening'
FS = F.FS
NAMES = dict(Healthy='정상', Bearing='베어링 손상', Flywheel='플라이휠 이상', LIV='흡입 밸브 누설', LOV='토출 밸브 누설',
             NRV='역지 밸브 이상', Piston='피스톤 링 마모', Riderbelt='라이더 벨트 이상')


def a_weight(f):
    f2 = np.maximum(f, 1.0) ** 2
    ra = (12194 ** 2 * f2 ** 2) / ((f2 + 20.6 ** 2) * np.sqrt((f2 + 107.7 ** 2) * (f2 + 737.9 ** 2)) * (f2 + 12194 ** 2))
    return (ra / ra.max()) ** 2


def psd(x):
    return welch(x, fs=FS, nperseg=1024)


def a_level(x):
    f, p = psd(x)
    return 10 * np.log10((p * a_weight(f)).sum() + 1e-20)


def write(path, x):
    pcm = np.clip(np.round(x * 32768), -32768, 32767).astype('<i2')
    with wave.open(str(path), 'wb') as h:
        h.setnchannels(1); h.setsampwidth(2); h.setframerate(FS); h.writeframes(pcm.tobytes())


def chain(clips, fade=0.03):
    n = int(fade * FS)
    out = clips[0].astype(np.float64)
    ramp = np.linspace(0, 1, n)
    for c in clips[1:]:
        c = c.astype(np.float64)
        out = np.concatenate([out[:-n], out[-n:] * (1 - ramp) + c[:n] * ramp, c[n:]])
    return out


def main():
    waves, labels, index = F.load_compressor()
    _, _, te = block_split(labels, index)
    eng = AppEngine()
    byst = {st: te[labels[te] == st][np.argsort(index[te[labels[te] == st]])] for st in np.unique(labels)}
    f, _ = psd(waves[0])
    band = (f >= 200) & (f <= 4000)
    mean_n = 10 * np.log10(np.mean([psd(waves[i])[1][band] for i in byst['Healthy']], axis=0))

    def sdist(i):
        return float(np.sqrt(np.mean((10 * np.log10(psd(waves[i])[1][band]) - mean_n) ** 2)))

    stats = {}
    for st, ids in byst.items():
        if st == 'Healthy':
            continue
        d = np.array([sdist(i) for i in ids])
        det = np.mean([eng.judge(waves[i].astype(float))['anomaly'] for i in ids])
        stats[st] = dict(median_spec_db=round(float(np.median(d)), 2), detection=float(det))
    cand = {k: v for k, v in stats.items() if v['detection'] == 1.0}
    easy = max(cand, key=lambda k: cand[k]['median_spec_db'])
    hard = min(cand, key=lambda k: cand[k]['median_spec_db'])
    OUT.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(0)
    ref_level = np.mean([a_level(waves[i]) for i in byst['Healthy']])
    result = dict(rule=__doc__.split('출력')[0].strip(), per_fault=stats, easy=easy, hard=hard, conditions={})

    used = set()
    # 정상 시연 파일: 정상 시험 녹음 앞 4개
    normal_play = list(byst['Healthy'][:4])
    write(OUT / 'play_0_normal.wav', chain([waves[i] for i in normal_play]))
    used |= set(normal_play)
    for tag, st in (('easy', easy), ('hard', hard)):
        ids = byst[st]
        d = np.array([sdist(i) for i in ids])
        order = np.argsort(np.abs(d - np.median(d))) if tag == 'easy' else np.argsort(d)
        play = [ids[k] for k in order[:4]]
        write(OUT / f'play_{1 if tag == "easy" else 2}_{tag}_{st}.wav', chain([waves[i] for i in play]))
        rest = [i for i in ids if i not in play]
        # 청취 시험: 기준 소리 + 정상 5 + 고장 5
        n_pool = [i for i in byst['Healthy'] if i not in used]
        ref_n, ref_f = n_pool[0], rest[0]
        normals = n_pool[1 + (0 if tag == 'easy' else 5): 6 + (0 if tag == 'easy' else 5)]
        faults = rest[1:6]
        items = [(i, 'Healthy') for i in normals] + [(i, st) for i in faults]
        perm = rng.permutation(len(items))
        rows = []
        folder = OUT / f'test_{tag}'
        folder.mkdir(exist_ok=True)
        for name, i in (('기준_정상.wav', ref_n), (f'기준_고장.wav', ref_f)):
            write(folder / name, waves[i].astype(np.float64) * 10 ** ((ref_level - a_level(waves[i])) / 20))
        for k, p in enumerate(perm, start=1):
            i, truth = items[p]
            x = waves[i].astype(np.float64)
            write(folder / f'{k:02d}.wav', x * 10 ** ((ref_level - a_level(x)) / 20))
            j = eng.judge(x)
            rows.append(dict(file=f'{k:02d}.wav', reading=int(index[i]), truth='정상' if truth == 'Healthy' else '고장',
                             spec_diff_db=round(sdist(i), 2), system=('고장' if j['anomaly'] else '정상'),
                             system_t2=round(j['t2'], 1), system_cause=NAMES[j['cause']]))
        acc = np.mean([r['truth'] == r['system'] for r in rows])
        result['conditions'][tag] = dict(fault=st, fault_name=NAMES[st], play_readings=[int(index[i]) for i in play],
                                         play_spec_db=[round(sdist(i), 2) for i in play], system_accuracy=float(acc), items=rows)
    (ROOT / 'reports/b-sound/demo_listening.json').write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding='utf-8')
    sheet = ['# 소리 듣고 맞히기(블라인드 청취 시험) 답안지', '',
             '먼저 `기준_정상.wav`와 `기준_고장.wav`를 들은 뒤, 01~10번을 듣고 정상인지 고장인지 적는다. 음량은 모두 맞춰 두었다(크기만으로는 맞힐 수 없음). 다시 들어도 된다.', '',
             '이름: ________', '']
    for tag, title in (('easy', '시험 A (test_easy 폴더)'), ('hard', '시험 B (test_hard 폴더)')):
        sheet += [f'## {title}', '', '| 번호 | 정상 / 고장 |', '|---|---|'] + [f'| {k:02d} |  |' for k in range(1, 11)] + ['']
    (ROOT / 'docs/DEMO_LISTENING_SHEET.md').write_text('\n'.join(sheet), encoding='utf-8')
    print('easy', easy, stats[easy], 'hard', hard, stats[hard])
    for tag in ('easy', 'hard'):
        c = result['conditions'][tag]
        print(tag, c['fault_name'], 'play', c['play_readings'], c['play_spec_db'], 'system acc', c['system_accuracy'])


if __name__ == '__main__':
    main()
