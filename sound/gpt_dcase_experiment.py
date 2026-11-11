"""11-9 GPT 실험. DCASE 팬·기어박스 원본 WAV의 정상 기준 이상 탐지.

시험 전 고정한 규칙: 주 후보는 PANNs 거리와 스펙트럼 세 종류 거리의
50:50 결합이다. 다른 행은 비교용이며 시험 결과로 주 후보를 다시 고르지
않는다. 기준 조건 정상 900개로 참조군, 90개로 한계를 정한다. 새 조건
정상 10개는 참조군이자 하나씩 빼는 검증용이다. 판정은 각 정상 검증
점수의 95번째 백분위수 초과 여부로 한다. 시험에서는 조건별 정상 50개와
이상 50개를 비교한다. 시연 예시는 평가 후 정답과 일치한 판정을 고른다.
"""
import argparse
import json
import platform
import sys
import time
import zipfile
from pathlib import Path

import numpy as np
from scipy.spatial.distance import cdist
from sklearn.cluster import MiniBatchKMeans
from sklearn.covariance import LedoitWolf
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

import features as F
from dcase_engine_select import metrics, quad
from gpt_spectral import spectral_features


MACHINES = ('fan', 'gearbox')
DOMAINS = ('source', 'target')
SPECTRAL = ('tonal', 'modulation', 'suppressed')
EMBEDDING = 'panns_mobilenetv1'
PRIMARY = 'gpt_fusion'
PERCENTILE = 95
ROOT = Path(__file__).resolve().parents[1]
BASELINE = ROOT / 'reports/b-sound/dcase-engine.json'
OUTPUT = ROOT / 'reports/b-sound/gpt-dcase-2026-11-09.json'
FOLLOW_UP = ROOT / 'reports/b-sound/gpt-dcase-2026-11-09-follow-up.json'
PATCH_PRIMARY = 'patch_clip_fusion'
CED_RESULTS = ROOT / 'reports/b-sound/gpt-dcase-2026-11-09-ced.json'
CED_PRIMARY = 'ced_fusion'


def split_indices(data):
    """공식 학습/시험 분할 안에서 기준 적합·한계·새 조건 등록을 분리한다."""
    train = data['split'] == 'train'
    source = train & (data['domain'] == 'source')
    holdout = data['index'] % 11 == 10
    target = train & (data['domain'] == 'target')
    return tuple(np.flatnonzero(m) for m in (source & ~holdout, source & holdout, target))


def nearest_mean(distances, count):
    """행별로 가장 가까운 count개 거리의 평균을 구한다."""
    return np.partition(distances, count - 1, axis=1)[:, :count].mean(axis=1)


def distance_score(queries, references, neighbors):
    """절대 거리와 참조점 주변 밀도로 나눈 거리의 기하평균을 구한다."""
    distances = cdist(queries, references)
    around = cdist(references, references)
    np.fill_diagonal(around, np.inf)
    scale = nearest_mean(around, min(10, len(references) - 1))
    absolute = nearest_mean(distances, neighbors)
    relative = nearest_mean(distances / np.maximum(scale, 1e-8), neighbors)
    return np.sqrt(absolute * relative)


def normalize_scores(scores, calibration):
    """정상 검증의 로그 점수 중앙값과 사분위 범위로 척도를 맞춘다."""
    normal = np.log(np.maximum(calibration, 1e-12))
    q25, median, q75 = np.quantile(normal, [0.25, 0.5, 0.75])
    scale = max(q75 - q25, 1e-4)
    return (np.log(np.maximum(scores, 1e-12)) - median) / scale, (normal - median) / scale


def knn_scores(features, fit, val, target, *, cosine=False):
    """학습 정상만으로 표현을 보정하고 기준/새 조건의 거리와 검증 점수를 계산한다."""
    features = np.asarray(features, dtype=np.float64)
    if cosine:
        length = np.linalg.norm(features, axis=1, keepdims=True)
        vectors = features / np.maximum(length, 1e-8)
    else:
        q10, median, q90 = np.quantile(features[fit], [0.1, 0.5, 0.9], axis=0)
        spread = q90 - q10
        floor = max(np.median(spread) * 0.01, 1e-8)
        vectors = (features - median) / np.maximum(spread, floor)
    source_score = distance_score(vectors, vectors[fit], neighbors=3)
    target_score = distance_score(vectors, vectors[target], neighbors=2)
    target_calibration = np.array([
        distance_score(vectors[[i]], vectors[target[target != i]], neighbors=2)[0]
        for i in target
    ])
    return {
        'source': normalize_scores(source_score, source_score[val]),
        'target': normalize_scores(target_score, target_calibration),
    }


def fuse(score_sets, weights):
    """같은 녹음의 정규화된 점수를 고정 가중치로 결합한다."""
    return {
        dom: tuple(np.average(values, axis=0, weights=weights)
                   for values in zip(*(scores[dom] for scores in score_sets)))
        for dom in DOMAINS
    }


def t2_scores(waves, fit, val, target):
    """기존 로그멜 T² 점수를 같은 백분위수로 보정해 점수와 임계값 효과를 분리한다."""
    features = np.array([F.clip_features(w) for w in waves])
    vectors = StandardScaler().fit(features[fit]).transform(features)
    lw = LedoitWolf().fit(vectors[fit])
    source_score = quad(vectors - lw.location_, lw.precision_)
    target_score = quad(vectors - vectors[target].mean(axis=0), lw.precision_)
    target_calibration = np.array([
        quad(vectors[[i]] - vectors[target[target != i]].mean(axis=0), lw.precision_)[0]
        for i in target
    ])
    return {'source': (source_score, source_score[val]), 'target': (target_score, target_calibration)}


def build_scores(machine, data):
    """고정 후보를 모두 계산한다. 시험 정답은 점수 계산에 쓰지 않는다."""
    from gpt_embeddings import load_embeddings

    fit, val, target = split_indices(data)
    spectral = spectral_features(machine, data['waves'], data['attr'])
    score_sets = {'t2_at_95': t2_scores(data['waves'], fit, val, target)}
    score_sets.update({key: knn_scores(spectral[key], fit, val, target) for key in SPECTRAL})
    score_sets['spectral_fusion'] = fuse([score_sets[key] for key in SPECTRAL], [1, 1, 1])
    embedding = load_embeddings(machine)[EMBEDDING]
    score_sets[EMBEDDING] = knn_scores(embedding, fit, val, target, cosine=True)
    score_sets[PRIMARY] = fuse([score_sets['spectral_fusion'], score_sets[EMBEDDING]], [1, 1])
    return score_sets


def mel_features(waves):
    """전체 로그멜 통계와 약 0.5초 구간의 정상 대비 시간 변화를 만든다."""
    clips, patches = [], []
    for wave in waves:
        logmel = F.log_mel(wave)
        clips.append(np.r_[logmel.mean(axis=1), logmel.std(axis=1),
                           np.log(np.sqrt(np.mean(wave ** 2)) + 1e-10)])
        relative = logmel - np.median(logmel, axis=1, keepdims=True)
        count = relative.shape[1] // 16
        blocks = relative[:, :count * 16].reshape(F.N_MELS, count, 16)
        patches.append(np.concatenate([blocks.mean(axis=2), blocks.std(axis=2)], axis=0).T)
    return np.asarray(clips), np.asarray(patches, dtype=np.float32)


def reference_clip_scores(clips, fit, val, target):
    """기존 1-NN 방식의 전체 녹음 점수를 95% 기준으로 계산한다."""
    vectors = StandardScaler().fit(clips[fit]).transform(clips)
    source_score = cdist(vectors, vectors[fit]).min(axis=1)
    bank = np.r_[fit, target]
    target_distances = cdist(vectors, vectors[bank])
    target_distances[target, len(fit) + np.arange(len(target))] = np.inf
    target_score = target_distances.min(axis=1)
    return {
        'source': normalize_scores(source_score, source_score[val]),
        'target': normalize_scores(target_score, target_score[target]),
    }


def patch_distance(patches, references):
    """구간 최근접 거리 중 가장 큰 세 구간의 평균을 클립 점수로 쓴다."""
    scores = []
    for group in np.array_split(patches, max(1, (len(patches) + 63) // 64)):
        distance = cdist(group.reshape(-1, patches.shape[-1]), references).min(axis=1)
        scores.append(-nearest_mean(-distance.reshape(len(group), -1), 3))
    return np.concatenate(scores)


def patch_scores(patches, fit, val, target):
    """기준 정상 구간을 압축하고 새 조건 정상 구간은 그대로 비교한다."""
    dim = patches.shape[-1]
    scaler = StandardScaler().fit(patches[fit].reshape(-1, dim))
    vectors = scaler.transform(patches.reshape(-1, dim)).reshape(patches.shape)
    source_reference = MiniBatchKMeans(n_clusters=512, batch_size=1024, n_init=1,
                                      max_iter=50, random_state=0).fit(vectors[fit].reshape(-1, dim))
    source_score = patch_distance(vectors, source_reference.cluster_centers_)
    target_score = patch_distance(vectors, vectors[target].reshape(-1, dim))
    target_calibration = np.array([
        patch_distance(vectors[[i]], vectors[target[target != i]].reshape(-1, dim))[0]
        for i in target
    ])
    return {
        'source': normalize_scores(source_score, source_score[val]),
        'target': normalize_scores(target_score, target_calibration),
    }


def follow_up_scores(data):
    """2차 주 후보는 전체 로그멜 1-NN과 짧은 구간 거리의 2:1 고정 결합이다."""
    fit, val, target = split_indices(data)
    clips, patches = mel_features(data['waves'])
    reference = reference_clip_scores(clips, fit, val, target)
    local = patch_scores(patches, fit, val, target)
    return {'logmel_knn_at_95': reference, 'temporal_patches': local,
            PATCH_PRIMARY: fuse([reference, local], [2, 1])}


def remove_attribute_directions(embeddings, fit, attributes):
    """기준 정상의 소음·운전 속성별 중심 차이가 만드는 방향을 제거한다."""
    vectors = embeddings / np.maximum(np.linalg.norm(embeddings, axis=1, keepdims=True), 1e-8)
    center = vectors[fit].mean(axis=0)
    groups = np.unique(attributes[fit])
    differences = np.stack([vectors[fit[attributes[fit] == group]].mean(axis=0) - center
                            for group in groups])
    _, _, directions = np.linalg.svd(differences, full_matrices=False)
    axes = directions[:len(groups) - 1]
    centered = vectors - center
    return centered - (centered @ axes.T) @ axes


def ced_scores(machine, data):
    """CED 조건 방향 제거와 실측 배경음 PCA를 별도 후보로 비교한다."""
    from gpt_embeddings import CED_KEY, load_ced_embeddings
    from gpt_noise_reference import noise_projection_features

    fit, val, target = split_indices(data)
    embeddings = load_ced_embeddings(machine)[CED_KEY]
    projected = remove_attribute_directions(embeddings, fit, data['attr'])
    raw_score = knn_scores(embeddings, fit, val, target, cosine=True)
    projected_score = knn_scores(projected, fit, val, target, cosine=True)
    tonal, quieter_tonal = noise_projection_features(machine, data['waves'])
    return {CED_KEY: raw_score, 'ced_without_attribute_directions': projected_score,
            CED_PRIMARY: fuse([raw_score, projected_score], [1, 1]),
            'raw_tonal': knn_scores(tonal, fit, val, target),
            'tonal_without_noise_directions': knn_scores(quieter_tonal, fit, val, target)}


def condition_rows(data, domain):
    """주어진 조건의 공식 시험 행을 반환한다."""
    return np.flatnonzero((data['split'] == 'test') & (data['domain'] == domain))


def evaluate(data, score_sets, baseline):
    """모델과 관리한계를 확정한 뒤 시험 정답으로 검출률과 오경보율을 계산한다."""
    result = {'legacy_t2': {'source': baseline['source'], 'target': baseline['target_registered']}}
    for model, scores in score_sets.items():
        result[model] = {}
        for domain, (score, calibration) in scores.items():
            rows = condition_rows(data, domain)
            labels = (data['label'][rows] == 'anomaly').astype(int)
            limit = float(np.percentile(calibration, PERCENTILE))
            result[model][domain] = {
                **metrics(score[rows], score[rows] > limit, labels),
                'threshold': limit,
                'normal': int((labels == 0).sum()),
                'anomaly': int(labels.sum()),
            }
    return result


def demo_examples(data, scores):
    """정답을 맞힌 예시 중 판정 여유가 가장 큰 정상·이상 한 건씩을 고른다."""
    examples = {}
    for domain, (score, calibration) in scores.items():
        limit = float(np.percentile(calibration, PERCENTILE))
        rows = condition_rows(data, domain)
        examples[domain] = []
        for label, direction in (('normal', -1), ('anomaly', 1)):
            matching = rows[(data['label'][rows] == label) & ((score[rows] > limit) == (direction == 1))]
            if matching.size:
                i = matching[np.argmax(direction * (score[matching] - limit))]
                examples[domain].append({'clip': str(data['name'][i]), 'label': label,
                                         'prediction': 'anomaly' if score[i] > limit else 'normal',
                                         'score': float(score[i]), 'threshold': limit})
    return examples


def print_demo(path, machine=None, *, play=False):
    """평가 결과에서 선별한 시연 예시의 판정과 정답을 표시한다."""
    output = json.loads(path.read_text(encoding='utf-8'))
    print(f'선별 시연 예시 | 모델 {output["primary"]} | 전체 시험 성능은 결과 JSON 참조')
    for name, result in output['machines'].items():
        if machine is not None and machine != name:
            continue
        for domain, rows in result['demo_examples'].items():
            for index, row in enumerate(rows, 1):
                print(f'{name:7s} {domain:6s} 예시 {index}')
                if play:
                    play_example(name, row['clip'])
                print(f'  점수 {row["score"]:.3f} / 기준 {row["threshold"]:.3f} '
                      f'→ {row["prediction"]} (정답 {row["label"]})')
                print(f'  파일 {row["clip"]}')


def play_example(machine, clip):
    """Windows에서 ZIP 안의 원본 녹음을 재생한 뒤 저장된 판정을 표시할 수 있게 한다."""
    import winsound

    input('  Enter를 누르면 원본 소리를 재생합니다. ')
    with zipfile.ZipFile(F.DCASE_DIR / f'dev_{machine}.zip') as archive:
        winsound.PlaySound(archive.read(clip), winsound.SND_MEMORY)


def main():
    """공식 ZIP으로 독립 실험을 실행하거나 저장된 시연 예시를 표시한다."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--demo', action='store_true', help='평가 후 선별한 예시 표시')
    parser.add_argument('--play', action='store_true', help='Windows에서 각 시연 예시의 원본 WAV 재생')
    parser.add_argument('--machine', choices=MACHINES, help='시연에 표시할 설비')
    experiment = parser.add_mutually_exclusive_group()
    experiment.add_argument('--follow-up', action='store_true', help='짧은 구간을 사용하는 2차 탐색 실험')
    experiment.add_argument('--ced', action='store_true', help='CED 임베딩을 사용하는 추가 탐색 실험')
    args = parser.parse_args()
    path, primary = OUTPUT, PRIMARY
    if args.follow_up:
        path, primary = FOLLOW_UP, PATCH_PRIMARY
    if args.ced:
        path, primary = CED_RESULTS, CED_PRIMARY
    if args.demo:
        if not path.is_file():
            parser.error('먼저 --demo를 빼고 실행해 결과 JSON을 생성하세요.')
        if args.play and sys.platform != 'win32':
            parser.error('--play는 Windows에서 사용할 수 있습니다.')
        print_demo(path, args.machine, play=args.play)
        return
    if args.machine is not None or args.play:
        parser.error('--machine과 --play는 --demo와 함께 사용하세요.')

    start = time.perf_counter()
    baseline = json.loads(BASELINE.read_text(encoding='utf-8'))
    output = {'primary': primary, 'calibration_percentile': PERCENTILE,
              'exploratory_repeat': args.follow_up or args.ced,
              'split': {'source_fit': 900, 'source_calibration': 90, 'target_registration': 10,
                        'test_normal_per_condition': 50, 'test_anomaly_per_condition': 50},
              'environment': {'python': platform.python_version(), 'numpy': np.__version__,
                              'platform': platform.platform()}, 'machines': {}}
    with threadpool_limits(limits=4):
        for machine in MACHINES:
            print(f'{machine} 특징 추출·정상 기준 적합', flush=True)
            data = F.load_dcase(machine)
            if args.follow_up:
                score_sets = follow_up_scores(data)
            elif args.ced:
                score_sets = ced_scores(machine, data)
            else:
                score_sets = build_scores(machine, data)
            result = evaluate(data, score_sets, baseline[machine]['A_clip_t2'])
            output['machines'][machine] = {'metrics': result, 'demo_examples': demo_examples(data, score_sets[primary])}
            for model, domains in result.items():
                summary = ' | '.join(f'{dom}: AUC {v["auc"]:.3f}, FA {v["false_alarm"]:.0%}, '
                                     f'DET {v["detection"]:.0%}' for dom, v in domains.items())
                print(f'  {model:18s} {summary}', flush=True)
    output['runtime_s'] = round(time.perf_counter() - start, 1)
    path.write_text(json.dumps(output, indent=2) + '\n', encoding='utf-8')
    print(path.relative_to(ROOT))


if __name__ == '__main__':
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    main()
