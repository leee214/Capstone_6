"""AudioSet 사전학습 PANNs MobileNetV1과 CED-Mini에서 고정 특징을 추출한다.

PANNs의 추론 구조를 사용한다.
https://github.com/qiuqiangkong/audioset_tagging_cnn
https://doi.org/10.5281/zenodo.3987831

The MIT License
Copyright (c) 2018-2020 Qiuqiang Kong

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in
all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
THE SOFTWARE.
"""

import argparse
import hashlib
import io
import math
import shutil
import tempfile
from pathlib import Path
from urllib.request import urlopen
import wave
import zipfile

import numpy as np
from scipy.signal import resample_poly
import torch
from torch import nn

from features import DATA_ROOT, DCASE_DIR, FS, mel_filterbank


CHECKPOINT = DATA_ROOT / "models" / "MobileNetV1_mAP=0.389.pth"
CHECKPOINT_URL = (
    "https://zenodo.org/records/3987831/files/MobileNetV1_mAP%3D0.389.pth?download=1"
)
CHECKPOINT_MD5 = "a419303e1c88aa1b9d2ac3811563d371"
FEATURE_KEY = "panns_mobilenetv1"
FEATURE_DIM = 1024
MODEL_FS = 32000
MODEL_NFFT = 1024
MODEL_HOP = 320
CED_KEY = "ced_mini"
CED_DIM = 256
CED_REVISION = "26c3ebcae85d4330f4fc26763f029539a3afcda0"
CED_CHECKPOINT = DATA_ROOT / "models" / "ced-mini-26c3ebc.safetensors"
CED_URL = f"https://huggingface.co/mispeech/ced-mini/resolve/{CED_REVISION}/model.safetensors"
CED_SHA256 = "e4070d02ca53ec7a1df83bbf779a0e70bc2bbc0a9bacde6330e1dc37c990b215"


def checkpoint_file(path, url, algorithm, expected_digest):
    """저장소 밖의 공식 가중치를 확인하고, 없으면 다운로드한다."""
    if path.is_file():
        verify_checkpoint(path, algorithm, expected_digest)
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temporary:
        pending = Path(temporary.name)
    try:
        with urlopen(url, timeout=90) as source, pending.open("wb") as output:
            shutil.copyfileobj(source, output)
        verify_checkpoint(pending, algorithm, expected_digest)
        pending.replace(path)
    finally:
        pending.unlink(missing_ok=True)
    return path


def verify_checkpoint(path, algorithm, expected_digest):
    """가중치 파일의 공식 배포 해시를 대조한다."""
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, algorithm).hexdigest()
    if digest != expected_digest:
        raise ValueError(f"가중치 해시 불일치: {path}")


def depthwise_block(in_channels, out_channels, pool):
    """깊이별 합성곱과 채널 혼합을 수행하는 블록을 구성한다."""
    return nn.Sequential(
        nn.Conv2d(in_channels, in_channels, 3, padding=1, groups=in_channels, bias=False),
        nn.AvgPool2d(pool),
        nn.BatchNorm2d(in_channels),
        nn.ReLU(inplace=True),
        nn.Conv2d(in_channels, out_channels, 1, bias=False),
        nn.BatchNorm2d(out_channels),
        nn.ReLU(inplace=True),
    )


class PannsEmbedding(nn.Module):
    """공식 가중치로 1,024차원 클립 특징을 계산한다."""

    def __init__(self):
        """체크포인트에서 추론용 합성곱, 정규화, 멜 필터를 읽는다."""
        super().__init__()
        path = checkpoint_file(CHECKPOINT, CHECKPOINT_URL, "md5", CHECKPOINT_MD5)
        checkpoint = torch.load(path, map_location="cpu", weights_only=True)["model"]
        self.register_buffer("mel", checkpoint["logmel_extractor.melW"], persistent=False)
        self.register_buffer("window", torch.hann_window(MODEL_NFFT), persistent=False)
        self.bn0 = nn.BatchNorm2d(64)
        self.features = nn.Sequential(
            nn.Sequential(
                nn.Conv2d(1, 32, 3, padding=1, bias=False),
                nn.AvgPool2d(2),
                nn.BatchNorm2d(32),
                nn.ReLU(inplace=True),
            ),
            depthwise_block(32, 64, 1),
            depthwise_block(64, 128, 2),
            depthwise_block(128, 128, 1),
            depthwise_block(128, 256, 2),
            depthwise_block(256, 256, 1),
            depthwise_block(256, 512, 2),
            *(depthwise_block(512, 512, 1) for _ in range(5)),
            depthwise_block(512, 1024, 2),
            depthwise_block(1024, 1024, 1),
        )
        self.fc1 = nn.Linear(1024, FEATURE_DIM)
        self.load_state_dict({key: checkpoint[key] for key in self.state_dict()})
        self.to(memory_format=torch.channels_last)
        self.eval()

    def forward(self, waves):
        """32 kHz 파형의 로그 멜을 계산하고 시간 평균과 최댓값을 모은다."""
        spectrum = torch.stft(
            waves, n_fft=MODEL_NFFT, hop_length=MODEL_HOP, window=self.window,
            return_complex=True,
        )
        power = spectrum.abs().square().transpose(1, 2)
        logmel = (power @ self.mel).clamp_min_(1e-10).log10_().mul_(10)
        normalized = self.bn0(logmel.transpose(1, 2).unsqueeze(-1)).transpose(1, 3)
        activation = self.features(normalized.contiguous(memory_format=torch.channels_last))
        frames = activation.mean(dim=-1)
        return self.fc1(frames.amax(dim=-1) + frames.mean(dim=-1)).relu_()

    @torch.inference_mode()
    def extract(self, waves, sample_rate=FS):
        """동일 길이의 모노 파형을 배치로 받아 클립별 특징을 반환한다."""
        samples = np.asarray(waves, dtype=np.float32)
        if samples.ndim == 1:
            samples = samples[np.newaxis]
        if samples.ndim != 2 or not samples.shape[1] or sample_rate <= 0:
            raise ValueError("길이가 같은 비어 있지 않은 모노 파형이 필요하다.")
        if sample_rate != MODEL_FS:
            gcd = math.gcd(sample_rate, MODEL_FS)
            samples = resample_poly(samples, MODEL_FS // gcd, sample_rate // gcd, axis=-1)
        minimum = MODEL_HOP * 32
        if samples.shape[1] < minimum:
            samples = np.pad(samples, ((0, 0), (0, minimum - samples.shape[1])))
        return self(torch.from_numpy(samples).to(self.mel.device)).cpu().numpy()


class CedMiniEmbedding(nn.Module):
    """Xiaomi CED-Mini의 패치 특징을 추출하고 시간·주파수 축에서 평균한다.

    체크포인트 및 모델 구성은 https://huggingface.co/mispeech/ced-mini (Apache-2.0).
    표준 PyTorch 레이어를 사용하며 체크포인트의 Python 코드를 실행하지 않는다.
    """

    def __init__(self):
        """가중치 이름을 PyTorch TransformerEncoderLayer 구조에 맞춰 읽는다."""
        from safetensors.torch import load_file

        super().__init__()
        source = load_file(checkpoint_file(CED_CHECKPOINT, CED_URL, "sha256", CED_SHA256))
        self.init_bn = nn.BatchNorm2d(64)
        self.patch = nn.Conv2d(1, CED_DIM, kernel_size=16, stride=16)
        self.blocks = nn.Sequential(*(
            nn.TransformerEncoderLayer(
                CED_DIM, 4, 4 * CED_DIM, dropout=0, activation="gelu",
                layer_norm_eps=1e-6, batch_first=True, norm_first=True,
            )
            for _ in range(12)
        ))
        self.norm = nn.LayerNorm(CED_DIM, eps=1e-6)
        self.register_buffer("freq_pos", source["encoder.freq_pos_embed"], persistent=False)
        self.register_buffer("time_pos", source["encoder.time_pos_embed"], persistent=False)
        self.register_buffer("window", torch.hann_window(512), persistent=False)
        mel = torch.from_numpy(mel_filterbank(fs=FS, n_fft=512).astype(np.float32).T)
        self.register_buffer("mel", mel, persistent=False)
        self.init_bn.load_state_dict({
            key: source[f"encoder.init_bn.{key}"] for key in self.init_bn.state_dict()
        })
        self.patch.load_state_dict({
            key: source[f"encoder.patch_embed.proj.{key}"] for key in self.patch.state_dict()
        })
        self.norm.load_state_dict({
            key: source[f"encoder.norm.{key}"] for key in self.norm.state_dict()
        })
        names = {
            "self_attn.in_proj_weight": "attn.qkv.weight",
            "self_attn.in_proj_bias": "attn.qkv.bias",
            "self_attn.out_proj.weight": "attn.proj.weight",
            "self_attn.out_proj.bias": "attn.proj.bias",
            "linear1.weight": "mlp.fc1.weight",
            "linear1.bias": "mlp.fc1.bias",
            "linear2.weight": "mlp.fc2.weight",
            "linear2.bias": "mlp.fc2.bias",
        }
        for i, layer in enumerate(self.blocks):
            layer.load_state_dict({
                key: source[f"encoder.blocks.{i}.{names.get(key, key)}"]
                for key in layer.state_dict()
            })
        self.eval()

    def forward(self, waves):
        """16 kHz 파형을 로그 멜과 256차원 클립 특징으로 변환한다."""
        spectrum = torch.stft(waves, n_fft=512, hop_length=160, window=self.window, return_complex=True)
        power = spectrum.abs().square().transpose(1, 2) @ self.mel
        logmel = power.clamp_min_(1e-10).log10_().mul_(10)
        logmel = torch.maximum(logmel, logmel.amax(dim=(1, 2), keepdim=True) - 120)
        normalized = self.init_bn(logmel.transpose(1, 2).unsqueeze(2)).transpose(1, 2)
        patches = self.patch(normalized)
        tokens = patches + self.freq_pos + self.time_pos[..., :patches.shape[-1]]
        tokens = tokens.flatten(2).transpose(1, 2).contiguous()
        return self.norm(self.blocks(tokens)).mean(dim=1)

    @torch.inference_mode()
    def extract(self, waves, sample_rate=FS):
        """동일 길이의 모노 파형 배치에서 처음 10초의 특징을 구한다."""
        samples = np.asarray(waves, dtype=np.float32)
        if samples.ndim == 1:
            samples = samples[np.newaxis]
        if samples.ndim != 2 or not samples.shape[1] or sample_rate <= 0:
            raise ValueError("길이가 같은 비어 있지 않은 모노 파형이 필요하다.")
        samples = samples[:, :10 * sample_rate]
        if sample_rate != FS:
            gcd = math.gcd(sample_rate, FS)
            samples = resample_poly(samples, FS // gcd, sample_rate // gcd, axis=-1)
        minimum = 16 * 160
        if samples.shape[1] < minimum:
            samples = np.pad(samples, ((0, 0), (0, minimum - samples.shape[1])))
        return self(torch.from_numpy(samples).to(self.mel.device)).cpu().numpy()


def archive_waves(archive, names):
    """공식 ZIP의 모노 PCM WAV를 float32 파형으로 읽는다."""
    waves = []
    for name in names:
        with wave.open(io.BytesIO(archive.read(name))) as handle:
            if (handle.getframerate(), handle.getnchannels(), handle.getsampwidth()) != (FS, 1, 2):
                raise ValueError(f"지원되지 않는 DCASE WAV 형식: {name}")
            samples = np.frombuffer(handle.readframes(handle.getnframes()), dtype="<i2")
        waves.append(samples.astype(np.float32) / 32768.0)
    return np.stack(waves)


def load_embeddings(machine, batch_size=12):
    """load_dcase와 같은 정렬로 PANNs 특징을 읽거나 캐시를 만든다."""
    return load_archive_embeddings(machine, batch_size, FEATURE_KEY, FEATURE_DIM, PannsEmbedding)


def load_ced_embeddings(machine, batch_size=12):
    """load_dcase와 같은 정렬로 CED-Mini 특징을 읽거나 캐시를 만든다."""
    return load_archive_embeddings(machine, batch_size, CED_KEY, CED_DIM, CedMiniEmbedding)


def load_archive_embeddings(machine, batch_size, feature_key, feature_dim, encoder_type):
    """기종별 공식 ZIP의 특징 배열을 저장소 밖에 캐시한다."""
    if machine not in ("fan", "gearbox") or batch_size < 1:
        raise ValueError("fan 또는 gearbox와 양수 배치 크기가 필요하다.")
    source = DCASE_DIR / f"dev_{machine}.zip"
    cache_dir = DATA_ROOT / "dcase2025-task2" / "gpt-cache"
    cache = cache_dir / f"{feature_key}-v1-{machine}.npz"
    with zipfile.ZipFile(source) as archive:
        entries = sorted(
            (entry for entry in archive.infolist()
             if entry.filename.endswith(".wav") and Path(entry.filename).parent.name in ("train", "test")),
            key=lambda entry: entry.filename,
        )
        names = [entry.filename for entry in entries]
        checksums = [entry.CRC for entry in entries]
        if cache.is_file():
            with np.load(cache, allow_pickle=False) as stored:
                values = stored[feature_key]
                if (np.array_equal(stored["names"], names)
                        and np.array_equal(stored["checksums"], checksums)
                        and values.shape == (len(names), feature_dim)):
                    return {feature_key: values}
        encoder = encoder_type()
        vectors = []
        for start in range(0, len(names), batch_size):
            waves = archive_waves(archive, names[start:start + batch_size])
            vectors.append(encoder.extract(waves))
    values = np.concatenate(vectors)
    cache_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=cache_dir, suffix=".npz", delete=False) as temporary:
        pending = Path(temporary.name)
    try:
        np.savez(pending, names=names, checksums=checksums, **{feature_key: values})
        pending.replace(cache)
    finally:
        pending.unlink(missing_ok=True)
    return {feature_key: values}


def main():
    """DCASE 팬·기어박스의 고정 임베딩 캐시를 준비한다."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--machine", choices=("fan", "gearbox"))
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--encoder", choices=("panns", "ced"), default="panns")
    args = parser.parse_args()
    torch.set_num_threads(args.threads)
    load = load_embeddings if args.encoder == "panns" else load_ced_embeddings
    for machine in (args.machine,) if args.machine else ("fan", "gearbox"):
        for key, values in load(machine).items():
            print(machine, key, values.shape, flush=True)


if __name__ == "__main__":
    main()
