"""휴대폰 재녹음 시험 결과를 정답·원본 판정과 비교한다.

입력
 - --in: 개발용 동기화 서버(android/tools/dev_sync_server.py --out)의 폴더(audio/*.wav, inspections/*.json)
         또는 휴대폰에서 꺼낸 WAV 폴더(하위 폴더 포함). 앱 판정 JSON이 없으면 같은 엔진으로 다시 계산한다.
 - --playlist: rerecord_playlist.py가 만든 재생 파일 폴더(기본 <FG_DATA_SOUND>/rerecord/playlist)

방법(녹음 전에 고정)
 - 짝 맞추기: 녹음마다 200 Hz~4 kHz 대역에서 모든 재생 파일과 정규화 상호상관을 구해 가장 큰 파일·위치를 고른다.
   녹음 순서나 다시 녹음한 것과 상관없이 어떤 재생 파일의 어느 구간인지 찾는다.
 - 주 판정(클립 단위): 공개 데이터는 3.125초 클립을 이어 붙인 것이므로, 녹음 안에 통째로 들어간 원본 클립마다
   녹음을 그 구간으로 잘라 판정하고 같은 원본 클립의 판정과 비교한다(원래 실험과 같은 단위).
   클립 경계에 걸친 창은 이어 붙인 자리의 불연속 때문에 정상도 T²가 크게 오르므로 주 판정에 쓰지 않는다.
 - 참고 판정(앱 화면과 같음): 녹음 10초를 3.125초 창 3개로 나눈 T²의 중앙값 > 관리한계, 원인 = 창별 확률 평균의
   1순위. 원본 쪽은 찾은 위치의 같은 길이 구간을 같은 방법으로 판정한다.
 - 기준 파일과 원인 분류기는 앱 assets(android/.../assets/engine)의 것을 그대로 쓴다.
 - 같은 재생 파일을 여러 번 녹음했으면 마지막 녹음을 집계에 쓰고 나머지는 목록에만 남긴다.
 - 녹음 10초가 재생 파일 끝을 넘으면(녹음 버튼을 늦게 누름) 집계에서 빼고 '다시 녹음'으로 표시한다.
 - 소리 변화: 녹음과 원본 구간의 Welch 스펙트럼(dB) 차이의 평균(음량 차)과, 평균을 뺀 RMS(모양 차, LSD).
 - 스윕(00_sweep.wav) 녹음은 판정하지 않고 옥타브 대역별 전달 특성(녹음 − 원본, 1 kHz 대역 기준 dB)만 낸다.

출력: reports/b-sound/rerecord-<tag>.json(전체), rerecord-<tag>-clips.csv(클립 단위)
"""
import argparse
import csv
import datetime as dt
import json
import sys
import wave
from pathlib import Path

import numpy as np
from scipy.signal import butter, fftconvolve, resample_poly, sosfiltfilt, welch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import features as F  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / 'android/app/src/main/assets/engine'
RECORD_S = 10.0
MIN_NCC = 0.2          # 이보다 낮으면 짝 맞추기를 '불확실'로 표시한다
OCTAVES = [63, 125, 250, 500, 1000, 2000, 4000]


def read_wav(path):
    with wave.open(str(path)) as h:
        assert h.getsampwidth() == 2, f'{path}: 16비트 PCM만 읽는다'
        x = np.frombuffer(h.readframes(h.getnframes()), dtype='<i2').astype(np.float64) / 32768.0
        if h.getnchannels() > 1:
            x = x.reshape(-1, h.getnchannels()).mean(1)
        rate = h.getframerate()
    if rate != F.FS:
        g = np.gcd(F.FS, rate)
        x = resample_poly(x, F.FS // g, rate // g)
    return x


class AppEngine:
    """앱(engine/Engine.kt)과 같은 판정. 기준 파일과 랜덤 포레스트를 앱 assets에서 그대로 읽는다."""

    def __init__(self, baseline='baseline_compressor_iit.json', forest='rf_compressor.json'):
        b = json.loads((ASSETS / baseline).read_text(encoding='utf-8'))
        self.mean, self.scale = np.array(b['feature_mean']), np.array(b['feature_scale'])
        self.precision = np.array(b['precision'])
        cond = b['conditions'][0]
        self.center, self.ucl = np.array(cond['center']), float(cond['ucl'])
        self.window = int(b['window_len'])
        r = json.loads((ASSETS / forest).read_text(encoding='utf-8'))
        self.classes, self.names = r['classes'], r['class_names']
        self.trees = [(np.array(t['feature']), np.array(t['threshold']), np.array(t['left']), np.array(t['right']),
                       t['value']) for t in r['trees']]

    def proba(self, f):
        acc = np.zeros(len(self.classes))
        for feat, thr, left, right, value in self.trees:
            n = 0
            while left[n] != -1:
                n = left[n] if f[feat[n]] <= thr[n] else right[n]
            acc += value[n]
        return acc / len(self.trees)

    def judge(self, x):
        n = len(x) // self.window
        feats = [F.clip_features(x[w * self.window:(w + 1) * self.window]) for w in range(n)]
        t2 = []
        for f in feats:
            d = (f - self.mean) / self.scale - self.center
            t2.append(float(d @ self.precision @ d))
        p = np.mean([self.proba(np.float32(f)) for f in feats], axis=0)
        top = int(np.argmax(p))
        return dict(t2=float(np.median(t2)), window_t2=t2, anomaly=bool(np.median(t2) > self.ucl),
                    windows_over=int(sum(v > self.ucl for v in t2)), n_windows=n,
                    cause=self.classes[top], cause_name=self.names[top], cause_p=float(p[top]),
                    p_normal=float(p[self.classes.index('Healthy')]))


def band(x):
    sos = butter(4, [200, 4000], btype='band', fs=F.FS, output='sos')
    y = sosfiltfilt(sos, x)
    return y - y.mean()


def best_match(rec, items):
    """(재생 파일 번호, 시작 표본, 정규화 상관값, 두 번째로 큰 다른 파일의 상관값)."""
    x = band(rec)
    scores = []
    for k, y in items.items():
        xs = x[:len(y)]  # 재생 파일보다 녹음이 길면 녹음 앞부분만으로 찾는다
        c = fftconvolve(y, xs[::-1], mode='valid')
        e = np.sqrt(np.maximum(fftconvolve(y ** 2, np.ones(len(xs)), mode='valid'), 0)) + 1e-12
        ncc = np.abs(c) / (e * (np.linalg.norm(xs) + 1e-12))
        j = int(np.argmax(ncc))
        scores.append((float(ncc[j]), k, j))
    scores.sort(reverse=True)
    return scores[0][1], scores[0][2], scores[0][0], scores[1][0] if len(scores) > 1 else 0.0


def spectrum_db(x):
    f, p = welch(x, fs=F.FS, nperseg=F.N_FFT, noverlap=F.N_FFT // 2)
    return f, 10 * np.log10(p + 1e-20)


def spectral_change(rec, ref):
    f, a = spectrum_db(rec)
    _, b = spectrum_db(ref)
    keep = (f >= 100) & (f <= 7900)
    d = a[keep] - b[keep]
    return float(d.mean()), float(np.sqrt(np.mean((d - d.mean()) ** 2)))


def octave_response(rec, ref):
    f, a = spectrum_db(rec)
    _, b = spectrum_db(ref)
    out = {}
    for c in OCTAVES:
        m = (f >= c / np.sqrt(2)) & (f < c * np.sqrt(2))
        out[c] = float(np.mean(a[m] - b[m]))
    ref1k = out[1000]
    return {str(c): round(v - ref1k, 1) for c, v in out.items()}


def load_recordings(root):
    """[(경로, 앱 판정 dict 또는 None, 정렬 키)]"""
    recs = []
    for wav in sorted(Path(root).rglob('*.wav')):
        js = wav.parent.parent / 'inspections' / f'{wav.stem}.json'
        app = json.loads(js.read_text(encoding='utf-8')) if js.exists() else None
        key = app['createdAt'] if app else wav.stat().st_mtime * 1000
        recs.append((wav, app, key))
    recs.sort(key=lambda r: r[2])
    return recs


def tally(rows):
    out = {}
    for kind in ('normal', 'fault'):
        g = [r for r in rows if r['kind'] == kind]
        if not g:
            continue
        t = dict(n=len(g))
        for side in ('orig', 'phone'):
            t[f'{side}_anomaly'] = f'{sum(r[f"{side}_anomaly"] for r in g)}/{len(g)}'
            t[f'{side}_cause_correct'] = f'{sum(r[f"{side}_cause"] == r["state"] for r in g)}/{len(g)}'
        t['t2_ratio_median'] = round(float(np.median([r['phone_t2'] / r['orig_t2'] for r in g])), 3)
        out[kind] = t
    return out


def clip_rows(r, rec, item, start, readings, eng):
    """녹음 안에 통째로 들어간 원본 클립마다 녹음을 잘라 판정하고 같은 원본 클립 판정과 나란히 둔다."""
    W, out = eng.window, []
    for c, reading in enumerate(readings):
        a, b = c * W - start, (c + 1) * W - start
        if a < 0 or b > len(rec):
            continue
        pc, oc = eng.judge(rec[a:b]), eng.judge(item[c * W:(c + 1) * W])
        out.append(dict(item=r['item'], file=r['file'], state=r['state'], kind=r['kind'], reading=int(reading),
                        phone_t2=pc['t2'], phone_anomaly=pc['anomaly'], phone_cause=pc['cause'],
                        phone_cause_p=round(pc['cause_p'], 3), orig_t2=oc['t2'], orig_anomaly=oc['anomaly'],
                        orig_cause=oc['cause'], orig_cause_p=round(oc['cause_p'], 3)))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--in', dest='inp', required=True)
    ap.add_argument('--playlist', default=str(F.DATA_ROOT / 'rerecord' / 'playlist'))
    ap.add_argument('--tag', default=dt.date.today().isoformat())
    ap.add_argument('--out', default=str(ROOT / 'reports/b-sound'))
    args = ap.parse_args()

    pl = Path(args.playlist)
    key = {int(r['item']): r for r in csv.DictReader(open(pl / 'answer_key.csv', encoding='utf-8-sig'))}
    items = {k: read_wav(pl / r['file']) for k, r in key.items()}
    items[0] = read_wav(pl / '00_sweep.wav')
    band_items = {k: band(v) for k, v in items.items()}
    eng = AppEngine()
    need = int(RECORD_S * F.FS * 0.95)

    rows, sweeps = [], []
    for wav, app, order in load_recordings(args.inp):
        rec = read_wav(wav)
        k, start, ncc, second = best_match(rec, band_items)
        seg = items[k][start:start + len(rec)]
        base = dict(file=wav.name, order=order, item=k, start_s=round(start / F.FS, 3), ncc=round(ncc, 3),
                    ncc_second=round(second, 3), match_ok=bool(ncc >= MIN_NCC and ncc > second))
        if k == 0:
            sweeps.append(dict(base, octave_db=octave_response(rec[:len(seg)], seg)))
            continue
        r = dict(base, state=key[k]['state'], kind=key[k]['kind'], covers=bool(len(seg) >= need))
        p, o = eng.judge(rec), eng.judge(seg)
        for side, j in (('phone', p), ('orig', o)):
            for f in ('t2', 'anomaly', 'windows_over', 'n_windows', 'cause', 'cause_p', 'p_normal'):
                r[f'{side}_{f}'] = j[f]
        r['level_db'], r['lsd_db'] = spectral_change(rec[:len(seg)], seg)
        if app:
            r['app_t2'], r['app_anomaly'] = app['t2'], app['anomaly']
            r['app_cause'] = app['causes'][0]['classId'] if app.get('causes') else None
        r['clips'] = clip_rows(r, rec, items[k], start, key[k]['readings'].split(), eng)
        rows.append(r)

    last = {}
    for r in rows:
        if r['match_ok'] and r['covers']:
            last[r['item']] = r  # 정렬 키 순서이므로 마지막 녹음이 남는다
    for r in rows:
        r['used'] = last.get(r['item']) is r
    used = [r for r in rows if r['used']]
    clips = [c for r in used for c in r['clips']]
    summary = dict(clip_level=tally(clips), recording_level_app_view=tally(used))
    if used:
        summary['level_change_db_median'] = round(float(np.median([r['level_db'] for r in used])), 1)
        summary['lsd_db_median'] = round(float(np.median([r['lsd_db'] for r in used])), 2)
    app_diff = [abs(r['app_t2'] - r['phone_t2']) / r['phone_t2'] for r in rows if r.get('app_t2') is not None]
    if app_diff:
        summary['app_vs_python_t2_max_rel_diff'] = float(max(app_diff))
    missing = sorted(set(key) - set(last))
    result = dict(rule=__doc__.split('출력')[0].strip(), tag=args.tag, input=str(args.inp), ucl=eng.ucl,
                  summary=summary, missing_items=missing,
                  redo=[r['file'] for r in rows if not r['covers'] or not r['match_ok']],
                  sweeps=sweeps, recordings=rows)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / f'rerecord-{args.tag}.json').write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding='utf-8')
    if clips:
        with open(out / f'rerecord-{args.tag}-clips.csv', 'w', newline='', encoding='utf-8-sig') as f:
            w = csv.DictWriter(f, fieldnames=list(clips[0]))
            w.writeheader()
            w.writerows(clips)

    print(f'녹음 {len(rows) + len(sweeps)}개 (스윕 {len(sweeps)}), 집계 {len(last)}개, 클립 {len(clips)}개, '
          f'빠진 재생 파일 {missing or "없음"}')
    for name, s in summary.items():
        print(name, s)
    for s in sweeps:
        print('스윕 전달 특성(1 kHz 기준 dB)', s['octave_db'])
    if result['redo']:
        print('다시 녹음:', result['redo'])
    return 0


if __name__ == '__main__':
    sys.exit(main())
