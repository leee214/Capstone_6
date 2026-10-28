"""공기압축기 기초 실험 (중간 보고서용). 결과: reports/b-sound/results.json

실험
 S1 상태별 Welch 파워 스펙트럼, 정상 대비 차이가 큰 주파수 대역
 S2 녹음 번호 인접도 분석: 같은 상태 안에서 번호가 가까운 녹음끼리 더 비슷한지(연속 녹음 여부 간접 확인)
 S3 공기압축기 원인 8종 분류: 무작위 분할 vs 녹음 번호 구간 분할
 S4 정상음만 사용한 이상 탐지: 마할라노비스 거리(Hotelling T²), PCA, 오토인코더, X̄-R 관리도(AUC, 관리한계 판정률)
"""
import json
import sys
import time
from pathlib import Path

import numpy as np
import torch
from sklearn.covariance import LedoitWolf
from sklearn.decomposition import PCA
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.ensemble import RandomForestClassifier

sys.path.insert(0, str(Path(__file__).resolve().parent))
import features as F  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'reports/b-sound/results.json'
SEED = 0


def classify(train_x, train_y, test_x, test_y, classes):
    """로지스틱 회귀와 랜덤 포레스트 두 가지로 정확도·macro-F1·혼동행렬."""
    result = {}
    models = {
        'logistic': make_pipeline(StandardScaler(), LogisticRegression(max_iter=3000, C=1.0)),
        'random_forest': RandomForestClassifier(n_estimators=300, random_state=SEED, n_jobs=-1),
    }
    for name, model in models.items():
        model.fit(train_x, train_y)
        pred = model.predict(test_x)
        result[name] = dict(accuracy=float(accuracy_score(test_y, pred)),
                            macro_f1=float(f1_score(test_y, pred, average='macro')),
                            confusion=confusion_matrix(test_y, pred, labels=classes).tolist(),
                            labels=classes)
    return result


def s1_spectrum(waves, labels):
    """상태별 평균 PSD와, 정상 대비 로그 PSD 차이가 큰 대역."""
    freqs = None
    mean_db = {}
    for cls in F.COMPRESSOR_CLASSES:
        spectra = []
        for x in [w for w, l in zip(waves, labels) if l == cls]:
            freqs, p = F.psd(x)
            spectra.append(10 * np.log10(p + 1e-14))
        mean_db[cls] = np.mean(spectra, axis=0)
    bands = [(0, 200), (200, 500), (500, 1000), (1000, 2000), (2000, 4000), (4000, 8000)]
    diff = {}
    for cls in F.COMPRESSOR_CLASSES[1:]:
        d = np.abs(mean_db[cls] - mean_db['Healthy'])
        diff[cls] = {f'{lo}-{hi}Hz': float(d[(freqs >= lo) & (freqs < hi)].mean()) for lo, hi in bands}
        diff[cls]['share_above_200Hz'] = float(d[freqs >= 200].sum() / d.sum())
    return dict(freqs_hz=freqs[::8].tolist(),
                mean_psd_db={k: v[::8].round(2).tolist() for k, v in mean_db.items()},
                mean_abs_db_diff_vs_healthy=diff)


def s2_adjacency(feats, labels, index):
    """같은 상태에서 녹음 번호 차이별 평균 특징 거리. 가까운 번호가 더 비슷하면 연속 녹음 가능성."""
    z = StandardScaler().fit_transform(feats)
    out = {}
    for cls in F.COMPRESSOR_CLASSES:
        m = labels == cls
        order = np.argsort(index[m])
        v = z[m][order]
        d1 = np.linalg.norm(v[1:] - v[:-1], axis=1).mean()
        rng = np.random.default_rng(SEED)
        perm = rng.permutation(len(v))
        dr = np.linalg.norm(v[perm[1:]] - v[perm[:-1]], axis=1).mean()
        out[cls] = dict(adjacent=float(d1), random_pair=float(dr), ratio=float(d1 / dr))
    return out


def block_split(labels, index, train=0.7, val=0.15):
    """상태마다 녹음 번호 순으로 앞 70% 학습, 다음 15% 검증, 마지막 15% 시험."""
    tr, va, te = [], [], []
    for cls in np.unique(labels):
        idx = np.where(labels == cls)[0]
        idx = idx[np.argsort(index[idx])]
        a, b = int(len(idx) * train), int(len(idx) * (train + val))
        tr += idx[:a].tolist(); va += idx[a:b].tolist(); te += idx[b:].tolist()
    return np.array(tr), np.array(va), np.array(te)


def xbar_r(train_normal_frames, test_frames, n=5):
    """X̄-R 관리도: 1초 구간 특징의 부분군(n=5) 평균·범위로 관리한계를 만들고, 클립이 한계를 벗어난 정도를 점수로."""
    A2, D3, D4 = 0.577, 0.0, 2.114

    def subgroups(frames):
        k = len(frames) // n
        g = np.array(frames[:k * n]).reshape(k, n, -1)
        return g.mean(1), g.max(1) - g.min(1)

    xbars, ranges = zip(*[subgroups(f) for f in train_normal_frames])
    xbar_bar = np.concatenate(xbars).mean(0)
    r_bar = np.concatenate(ranges).mean(0)
    ucl, lcl = xbar_bar + A2 * r_bar, xbar_bar - A2 * r_bar
    r_ucl = D4 * r_bar
    width = (ucl - lcl) / 2 + 1e-9
    scores, flags = [], []
    for f in test_frames:
        xb, rg = subgroups(f)
        exceed = np.maximum(np.abs(xb - xbar_bar) / width - 1, 0).sum() + np.maximum(rg / (r_ucl + 1e-9) - 1, 0).sum()
        scores.append(float(exceed))
        flags.append(bool(((xb > ucl) | (xb < lcl)).any() or (rg > r_ucl).any()))
    return np.array(scores), np.array(flags), dict(ucl=ucl.tolist(), lcl=lcl.tolist(), r_ucl=r_ucl.tolist())


def frame_features(x, seg=0.3125):
    """10개 구간(3.125초 / 10)으로 나눠 구간별 대역 에너지 특징(8대역)을 만든다."""
    step = int(seg * F.FS)
    edges = [0, 200, 500, 1000, 2000, 3000, 4000, 6000, 8000]
    frames = []
    for s in range(0, len(x) - step + 1, step):
        f, p = F.psd(x[s:s + step]) if step >= F.N_FFT else (None, None)
        frames.append([np.log(p[(f >= lo) & (f < hi)].sum() + 1e-14) for lo, hi in zip(edges[:-1], edges[1:])])
    return np.array(frames)


def train_autoencoder(train_x, epochs=300):
    """작은 완전연결 오토인코더(정상만 학습). 복원 오차를 이상 점수로 쓴다."""
    torch.manual_seed(SEED)
    d = train_x.shape[1]
    model = torch.nn.Sequential(torch.nn.Linear(d, 64), torch.nn.ReLU(), torch.nn.Linear(64, 16), torch.nn.ReLU(),
                                torch.nn.Linear(16, 64), torch.nn.ReLU(), torch.nn.Linear(64, d))
    opt = torch.optim.Adam(model.parameters(), lr=1e-3)
    x = torch.tensor(train_x, dtype=torch.float32)
    for _ in range(epochs):
        opt.zero_grad()
        loss = ((model(x) - x) ** 2).mean()
        loss.backward()
        opt.step()
    model.eval()
    return lambda v: ((model(torch.tensor(v, dtype=torch.float32)) - torch.tensor(v, dtype=torch.float32)) ** 2
                      ).mean(1).detach().numpy()


def s4_anomaly(waves, feats, labels, index):
    """정상(Healthy) 학습 구간만으로 학습, 시험 구간의 정상 vs 각 불량 AUC."""
    tr, va, te = block_split(labels, index)
    normal_tr = tr[labels[tr] == 'Healthy']
    scaler = StandardScaler().fit(feats[normal_tr])
    z = scaler.transform(feats)
    pca = PCA(n_components=0.95, random_state=SEED).fit(z[normal_tr])
    pca_score = ((z - pca.inverse_transform(pca.transform(z))) ** 2).mean(1)
    ae = train_autoencoder(z[normal_tr])
    ae_score = ae(z)
    frames = [frame_features(w) for w in waves]
    xr_score, xr_flag, limits = xbar_r([frames[i] for i in normal_tr], frames)
    lw = LedoitWolf().fit(z[normal_tr])
    t2 = lw.mahalanobis(z)  # Hotelling T²: (x-μ)ᵀ Σ⁻¹ (x-μ), 공분산은 Ledoit-Wolf 축소 추정
    normal_va = va[labels[va] == 'Healthy']
    ucl = float(np.percentile(t2[normal_va], 99))  # 관리한계: 검증 정상 녹음의 99번째 백분위수
    y = (labels != 'Healthy').astype(int)
    out = {}
    for name, score in [('mahalanobis_t2', t2), ('xbar_r', xr_score), ('pca', pca_score), ('autoencoder', ae_score)]:
        per = {}
        for cls in F.COMPRESSOR_CLASSES[1:]:
            m = np.isin(np.arange(len(labels)), te) & np.isin(labels, ['Healthy', cls])
            per[cls] = float(roc_auc_score(y[m], score[m]))
        m = np.isin(np.arange(len(labels)), te)
        out[name] = dict(auc_all=float(roc_auc_score(y[m], score[m])), auc_by_fault=per)
    m_norm = np.isin(np.arange(len(labels)), te) & (labels == 'Healthy')
    m_fault = np.isin(np.arange(len(labels)), te) & (labels != 'Healthy')
    out['xbar_r']['rule_flag_rate'] = dict(normal=float(xr_flag[m_norm].mean()), fault=float(xr_flag[m_fault].mean()))
    out['mahalanobis_t2']['ucl_val_p99'] = ucl
    out['mahalanobis_t2']['rule_flag_rate'] = dict(normal=float((t2[m_norm] > ucl).mean()),
                                                   fault=float((t2[m_fault] > ucl).mean()))
    out['_t2_scores'] = dict(index=te.tolist(), score=t2[te].tolist(), label=labels[te].tolist(), ucl=ucl)
    out['test_counts'] = dict(normal=int(m_norm.sum()), fault=int(m_fault.sum()))
    return out


def main():
    started = time.time()
    waves, labels, index = F.load_compressor()
    feats = np.array([F.clip_features(w) for w in waves])
    results = dict(dataset=dict(compressor_clips=len(waves), feature_dim=int(feats.shape[1])))
    results['S1_spectrum'] = s1_spectrum(waves, labels)
    results['S2_adjacency'] = s2_adjacency(feats, labels, index)
    tr, te = train_test_split(np.arange(len(labels)), test_size=0.15, stratify=labels, random_state=SEED)
    results['S3_random_split'] = classify(feats[tr], labels[tr], feats[te], labels[te], F.COMPRESSOR_CLASSES)
    btr, bva, bte = block_split(labels, index)
    results['S3_block_split'] = classify(feats[np.concatenate([btr, bva])], labels[np.concatenate([btr, bva])],
                                         feats[bte], labels[bte], F.COMPRESSOR_CLASSES)
    results['S4_anomaly'] = s4_anomaly(waves, feats, labels, index)
    results['runtime_s'] = round(time.time() - started, 1)
    results['environment'] = dict(python=sys.version.split()[0], numpy=np.__version__, torch=torch.__version__)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(results, indent=2) + '\n', encoding='utf-8')
    brief = {k: v for k, v in results.items() if k not in ('S1_spectrum',)}
    print(json.dumps(brief, indent=1)[:6000])
    return 0


if __name__ == '__main__':
    sys.exit(main())
