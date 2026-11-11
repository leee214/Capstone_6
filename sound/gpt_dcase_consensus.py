"""DCASE 재실험. 정상 기준 네 종류가 모두 벗어났을 때 경보를 준다.

기준 정상 적합 900개와 새 조건 정상 10개를 하나의 참조군으로 쓴다.
코사인 1-NN, 국소밀도 보정, 축소 마할라노비스, PCA 잔차를 비교한다.
주 후보는 정상 검증 점수로 표준화한 네 점수의 최솟값이다. 기준 정상
90개 및 새 조건 정상 10개 LOO에서 고정 p95 한계로 판정한다.
"""
import argparse
import json
import time

import numpy as np
from scipy.spatial.distance import cdist
from sklearn.covariance import LedoitWolf
from sklearn.decomposition import PCA
from threadpoolctl import threadpool_limits

import features as F
from dcase_engine_select import quad
from gpt_dcase_adapt import official_metrics, supported_scores
from gpt_dcase_experiment import BASELINE, DOMAINS, MACHINES, ROOT, evaluate, nearest_mean, split_indices
from gpt_embeddings import CED_KEY, FEATURE_KEY, load_ced_embeddings, load_embeddings


OUTPUT = ROOT / 'reports/b-sound/gpt-dcase-2026-11-09-consensus.json'
BACKENDS = ('cosine_knn', 'local_density', 'mahalanobis', 'pca_residual')


def nearest_scores(distances, bank_distances):
    """최근접 코사인 거리와 그 이웃의 국소밀도로 보정한 점수를 반환한다."""
    closest = distances.argmin(axis=1)
    radius = nearest_mean(bank_distances, 5)
    first = distances[np.arange(len(distances)), closest]
    return np.c_[first, first / np.maximum(radius[closest], 1e-9)]


def covariance_scores(vectors, center, precision, axes):
    """정상 공분산 거리와 정상 PCA 부분공간 바깥의 잔차를 반환한다."""
    delta = vectors - center
    return np.c_[np.sqrt(np.maximum(quad(delta, precision), 0)),
                 np.linalg.norm(delta - (delta @ axes.T) @ axes, axis=1)]


def consensus_scores(vectors, fit, val, target):
    """학습 정상만으로 네 탐지기를 적합하고 조건별 정상 점수를 표준화한다."""
    vectors = np.asarray(vectors, dtype=np.float64)
    unit = vectors / np.maximum(np.linalg.norm(vectors, axis=1, keepdims=True), 1e-9)
    reference = np.r_[fit, target]
    bank = unit[reference]
    distances = cdist(unit, bank, metric='sqeuclidean') / 2
    bank_distances = distances[reference].copy()
    np.fill_diagonal(bank_distances, np.inf)
    center = vectors[reference].mean(axis=0)
    precision = LedoitWolf().fit(vectors[fit]).precision_
    axes = PCA(n_components=0.9, svd_solver='full').fit(vectors[fit]).components_
    scores = np.c_[nearest_scores(distances, bank_distances), covariance_scores(vectors, center, precision, axes)]
    loo = []
    for i, row in enumerate(target, len(fit)):
        keep = np.arange(len(reference)) != i
        without_center = (center * len(reference) - vectors[row]) / (len(reference) - 1)
        closest = nearest_scores(distances[[row]][:, keep], bank_distances[np.ix_(keep, keep)])
        other = covariance_scores(vectors[[row]], without_center, precision, axes)
        loo.append(np.c_[closest, other][0])
    result = {name: {} for name in (*BACKENDS, 'zmin')}
    for domain, calibration in zip(DOMAINS, (scores[val], np.array(loo))):
        mean = calibration.mean(axis=0)
        spread = np.maximum(calibration.std(axis=0), 1e-9)
        z = (scores - mean) / spread
        z_val = (calibration - mean) / spread
        for i, name in enumerate(BACKENDS):
            result[name][domain] = (z[:, i], z_val[:, i])
        result['zmin'][domain] = (z.min(axis=1), z_val.min(axis=1))
    return result


def main():
    """캐시된 공개 모델 특징을 읽어 DCASE 원본의 고정 비교를 실행한다."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--beats', action='store_true', help='추가로 BEATs AS2M 특징으로 비교')
    args = parser.parse_args()
    encoders = {CED_KEY: load_ced_embeddings, FEATURE_KEY: load_embeddings}
    primary = CED_KEY
    if args.beats:
        from gpt_beats import BEATS_KEY, load_beats_embeddings

        encoders = {BEATS_KEY: load_beats_embeddings}
        primary = BEATS_KEY
    path = OUTPUT.with_stem(OUTPUT.stem + '-beats') if args.beats else OUTPUT
    started = time.perf_counter()
    baseline = json.loads(BASELINE.read_text(encoding='utf-8'))
    pending = {}
    with threadpool_limits(limits=4):
        for machine in MACHINES:
            data = F.load_dcase(machine)
            del data['waves']
            split = split_indices(data)
            candidates = {}
            for encoder, loader in encoders.items():
                print(machine, encoder, flush=True)
                vectors = loader(machine)[encoder]
                candidates.update({f'{encoder}_{k}': v for k, v in consensus_scores(vectors, *split).items()})
                if args.beats:
                    fit, val, target = split
                    item = dict(data=data, fit=fit, val=val, target=target)
                    candidates[f'{encoder}_supported'] = supported_scores(vectors, item)
            pending[machine] = (data, candidates)
    result = {'primary': f'{primary}_zmin', 'exploratory_repeat': True, 'machines': {}}
    for machine, (data, candidates) in pending.items():
        rows = evaluate(data, candidates, baseline[machine]['A_clip_t2'])
        result['machines'][machine] = {'within_condition': rows, 'dcase': official_metrics(data, candidates)}
        for name, metrics in rows.items():
            print(machine, name, ' | '.join(f'{dom}: AUC {v["auc"]:.3f}, '
                  f'FA {v["false_alarm"]:.0%}, DET {v["detection"]:.0%}' for dom, v in metrics.items()), flush=True)
    result['runtime_s'] = round(time.perf_counter() - started, 1)
    path.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
