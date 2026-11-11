"""결과 화면 캡처(art/screens/result)로 발표 슬라이드용 그림을 만든다.

입력: bash android/art/result_scenario.sh 로 찍은 result_anomaly.png, result_normal.png, result_anomaly_full.png
출력(reports/b-sound/app_result/)
 - slide_result_main.png    16:9(3840×2160). 이상 결과 화면 + 정상 결과 화면 + 화면 읽는 법 4개
 - slide_result_report.png  16:9. 이상 결과 리포트를 스크롤 순서대로 휴대폰 4대에 나눠 보여 줌
 - phone_result_anomaly.png, phone_result_normal.png  휴대폰 틀에 넣은 단독 그림(투명 배경)
 - result_anomaly_long.png  리포트 전체를 한 장으로(둥근 모서리)
꾸밈은 흰 바탕, 회색 글자, 작은 번호 표식만 쓴다(앱 결과 화면과 같은 색).
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
SHOTS = HERE / 'screens' / 'result'
OUT = HERE.parents[1] / 'reports' / 'b-sound' / 'app_result'
FB = 'C:/Windows/Fonts/malgunbd.ttf'
FR = 'C:/Windows/Fonts/malgun.ttf'
INK = (25, 31, 40)
BODY = (78, 89, 104)
SUB = (139, 149, 161)
LINE = (209, 214, 219)
BLUE = (49, 130, 246)
RED = (240, 68, 82)
GREEN = (0, 168, 107)
STATUS_H, BAR_H = 150, 276   # 1080×2400 화면에서 상태 표시줄, 아래 버튼 막대 높이


def font(path, size):
    return ImageFont.truetype(path, size)


def phone(screen: Image.Image, width: int) -> Image.Image:
    """검은 베젤 + 얇은 회색 테두리 + 펀치홀 카메라 + 옆 버튼 + 옅은 그림자."""
    s = width / 1080
    scr = screen.convert('RGB').resize((width, round(screen.height * s)), Image.LANCZOS)
    bez, rim, r = round(24 * s), round(7 * s), round(116 * s)
    W, H = width + 2 * (bez + rim), scr.height + 2 * (bez + rim)
    pad = round(90 * s)
    img = Image.new('RGBA', (W + 2 * pad, H + 2 * pad), (0, 0, 0, 0))
    sh = Image.new('RGBA', img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([pad + 14 * s, pad + 40 * s, pad + W - 14 * s, pad + H + 20 * s], r + bez, fill=(20, 28, 40, 60))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(round(36 * s))))
    d = ImageDraw.Draw(img)
    for y0, y1 in ((0.20, 0.27), (0.31, 0.38)):
        d.rounded_rectangle([pad + W - 2 * s, pad + H * y0, pad + W + 6 * s, pad + H * y1], round(4 * s), fill=(150, 155, 162, 255))
    body = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    bd = ImageDraw.Draw(body)
    bd.rounded_rectangle([0, 0, W - 1, H - 1], r + bez + rim, fill=(178, 183, 190, 255))
    bd.rounded_rectangle([rim, rim, W - 1 - rim, H - 1 - rim], r + bez, fill=(12, 13, 16, 255))
    m = Image.new('L', scr.size, 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, scr.width - 1, scr.height - 1], r, fill=255)
    body.paste(scr, (rim + bez, rim + bez), m)
    cx = W // 2
    ImageDraw.Draw(body).ellipse([cx - 14 * s, rim + bez + 34 * s, cx + 14 * s, rim + bez + 62 * s], fill=(10, 11, 14, 255))
    img.alpha_composite(body, (pad, pad))
    return img


def screen_origin(x0, y0, width):
    """phone()을 (x0, y0)에 붙였을 때 화면(1080×2400) 왼쪽 위 좌표와 배율."""
    s = width / 1080
    off = round(90 * s) + round(7 * s) + round(24 * s)
    return x0 + off, y0 + off, s


def scrolled(full: Image.Image, first: Image.Image, y0: int) -> Image.Image:
    """긴 캡처의 y0부터를, 상태 표시줄과 아래 버튼 막대가 있는 1080×2400 화면으로 만든다."""
    content_h = 2400 - STATUS_H - BAR_H
    s = Image.new('RGB', (1080, 2400), (242, 244, 246))
    s.paste(full.crop((0, y0, 1080, y0 + content_h)), (0, STATUS_H))
    s.paste(first.crop((0, 0, 1080, STATUS_H)), (0, 0))
    s.paste(full.crop((0, full.height - BAR_H, 1080, full.height)), (0, 2400 - BAR_H))
    return s


def title(c, text, sub):
    d = ImageDraw.Draw(c)
    d.text((160, 120), text, font=font(FB, 84), fill=INK)
    d.text((162, 240), sub, font=font(FR, 40), fill=BODY)


def num(d, x, y, n, r=26, color=INK):
    d.ellipse([x - r, y - r, x + r, y + r], fill=color)
    f = font(FB, int(r * 1.15))
    tw = d.textlength(str(n), font=f)
    d.text((x - tw / 2, y - r * 0.80), str(n), font=f, fill=(255, 255, 255))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    an = Image.open(SHOTS / 'result_anomaly.png').convert('RGB')
    no = Image.open(SHOTS / 'result_normal.png').convert('RGB')
    full = Image.open(SHOTS / 'result_anomaly_full.png').convert('RGB')
    phone(an, 1080).save(OUT / 'phone_result_anomaly.png')
    phone(no, 1080).save(OUT / 'phone_result_normal.png')

    # ── 슬라이드 1 ──
    W, H = 3840, 2160
    c = Image.new('RGBA', (W, H), (255, 255, 255, 255))
    title(c, '점검 결과 화면', '10초 녹음 후 휴대폰에 바로 표시되는 화면입니다')
    small_w, big_w = 470, 640
    sx0, sy0 = 560, 560
    bx0, by0 = 1250, 330
    ps, pb = phone(no, small_w), phone(an, big_w)
    c.alpha_composite(ps, (sx0, sy0))
    c.alpha_composite(pb, (bx0, by0))
    d = ImageDraw.Draw(c)
    for (x0, y0, ph, w, label, col) in ((sx0, sy0, ps, small_w, '정상일 때', GREEN), (bx0, by0, pb, big_w, '이상일 때', RED)):
        pad = round(90 * w / 1080)
        f = font(FB, 44)
        tw = d.textlength(label, font=f)
        cx = x0 + ph.width / 2
        y = y0 + ph.height - pad + 30
        d.ellipse([cx - tw / 2 - 40, y + 20, cx - tw / 2 - 20, y + 40], fill=col)
        d.text((cx - tw / 2, y), label, font=f, fill=INK)
    ox, oy, s = screen_origin(bx0, by0, big_w)
    pts = {1: (690, 470), 2: (468, 732), 3: (382, 1824), 4: (672, 2066)}   # 1080×2400 화면 좌표
    items = [
        (1, '할 일을 한 문장으로', ['판정과 해야 할 일을 맨 위에 씁니다', '“흡입 밸브 점검이 필요합니다”']),
        (2, '고장 부위를 3D로', ['실제 장비와 같은 모양의 3D 모델에서', '의심 부위를 빨갛게 칠하고 확률을 표시합니다']),
        (3, '숫자 세 개로 요약', ['이상 정도(관리한계의 12.4배), 원인 후보,', '지난 점검 결과를 나란히 보여 줍니다']),
        (4, '지난 점검과 비교', ['정상·주의·이상 눈금 위에', '지난 점검(빈 원)과 이번 점검(채운 원)을 함께 둡니다']),
    ]
    lx = 2350
    ys = [470, 830, 1190, 1550]
    edge = bx0 + pb.width - round(90 * big_w / 1080) + 60
    for (n, head, body), y in zip(items, ys):
        px, py = ox + pts[n][0] * s, oy + pts[n][1] * s
        d.line([(px, py), (edge, y + 34), (lx - 40, y + 34)], fill=LINE, width=4, joint='curve')
        d.ellipse([px - 13, py - 13, px + 13, py + 13], fill=(255, 255, 255), outline=INK, width=5)
        num(d, lx + 26, y + 34, n)
        d.text((lx + 80, y), head, font=font(FB, 52), fill=INK)
        yy = y + 84
        for line in body:
            d.text((lx + 82, yy), line, font=font(FR, 38), fill=BODY)
            yy += 56
    d.text((160, 2050), '화면 값: 공개 공기압축기 데이터(Verma et al., 2016)의 시험용 실제 녹음을 앱이 휴대폰에서 판정한 결과 · 점검 날짜는 시연용으로 정함',
           font=font(FR, 32), fill=SUB)
    c.convert('RGB').save(OUT / 'slide_result_main.png', optimize=True)

    # ── 슬라이드 2 ──
    c = Image.new('RGBA', (W, H), (255, 255, 255, 255))
    title(c, '점검 결과 리포트', '위에서 아래로 판정 → 근거 → 비교 → 원인 → 점검 항목 순서로 읽습니다')
    screens = [an, scrolled(full, an, 2100), scrolled(full, an, 3600), scrolled(full, an, full.height - BAR_H - (2400 - STATUS_H - BAR_H))]
    caps = [('판정과 고장 부위', '할 일 · 3D 의심 부위 · 요약'),
            ('왜 이렇게 판정했나', '평소 소리와 이번 소리 비교'),
            ('지난 점검과 원인', '최근 8회 추세 · 원인 후보 3개'),
            ('점검 항목', '안전 → 부위 점검 → 다시 녹음')]
    pw = 640
    phones = [phone(sc, pw) for sc in screens]
    gap = (W - 2 * 120 - 4 * phones[0].width) / 3
    d = ImageDraw.Draw(c)
    for i, (p, (h1, h2)) in enumerate(zip(phones, caps)):
        x = int(120 + i * (p.width + gap))
        c.alpha_composite(p, (x, 330))
        d = ImageDraw.Draw(c)
        cx = x + p.width / 2
        y = 330 + p.height - round(90 * pw / 1080) + 30
        f1, f2 = font(FB, 46), font(FR, 34)
        t1 = d.textlength(h1, font=f1)
        num(d, cx - t1 / 2 - 44, y + 30, i + 1, r=24)
        d.text((cx - t1 / 2, y), h1, font=f1, fill=INK)
        t2 = d.textlength(h2, font=f2)
        d.text((cx - t2 / 2, y + 70), h2, font=f2, fill=BODY)
    c.convert('RGB').save(OUT / 'slide_result_report.png', optimize=True)

    # ── 긴 리포트 한 장 ──
    m = Image.new('L', full.size, 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, full.width - 1, full.height - 1], 80, fill=255)
    out = Image.new('RGBA', full.size, (0, 0, 0, 0))
    out.paste(full, (0, 0), m)
    out.save(OUT / 'result_anomaly_long.png')
    for p in sorted(OUT.glob('*.png')):
        print(p.name, Image.open(p).size)


if __name__ == '__main__':
    main()
