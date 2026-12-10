"""현장 앱이 휴대폰에서 쓰는 정상 기준·원인 분류기와, Kotlin 계산 검증용 기준값을 내보낸다.

출력
 - android/app/src/main/assets/engine/baseline_<id>.json : 표준화(평균·표준편차), 조건별 중심·관리한계, 공유 정밀도 행렬
 - android/app/src/main/assets/engine/rf_compressor.json  : 공기압축기 원인 분류 랜덤 포레스트(트리 300그루)
 - android/app/src/test/resources/engine_vectors.json    : 실측 녹음 몇 개의 특징·T²·원인 확률과 리샘플링 결과(단위 시험용)

정상 기준은 실험과 같은 데이터·분할·방법으로 만든다(run_experiments.py S4, dcase_engine_select.py 후보 A).
 - 공기압축기: 상태별 녹음 번호 앞 70% 정상으로 기준, 다음 15% 정상의 T² 99번째 백분위수가 관리한계.
 - 팬·기어박스: 기준 조건 정상 990개 중 번호 % 11 == 10인 90개로 관리한계, 나머지 900개로 기준.
   새 조건은 정상 10개 평균을 중심으로, 각 녹음을 나머지 9개 평균으로 평가한 T²의 최댓값을 관리한계로 한다.
원인 분류기는 공기압축기 구간 분할의 학습·검증 85%로 학습한다(run_experiments.py S3, random_state=0).
"""
import json
import sys
from pathlib import Path

import numpy as np
from scipy.signal import resample_poly
from sklearn.covariance import LedoitWolf
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import StandardScaler

sys.path.insert(0, str(Path(__file__).resolve().parent))
import features as F  # noqa: E402
from run_experiments import SEED, block_split  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / 'android/app/src/main/assets/engine'
TEST_RES = ROOT / 'android/app/src/test/resources'
ENGINE_VERSION = 1
CAUSE_NAMES = dict(Healthy='정상', Bearing='베어링 손상', Flywheel='플라이휠 이상', LIV='흡입 밸브 누설',
                   LOV='토출 밸브 누설', NRV='역지 밸브 이상', Piston='피스톤 링 마모', Riderbelt='라이더 벨트 이상')


def quad(d, precision):
    return np.einsum('ij,jk,ik->i', d, precision, d)


def baseline_doc(bid, title, source, window_len, scaler, precision, conditions):
    return dict(format='fg-baseline', engine_version=ENGINE_VERSION, id=bid, title=title, source=source,
                sample_rate=F.FS, n_fft=F.N_FFT, hop=F.HOP, n_mels=F.N_MELS, window_len=int(window_len),
                aggregate='median', feature_mean=scaler.mean_.tolist(), feature_scale=scaler.scale_.tolist(),
                precision=precision.tolist(), conditions=conditions)


def export_compressor(vectors):
    waves, labels, index = F.load_compressor()
    feats = np.array([F.clip_features(w) for w in waves])
    tr, va, te = block_split(labels, index)
    normal_tr = tr[labels[tr] == 'Healthy']
    normal_va = va[labels[va] == 'Healthy']
    scaler = StandardScaler().fit(feats[normal_tr])
    z = scaler.transform(feats)
    lw = LedoitWolf().fit(z[normal_tr])
    t2 = lw.mahalanobis(z)
    ucl = float(np.percentile(t2[normal_va], 99))
    doc = baseline_doc('compressor_iit', '공기압축기(IIT 칸푸르 실측)', 'Verma et al. 2016, 정상 학습 157개·검증 34개',
                       len(waves[0]), scaler, lw.precision_,
                       [dict(id='default', name='단일 운전 조건', center=lw.location_.tolist(), ucl=ucl,
                             enrolled=int(len(normal_tr)))])
    (ASSETS / 'baseline_compressor_iit.json').write_text(json.dumps(doc), encoding='utf-8')

    fit_idx = np.concatenate([tr, va])
    rf = RandomForestClassifier(n_estimators=300, random_state=SEED, n_jobs=-1).fit(feats[fit_idx], labels[fit_idx])
    trees = []
    for est in rf.estimators_:
        t = est.tree_
        value = t.value[:, 0, :]
        value = value / value.sum(1, keepdims=True)
        leaf = t.children_left == -1
        # 잎 노드만 클래스 확률을 가진다. 내부 노드는 빈 목록으로 두어 파일을 줄인다
        trees.append(dict(feature=t.feature.tolist(), threshold=t.threshold.tolist(), left=t.children_left.tolist(),
                          right=t.children_right.tolist(),
                          value=[[round(float(v), 6) for v in value[n]] if leaf[n] else [] for n in range(t.node_count)]))
    classes = rf.classes_.tolist()
    rf_doc = dict(format='fg-random-forest', engine_version=ENGINE_VERSION, id='rf_compressor',
                  classes=classes, class_names=[CAUSE_NAMES[c] for c in classes], normal_class='Healthy',
                  trees=trees, trained_on='공기압축기 구간 분할 학습·검증 85%')
    (ASSETS / 'rf_compressor.json').write_text(json.dumps(rf_doc, separators=(',', ':')), encoding='utf-8')

    # 검증용: 시험 구간의 정상 2개와 불량 몇 종
    picks = []
    for cls in ['Healthy', 'Healthy', 'LIV', 'Bearing', 'Piston']:
        cand = [i for i in te if labels[i] == cls and i not in picks]
        picks.append(cand[0])
    proba = rf.predict_proba(feats[picks])
    for k, i in enumerate(picks):
        vectors['clips'].append(dict(dataset='compressor', zip_entry=f'{labels[i]}/preprocess_Reading{index[i]}.wav',
                                     label=str(labels[i]), baseline='compressor_iit', condition='default',
                                     features=feats[i].tolist(), t2=float(t2[i]), ucl=ucl,
                                     rf_proba=proba[k].tolist()))
    # 리샘플링 검증: 실측 녹음을 48 kHz·44.1 kHz로 올린 신호를 다시 16 kHz로 내린 결과
    x = waves[picks[0]].astype(np.float64)
    for up, down in [(3, 1), (441, 160)]:
        hi = resample_poly(x, up, down)
        back = resample_poly(hi, down, up)
        step = max(1, len(back) // 400)
        vectors['resample'].append(dict(zip_entry=vectors['clips'][0]['zip_entry'], up=up, down=down,
                                        len_hi=len(hi), len_back=len(back), step=step,
                                        hi_samples=hi[::step].tolist(), back_samples=back[::step].tolist()))
    print('compressor: ucl', round(ucl, 3), 'trees', len(trees))


def export_dcase(machine, title, vectors):
    data = F.load_dcase(machine)
    src = np.where((data['split'] == 'train') & (data['domain'] == 'source'))[0]
    is_val = data['index'][src] % 11 == 10
    fit, val = src[~is_val], src[is_val]
    tgt = np.where((data['split'] == 'train') & (data['domain'] == 'target'))[0]
    clip = np.array([F.clip_features(w) for w in data['waves']])
    scaler = StandardScaler().fit(clip[fit])
    z = scaler.transform(clip)
    lw = LedoitWolf().fit(z[fit])
    s_src = quad(z - lw.location_, lw.precision_)
    ucl_s = float(np.percentile(s_src[val], 99))
    c_t = z[tgt].mean(0)
    loo = [quad((z[[i]] - z[[j for j in tgt if j != i]].mean(0)), lw.precision_)[0] for i in tgt]
    ucl_t = float(max(loo))
    kind = '섞인 소음' if machine == 'fan' else '운전 속성'  # 조건 속성: 팬 n_<소음 종류>, 기어박스 pro_<운전 속성>
    src_attr = [f'{kind} ' + '·'.join(sorted({a.split('_')[-1] for a in data['attr'][fit]}))]
    tgt_attr = [f'{kind} ' + '·'.join(sorted({a.split('_')[-1] for a in data['attr'][tgt]}))]
    doc = baseline_doc(f'{machine}_dcase', title, f'DCASE 2025 Task 2 개발 데이터({machine}), 기준 조건 정상 900개·검증 90개, 새 조건 정상 10개',
                       len(data['waves'][0]), scaler, lw.precision_,
                       [dict(id='source', name='기준 조건', detail=', '.join(src_attr), center=lw.location_.tolist(),
                             ucl=ucl_s, enrolled=int(len(fit))),
                        dict(id='target', name='새 조건', detail=', '.join(tgt_attr), center=c_t.tolist(),
                             ucl=ucl_t, enrolled=int(len(tgt)))])
    (ASSETS / f'baseline_{machine}_dcase.json').write_text(json.dumps(doc), encoding='utf-8')
    test = np.where(data['split'] == 'test')[0]
    for dom in ('source', 'target'):
        for lab in ('normal', 'anomaly'):
            i = [k for k in test if data['domain'][k] == dom and data['label'][k] == lab][0]
            center = lw.location_ if dom == 'source' else c_t
            vectors['clips'].append(dict(dataset=machine, zip_entry=data['name'][i], label=lab,
                                         baseline=f'{machine}_dcase', condition=dom, features=clip[i].tolist(),
                                         t2=float(quad((z[[i]] - center), lw.precision_)[0]),
                                         ucl=ucl_s if dom == 'source' else ucl_t, rf_proba=None))
    print(machine, 'ucl source', round(ucl_s, 3), 'target', round(ucl_t, 3))


def main():
    ASSETS.mkdir(parents=True, exist_ok=True)
    TEST_RES.mkdir(parents=True, exist_ok=True)
    vectors = dict(note='Python 엔진 기준값. 녹음 자체는 저장소에 없고 시험 때 FG_DATA_SOUND의 원본 zip에서 읽는다.',
                   engine_version=ENGINE_VERSION, clips=[], resample=[])
    export_compressor(vectors)
    export_dcase('fan', '원심 송풍기(DCASE 2025 팬, 공장 소음 포함)', vectors)
    export_dcase('gearbox', '기어 감속기(DCASE 2025 기어박스, 공장 소음 포함)', vectors)
    (TEST_RES / 'engine_vectors.json').write_text(json.dumps(vectors), encoding='utf-8')
    for p in sorted(ASSETS.glob('*.json')):
        print(p.name, round(p.stat().st_size / 1024), 'KB')
    return 0


if __name__ == '__main__':
    sys.exit(main())
