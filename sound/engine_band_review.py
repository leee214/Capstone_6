"""공기압축기 엔진 특징 후보의 녹음 조건 강건성 검토(학습·검증 녹음만 사용). 결과: reports/b-sound/engine-band-review.json

규칙(실행 전에 고정, 2026-11-09)
 - 데이터: 공기압축기 구간 분할의 학습(앞 70%)과 검증(다음 15%)만. 시험 구간(마지막 15%)은 읽지 않는다.
 - 후보(단순한 순서):
   A 현재: 64개 멜 대역 로그 멜(바닥 1e-10)의 시간 평균·표준편차 + 로그 RMS (129차원)
   B 대역 제한: 학습 정상 녹음의 대역별 평균 로그 멜이 −20 이상인 대역만 사용 (+ 로그 RMS)
   C B + 로그 바닥: log(멜 파워 + 바닥). 바닥 = −80 dBFS 백색 잡음의 대역별 평균 멜 파워
   D C + 음량 정규화: 녹음마다 로그 멜에서 (사용 대역·전 프레임) 평균을 빼고 로그 RMS를 뺌(모양만)
 - 정상 기준: 학습 정상으로 표준화·Ledoit-Wolf, UCL = 깨끗한 검증 정상 T²의 99번째 백분위수(앱과 같음).
   원인 분류: 학습 구간 8개 상태로 랜덤 포레스트(300그루, random_state 0)를 학습해 검증 구간으로 평가.
 - 녹음 조건 변화(검증 녹음에 적용): 백색 잡음 −80·−70·−60 dBFS 더하기(시드 0), 음량 −6·+6 dB, 200 Hz 고역 통과(2차).
 - 지표: 검증 정상 오경보율, 검증 불량 검출률, 깨끗한 검증 AUC(정상 vs 불량 T²), 원인 정확도.
   깨끗한 검증 정상 오경보는 UCL을 같은 녹음으로 정했으므로 약 1%가 된다(참고용).
 - 채택 조건: (R1) 깨끗한 검증 AUC ≥ 0.99, 원인 정확도 ≥ 0.98.
              (R2) 잡음 −70 dBFS, 음량 ±6 dB, 200 Hz 고역 통과 각각에서 정상 오경보 ≤ 10%, 불량 검출 ≥ 90%.
   A→D 순서로 R1·R2를 모두 만족하는 첫 후보를 고른다. 없으면 R1을 만족하는 후보 중 R2 조건을 가장 많이
   만족하는 후보(같으면 단순한 것)를 고르고, 재녹음 시험에서 성능 유지를 기대할 수 없다고 기록한다.
"""
import json
import sys
import time
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfilt, stft
from sklearn.covariance import LedoitWolf
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import roc_auc_score
from sklearn.preprocessing import StandardScaler

sys.path.insert(0, str(Path(__file__).resolve().parent))
import features as F  # noqa: E402
from run_experiments import SEED, block_split  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'reports/b-sound/engine-band-review.json'
BAND_MIN_LOGMEL = -20.0
FLOOR_DBFS = -80.0
CONDITIONS = ['clean', 'noise-80', 'noise-70', 'noise-60', 'gain-6', 'gain+6', 'highpass200']
R2_CONDITIONS = ['noise-70', 'gain-6', 'gain+6', 'highpass200']
MAX_FA, MIN_DET, MIN_AUC, MIN_ACC = 0.10, 0.90, 0.99, 0.98


def mel_power(x):
    _, _, z = stft(x, fs=F.FS, nperseg=F.N_FFT, noverlap=F.N_FFT - F.HOP, window='hann', boundary=None)
    return F.MEL @ (np.abs(z) ** 2)


def perturb(x, cond, rng):
    if cond == 'clean':
        return x
    if cond.startswith('noise'):
        return x + rng.standard_normal(len(x)) * 10 ** (float(cond[5:]) / 20)
    if cond.startswith('gain'):
        return x * 10 ** (float(cond[4:]) / 20)
    sos = butter(2, 200, btype='high', fs=F.FS, output='sos')
    return sosfilt(sos, x)


def features(p, x, cand, keep, floor):
    rms = [np.log(np.sqrt(np.mean(x ** 2)) + 1e-10)]
    if cand == 'A':
        m = np.log(p + 1e-10)
        return np.concatenate([m.mean(1), m.std(1), rms])
    if cand == 'B':
        m = np.log(p[keep] + 1e-10)
        return np.concatenate([m.mean(1), m.std(1), rms])
    m = np.log(p[keep] + floor[keep, None])
    if cand == 'C':
        return np.concatenate([m.mean(1), m.std(1), rms])
    m = m - m.mean()
    return np.concatenate([m.mean(1), m.std(1)])


def main():
    started = time.time()
    waves, labels, index = F.load_compressor()
    tr, va, _ = block_split(labels, index)
    ntr, nva = tr[labels[tr] == 'Healthy'], va[labels[va] == 'Healthy']
    fva = va[labels[va] != 'Healthy']

    mean_logmel = np.mean([np.log(mel_power(waves[i]) + 1e-10).mean(1) for i in ntr], axis=0)
    keep = np.where(mean_logmel >= BAND_MIN_LOGMEL)[0]
    centers = F.mel_to_hz(np.linspace(F.hz_to_mel(0), F.hz_to_mel(F.FS / 2), F.N_MELS + 2))[1:-1]
    noise = np.random.default_rng(SEED).standard_normal(F.FS * 60) * 10 ** (FLOOR_DBFS / 20)
    floor = mel_power(noise).mean(1)

    cands = ['A', 'B', 'C', 'D']
    train_feats = {c: np.array([features(mel_power(waves[i]), waves[i], c, keep, floor) for i in tr]) for c in cands}
    val_feats = {}
    for cond in CONDITIONS:
        rng = np.random.default_rng(SEED)
        xs = [perturb(waves[i].astype(np.float64), cond, rng) for i in va]
        ps = [mel_power(x) for x in xs]
        val_feats[cond] = {c: np.array([features(p, x, c, keep, floor) for p, x in zip(ps, xs)]) for c in cands}

    is_n = np.array([labels[i] == 'Healthy' for i in va])
    result = dict(rule=__doc__.split('"""')[0].strip(), kept_bands=int(len(keep)),
                  kept_upper_hz=round(float(centers[keep].max()), 0), floor_dbfs=FLOOR_DBFS, candidates={})
    for c in cands:
        ntr_rows = np.array([k for k, i in enumerate(tr) if labels[i] == 'Healthy'])
        sc = StandardScaler().fit(train_feats[c][ntr_rows])
        lw = LedoitWolf().fit(sc.transform(train_feats[c][ntr_rows]))
        t2 = lambda X: lw.mahalanobis(sc.transform(X))
        clean_t2 = t2(val_feats['clean'][c])
        ucl = float(np.percentile(clean_t2[is_n], 99))
        rf = RandomForestClassifier(n_estimators=300, random_state=SEED, n_jobs=-1).fit(train_feats[c], labels[tr])
        rows = {}
        for cond in CONDITIONS:
            s = t2(val_feats[cond][c])
            pred = rf.predict(val_feats[cond][c])
            rows[cond] = dict(false_alarm=round(float((s[is_n] > ucl).mean()), 4),
                              detection=round(float((s[~is_n] > ucl).mean()), 4),
                              auc=round(float(roc_auc_score(~is_n, s)), 4),
                              cause_acc=round(float((pred == labels[va]).mean()), 4),
                              median_normal_t2=round(float(np.median(s[is_n])), 1))
        r1 = rows['clean']['auc'] >= MIN_AUC and rows['clean']['cause_acc'] >= MIN_ACC
        r2 = {cond: rows[cond]['false_alarm'] <= MAX_FA and rows[cond]['detection'] >= MIN_DET for cond in R2_CONDITIONS}
        result['candidates'][c] = dict(dim=int(train_feats[c].shape[1]), ucl=round(ucl, 2), R1=r1, R2=r2,
                                       R2_passed=int(sum(r2.values())), conditions=rows)
    full = [c for c in cands if result['candidates'][c]['R1'] and all(result['candidates'][c]['R2'].values())]
    if full:
        sel, note = full[0], 'R1·R2 모두 만족'
    else:
        ok = [c for c in cands if result['candidates'][c]['R1']]
        sel = max(ok, key=lambda c: (result['candidates'][c]['R2_passed'], -cands.index(c))) if ok else None
        note = 'R1·R2를 모두 만족하는 후보 없음: 재녹음 시험에서 성능 유지를 기대할 수 없음'
    result['selection'] = dict(selected=sel, note=note)
    result['runtime_s'] = round(time.time() - started, 1)
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    print('kept bands', len(keep), 'up to', result['kept_upper_hz'], 'Hz')
    for c in cands:
        v = result['candidates'][c]
        print(f'{c} dim {v["dim"]} R1 {v["R1"]} R2 {v["R2"]}')
        for cond, m in v['conditions'].items():
            print(f'   {cond:12s} FA {m["false_alarm"]:.3f} DET {m["detection"]:.3f} AUC {m["auc"]:.3f} '
                  f'cause {m["cause_acc"]:.3f} normalT2 {m["median_normal_t2"]}')
    print('selected', sel, '-', note, 'runtime', result['runtime_s'])
    return 0


if __name__ == '__main__':
    sys.exit(main())
