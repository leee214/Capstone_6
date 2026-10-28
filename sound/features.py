"""공통: 소리 읽기와 푸리에 기반 특징 추출.

- STFT: 창 1024점(16 kHz에서 64 ms), 50% 겹침, Hann 창
- 로그 멜 스펙트로그램: 64개 멜 대역(0~8 kHz)
- 클립 특징: 멜 대역별 시간 평균·표준편차(128차원) + RMS
"""
import io
import os
import zipfile
import wave
from pathlib import Path

import numpy as np
from scipy.signal import stft, welch

FS = 16000
N_FFT = 1024
HOP = 512
N_MELS = 64
# 데이터는 저장소 밖에 둔다. 기본 위치는 <홈>/fg-data/sound, 환경 변수 FG_DATA_SOUND로 바꿀 수 있다(docs/DATA.md).
DATA_ROOT = Path(os.environ.get('FG_DATA_SOUND', Path.home() / 'fg-data' / 'sound'))
COMPRESSOR_ZIP = DATA_ROOT / 'air-compressor/raw/AirCompressorDataset.zip'
DCASE_DIR = DATA_ROOT / 'dcase2025-task2/raw'
COMPRESSOR_CLASSES = ['Healthy', 'Bearing', 'Flywheel', 'LIV', 'LOV', 'NRV', 'Piston', 'Riderbelt']


def hz_to_mel(f):
    return 2595.0 * np.log10(1.0 + f / 700.0)


def mel_to_hz(m):
    return 700.0 * (10 ** (m / 2595.0) - 1.0)


def mel_filterbank(fs=FS, n_fft=N_FFT, n_mels=N_MELS):
    """삼각형 멜 필터 묶음 (n_mels × n_fft/2+1)."""
    freqs = np.linspace(0, fs / 2, n_fft // 2 + 1)
    edges = mel_to_hz(np.linspace(hz_to_mel(0), hz_to_mel(fs / 2), n_mels + 2))
    bank = np.zeros((n_mels, len(freqs)))
    for i in range(n_mels):
        lo, mid, hi = edges[i], edges[i + 1], edges[i + 2]
        up = (freqs - lo) / (mid - lo)
        down = (hi - freqs) / (hi - mid)
        bank[i] = np.clip(np.minimum(up, down), 0, None)
    return bank


MEL = mel_filterbank()


def log_mel(x):
    """로그 멜 스펙트로그램 (n_mels × 프레임)."""
    _, _, z = stft(x, fs=FS, nperseg=N_FFT, noverlap=N_FFT - HOP, window='hann', boundary=None)
    power = np.abs(z) ** 2
    return np.log(MEL @ power + 1e-10)


def clip_features(x):
    """멜 대역별 평균·표준편차 + 로그 RMS."""
    m = log_mel(x)
    return np.concatenate([m.mean(1), m.std(1), [np.log(np.sqrt(np.mean(x ** 2)) + 1e-10)]])


def psd(x):
    """Welch 파워 스펙트럼 밀도 (주파수, 값)."""
    return welch(x, fs=FS, nperseg=N_FFT, noverlap=N_FFT // 2)


def load_compressor():
    """(소리 배열 목록, 상태 이름, 녹음 번호) — 16 kHz, -1~1 범위."""
    waves, labels, index = [], [], []
    with zipfile.ZipFile(COMPRESSOR_ZIP) as archive:
        for name in sorted(archive.namelist()):
            if not name.lower().endswith('.wav'):
                continue
            label = name.split('/')[-2]
            with wave.open(io.BytesIO(archive.read(name))) as handle:
                assert handle.getframerate() == FS and handle.getnchannels() == 1
                data = np.frombuffer(handle.readframes(handle.getnframes()), dtype='<i2')
            waves.append(data.astype(np.float32) / 32768.0)
            labels.append(label)
            index.append(int(name.split('Reading')[-1].split('.')[0]))
    return waves, np.array(labels), np.array(index)


def load_dcase(machine):
    """DCASE 2025 Task 2 개발 데이터(dev_<machine>.zip)를 압축을 풀지 않고 읽는다.
    파일 이름: section_00_<source|target>_<train|test>_<normal|anomaly>_<번호>_<속성>.wav
    반환: 소리 목록(16 kHz, -1~1), 도메인, 분할, 정상/이상, 번호, 속성 문자열, 파일 이름."""
    out = dict(waves=[], domain=[], split=[], label=[], index=[], attr=[], name=[])
    with zipfile.ZipFile(DCASE_DIR / f'dev_{machine}.zip') as archive:
        for name in sorted(archive.namelist()):
            stem = name.split('/')[-1][:-4]
            parts = stem.split('_')
            if not name.endswith('.wav') or len(parts) < 6 or parts[0] != 'section' or parts[3] not in ('train', 'test'):
                continue  # 보조 녹음(supplemental) 등은 쓰지 않는다
            with wave.open(io.BytesIO(archive.read(name))) as handle:
                assert handle.getframerate() == FS and handle.getnchannels() == 1 and handle.getsampwidth() == 2
                data = np.frombuffer(handle.readframes(handle.getnframes()), dtype='<i2')
            out['waves'].append(data.astype(np.float32) / 32768.0)
            out['domain'].append(parts[2])
            out['split'].append(parts[3])
            out['label'].append(parts[4])
            out['index'].append(int(parts[5]))
            out['attr'].append('_'.join(parts[6:]))
            out['name'].append(name)
    return {k: (np.array(v) if k != 'waves' else v) for k, v in out.items()}
