"""시연 영상 화면 그리기(1920×1080). 앱과 같은 색·글꼴 규칙(밝은 회색 바탕, 흰 카드, 파랑 강조, 상태색 3가지).

레이어
 - chrome(t 무관): 바탕, 윗줄 제목·근거 문구, 카메라·휴대폰 자리(투명 구멍, 둥근 모서리), 이름표.
 - live(t): 윗줄 시계, 카메라 위 '지금 재생' 표시, 아래 대시보드 3칸(진행, 판정, 누적 결과).
 - title_card / end_card: 앞뒤 화면.
영상 합성은 compose.py가 한다. 이 파일은 그림만 만든다.
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1920, 1080
M = 28
# 앱 색(ui/theme/Theme.kt)
BG = (242, 244, 246)
CARD = (255, 255, 255)
LINE = (229, 232, 235)
T1, T2, T3 = (25, 31, 40), (78, 89, 104), (139, 149, 161)
BLUE, BLUE_BG = (49, 130, 246), (232, 243, 255)
GREEN, GREEN_BG = (0, 168, 107), (230, 247, 240)
RED, RED_BG = (240, 68, 82), (253, 237, 239)
ORANGE, ORANGE_BG = (255, 149, 0), (255, 244, 229)

TOP_H = 84
import os
# 카메라 방향: 기본 가로(탭 카메라 앱 녹화, 16:9). FG_CAM_PORTRAIT=1이면 세로(탭 가상 카메라 506×720).
PORTRAIT = os.environ.get('FG_CAM_PORTRAIT') == '1'
if PORTRAIT:
    CAM = (M, TOP_H + 12, 672, H - TOP_H - 12 - M)
    DASH = (CAM[0] + CAM[2] + 24, CAM[1], 1232 - (CAM[0] + CAM[2] + 24), CAM[3])  # 대시보드 3칸 위아래
else:
    CAM = (M, TOP_H + 12, 1200, 675)
    DASH = (M, CAM[1] + CAM[3] + 16, 1200, H - (CAM[1] + CAM[3] + 16) - M)  # 대시보드 3칸 가로
PHONE_SCREEN_H = 900
PHONE_SCREEN_W = round(PHONE_SCREEN_H * 1080 / 2340)  # 415
BEZEL = 14
PHONE_X = 1256 + (W - M - 1256 - (PHONE_SCREEN_W + 2 * BEZEL)) // 2
PHONE_Y = TOP_H + 52
PHONE = (PHONE_X + BEZEL, PHONE_Y + BEZEL, PHONE_SCREEN_W, PHONE_SCREEN_H)  # 화면 영역

FONT = Path('C:/Windows/Fonts/NotoSansKR-VF.ttf')
_fonts = {}


def font(size, weight=500):
    key = (size, weight)
    if key not in _fonts:
        f = ImageFont.truetype(str(FONT), size)
        try:
            f.set_variation_by_axes([weight])
        except Exception:
            pass
        _fonts[key] = f
    return _fonts[key]


def rrect(d, box, r, fill=None, outline=None, width=1):
    d.rounded_rectangle(box, radius=r, fill=fill, outline=outline, width=width)


def shadow(img, box, r, blur=18, alpha=28, dy=6):
    x0, y0, x1, y1 = box
    sh = Image.new('L', img.size, 0)
    ImageDraw.Draw(sh).rounded_rectangle((x0, y0 + dy, x1, y1 + dy), radius=r, fill=alpha)
    sh = sh.filter(ImageFilter.GaussianBlur(blur))
    img.paste((0, 0, 0), (0, 0), sh)


def text(d, xy, s, size, weight=500, fill=T1, anchor='la'):
    d.text(xy, s, font=font(size, weight), fill=fill, anchor=anchor)


def tw(s, size, weight=500):
    return font(size, weight).getlength(s)


def chip(d, x, y, s, size=17, fg=BLUE, bg=BLUE_BG, weight=600, pad=12, h=34):
    w = tw(s, size, weight) + 2 * pad
    rrect(d, (x, y, x + w, y + h), h // 2, fill=bg)
    text(d, (x + pad, y + h / 2), s, size, weight, fg, 'lm')
    return x + w


def chrome(meta):
    """고정 레이어(RGBA). 카메라·휴대폰 화면 자리는 투명."""
    img = Image.new('RGBA', (W, H), BG + (255,))
    d = ImageDraw.Draw(img)
    # 윗줄
    rrect(d, (M, 20, M + 44, 64), 12, fill=BLUE)
    text(d, (M + 22, 42), 'FG', 20, 800, (255, 255, 255), 'mm')
    text(d, (M + 60, 18), meta['title'], 26, 750)
    text(d, (M + 60, 54), meta['basis'], 15, 450, T2)
    # 카메라 카드
    cx, cy, cw, ch = CAM
    shadow(img, (cx, cy, cx + cw, cy + ch), 20)
    d = ImageDraw.Draw(img)
    hole = Image.new('L', (W, H), 0)
    ImageDraw.Draw(hole).rounded_rectangle((cx, cy, cx + cw, cy + ch), radius=20, fill=255)
    # 휴대폰(기기 틀)
    px, py = PHONE_X, PHONE_Y
    pw, ph = PHONE_SCREEN_W + 2 * BEZEL, PHONE_SCREEN_H + 2 * BEZEL
    text(d, (px + pw / 2, TOP_H + 26), meta['phone_label'], 17, 650, T2, 'mm')
    shadow(img, (px, py, px + pw, py + ph), 44, blur=22, alpha=40, dy=10)
    d = ImageDraw.Draw(img)
    rrect(d, (px, py, px + pw, py + ph), 46, fill=(28, 30, 34))
    rrect(d, (px + 3, py + 3, px + pw - 3, py + ph - 3), 43, outline=(70, 74, 82), width=2)
    sx, sy, sw, sh_ = PHONE
    ImageDraw.Draw(hole).rounded_rectangle((sx, sy, sx + sw, sy + sh_), radius=34, fill=255)
    img.putalpha(Image.eval(hole, lambda v: 255 - v))
    d = ImageDraw.Draw(img)
    # 카메라 위 고정 이름표(반투명은 live에서)
    return img


def _cam_overlay(d, s_left, s_right=None):
    cx, cy, cw, ch = CAM
    # 왼쪽 위: 카메라 이름
    w = tw(s_left, 17, 650) + 52
    rrect(d, (cx + 16, cy + 16, cx + 16 + w, cy + 52), 18, fill=(0, 0, 0, 150))
    d.ellipse((cx + 30, cy + 29, cx + 40, cy + 39), fill=RED)
    text(d, (cx + 50, cy + 34), s_left, 17, 650, (255, 255, 255), 'lm')
    if s_right:
        w2 = tw(s_right, 18, 700) + 32
        rrect(d, (cx + cw - 16 - w2, cy + 16, cx + cw - 16, cy + 54), 19, fill=(0, 0, 0, 160))
        text(d, (cx + cw - 16 - w2 / 2, cy + 35), s_right, 18, 700, (255, 255, 255), 'mm')


def _card(img, box, title):
    shadow(img, box, 18, blur=14, alpha=20, dy=4)
    d = ImageDraw.Draw(img)
    rrect(d, box, 18, fill=CARD)
    text(d, (box[0] + 22, box[1] + 18), title, 16, 650, T3)
    return d


def fmt_ratio(r):
    if not r:
        return '-'
    return f'{r:.2f}배' if r < 1 else f'{r:.1f}배'


def vcolor(v):
    return RED if v == '이상' else (GREEN if v == '정상' else T3)


def state_at(t, ev):
    """시각 t(영상 시작 기준 초)의 진행 상태."""
    items = ev['items']
    cur = None
    for i, it in enumerate(items):
        if t >= it['t_play']:
            cur = i
    if cur is None:
        return dict(idx=None, phase='ready')
    it = items[cur]
    if t < it['t_rec']:
        phase = 'play'
    elif t < it['t_rec'] + 12:
        phase = 'rec'
    elif t < it['t_result']:
        phase = 'analyze'
    else:
        phase = 'result'
    return dict(idx=cur, phase=phase)


def live(t, ev, meta):
    img = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    st = state_at(t, ev)
    items = ev['items']
    # 윗줄 오른쪽: 녹화 표시 + 경과 시간
    mm, ss = divmod(int(max(0, t)), 60)
    x = W - M - 120
    chip(d, x - tw(meta['badge'], 16, 650) - 40, 25, meta['badge'], 16, T2, (229, 232, 235), 650)
    rrect(d, (x, 25, W - M, 59), 17, fill=(25, 31, 40))
    d.ellipse((x + 14, 37, x + 24, 47), fill=RED)
    text(d, (x + 34, 42), f'{mm:02d}:{ss:02d}', 18, 700, (255, 255, 255), 'lm')
    # 휴대폰 카메라 미리보기 가림 표시
    if ev.get('mask_label') and any(a <= t <= b for a, b in ev.get('mask', [])):
        s_m = '카메라 미리보기 가림(개인 공간)'
        mw = tw(s_m, 16, 650) + 28
        mx = PHONE[0] + PHONE[2] / 2
        my = PHONE[1] + int(PHONE[3] * 0.29)
        rrect(d, (mx - mw / 2, my - 18, mx + mw / 2, my + 18), 18, fill=(0, 0, 0, 170))
        text(d, (mx, my), s_m, 16, 650, (255, 255, 255), 'mm')
    # 빨리 감기 표시
    if any(a <= t <= b for a, b in ev.get('ff', [])):
        s_f = f"▶▶ {ev.get('ff_speed', 4)}배속 · 화면 이동 구간"
        fw = tw(s_f, 20, 750) + 36
        fx = CAM[0] + CAM[2] / 2
        rrect(d, (fx - fw / 2, CAM[1] + CAM[3] - 64, fx + fw / 2, CAM[1] + CAM[3] - 20), 22, fill=(25, 31, 40, 210))
        text(d, (fx, CAM[1] + CAM[3] - 42), s_f, 20, 750, (255, 255, 255), 'mm')
    # 카메라 이름표
    right = None
    if st['idx'] is not None and st['phase'] != 'result':
        right = f"재생 중 · 시험 {st['idx'] + 1}/{len(items)}"
    _cam_overlay(d, meta['camera_label'], right)
    # 대시보드
    x0, y0, w, h = DASH
    g = 16
    if PORTRAIT:
        h1, h2 = 262, 290
        b1 = (x0, y0, x0 + w, y0 + h1)
        b2 = (x0, b1[3] + g, x0 + w, b1[3] + g + h2)
        b3 = (x0, b2[3] + g, x0 + w, y0 + h)
    else:
        w1, w2 = 344, 384
        b1 = (x0, y0, x0 + w1, y0 + h)
        b2 = (b1[2] + g, y0, b1[2] + g + w2, y0 + h)
        b3 = (b2[2] + g, y0, x0 + w, y0 + h)
    # 1. 진행
    d = _card(img, b1, '진행')
    if st['idx'] is None:
        text(d, (b1[0] + 22, b1[1] + 52), '시작 대기', 30, 750)
        text(d, (b1[0] + 22, b1[1] + 98), f"시험 소리 {len(items)}개를 차례로 재생합니다", 16, 450, T2)
    else:
        it = items[st['idx']]
        text(d, (b1[0] + 22, b1[1] + 48), f"시험 {st['idx'] + 1}", 34, 800)
        text(d, (b1[0] + 22 + tw(f"시험 {st['idx'] + 1}", 34, 800) + 8, b1[1] + 62), f"/ {len(items)}", 20, 600, T3)
        text(d, (b1[0] + 22, b1[1] + 100), it['source_short'], 15, 450, T2)
        steps = [('play', '재생'), ('rec', '녹음 10초'), ('analyze', '분석'), ('result', '판정')]
        order = [s for s, _ in steps]
        cur = order.index(st['phase'])
        sx = b1[0] + 22
        for k, (key, lab) in enumerate(steps):
            done, active = k < cur, k == cur
            fg = (255, 255, 255) if active else (BLUE if done else T3)
            bg = BLUE if active else (BLUE_BG if done else BG)
            sx = chip(d, sx, b1[1] + 134, lab, 15, fg, bg, 650, 10, 30) + 6
        # 녹음 진행 막대
        by = b1[1] + 186
        rrect(d, (b1[0] + 22, by, b1[2] - 22, by + 10), 5, fill=BG)
        if st['phase'] == 'rec':
            frac = min(1, (t - it['t_rec']) / 12)
            rrect(d, (b1[0] + 22, by, b1[0] + 22 + (b1[2] - b1[0] - 44) * frac, by + 10), 5, fill=BLUE)
            left = max(0, 12 - (t - it['t_rec']))
            text(d, (b1[0] + 22, by + 20), f"휴대폰 녹음 중 · {left:4.1f}초 남음 (예비 2초 포함)", 15, 500, T2)
        elif st['phase'] in ('analyze', 'result'):
            rrect(d, (b1[0] + 22, by, b1[2] - 22, by + 10), 5, fill=BLUE)
            text(d, (b1[0] + 22, by + 20), '녹음 완료 · 휴대폰에서 바로 분석', 15, 500, T2)
        else:
            text(d, (b1[0] + 22, by + 20), '스피커 재생 시작 → 약 1초 뒤 녹음', 15, 500, T2)
    # 2. 판정
    d = _card(img, b2, '판정 (휴대폰 앱 결과)')
    it = items[st['idx']] if st['idx'] is not None else None
    if it is None or st['phase'] != 'result':
        rrect(d, (b2[0] + 22, b2[1] + 52, b2[0] + 150, b2[1] + 96), 22, fill=BG)
        text(d, (b2[0] + 86, b2[1] + 74), '대기', 22, 750, T3, 'mm')
        text(d, (b2[0] + 22, b2[1] + 122), '녹음이 끝나면 결과가 표시됩니다', 16, 450, T3)
    elif it['verdict'] == '판정 안 함':
        rrect(d, (b2[0] + 22, b2[1] + 52, b2[0] + 190, b2[1] + 96), 22, fill=ORANGE_BG)
        text(d, (b2[0] + 106, b2[1] + 74), '판정 안 함', 22, 800, ORANGE, 'mm')
        text(d, (b2[0] + 22, b2[1] + 122), '녹음 품질 검사 불합격(잘못된 판정을 막기 위해 판정하지 않음)', 15, 500, T2)
    else:
        bad = it['verdict'] == '이상'
        fg, bg = (RED, RED_BG) if bad else (GREEN, GREEN_BG)
        rrect(d, (b2[0] + 22, b2[1] + 50, b2[0] + 138, b2[1] + 98), 24, fill=bg)
        text(d, (b2[0] + 80, b2[1] + 73), it['verdict'], 26, 800, fg, 'mm')
        text(d, (b2[0] + 156, b2[1] + 56), '이상 정도', 14, 600, T3)
        text(d, (b2[0] + 156, b2[1] + 74), fmt_ratio(it['ratio']), 30, 800, fg)
        text(d, (b2[0] + 156 + tw(fmt_ratio(it['ratio']), 30, 800) + 8, b2[1] + 90), '관리한계 대비', 14, 500, T3)
        # 게이지(로그 눈금 0.1~10배, 관리한계 1배)
        import math
        gx0, gx1, gy = b2[0] + 22, b2[2] - 22, b2[1] + 140
        rrect(d, (gx0, gy, gx1, gy + 12), 6, fill=BG)
        pos = lambda r: gx0 + (gx1 - gx0) * (math.log10(min(max(r, 0.1), 10)) + 1) / 2  # noqa: E731
        rrect(d, (gx0, gy, pos(1.0), gy + 12), 6, fill=GREEN_BG)
        rrect(d, (pos(1.0), gy, gx1, gy + 12), 6, fill=RED_BG)
        x1 = pos(1.0)
        d.line((x1, gy - 8, x1, gy + 20), fill=T2, width=2)
        text(d, (x1, gy + 26), '관리한계', 13, 600, T2, 'ma')
        mx = pos(it['ratio'])
        d.ellipse((mx - 10, gy - 4, mx + 10, gy + 16), fill=fg, outline=(255, 255, 255), width=3)
        for r, lab in ((0.1, '0.1'), (10, '10배')):
            text(d, (pos(r), gy + 26), lab, 12, 500, T3, 'la' if r < 1 else 'ra')
        cause = f"원인 후보  {it['cause']} {round(it['prob'] * 100)}%" if it.get('cause') else '원인 후보  없음'
        text(d, (b2[0] + 22, b2[1] + 196), cause, 18, 700 if it.get('cause') else 500, T1 if it.get('cause') else T3)
    # 3. 누적 결과
    d = _card(img, b3, '누적 결과')
    done = [i for i, it in enumerate(items) if st['idx'] is not None and (i < st['idx'] or (i == st['idx'] and st['phase'] == 'result'))]
    ok = sum(items[i]['verdict_ok'] for i in done)
    if done:
        text(d, (b3[2] - 22, b3[1] + 18), f'맞음 {ok}/{len(done)}', 16, 750, GREEN if ok == len(done) else ORANGE, 'ra')
    cols = [b3[0] + 22, b3[0] + 52, b3[0] + 146, b3[0] + 210, b3[0] + 300]
    hy = b3[1] + 50
    for c, lab in zip(cols, ['#', '실제 상태', '판정', '이상 정도', '원인']):
        text(d, (c, hy), lab, 13, 600, T3)
    d.line((b3[0] + 22, hy + 24, b3[2] - 22, hy + 24), fill=LINE, width=1)
    rh = (b3[3] - (hy + 32) - 12) / len(items)
    for i, it in enumerate(items):
        y = hy + 32 + i * rh + rh / 2
        shown = i in done
        active = st['idx'] == i and not shown
        if active:
            rrect(d, (b3[0] + 14, y - rh / 2 + 2, b3[2] - 14, y + rh / 2 - 2), 8, fill=BLUE_BG)
        text(d, (cols[0], y), str(i + 1), 15, 600, T2, 'lm')
        if shown:
            text(d, (cols[1], y), it['truth'], 15, 600, T1, 'lm')
            text(d, (cols[2], y), it['verdict'], 15 if len(it['verdict']) < 4 else 13, 750, vcolor(it['verdict']), 'lm')
            text(d, (cols[3], y), fmt_ratio(it['ratio']), 15, 600, T1, 'lm')
            cz = f"{it['cause']} {round(it['prob'] * 100)}%" if it.get('cause') else '-'
            text(d, (cols[4], y), cz, 14, 500, T1 if it.get('cause') else T3, 'lm')
            mark = '✓' if it['verdict_ok'] else '✗'
            text(d, (b3[2] - 24, y), mark, 18, 800, GREEN if it['verdict_ok'] else RED, 'rm')
        else:
            text(d, (cols[1], y), '재생 중…' if active else '·', 15, 500, BLUE if active else T3, 'lm')
    return img


def title_card(meta):
    img = Image.new('RGB', (W, H), BG)
    d = ImageDraw.Draw(img)
    rrect(d, (W / 2 - 40, 300, W / 2 + 40, 380), 22, fill=BLUE)
    text(d, (W / 2, 340), 'FG', 36, 800, (255, 255, 255), 'mm')
    text(d, (W / 2, 440), meta['title'], 52, 800, T1, 'mm')
    text(d, (W / 2, 510), meta['subtitle'], 26, 500, T2, 'mm')
    y = 600
    for line in meta['intro_lines']:
        text(d, (W / 2, y), line, 22, 500, T2, 'mm')
        y += 40
    chip_w = tw(meta['badge'], 20, 650) + 28
    ImageDraw.Draw(img).rounded_rectangle((W / 2 - chip_w / 2, y + 30, W / 2 + chip_w / 2, y + 72), radius=21, fill=(229, 232, 235))
    text(d, (W / 2, y + 51), meta['badge'], 20, 650, T2, 'mm')
    return img


def end_card(ev, meta):
    img = Image.new('RGB', (W, H), BG)
    items = ev['items']
    d = ImageDraw.Draw(img)
    ok = sum(it['verdict_ok'] for it in items)
    text(d, (W / 2, 150), '시연 결과', 48, 800, T1, 'mm')
    text(d, (W / 2, 210), f'시험 소리 {len(items)}개 중 {ok}개 판정 일치', 26, 600, GREEN if ok == len(items) else ORANGE, 'mm')
    bx0, bx1 = 360, W - 360
    box = (bx0, 270, bx1, 270 + 90 + 64 * len(items))
    shadow(img, box, 22)
    d = ImageDraw.Draw(img)
    rrect(d, box, 22, fill=CARD)
    cols = [bx0 + 40, bx0 + 110, bx0 + 330, bx0 + 500, bx0 + 700, bx1 - 60]
    for c, lab in zip(cols, ['#', '실제 상태', '판정', '이상 정도', '원인 후보', '']):
        text(d, (c, 310), lab, 18, 600, T3)
    d.line((bx0 + 30, 348, bx1 - 30, 348), fill=LINE, width=2)
    for i, it in enumerate(items):
        y = 390 + i * 64
        text(d, (cols[0], y), str(i + 1), 22, 600, T2, 'lm')
        text(d, (cols[1], y), it['truth'], 22, 650, T1, 'lm')
        text(d, (cols[2], y), it['verdict'], 22, 800, vcolor(it['verdict']), 'lm')
        text(d, (cols[3], y), fmt_ratio(it['ratio']), 22, 650, T1, 'lm')
        text(d, (cols[4], y), f"{it['cause']} {round(it['prob'] * 100)}%" if it.get('cause') else '-', 22, 500, T1, 'lm')
        text(d, (cols[5], y), '✓' if it['verdict_ok'] else '✗', 26, 800, GREEN if it['verdict_ok'] else RED, 'mm')
    y = box[3] + 60
    for line in meta['notes']:
        text(d, (W / 2, y), line, 19, 450, T2, 'mm')
        y += 34
    return img
