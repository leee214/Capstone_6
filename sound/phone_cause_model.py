"""휴대폰 경로 원인 분류기(정상·역지 밸브·토출 밸브)를 학습해 앱 형식으로 내보낸다(RERECORD_TEST.md 1.3절).

규칙(녹음 전에 고정)
 - 입력: 앱에서 꺼낸 휴대폰 녹음(등록 녹음 files/enroll, 점검 녹음 files/recordings). 녹음마다 재생 파일과 소리로 대조해
   어떤 파일인지 찾는다(rerecord_compare.best_match, <FG_DATA_SOUND>/demo_live 아래 재생 파일).
 - 학습: 정상 = 시연 설비 등록 녹음(--healthy-from~--healthy-to 시각), 고장 = 4_원인학습의 NRV·LOV.
 - 특징: 앱과 같은 10초 전체 창 129차원. 랜덤 포레스트(트리 300, random_state 0).
 - 검증: 5_원인검증 NRV·LOV, 2_사전점검 정상. 고장 원인 1순위 정확도 70% 이상이면 내보낸다. 검증으로 모델을 바꾸지 않는다.

사용: python sound/phone_cause_model.py --rec <꺼낸 녹음 폴더(enroll/, recordings/, *.txt)> --machine AC-04
      --healthy-from 13:22 --healthy-to 13:29 --out <dev_sync_server --out 폴더>
출력: <out>/models/<설비>_cause.json(fg-random-forest, id rf_<설비>), <rec>/matches.json, <rec>/cause_model_report.json
"""
import argparse
import glob
import json
import sys
from pathlib import Path

import numpy as np
from sklearn.ensemble import RandomForestClassifier

sys.path.insert(0, str(Path(__file__).resolve().parent))
import features as F  # noqa: E402
from export_app_models import ENGINE_VERSION  # noqa: E402
from rerecord_compare import band, best_match, read_wav  # noqa: E402

LIVE = F.DATA_ROOT / 'demo_live'
FOLDERS = ['1_등록', '2_사전점검', '3_시연', '4_원인학습', '5_원인검증']
NAMES = dict(Healthy='정상', NRV='역지 밸브 이상', LOV='토출 밸브 누설')
FAULTS = ('NRV', 'LOV')


def match_all(rec):
    path = rec / 'matches.json'
    if path.exists():
        return json.loads(path.read_text(encoding='utf-8'))
    items = {f'{sub}/{Path(f).stem}': band(read_wav(f)) for sub in FOLDERS for f in glob.glob(str(LIVE / sub / '*.wav'))}
    times = {}
    for d in ('enroll', 'recordings'):
        for line in (rec / f'{d}.txt').read_text(encoding='utf-8').splitlines():
            p = line.split()
            if len(p) == 3:
                times[p[2]] = p[1]
    rows = []
    for d in ('enroll', 'recordings'):
        for f in sorted((rec / d).glob('*.wav')):
            k, _, c, c2 = best_match(read_wav(f), items)
            rows.append(dict(dir=d, file=f.name, time=times.get(f.name, ''), match=k, ncc=round(c, 3), second=round(c2, 3)))
    rows.sort(key=lambda r: (r['time'], r['dir']))
    path.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding='utf-8')
    return rows


def label(r):
    return 'Healthy' if ('1_등록' in r['match'] or '정상' in r['match']) else r['match'].split('/')[1][:3]


def export(rf, model_id, trained_on):
    trees = []
    for est in rf.estimators_:
        t = est.tree_
        value = t.value[:, 0, :]
        value = value / value.sum(1, keepdims=True)
        leaf = t.children_left == -1
        trees.append(dict(feature=t.feature.tolist(), threshold=t.threshold.tolist(), left=t.children_left.tolist(),
                          right=t.children_right.tolist(),
                          value=[[round(float(v), 6) for v in value[n]] if leaf[n] else [] for n in range(t.node_count)]))
    classes = rf.classes_.tolist()
    return dict(format='fg-random-forest', engine_version=ENGINE_VERSION, id=model_id, classes=classes,
                class_names=[NAMES[c] for c in classes], normal_class='Healthy', trees=trees, trained_on=trained_on)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--rec', required=True)
    ap.add_argument('--machine', required=True)
    ap.add_argument('--healthy-from', required=True)
    ap.add_argument('--healthy-to', required=True)
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    rec = Path(a.rec)
    rows = match_all(rec)
    feat = lambda r: F.clip_features(read_wav(rec / r['dir'] / r['file']))  # noqa: E731
    healthy = [r for r in rows if r['dir'] == 'enroll' and r['match'].startswith('1_등록/')
               and a.healthy_from <= r['time'] <= a.healthy_to]
    faults = [r for r in rows if r['dir'] == 'enroll' and r['match'].startswith('4_원인학습/') and label(r) in FAULTS]
    val = [r for r in rows if r['dir'] == 'enroll' and r['match'].startswith('5_원인검증/') and label(r) in FAULTS]
    val += [r for r in rows if r['dir'] == 'recordings' and r['match'].startswith('2_사전점검/') and '정상' in r['match']
            and r['time'] >= a.healthy_to]
    train = healthy + faults
    x = np.array([feat(r) for r in train])
    y = np.array([label(r) for r in train])
    rf = RandomForestClassifier(n_estimators=300, random_state=0, n_jobs=-1).fit(x, y)
    report = dict(train={c: int((y == c).sum()) for c in rf.classes_}, validation=[])
    for r in val:
        p = rf.predict_proba(np.float32(feat(r))[None])[0]
        k = int(np.argmax(p))
        report['validation'].append(dict(file=r['match'], truth=label(r), pred=str(rf.classes_[k]), prob=round(float(p[k]), 3)))
    fv = [v for v in report['validation'] if v['truth'] != 'Healthy']
    acc = sum(v['truth'] == v['pred'] for v in fv) / len(fv)
    report['fault_top1_accuracy'] = acc
    (rec / 'cause_model_report.json').write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding='utf-8')
    for v in report['validation']:
        print(f"{v['file']}: 정답 {v['truth']}, 예측 {v['pred']} {v['prob']:.2f}")
    print(f"학습 {report['train']}, 검증 고장 원인 1순위 정확도 {acc:.0%}")
    if acc < 0.7:
        sys.exit('검증 기준(70%) 미달: 내보내지 않는다')
    out = Path(a.out) / 'models'
    out.mkdir(parents=True, exist_ok=True)
    doc = export(rf, f'rf_{a.machine}', f'휴대폰 경로 녹음 정상 {len(healthy)}·NRV {int((y == "NRV").sum())}·LOV {int((y == "LOV").sum())}')
    (out / f'{a.machine}_cause.json').write_text(json.dumps(doc, separators=(',', ':')), encoding='utf-8')
    print(f'내보냄: {out / (a.machine + "_cause.json")}')


if __name__ == '__main__':
    main()
