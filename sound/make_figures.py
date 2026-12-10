"""중간 보고서 그림 생성 (Pillow). 결과: reports/b-sound/fig*.png

fig1 서비스·시스템 흐름, fig2 상태별 평균 파워 스펙트럼, fig3 T² 관리도
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import features as F  # noqa: E402


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'reports/b-sound'
FONT = 'C:/Windows/Fonts/malgun.ttf'
BOLD = 'C:/Windows/Fonts/malgunbd.ttf'
S = 2  # 해상도 배율


def font(size, bold=False):
    return ImageFont.truetype(BOLD if bold else FONT, size * S)


def canvas(w, h):
    img = Image.new('RGB', (w * S, h * S), 'white')
    return img, ImageDraw.Draw(img)


def text_center(d, box, txt, f, fill='black'):
    x0, y0, x1, y1 = box
    lines = txt.split('\n')
    hs = [d.textbbox((0, 0), l, font=f)[3] for l in lines]
    y = (y0 + y1) / 2 - sum(hs) / 2 - (len(lines) - 1) * 2 * S
    for l, h in zip(lines, hs):
        w = d.textlength(l, font=f)
        d.text(((x0 + x1) / 2 - w / 2, y), l, font=f, fill=fill)
        y += h + 4 * S


def arrow(d, p0, p1, fill='#444'):
    d.line([p0, p1], fill=fill, width=2 * S)
    v = np.array(p1, float) - np.array(p0, float)
    v /= np.linalg.norm(v)
    n = np.array([-v[1], v[0]])
    tip = np.array(p1, float)
    a, b = tip - v * 9 * S + n * 5 * S, tip - v * 9 * S - n * 5 * S
    d.polygon([tuple(tip), tuple(a), tuple(b)], fill=fill)


def fig1():
    img, d = canvas(900, 330)
    f, fb = font(15), font(15, True)
    top = [('① 상담·현장 진단', '#e8eef7'), ('② 설비 등록\n(QR·사양·녹음 위치)', '#e8eef7'),
           ('③ 운전 조건별\n정상 소리 확보', '#e8eef7'), ('④ 설비 전용\n모델 구축', '#e8eef7')]
    bottom = [('⑦ 정기 방문·재보정', '#f3f3f3'), ('⑥ 수리 피드백·\n불량 소리 축적', '#f3f3f3'),
              ('⑤ 앱 제공·\n순회 점검(10초 녹음)', '#fbefe4')]
    bw, bh, gap = 190, 70, 30
    x = 20
    boxes = []
    for t, c in top:
        b = (x * S, 30 * S, (x + bw) * S, (30 + bh) * S)
        d.rounded_rectangle(b, radius=8 * S, fill=c, outline='#5a6f8f', width=2 * S)
        text_center(d, b, t, fb)
        boxes.append(b); x += bw + gap
    for i in range(3):
        arrow(d, (boxes[i][2], (boxes[i][1] + boxes[i][3]) / 2), (boxes[i + 1][0], (boxes[i][1] + boxes[i][3]) / 2))
    xs = [boxes[3][0], boxes[1][0] + (boxes[2][0] - boxes[1][0]) // 2, boxes[0][0]]
    xs = [boxes[3][0] - (bw + gap) * S * k for k in (0, 1, 2)][::-1]
    bboxes = []
    for (t, c), xx in zip(bottom, xs):
        b = (xx, 150 * S, xx + bw * S, (150 + bh) * S)
        d.rounded_rectangle(b, radius=8 * S, fill=c, outline='#5a6f8f', width=2 * S)
        text_center(d, b, t, fb)
        bboxes.append(b)
    arrow(d, ((boxes[3][0] + boxes[3][2]) / 2, boxes[3][3]), ((bboxes[2][0] + bboxes[2][2]) / 2, bboxes[2][1]))
    arrow(d, (bboxes[2][0], (bboxes[2][1] + bboxes[2][3]) / 2), (bboxes[1][2], (bboxes[1][1] + bboxes[1][3]) / 2))
    arrow(d, (bboxes[1][0], (bboxes[1][1] + bboxes[1][3]) / 2), (bboxes[0][2], (bboxes[0][1] + bboxes[0][3]) / 2))
    eng = (20 * S, 255 * S, 880 * S, 315 * S)
    d.rounded_rectangle(eng, radius=8 * S, fill='#eef6ee', outline='#5f8f5f', width=2 * S)
    text_center(d, eng, '[1단계, 등록 직후] STFT·로그 멜 특징 → 설비별 정상 기준(T² 관리도) 정상·이상 판정·추세\n'
                        '[3단계, 불량 소리 축적 후 자동 적용] 원인 분류 → 확신도·판단 보류 → 원인별 점검 항목', f)
    img.save(OUT / 'fig1_service_flow.png')


def axes(d, box, xr, yr, xlabel, ylabel, xticks, yticks, f):
    x0, y0, x1, y1 = box
    d.rectangle(box, outline='#333', width=S)
    tx = lambda v: x0 + (v - xr[0]) / (xr[1] - xr[0]) * (x1 - x0)
    ty = lambda v: y1 - (v - yr[0]) / (yr[1] - yr[0]) * (y1 - y0)
    for v in xticks:
        d.line([(tx(v), y1), (tx(v), y1 + 4 * S)], fill='#333', width=S)
        lab = f'{v:g}'
        d.text((tx(v) - d.textlength(lab, font=f) / 2, y1 + 6 * S), lab, font=f, fill='#333')
    for v in yticks:
        d.line([(x0 - 4 * S, ty(v)), (x0, ty(v))], fill='#333', width=S)
        d.line([(x0, ty(v)), (x1, ty(v))], fill='#eeeeee', width=S)
        lab = f'{v:g}'
        d.text((x0 - 8 * S - d.textlength(lab, font=f), ty(v) - 8 * S), lab, font=f, fill='#333')
    d.text(((x0 + x1) / 2 - d.textlength(xlabel, font=f) / 2, y1 + 26 * S), xlabel, font=f, fill='#333')
    tmp = Image.new('RGBA', (int(d.textlength(ylabel, font=f)) + 4, 24 * S), (255, 255, 255, 0))
    ImageDraw.Draw(tmp).text((0, 0), ylabel, font=f, fill='#333')
    return tx, ty, tmp.rotate(90, expand=True)


def fig2(results):
    s = results['S1_spectrum']
    freqs = np.array(s['freqs_hz'])
    img, d = canvas(620, 360)
    f = font(12)
    box = (70 * S, 20 * S, 600 * S, 300 * S)
    series = [('Healthy', '#222222', '정상'), ('LIV', '#c0392b', '흡입 밸브 누설'),
              ('NRV', '#2e86c1', '역지 밸브'), ('Bearing', '#27ae60', '베어링')]
    allv = np.concatenate([np.array(s['mean_psd_db'][k]) for k, _, _ in series])
    lo, hi = np.floor(allv.min() / 10) * 10, np.ceil(allv.max() / 10) * 10
    tx, ty, ylab = axes(d, box, (0, 5000), (lo, hi), '주파수 (Hz)', '파워 스펙트럼 밀도 (dB)',
                        [0, 1000, 2000, 3000, 4000, 5000], list(np.arange(lo, hi + 1, 10)), f)
    img.paste(ylab, (8 * S, 90 * S), ylab)
    for k, c, _ in series:
        v = np.array(s['mean_psd_db'][k])
        keep = freqs <= 5000
        d.line([(tx(a), ty(b)) for a, b in zip(freqs[keep], v[keep])], fill=c, width=2 * S)
    y = 28
    for k, c, name in series:
        d.line([(440 * S, (y + 8) * S), (470 * S, (y + 8) * S)], fill=c, width=3 * S)
        d.text((476 * S, y * S), name, font=f, fill='#222')
        y += 18
    img.save(OUT / 'fig2_psd.png')


def fig3(results):
    """Hotelling T²(마할라노비스 거리) 관리도: 시험 녹음 순서대로 점수와 관리한계(UCL)."""
    t = results['S4_anomaly']['_t2_scores']
    score, label, ucl = np.array(t['score']), np.array(t['label']), t['ucl']
    order = [i for i in range(len(label)) if label[i] == 'Healthy'][:20] +             [i for i in range(len(label)) if label[i] == 'LIV'][:10] +             [i for i in range(len(label)) if label[i] == 'Bearing'][:10]
    vals = np.log10(score[order])
    img, d = canvas(620, 350)
    f = font(12)
    box = (70 * S, 20 * S, 600 * S, 270 * S)
    lo, hi = np.floor(min(vals.min(), np.log10(ucl)) * 2) / 2 - 0.5, np.ceil(vals.max() * 2) / 2
    n = len(vals)
    yt = list(np.arange(lo, hi + 0.01, 0.5))
    tx, ty, ylab = axes(d, box, (0, n + 1), (lo, hi), '시험 녹음 순서', 'log10 T² (마할라노비스 거리)',
                        list(range(0, n + 1, 5)), yt, f)
    img.paste(ylab, (8 * S, 60 * S), ylab)
    d.line([(box[0], ty(np.log10(ucl))), (box[2], ty(np.log10(ucl)))], fill='#c0392b', width=S * 2)
    d.text((box[0] + 6 * S, ty(np.log10(ucl)) - 18 * S), 'UCL (검증 정상 99%)', font=f, fill='#c0392b')
    prev = None
    for k, (v, i) in enumerate(zip(vals, order), 1):
        p = (tx(k), ty(v))
        if prev:
            d.line([prev, p], fill='#999999', width=S)
        col = '#2e86c1' if label[i] == 'Healthy' else '#c0392b'
        d.ellipse([p[0] - 4 * S, p[1] - 4 * S, p[0] + 4 * S, p[1] + 4 * S], fill=col)
        prev = p
    d.ellipse([84 * S, 329 * S, 94 * S, 339 * S], fill='#2e86c1')
    d.text((100 * S, 324 * S), '정상 시험 녹음(20개)', font=f, fill='#222')
    d.ellipse([250 * S, 329 * S, 260 * S, 339 * S], fill='#c0392b')
    d.text((266 * S, 324 * S), '불량 시험 녹음(흡입 밸브 누설 10개, 베어링 10개)', font=f, fill='#222')
    img.save(OUT / 'fig3_t2_chart.png')


def fig6():
    """현장 앱 구조: 녹음·판정 파이프라인(위), 저장·동기화(아래), 화면 계층(왼쪽)."""
    img, d = canvas(900, 360)
    f, fb, fs = font(12), font(12, True), font(10)
    blue, green, gray = ('#e8eef7', '#5a6f8f'), ('#eef6ee', '#5f8f5f'), ('#f3f3f3', '#8a8a8a')

    def box(x, y, w, h, title, sub, col):
        b = (x * S, y * S, (x + w) * S, (y + h) * S)
        d.rounded_rectangle(b, radius=8 * S, fill=col[0], outline=col[1], width=2 * S)
        text_center(d, (b[0], b[1], b[2], b[1] + (h * 0.55) * S), title, fb)
        text_center(d, (b[0], b[1] + (h * 0.45) * S, b[2], b[3]), sub, fs, fill='#444')
        return b

    def right(a, b):
        arrow(d, (a[2], (a[1] + a[3]) / 2), (b[0], (b[1] + b[3]) / 2))

    ui = box(14, 20, 150, 320, '화면 계층', 'Jetpack Compose\nNavigation (19 경로)\nViewModel (Hilt)\n\n상태 단방향 흐름\nUI ← StateFlow', gray)
    y1, h = 30, 72
    mic = box(190, y1, 120, h, '녹음', 'AudioRecord\nUNPROCESSED 48 kHz', blue)
    dec = box(330, y1, 120, h, '3:1 데시메이션', 'FIR 저역통과\n→ 16 kHz PCM', blue)
    qc = box(470, y1, 120, h, '품질 검사', '길이·크기\n클리핑·무음', blue)
    feat = box(610, y1, 130, h, '특징 추출', 'STFT 1024/512\n로그 멜 64 → 129차원', blue)
    t2 = box(760, y1, 126, h, 'T² 판정', '정밀도 행렬 P 사용\nT² > UCL 이면 이상', blue)
    for a, b in ((mic, dec), (dec, qc), (qc, feat), (feat, t2)):
        right(a, b)
    base = box(760, 150, 126, 64, '설비 기준 파일', 'μ · P · UCL (조건별)\nfloat32, 약 67 KB', green)
    arrow(d, ((base[0] + base[2]) / 2, base[1]), ((t2[0] + t2[2]) / 2, t2[3]))
    db = box(470, 150, 150, 64, '로컬 DB (Room)', '점검·녹음 경로·결과\n동기화 상태', green)
    arrow(d, (t2[0] + 20 * S, t2[3]), (db[2], (db[1] + db[3]) / 2))
    wm = box(470, 262, 150, 64, 'WorkManager', '네트워크 연결 시\n지수 백오프 재시도', green)
    arrow(d, ((db[0] + db[2]) / 2, db[3]), ((wm[0] + wm[2]) / 2, wm[1]))
    srv = box(660, 262, 226, 64, '서비스 서버 API', 'POST /inspections · /repairs\nGET /machines/{id}/model', gray)
    right(wm, srv)
    arrow(d, ((srv[0] + srv[2]) / 2 + 40 * S, srv[1]), ((base[0] + base[2]) / 2, base[3]))
    model3d = box(190, 150, 250, 64, '3D 녹음 위치 (SceneView)', 'GLB 모델 + rec_point 노드\nFilament PBR 렌더', gray)
    cam = box(190, 262, 250, 64, '카메라 (CameraX)', 'QR·명판 인식(ML Kit)\n등록 사진 겹침 정합', gray)
    for b in (mic, model3d, cam):
        arrow(d, (ui[2], (b[1] + b[3]) / 2), (b[0], (b[1] + b[3]) / 2))
    img.save(OUT / 'fig6_app_architecture.png')


def fig7():
    """소음 강건성 연구 설계: 소음 증강 학습과 GAN 복원 전후의 같은 진단기 비교(경로 A·B·C)."""
    img, d = canvas(900, 320)
    f, fb = font(12), font(12, True)
    blue, green, gray = ('#e8eef7', '#5a6f8f'), ('#eef6ee', '#5f8f5f'), ('#f3f3f3', '#8a8a8a')

    def box(x, y, w, h, txt, col, bold=True):
        b = (x * S, y * S, (x + w) * S, (y + h) * S)
        d.rounded_rectangle(b, radius=8 * S, fill=col[0], outline=col[1], width=2 * S)
        text_center(d, b, txt, fb if bold else f)
        return b

    def mid(b):
        return (b[1] + b[3]) / 2

    def elbow(p0, xm, p1):
        """p0에서 xm까지 가로, p1 높이까지 세로, p1까지 가로 화살표."""
        d.line([p0, (xm, p0[1]), (xm, p1[1])], fill='#444', width=2 * S)
        arrow(d, (xm, p1[1]), p1)

    d.text((14 * S, 50 * S), '학습', font=fb, fill='#222')
    d.text((14 * S, 212 * S), '평가', font=fb, fill='#222')
    d.line([(14 * S, 124 * S), (886 * S, 124 * S)], fill='#cccccc', width=S)

    src = box(60, 28, 170, 64, '설비 원음 +\n실제 배경 소음(학습용)', gray)
    mix = box(270, 28, 140, 64, 'SNR 혼합\n20 · 10 dB', blue)
    arrow(d, (src[2], mid(src)), (mix[0], mid(mix)))
    t_diag = box(450, 8, 190, 48, '소음 증강 진단기 학습', blue)
    t_gan = box(450, 64, 190, 48, 'GAN 복원 모델 학습\n(혼합음 → 원음)', green)
    elbow((mix[2], mid(mix)), 430 * S, (t_diag[0], mid(t_diag)))
    elbow((mix[2], mid(mix)), 430 * S, (t_gan[0], mid(t_gan)))

    y_in = box(60, 196, 170, 64, '시험 혼합음 y\n(시험용 소음, 20 · 10 · 0 dB)', gray)
    a = box(450, 140, 190, 44, '(A) 기준 진단기', blue)
    b = box(450, 200, 190, 44, '(B) 소음 증강 진단기', blue)
    g = box(270, 260, 140, 44, 'GAN 복원 G(y)', green)
    c = box(450, 260, 190, 44, '(C) B와 같은 진단기', blue)
    for t in (a, b):
        elbow((y_in[2], mid(y_in)), 250 * S, (t[0], mid(t)))
    elbow((y_in[2], mid(y_in)), 250 * S, (g[0], mid(g)))
    arrow(d, (g[2], mid(g)), (c[0], mid(c)))
    cmp_ = box(680, 140, 206, 164, '진단 성능 비교\n\nA – B : 증강 효과\nB – C : 복원 효과\n\nAUC · 검출률 · 오경보율', gray)
    for t in (a, b, c):
        arrow(d, (t[2], mid(t)), (cmp_[0], mid(t)))
    img.save(OUT / 'fig7_noise_restoration.png')


def main():
    results = json.loads((OUT / 'results.json').read_text(encoding='utf-8'))
    fig1(); fig2(results); fig3(results); fig6(); fig7()
    print('figures written')


if __name__ == '__main__':
    main()
