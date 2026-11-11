"""1단계 엔진(특징 × 탐지기) 선택과 새 운전 조건 등록 검증. 결과: reports/b-sound/dcase-engine.json

규칙(결과를 보기 전에 고정)
 - 후보: (A) 녹음 단위 특징(로그 멜 64대역 평균·표준편차 + RMS, 129차원) + T²
         (B) 같은 특징 + k-최근접 이웃(k=1)
         (C) 프레임 특징(로그 멜 64대역 연속 5프레임, 320차원) + 프레임별 T²의 녹음 평균
 - 기준 조건: 정상 990개 중 번호 % 11 == 10인 90개로 UCL(99번째 백분위수), 나머지 900개로 정상 기준.
 - 새 조건 등록: 점검 때 운전 조건을 기록하므로 조건별 기준을 쓴다. 새 조건 정상 10개로
     T²: 중심 = 10개 평균(공분산은 기준 조건 것을 공유), kNN: 기준 조건 900개 + 새 조건 10개를 기억,
     UCL = 10개 각각을 나머지 9개(또는 나머지 기억)로 평가한 점수의 최댓값.
   등록 전(기준 조건 기준·UCL 그대로)과 비교한다.
 - 선택: 팬에서 (기준 조건 AUC + 등록 후 새 조건 AUC) / 2가 가장 높은 후보. 기어박스는 선택에 쓰지 않고 확인에만 쓴다.
 - 불확실성: 각 기계에서 후보끼리 선택 점수 차이의 95% 구간을 시험 녹음 부트스트랩(조건·정상/이상별 복원 추출,
   2,000회, 시드 0, 같은 표본을 모든 후보에 공통 적용)으로 구한다.
"""
import json
import sys
import time
from pathlib import Path

import numpy as np
from sklearn.covariance import LedoitWolf
from sklearn.metrics import roc_auc_score
from sklearn.neighbors import NearestNeighbors
from sklearn.preprocessing import StandardScaler

sys.path.insert(0, str(Path(__file__).resolve().parent))
import features as F  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'reports/b-sound/dcase-engine.json'
CONTEXT = 5
N_BOOT = 2000


def frames_of(x):
    """로그 멜(64 × T)을 연속 5프레임씩 이어 붙인 (T−4) × 320 행렬."""
    m = F.log_mel(x).T
    return np.concatenate([m[i:len(m) - CONTEXT + 1 + i] for i in range(CONTEXT)], axis=1)


def quad(d, precision):
    return np.einsum('ij,jk,ik->i', d, precision, d)


def metrics(score, flag, y):
    return dict(auc=round(float(roc_auc_score(y, score)), 4), pauc=round(float(roc_auc_score(y, score, max_fpr=0.1)), 4),
                false_alarm=round(float(flag[y == 0].mean()), 4), detection=round(float(flag[y == 1].mean()), 4))


def evaluate(data, fit, val, tgt, test, src_score, tgt_score, ucl_s, ucl_t_reg):
    """기준 조건 시험: 기준 점수·UCL. 새 조건 시험: 등록 전(기준 점수·기준 UCL)과 등록 후(조건 점수·조건 UCL)."""
    out = {}
    for dom in ('source', 'target'):
        m = test & (data['domain'] == dom)
        y = (data['label'][m] == 'anomaly').astype(int)
        if dom == 'source':
            out['source'] = metrics(src_score[m], src_score[m] > ucl_s, y)
        else:
            out['target_before'] = metrics(src_score[m], src_score[m] > ucl_s, y)
            out['target_registered'] = metrics(tgt_score[m], tgt_score[m] > ucl_t_reg, y)
    return out


def run(machine):
    data = F.load_dcase(machine)
    src = np.where((data['split'] == 'train') & (data['domain'] == 'source'))[0]
    is_val = data['index'][src] % 11 == 10
    fit, val = src[~is_val], src[is_val]
    tgt = np.where((data['split'] == 'train') & (data['domain'] == 'target'))[0]
    test = data['split'] == 'test'
    result, scores = {}, {}

    # (A)(B) 녹음 단위 특징
    clip = np.array([F.clip_features(w) for w in data['waves']])
    z = StandardScaler().fit(clip[fit]).transform(clip)
    lw = LedoitWolf().fit(z[fit])
    s_src = quad(z - lw.location_, lw.precision_)
    c_t = z[tgt].mean(0)
    s_tgt = quad(z - c_t, lw.precision_)
    loo = [quad((z[[i]] - z[[j for j in tgt if j != i]].mean(0)), lw.precision_)[0] for i in tgt]
    result['A_clip_t2'] = evaluate(data, fit, val, tgt, test, s_src, s_tgt, np.percentile(s_src[val], 99), max(loo))
    scores['A_clip_t2'] = (s_src, s_tgt)

    nn_src = NearestNeighbors(n_neighbors=1).fit(z[fit])
    k_src = nn_src.kneighbors(z)[0][:, 0]
    memory = np.concatenate([fit, tgt])
    nn_reg = NearestNeighbors(n_neighbors=2).fit(z[memory])
    dist, idx = nn_reg.kneighbors(z)
    self_hit = memory[idx[:, 0]] == np.arange(len(z))  # 기억에 들어 있는 녹음은 자기 자신을 건너뛴다
    k_reg = np.where(self_hit, dist[:, 1], dist[:, 0])
    result['B_clip_knn'] = evaluate(data, fit, val, tgt, test, k_src, k_reg,
                                    np.percentile(k_src[val], 99), k_reg[tgt].max())
    scores['B_clip_knn'] = (k_src, k_reg)

    # (C) 프레임 특징 + 프레임별 T²
    frames = [frames_of(w) for w in data['waves']]
    sample = np.concatenate([frames[i][::4] for i in fit])
    scaler = StandardScaler().fit(sample)
    lwf = LedoitWolf().fit(scaler.transform(sample))
    zf = [scaler.transform(f) for f in frames]
    f_src = np.array([quad(f - lwf.location_, lwf.precision_).mean() for f in zf])
    tgt_mean = lambda ids: np.concatenate([zf[i] for i in ids]).mean(0)
    c_tf = tgt_mean(tgt)
    f_tgt = np.array([quad(f - c_tf, lwf.precision_).mean() for f in zf])
    loo_f = [quad(zf[i] - tgt_mean([j for j in tgt if j != i]), lwf.precision_).mean() for i in tgt]
    result['C_frame_t2'] = evaluate(data, fit, val, tgt, test, f_src, f_tgt, np.percentile(f_src[val], 99), max(loo_f))
    scores['C_frame_t2'] = (f_src, f_tgt)
    result['bootstrap'] = bootstrap(data, test, scores)
    return result


def bootstrap(data, test, scores):
    """선택 점수 (기준 AUC + 등록 후 새 조건 AUC) / 2의 후보 간 차이와 95% 구간."""
    rng = np.random.default_rng(0)
    groups = {}
    for dom in ('source', 'target'):
        m = np.where(test & (data['domain'] == dom))[0]
        y = (data['label'][m] == 'anomaly').astype(int)
        groups[dom] = (m, y, [np.where(y == c)[0] for c in (0, 1)])

    def rule_score(name, picks):
        s_src, s_tgt = scores[name]
        aucs = []
        for dom, score in (('source', s_src), ('target', s_tgt)):
            m, y, _ = groups[dom]
            i = picks[dom]
            aucs.append(roc_auc_score(y[i], score[m][i]))
        return (aucs[0] + aucs[1]) / 2

    names = list(scores)
    full = {dom: np.arange(len(groups[dom][0])) for dom in groups}
    point = {n: rule_score(n, full) for n in names}
    boots = {n: [] for n in names}
    for _ in range(N_BOOT):
        picks = {dom: np.concatenate([rng.choice(c, len(c)) for c in groups[dom][2]]) for dom in groups}
        for n in names:
            boots[n].append(rule_score(n, picks))
    boots = {n: np.array(v) for n, v in boots.items()}
    out = {'rule_score': {n: round(float(v), 4) for n, v in point.items()}, 'diff_ci95': {}}
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            d = boots[b] - boots[a]
            out['diff_ci95'][f'{b}-{a}'] = dict(diff=round(float(point[b] - point[a]), 4),
                                               lo=round(float(np.percentile(d, 2.5)), 4),
                                               hi=round(float(np.percentile(d, 97.5)), 4))
    return out


def main():
    started = time.time()
    out = {m: run(m) for m in ('fan', 'gearbox')}
    cands = [k for k in out['fan'] if k != 'bootstrap']
    choice = max(cands, key=lambda k: (out['fan'][k]['source']['auc'] + out['fan'][k]['target_registered']['auc']) / 2)
    out['selection'] = dict(rule='fan: mean of source AUC and registered target AUC', selected=choice)
    out['runtime_s'] = round(time.time() - started, 1)
    OUT.write_text(json.dumps(out, indent=2) + '\n', encoding='utf-8')
    for m in ('fan', 'gearbox'):
        print(m)
        for k, v in out[m].items():
            if k == 'bootstrap':
                print('  bootstrap', v)
                continue
            print(f'  {k:12s} ' + ' | '.join(f'{d}: AUC {v[d]["auc"]:.3f} FA {v[d]["false_alarm"]:.2f} DET {v[d]["detection"]:.2f}'
                                              for d in ('source', 'target_before', 'target_registered')))
    print('selected', choice, 'runtime', out['runtime_s'])
    return 0


if __name__ == '__main__':
    sys.exit(main())
