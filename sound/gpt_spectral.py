"""공개 실측 소음 프로파일과 회전음의 스펙트럼을 쓰는 실험용 특징."""
import io
import wave
import zipfile

import numpy as np
from scipy.fft import rfft
from scipy.ndimage import gaussian_filter1d

from features import DCASE_DIR, FS

TONAL_WINDOW = 4096
MODULATION_WINDOW = 256
MODULATION_HOP = 64
ENVELOPE_WINDOW = 256
ENVELOPE_BANDS_HZ = (125, 250, 500, 1000, 2000, 4000, 8000)
FLOOR = 1e-12


def _window_power(signal, window, hop):
    """Hann 창을 적용해 프레임별 한쪽 파워 스펙트럼을 구한다."""
    if len(signal) < window:
        signal = np.pad(signal, (0, window - len(signal)))
    frames = np.lib.stride_tricks.sliding_window_view(signal, window)[::hop]
    taper = np.hanning(window).astype(np.float32)
    return np.abs(rfft(frames * taper, axis=-1)) ** 2 / np.dot(taper, taper)


def _stationary_power(signal):
    """지속적으로 나타나는 성분을 보기 위해 시간 중앙값을 사용한다."""
    return np.median(_window_power(signal, TONAL_WINDOW, TONAL_WINDOW // 2), axis=0)


def _tonal_features(power):
    """광대역 음색과 주변 대역보다 두드러지는 좁은 주파수 성분을 나타낸다."""
    log_power = np.log(np.maximum(power, FLOOR))
    broad = gaussian_filter1d(log_power, 12)
    # 약 31~7,500 Hz. 4빈 단위 최대값으로 미세한 회전수 오차를 흡수한다.
    peak = (log_power - broad)[8:1928].reshape(-1, 4).max(axis=1)
    # 배경의 전체 크기에 영향받지 않는 넓은 대역의 스펙트럼 모양.
    shape = broad[8:1928].reshape(-1, 16)
    shape = shape.mean(axis=1)
    shape -= np.median(shape)
    return np.concatenate((peak, shape))


def _modulation_features(signal):
    """대역별 에너지 포락선에서 약 2~100 Hz의 반복 변화를 구한다."""
    spectrum = _window_power(signal, MODULATION_WINDOW, MODULATION_HOP)
    bins = np.fft.rfftfreq(MODULATION_WINDOW, 1 / FS)
    band_power = np.array([
        spectrum[:, (bins >= lo) & (bins < hi)].sum(axis=1)
        for lo, hi in zip(ENVELOPE_BANDS_HZ[:-1], ENVELOPE_BANDS_HZ[1:])
    ])
    log_band = np.log(np.maximum(band_power, FLOOR))
    center = np.median(log_band, axis=1, keepdims=True)
    bands = np.clip(log_band - center, -3, 3)
    periodicity = []
    for trace in bands:
        psd = _window_power(trace, ENVELOPE_WINDOW, ENVELOPE_WINDOW // 2).mean(axis=0)
        psd = psd[2:102]
        normalized = psd / max(float(psd.mean()), FLOOR)
        periodicity.append(np.log1p(normalized.reshape(-1, 2).mean(axis=1)))
    return np.concatenate(periodicity)


def _noise_references(machine):
    """보조 ZIP 녹음에서 소음 종류별 중앙 파워를 만든다."""
    grouped = {}
    with zipfile.ZipFile(DCASE_DIR / f"dev_{machine}.zip") as archive:
        for path in sorted(archive.namelist()):
            if "/supplemental/" not in path or not path.endswith(".wav"):
                continue
            name = path.rsplit("/", 1)[-1].removesuffix(".wav")
            fields = name.split("_")
            if len(fields) < 4 or fields[2] != "noise":
                continue
            with wave.open(io.BytesIO(archive.read(path))) as audio:
                if (audio.getframerate(), audio.getnchannels(), audio.getsampwidth()) != (FS, 1, 2):
                    raise ValueError(f"보조 WAV는 16 kHz 모노 PCM16이어야 합니다: {name}")
                signal = np.frombuffer(audio.readframes(audio.getnframes()), dtype="<i2")
            power = _stationary_power(signal.astype(np.float32) / 32768)
            # 보조 파일 사이의 녹음 레벨 차이는 파워 모양 비교에서 제거한다.
            power /= max(float(power.sum()), FLOOR)
            attr = "_".join(fields[4:])
            grouped.setdefault(attr, []).append(power)
    if not grouped:
        raise ValueError(f"{machine} ZIP에서 보조 소음 녹음을 찾을 수 없습니다.")
    return {attr: np.median(values, axis=0) for attr, values in grouped.items()}


def _suppress_background(power, attribute, references):
    """알려진 소음 종류나 지속적인 피크가 맞는 소음의 일부를 뺀다."""
    smooth = gaussian_filter1d(power, 12)
    band = slice(20, 1280)
    if attribute not in references:
        # 넓은 파워 곡선에는 설비 자체의 영향도 남는다. 좁은 배경음
        # 피크가 녹음에도 있는지 비교하면 미등록 소음도 찾을 수 있다.
        focus = slice(20, 1024)
        log_power = np.log(np.maximum(power, FLOOR))
        contrast = (log_power - gaussian_filter1d(log_power, 12))[focus]
        agreement = {}
        for name, profile in references.items():
            log_profile = np.log(np.maximum(profile, FLOOR))
            peaks = (log_profile - gaussian_filter1d(log_profile, 12))[focus]
            weight = np.maximum(peaks - np.quantile(peaks, 0.97), 0)
            agreement[name] = np.dot(contrast, weight) / max(float(weight.sum()), FLOOR)
        attribute = max(agreement, key=agreement.get)
    profile = gaussian_filter1d(references[attribute], 3)
    smooth_profile = gaussian_filter1d(profile, 12)
    level = np.quantile(smooth[band] / np.maximum(smooth_profile[band], FLOOR), 0.25)
    # 바닥을 남겨 보조 녹음과 일치하지 않는 결함 성분이 과하게 없어지는 일을 줄인다.
    return np.maximum(power - 0.8 * level * profile, 0.2 * power)


def spectral_features(machine, waves, attributes=None):
    """녹음 순서대로 tonal, modulation, suppressed 특징 행렬을 반환한다."""
    if attributes is None:
        attributes = [""] * len(waves)
    references = _noise_references(machine)
    features = {"tonal": [], "modulation": [], "suppressed": []}
    for signal, attr in zip(waves, attributes, strict=True):
        signal = np.asarray(signal, dtype=np.float32)
        power = _stationary_power(signal)
        features["tonal"].append(_tonal_features(power))
        features["modulation"].append(_modulation_features(signal))
        suppressed = _suppress_background(power, attr, references)
        features["suppressed"].append(_tonal_features(suppressed))
    return {name: np.asarray(rows, dtype=np.float32) for name, rows in features.items()}
