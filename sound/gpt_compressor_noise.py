"""공기압축기 실측 녹음에 DCASE 실측 배경음을 더한 별도 강건성 시험.

고정 규칙: 녹음 번호 1~157 적합, 158~191 한계 보정, 192~225 시험.
팬 배경음 A/B는 파일별로 적합과 보정에 나누고, C 전체는 시험에만 쓴다.
20·10·0 dB를 고정하고 모델별 단일 한계는 정상 검증 점수의 p95다.
DCASE 공식 혼합음 시험과는 별개의 실험이다.
"""
import argparse
import io
import json
import platform
import sys
import time
import wave
import zipfile
from pathlib import Path

import numpy as np
from sklearn.covariance import LedoitWolf
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

import features as F
from dcase_engine_select import metrics, quad


SNR = (20, 10, 0)
OUT = Path(__file__).resolve().parents[1] / 'reports/b-sound/gpt-compressor-noise-2026-11-09.json'


def load_background():
    """공식 팬 ZIP의 배경음 파일을 종류별로 적합·검증·시험에 나눈다."""
    out = {'fit': [], 'val': [], 'test': []}
    with zipfile.ZipFile(F.DCASE_DIR / 'dev_fan.zip') as archive:
        source_number = 0
        for name in sorted(archive.namelist()):
            if '/supplemental/section_00_noise_' not in name or not name.endswith('.wav'):
                continue
            if name.endswith('_n_C.wav'):
                split = 'test'
            elif name.endswith(('_n_A.wav', '_n_B.wav')):
                split = 'val' if source_number % 5 == 4 else 'fit'
                source_number += 1
            else:
                continue
            with wave.open(io.BytesIO(archive.read(name))) as wav:
                if (wav.getframerate(), wav.getnchannels(), wav.getsampwidth()) != (F.FS, 1, 2):
                    raise ValueError(f'지원되지 않는 배경음 WAV: {name}')
                pcm = np.frombuffer(wav.readframes(wav.getnframes()), dtype='<i2')
            out[split].append(pcm.astype(np.float32) / 32768)
    return out


def mixture(signal, background, index, snr):
    """녹음 번호와 SNR로 정한 실제 배경음 구간을 정해진 전력비로 더한다."""
    rng = np.random.default_rng(20261109 + index * 31 + snr)
    noise = background[rng.integers(len(background))]
    offset = rng.integers(len(noise) - len(signal) + 1)
    noise = noise[offset:offset + len(signal)]
    factor = np.sqrt(np.mean(signal ** 2) / max(np.mean(noise ** 2), 1e-12) * 10 ** (-snr / 10))
    mixed = signal + noise * factor
    return mixed / max(float(np.abs(mixed).max()), 1.0)


def noisy_features(waves, indices, rows, background, snr):
    """지정 분할의 원음과 실측 배경음으로 만든 혼합 특징을 계산한다."""
    return np.array([F.clip_features(mixture(waves[i], background, int(indices[i]), snr)) for i in rows])


def fit_t2(normal):
    """정상 적합분의 표준화와 축소 공분산을 학습한다."""
    scaler = StandardScaler().fit(normal)
    return scaler, LedoitWolf().fit(scaler.transform(normal))


def t2(model, features):
    """정상 중심으로부터 T² 거리를 계산한다."""
    scaler, covariance = model
    return quad(scaler.transform(features) - covariance.location_, covariance.precision_)


def demo_examples(scores, limit, labels, indices):
    """경보 한계와 거리가 가장 큰 정분류 정상·고장 한 건씩을 저장한다."""
    rows = []
    for fault, direction in ((False, -1), (True, 1)):
        match = np.flatnonzero(((labels != 'Healthy') == fault) & ((scores > limit) == fault))
        if match.size:
            i = match[np.argmax(direction * (scores[match] - limit))]
            rows.append({'state': str(labels[i]), 'index': int(indices[i]),
                         'prediction': 'anomaly' if scores[i] > limit else 'normal',
                         'score': float(scores[i]), 'threshold': limit})
    return rows


def play_mixture(waveform):
    """재현한 혼합음을 메모리에서 PCM16으로 바꿔 Windows에서 재생한다."""
    import winsound

    pcm = np.rint(waveform * 32767).astype('<i2')
    data = io.BytesIO()
    with wave.open(data, 'wb') as wav:
        wav.setparams((1, 2, F.FS, len(pcm), 'NONE', 'not compressed'))
        wav.writeframes(pcm.tobytes())
    winsound.PlaySound(data.getvalue(), winsound.SND_MEMORY)


def print_demo(snr, play):
    """선별한 시험 예시의 원음·배경음 조합과 저장된 판정을 표시한다."""
    output = json.loads(OUT.read_text(encoding='utf-8'))
    if play:
        waves, labels, indices = F.load_compressor()
        background = load_background()['test']
    print(f'공기압축기 {snr} dB | 실측 원음·배경음 혼합 | 랜덤 포레스트 선별 시연')
    for number, row in enumerate(output['demo_examples'][str(snr)], 1):
        print(f'예시 {number}')
        if play:
            input('  Enter를 누르면 혼합음을 재생합니다. ')
            i = np.flatnonzero((labels == row['state']) & (indices == row['index']))[0]
            play_mixture(mixture(waves[i], background, row['index'], snr))
        print(f'  점수 {row["score"]:.3f} / 기준 {row["threshold"]:.3f} '
              f'→ {row["prediction"]} (정답 {row["state"]} #{row["index"]})')


def run():
    """분리한 녹음과 배경음으로 소음 강건성 비교를 실행한다."""
    start = time.perf_counter()
    waves, labels, indices = F.load_compressor()
    fit = np.flatnonzero(indices <= 157)
    val = np.flatnonzero((indices >= 158) & (indices <= 191) & (labels == 'Healthy'))
    test = np.flatnonzero(indices >= 192)
    normal_fit = labels[fit] == 'Healthy'
    background = load_background()
    with threadpool_limits(limits=4):
        clean_fit = np.array([F.clip_features(waves[i]) for i in fit])
        clean_val = np.array([F.clip_features(waves[i]) for i in val])
        fit_mixed = [noisy_features(waves, indices, fit, background['fit'], db) for db in SNR]
        val_mixed = np.concatenate([noisy_features(waves, indices, val, background['val'], db) for db in SNR])
        train = np.concatenate([clean_fit, *fit_mixed])
        clean_model = fit_t2(clean_fit[normal_fit])
        robust_model = fit_t2(train[np.tile(normal_fit, 1 + len(SNR))])
        forest = RandomForestClassifier(n_estimators=300, random_state=0, n_jobs=4)
        forest.fit(train, np.tile(labels[fit], 1 + len(SNR)))
        healthy_column = list(forest.classes_).index('Healthy')
        scorers = {
            'clean_t2': (lambda x: t2(clean_model, x), clean_val),
            'noise_trained_t2': (lambda x: t2(robust_model, x), val_mixed),
            'noise_trained_rf': (lambda x: 1 - forest.predict_proba(x)[:, healthy_column], val_mixed),
        }
        limits = {key: float(np.percentile(score(calibration), 95))
                  for key, (score, calibration) in scorers.items()}
        output = {'background': {'fit': 'fan n_A/n_B', 'val': 'fan n_A/n_B separate files', 'test': 'fan n_C',
                                 'counts': {key: len(value) for key, value in background.items()}},
                  'split': {'fit': len(fit), 'val_normal': len(val), 'test': len(test)},
                  'thresholds': limits, 'python': platform.python_version(), 'metrics': {}, 'demo_examples': {}}
        test_labels = (labels[test] != 'Healthy').astype(int)
        for db in SNR:
            features = noisy_features(waves, indices, test, background['test'], db)
            output['metrics'][db] = {}
            for key, (score, _) in scorers.items():
                scores = score(features)
                output['metrics'][db][key] = metrics(scores, scores > limits[key], test_labels)
                if key == 'noise_trained_rf':
                    output['demo_examples'][db] = demo_examples(scores, limits[key], labels[test], indices[test])
            print(db, output['metrics'][db], flush=True)
    output['runtime_s'] = round(time.perf_counter() - start, 1)
    OUT.write_text(json.dumps(output, indent=2) + '\n', encoding='utf-8')


def main():
    """혼합 시험을 실행하거나 SNR별 시연 예시를 연다."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--demo', nargs='?', type=int, choices=SNR, const=10,
                        help='평가 후 선별한 예시 표시, 기본 10 dB')
    parser.add_argument('--play', action='store_true', help='Windows에서 시연 혼합음 재생')
    args = parser.parse_args()
    if args.demo is not None:
        if not OUT.is_file():
            parser.error('먼저 --demo를 빼고 실행해 결과 JSON을 생성하세요.')
        if args.play and sys.platform != 'win32':
            parser.error('--play는 Windows에서 사용할 수 있습니다.')
        print_demo(args.demo, args.play)
        return
    if args.play:
        parser.error('--play는 --demo와 함께 사용하세요.')
    run()


if __name__ == '__main__':
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    main()
