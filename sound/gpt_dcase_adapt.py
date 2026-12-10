"""DCASE 정상·배경음 구분 학습과 새 조건 정상 참조군 보강.

시험 전에 고정한 주 후보는 정상/배경음 대조학습 특징과 로그멜 특징의
조건 보강 kNN 점수를 각각 정상 보정한 뒤 2:1로 결합한다. 재구성만
학습한 모델과 대조학습 모델, 보강 전후를 함께 기록한다. 두 기계 모두
기준 정상 900개와 실제 보조 배경음으로 학습하고, 기준 정상 90개와
새 조건 정상 10개만 경보 보정에 쓴다. 10개는 하나씩 빼고 점수를 낸다.
목표는 각 공식 시험 조건에서 오경보 2/50 이하와 검출 40/50 이상이다.
"""
import io
import json
import platform
import time
import wave
import zipfile

import numpy as np
import torch
import torch.nn.functional as nnf
from sklearn.metrics import roc_auc_score
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits
from torch import nn

import features as F
from gpt_dcase_experiment import (
    BASELINE, DOMAINS, MACHINES, PERCENTILE, ROOT, condition_rows, distance_score,
    evaluate, fuse, knn_scores, normalize_scores, split_indices,
)


OUTPUT = ROOT / 'reports/b-sound/gpt-dcase-2026-11-09-adapt.json'
PRIMARY = 'trained_supported_fusion'
EPOCHS = 18
BATCH = 128
FRAMES = 64
STRIDE = 48
SEED = 20261109


def background(machine):
    """공식 ZIP에 포함된 실측 배경음만 읽는다."""
    with zipfile.ZipFile(F.DCASE_DIR / f'dev_{machine}.zip') as archive:
        files = sorted(name for name in archive.namelist()
                       if '/supplemental/section_00_noise_' in name and name.endswith('.wav'))
        signals = []
        for name in files:
            with wave.open(io.BytesIO(archive.read(name))) as wav:
                if (wav.getframerate(), wav.getnchannels(), wav.getsampwidth()) != (F.FS, 1, 2):
                    raise ValueError(f'지원되지 않는 배경음: {name}')
                pcm = np.frombuffer(wav.readframes(wav.getnframes()), dtype='<i2')
            signals.append(pcm.astype(np.float32) / 32768)
    if len(signals) != 100:
        raise ValueError(f'{machine}: 배경음 100개 필요, 실제 {len(signals)}개')
    return signals


def extract(waves):
    """클립 로그멜 통계와 겹치는 2초 구간의 상대 스펙트럼을 만든다."""
    clips, patches = [], []
    for samples in waves:
        mel = F.log_mel(samples).astype(np.float32)
        rms = np.log(np.sqrt(np.mean(samples ** 2)) + 1e-10)
        clips.append(np.r_[mel.mean(axis=1), mel.std(axis=1), rms])
        starts = list(range(0, mel.shape[1] - FRAMES + 1, STRIDE))
        last = mel.shape[1] - FRAMES
        if starts[-1] != last:
            starts.append(last)
        blocks = np.stack([mel[:, start:start + FRAMES] for start in starts])
        patches.append(blocks - blocks.mean(axis=(1, 2), keepdims=True))
    return np.stack(clips), np.stack(patches)


class PatchEncoder(nn.Module):
    """2초 로그멜 구간의 압축 표현, 복원 및 학습용 분류기를 구성한다."""

    def __init__(self, attributes):
        """주파수와 시간 방향의 구간 패턴을 함께 보존한다."""
        super().__init__()
        self.encoder = nn.Sequential(
            nn.Conv2d(1, 8, 5, stride=2, padding=2), nn.GroupNorm(2, 8), nn.SiLU(),
            nn.Conv2d(8, 16, 3, stride=2, padding=1), nn.GroupNorm(4, 16), nn.SiLU(),
            nn.Conv2d(16, 24, 3, stride=2, padding=1), nn.GroupNorm(4, 24), nn.SiLU(),
            nn.Flatten(), nn.Linear(24 * 8 * 8, 64), nn.LayerNorm(64),
        )
        self.decoder = nn.Sequential(
            nn.Linear(64, 24 * 8 * 8), nn.SiLU(), nn.Unflatten(1, (24, 8, 8)),
            nn.ConvTranspose2d(24, 16, 4, stride=2, padding=1), nn.SiLU(),
            nn.ConvTranspose2d(16, 8, 4, stride=2, padding=1), nn.SiLU(),
            nn.ConvTranspose2d(8, 1, 4, stride=2, padding=1),
        )
        self.role = nn.Linear(64, 3)
        self.attribute = nn.Linear(64, attributes)
        self.project = nn.Sequential(nn.Linear(64, 64), nn.SiLU(), nn.Linear(64, 32))

    def forward(self, x):
        """학습과 평가에 공통으로 쓰는 복원과 압축 특징을 반환한다."""
        latent = self.encoder(x)
        return latent, self.decoder(latent)


def contrastive_loss(latent, roles):
    """동일 설비 구간끼리 가깝게, 별도 설비·배경음과는 멀게 학습한다."""
    unit = nnf.normalize(latent, dim=1)
    logits = unit @ unit.T / 0.1
    diagonal = torch.eye(len(roles), dtype=torch.bool)
    positive = (roles[:, None] == roles[None, :]) & ~diagonal
    log_probability = logits - logits.masked_fill(diagonal, -torch.inf).logsumexp(dim=1, keepdim=True)
    return -(log_probability.masked_fill(~positive, 0).sum(dim=1) / positive.sum(dim=1).clamp_min(1)).mean()


def train(patches, roles, attrs, *, use_noise):
    """고정 에포크로 학습하고 공식 시험 녹음과 정답은 받지 않는다."""
    torch.manual_seed(SEED)
    model = PatchEncoder(int(attrs.max()) + 1).to(memory_format=torch.channels_last)
    opt = torch.optim.AdamW(model.parameters(), lr=1e-3)
    normal = torch.where(roles < 2)[0]
    noise = torch.where(roles == 2)[0]
    sampler = torch.Generator().manual_seed(SEED)
    for epoch in range(EPOCHS):
        order = normal[torch.randperm(len(normal), generator=sampler)]
        for selected in order.split(BATCH):
            if use_noise:
                noise_rows = noise[torch.randint(len(noise), (max(1, len(selected) // 4),), generator=sampler)]
                rows = torch.cat([selected, noise_rows])
            else:
                rows = selected
            x = patches[rows].contiguous(memory_format=torch.channels_last)
            latent, reconstruction = model(x)
            count = len(selected)
            loss = nnf.mse_loss(reconstruction[:count], x[:count])
            if use_noise:
                loss = (loss + 0.4 * nnf.cross_entropy(model.role(latent), roles[rows])
                        + 0.2 * nnf.cross_entropy(model.attribute(latent[:count]), attrs[selected])
                        + 0.15 * contrastive_loss(model.project(latent), roles[rows]))
            opt.zero_grad(set_to_none=True)
            loss.backward()
            opt.step()
        if epoch == 0 or (epoch + 1) % 6 == 0:
            print(f'{"contrastive" if use_noise else "reconstruction"} epoch {epoch + 1}/{EPOCHS}', flush=True)
    return model.eval()


def training_tensors(inputs):
    """적합용 정상과 별도 배경음을 모으고 정상 적합분으로 입력을 표준화한다."""
    normal, noise, roles, attrs = [], [], [], []
    all_attrs = sorted({f'{m}/{a}' for m, item in inputs.items()
                        for a in item['data']['attr'][item['fit']]})
    attr_ids = {a: i for i, a in enumerate(all_attrs)}
    for i, (machine, item) in enumerate(inputs.items()):
        selected = item['patches'][item['fit']]
        count = selected.shape[1]
        normal.append(selected.reshape(-1, F.N_MELS, FRAMES))
        roles.extend([i] * (len(selected) * count))
        attrs.extend(np.repeat([attr_ids[f'{machine}/{a}'] for a in item['data']['attr'][item['fit']]], count))
        _, noise_patches = extract(background(machine))
        noise.append(noise_patches.reshape(-1, F.N_MELS, FRAMES))
    normal = np.concatenate(normal)
    noise = np.concatenate(noise)
    mean = normal.mean(axis=(0, 2), keepdims=True)
    std = np.maximum(normal.std(axis=(0, 2), keepdims=True), 0.1)
    patches = (np.concatenate([normal, noise]) - mean) / std
    roles.extend([2] * len(noise))
    attrs.extend([0] * len(noise))
    return torch.from_numpy(patches[:, None]), torch.tensor(roles), torch.tensor(attrs), mean, std


@torch.inference_mode()
def encode(model, patches, mean, std):
    """각 클립의 압축 특징 평균·표준편차와 구간 복원 오차를 구한다."""
    clips, count, _, _ = patches.shape
    x = (patches.reshape(-1, F.N_MELS, FRAMES) - mean) / std
    embeddings, errors = [], []
    for batch in torch.from_numpy(x[:, None]).split(BATCH):
        latent, reconstructed = model(batch.contiguous(memory_format=torch.channels_last))
        embeddings.append(latent.numpy())
        errors.append((batch - reconstructed).square().mean(dim=(1, 2, 3)).numpy())
    vectors = np.concatenate(embeddings).reshape(clips, count, -1)
    return np.c_[vectors.mean(axis=1), vectors.std(axis=1)], np.concatenate(errors).reshape(clips, count).mean(axis=1)


def grouped_reference(vectors, fit, target, attrs):
    """새 조건 중심에 가까운 기준 조건의 정상 편차를 절반으로 옮긴다."""
    source_groups = [vectors[fit[attrs[fit] == a]] for a in np.unique(attrs[fit])]
    centers = np.stack([rows.mean(axis=0) for rows in source_groups])
    banks = [vectors[target]]
    for attribute in np.unique(attrs[target]):
        group = vectors[target[attrs[target] == attribute]]
        center = group.mean(axis=0)
        match = np.argmin(np.square(centers - center).mean(axis=1))
        banks.append(center + 0.5 * (source_groups[match] - centers[match]))
    return np.concatenate(banks)


def supported_scores(features, item):
    """기준 조건의 실측 정상과 새 조건에 정렬된 정상 참조군으로 점수를 낸다."""
    fit, val, target = item['fit'], item['val'], item['target']
    attrs = item['data']['attr']
    vectors = StandardScaler().fit(features[fit]).transform(features)
    source = distance_score(vectors, vectors[fit], 3)
    target_score = distance_score(vectors, grouped_reference(vectors, fit, target, attrs), 3)
    target_calibration = np.array([
        distance_score(vectors[[i]], grouped_reference(vectors, fit, target[target != i], attrs), 3)[0]
        for i in target
    ])
    return {'source': normalize_scores(source, source[val]),
            'target': normalize_scores(target_score, target_calibration)}


def score_candidates(item, plain, learned):
    """고정 결합 및 학습·참조군을 분리한 비교 점수를 만든다."""
    fit, val, target = item['fit'], item['val'], item['target']
    simple = knn_scores(learned[0], fit, val, target)
    supported = supported_scores(learned[0], item)
    raw = supported_scores(item['clips'], item)
    reconstruction = {'source': normalize_scores(learned[1], learned[1][val]),
                      'target': normalize_scores(learned[1], learned[1][target])}
    return {'ae_reference': supported_scores(plain[0], item), 'contrastive_knn': simple,
            'contrastive_supported': supported, 'logmel_supported': raw,
            'reconstruction_error': reconstruction, PRIMARY: fuse([supported, raw], [2, 1])}


def official_metrics(data, candidates):
    """조건별 보정 점수를 합쳐 대회 정의의 AUC와 pAUC도 계산한다."""
    source, target = (condition_rows(data, name) for name in DOMAINS)
    labels = {domain: (data['label'][rows] == 'anomaly').astype(int)
              for domain, rows in zip(DOMAINS, (source, target))}
    truth = np.r_[labels['source'], labels['target']]
    output = {}
    for name, scores in candidates.items():
        values = {domain: scores[domain][0][rows] - np.percentile(scores[domain][1], PERCENTILE)
                  for domain, rows in zip(DOMAINS, (source, target))}
        all_scores = np.r_[values['source'], values['target']]
        output[name] = {'pauc': round(float(roc_auc_score(truth, all_scores, max_fpr=0.1)), 4)}
        for domain in DOMAINS:
            normal = values[domain][labels[domain] == 0]
            faults = all_scores[truth == 1]
            auc = roc_auc_score(np.r_[np.zeros(len(normal)), np.ones(len(faults))], np.r_[normal, faults])
            output[name][f'auc_{domain}'] = round(float(auc), 4)
    return output


def main():
    """특징 학습과 보정을 마친 뒤 공식 원본 시험 결과를 독립 JSON에 기록한다."""
    started = time.perf_counter()
    torch.set_num_threads(4)
    baseline = json.loads(BASELINE.read_text(encoding='utf-8'))
    inputs, pending = {}, {}
    with threadpool_limits(limits=4):
        for machine in MACHINES:
            print(f'{machine}: log-mel', flush=True)
            data = F.load_dcase(machine)
            fit, val, target = split_indices(data)
            clips, patches = extract(data['waves'])
            inputs[machine] = dict(data=data, fit=fit, val=val, target=target, clips=clips, patches=patches)
            del data['waves']
        x, role, attr, mean, std = training_tensors(inputs)
        plain = train(x, role, attr, use_noise=False)
        learned = train(x, role, attr, use_noise=True)
        for machine, item in inputs.items():
            print(f'{machine}: calibrated scores', flush=True)
            pending[machine] = score_candidates(item, encode(plain, item['patches'], mean, std),
                                                encode(learned, item['patches'], mean, std))
    results = {'primary': PRIMARY, 'epochs': EPOCHS, 'seed': SEED, 'calibration_percentile': PERCENTILE,
               'target_criterion': {'max_false_alarms_of_50': 2, 'min_detections_of_50': 40},
               'environment': {'python': platform.python_version(), 'torch': str(torch.__version__)},
               'exploratory_repeat': True, 'machines': {}}
    for machine, candidates in pending.items():
        data = inputs[machine]['data']
        metrics = evaluate(data, candidates, baseline[machine]['A_clip_t2'])
        results['machines'][machine] = {'within_condition': metrics, 'dcase': official_metrics(data, candidates)}
        for name, domains in metrics.items():
            print(machine, name, ' | '.join(f'{dom}: AUC {v["auc"]:.3f}, '
                  f'FA {v["false_alarm"]:.0%}, DET {v["detection"]:.0%}' for dom, v in domains.items()), flush=True)
    results['runtime_s'] = round(time.perf_counter() - started, 1)
    OUTPUT.write_text(json.dumps(results, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
