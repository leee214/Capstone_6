"""실측 배경음에서 학습한 스펙트럼 변동을 약화하는 실험용 특징."""
import io
import wave
import zipfile

import numpy as np
from sklearn.decomposition import PCA

from features import DCASE_DIR, FS
from gpt_spectral import _stationary_power, _tonal_features

NOISE_COMPONENTS = 8
ATTENUATION = 0.15


def _noise_tonal_training(machine):
    """보조 배경음 파일의 80%에서 정적 스펙트럼 특징을 읽는다."""
    rows = []
    with zipfile.ZipFile(DCASE_DIR / f"dev_{machine}.zip") as archive:
        names = [
            name for name in sorted(archive.namelist())
            if "/supplemental/section_00_noise_" in name and name.endswith(".wav")
        ]
        for index, name in enumerate(names):
            # 5번째마다 한 파일은 원본 보존 확인용으로 제외한다.
            if index % 5 == 4:
                continue
            with wave.open(io.BytesIO(archive.read(name))) as audio:
                if (audio.getframerate(), audio.getnchannels(), audio.getsampwidth()) != (FS, 1, 2):
                    raise ValueError(f"보조 WAV는 16 kHz 모노 PCM16이어야 합니다: {name}")
                pcm = np.frombuffer(audio.readframes(audio.getnframes()), dtype="<i2")
            signal = pcm.astype(np.float32) / 32768
            rows.append(_tonal_features(_stationary_power(signal)))
    if len(rows) < NOISE_COMPONENTS:
        raise ValueError(f"{machine} ZIP에 보조 소음 녹음이 부족합니다.")
    return np.asarray(rows, dtype=np.float32)


def noise_projected_features(machine, tonal):
    """배경음의 상위 변동 방향을 약화하고 나머지 특징은 그대로 둔다."""
    noise = _noise_tonal_training(machine)
    directions = PCA(n_components=NOISE_COMPONENTS, svd_solver="full").fit(noise).components_
    tonal = np.asarray(tonal, dtype=np.float32)
    return tonal - ATTENUATION * ((tonal @ directions.T) @ directions)


def noise_projection_features(machine, waves):
    """녹음당 스펙트럼을 한 번 계산해 원본 특징과 배경음 투영 특징을 반환한다."""
    tonal = np.asarray(
        [_tonal_features(_stationary_power(waveform)) for waveform in waves],
        dtype=np.float32,
    )
    return tonal, noise_projected_features(machine, tonal)
