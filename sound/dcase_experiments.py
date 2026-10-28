"""DCASE 2025 Task 2 팬·기어박스로 1단계(정상 소리만 쓰는 이상 탐지) 검증. 결과: reports/b-sound/dcase-results.json

데이터(기계마다 한 대, 정상·이상 모두 같은 기계): 기준 조건(source) 정상 990개, 새 조건(target) 정상 10개,
시험은 조건별 정상 50 + 이상 50. 팬은 섞인 공장 소음이, 기어박스는 운전 상태가 조건에 따라 다르다(속성 문자열로 확인).

실험(규칙은 결과를 보기 전에 고정)
 D1 기법 비교: 기준 조건 정상 990개 중 번호를 11로 나눈 나머지가 10인 90개(속성별로 고르게 퍼짐)로 관리한계
    (UCL = 99번째 백분위수)를 정하고, 나머지 900개로 정상 기준을 만든다. T² 관리도, PCA 복원 오차, 오토인코더, k-최근접 이웃(k=1), X̄-R 관리도를 조건별 AUC·pAUC(FPR≤0.1)와
    관리한계 기준 정상 오경보율·이상 검출률로 비교한다. X̄-R은 1초 구간 대역 에너지(부분군 n=5)이고 자체 관리한계 규칙을 쓴다.
 D2 새 조건 등록: 새 조건 정상 10개의 평균을 그 조건의 기준 중심으로 추가한다(공분산은 기준 조건 것을 공유).
    점수 = 등록된 조건 중심들까지의 T² 중 최솟값, UCL은 D1과 같은 방식(기준 조건 검증 녹음)으로 다시 정한다.
    등록 전(D1의 T²)과 조건별 오경보율·검출률·AUC를 비교한다.
"""
import json
import sys
import time
from pathlib import Path

import numpy as np
from sklearn.covariance import LedoitWolf
from sklearn.decomposition import PCA
from sklearn.metrics import roc_auc_score
from sklearn.neighbors import NearestNeighbors
from sklearn.preprocessing import StandardScaler

sys.path.insert(0, str(Path(__file__).resolve().parent))
import features as F  # noqa: E402
from run_experiments import frame_features, train_autoencoder, xbar_r  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'reports/b-sound/dcase-results.json'
MACHINES = ['fan', 'gearbox']
SEED = 0


def t2(z, center, precision):
    d = z - center
    return np.einsum('ij,jk,ik->i', d, precision, d)


def rule(score, ucl):
    return score > ucl


def summarize(score, flag, data, test):
    """조건별 AUC, pAUC(FPR≤0.1), 정상 오경보율, 이상 검출률."""
    out = {}
    for dom in ('source', 'target'):
        m = test & (data['domain'] == dom)
        y = (data['label'][m] == 'anomaly').astype(int)
        out[dom] = dict(auc=round(float(roc_auc_score(y, score[m])), 4),
                        pauc=round(float(roc_auc_score(y, score[m], max_fpr=0.1)), 4),
                        false_alarm=round(float(flag[m][y == 0].mean()), 4),
                        detection=round(float(flag[m][y == 1].mean()), 4))
    return out


def run(machine):
    data = F.load_dcase(machine)
    feats = np.array([F.clip_features(w) for w in data['waves']])
    src_train = np.where((data['split'] == 'train') & (data['domain'] == 'source'))[0]
    is_val = data['index'][src_train] % 11 == 10  # 번호가 속성별로 묶여 있어 고르게 뽑는다
    fit, val = src_train[~is_val], src_train[is_val]
    tgt_train = np.where((data['split'] == 'train') & (data['domain'] == 'target'))[0]
    test = data['split'] == 'test'

    scaler = StandardScaler().fit(feats[fit])
    z = scaler.transform(feats)
    scores = {}
    lw = LedoitWolf().fit(z[fit])
    scores['t2'] = t2(z, lw.location_, lw.precision_)
    pca = PCA(n_components=0.95, random_state=SEED).fit(z[fit])
    scores['pca'] = ((z - pca.inverse_transform(pca.transform(z))) ** 2).mean(1)
    scores['autoencoder'] = train_autoencoder(z[fit])(z)
    scores['knn_k1'] = NearestNeighbors(n_neighbors=1).fit(z[fit]).kneighbors(z)[0][:, 0]

    methods = {}
    for name, s in scores.items():
        ucl = float(np.percentile(s[val], 99))
        methods[name] = dict(ucl=ucl, **summarize(s, rule(s, ucl), data, test))
    frames = [frame_features(w, seg=1.0) for w in data['waves']]
    xr_score, xr_flag, _ = xbar_r([frames[i] for i in fit], frames)
    methods['xbar_r'] = summarize(xr_score, xr_flag, data, test)

    # D2 새 조건 등록: 기준 조건 중심 + 새 조건 중심(정상 10개 평균), 공분산 공유
    centers = [lw.location_, z[tgt_train].mean(0)]
    reg = np.min([t2(z, c, lw.precision_) for c in centers], axis=0)
    reg_ucl = float(np.percentile(reg[val], 99))
    registration = dict(before=methods['t2'], after=dict(ucl=reg_ucl, **summarize(reg, rule(reg, reg_ucl), data, test)))

    attrs = {dom: sorted(set(data['attr'][data['domain'] == dom])) for dom in ('source', 'target')}
    plot = {}
    for key, s, u in (('before', scores['t2'], methods['t2']['ucl']), ('after', reg, reg_ucl)):
        m = test & (data['domain'] == 'target')
        plot[key] = dict(score=s[m].tolist(), label=data['label'][m].tolist(), ucl=u)
    return dict(counts=dict(fit=len(fit), val=len(val), target_train=len(tgt_train),
                            test={f'{d}_{l}': int((test & (data['domain'] == d) & (data['label'] == l)).sum())
                                  for d in ('source', 'target') for l in ('normal', 'anomaly')}),
                attributes=attrs, methods=methods, registration=registration, _target_scores=plot)


def main():
    started = time.time()
    result = {m: run(m) for m in MACHINES}
    result['runtime_s'] = round(time.time() - started, 1)
    OUT.write_text(json.dumps(result, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    for m in MACHINES:
        r = result[m]
        print(m, r['counts'], 'attrs', {k: v[:6] for k, v in r['attributes'].items()})
        for name, v in r['methods'].items():
            print(f'  {name:12s} src AUC {v["source"]["auc"]:.3f} FA {v["source"]["false_alarm"]:.2f} DET {v["source"]["detection"]:.2f}'
                  f' | tgt AUC {v["target"]["auc"]:.3f} FA {v["target"]["false_alarm"]:.2f} DET {v["target"]["detection"]:.2f}')
        a = r['registration']['after']
        print(f'  registered   src AUC {a["source"]["auc"]:.3f} FA {a["source"]["false_alarm"]:.2f} DET {a["source"]["detection"]:.2f}'
              f' | tgt AUC {a["target"]["auc"]:.3f} FA {a["target"]["false_alarm"]:.2f} DET {a["target"]["detection"]:.2f}')
    print('runtime', result['runtime_s'])
    return 0


if __name__ == '__main__':
    sys.exit(main())
