"""에뮬레이터 캡처를 휴대폰 틀에 넣어 보고서 그림을 만든다.

사용법: python mockup.py   → reports/b-sound/fig4_app_flow.png, fig5_app_more.png
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
SHOTS = HERE / 'screens'
OUT = Path('C:/Users/rhksd/fg-android').resolve().parent / 'fg-android'  # 정션 기준
REPORT = Path(__file__).resolve().parents[2] / 'reports' / 'b-sound'
FONT = 'C:/Windows/Fonts/malgunbd.ttf'


def phone(shot: Path, width=540):
    """둥근 모서리 화면 + 검은 베젤 + 그림자."""
    im = Image.open(shot).convert('RGB')
    h = int(im.height * width / im.width)
    im = im.resize((width, h), Image.LANCZOS)
    bezel, r = 18, 52
    W, H = width + bezel * 2, h + bezel * 2
    frame = Image.new('RGBA', (W + 40, H + 40), (0, 0, 0, 0))
    shadow = Image.new('RGBA', frame.size, (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle([20, 26, 20 + W, 26 + H], r + bezel, fill=(15, 42, 74, 70))
    from PIL import ImageFilter
    shadow = shadow.filter(ImageFilter.GaussianBlur(14))
    frame.alpha_composite(shadow)
    body = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(body).rounded_rectangle([0, 0, W - 1, H - 1], r + bezel, fill=(16, 19, 26, 255))
    mask = Image.new('L', im.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, width - 1, h - 1], r, fill=255)
    body.paste(im, (bezel, bezel), mask)
    # 카메라 구멍
    ImageDraw.Draw(body).ellipse([W // 2 - 9, bezel + 14, W // 2 + 9, bezel + 32], fill=(16, 19, 26, 255))
    frame.alpha_composite(body, (20, 20))
    return frame


def figure(items, out: Path, cols=None):
    phones = [phone(SHOTS / f'{name}.png') for name, _ in items]
    cols = cols or len(phones)
    pw, ph = phones[0].size
    gap, label_h = 26, 78
    rows = (len(phones) + cols - 1) // cols
    W = cols * pw + (cols - 1) * gap + 60
    H = rows * (ph + label_h) + 40
    canvas = Image.new('RGBA', (W, H), (255, 255, 255, 255))
    d = ImageDraw.Draw(canvas)
    font = ImageFont.truetype(FONT, 34)
    for i, (img, (_, label)) in enumerate(zip(phones, items)):
        x = 30 + (i % cols) * (pw + gap)
        y = 20 + (i // cols) * (ph + label_h)
        canvas.alpha_composite(img, (x, y))
        tw = d.textlength(label, font=font)
        d.text((x + pw / 2 - tw / 2, y + ph + 8), label, font=font, fill=(21, 27, 38))
    canvas.convert('RGB').save(out, optimize=True)
    print(out, canvas.size)


REPORT.mkdir(parents=True, exist_ok=True)
figure([('home', '① 순회 점검 목록'), ('model_AC-01', '② 3D 녹음 위치'), ('guide_AC-01', '③ 위치 맞추기'),
        ('record_AC-01', '④ 10초 녹음'), ('result_AC-01', '⑤ 판정 결과')], REPORT / 'fig4_app_flow.png')
figure([('scan', 'QR 설비 선택'), ('machine_AC-01', '설비 상세'), ('analyzing_AC-01', '휴대폰 내 분석'), ('trend_AC-01', 'T² 추세'),
        ('repair_AC-01', '수리 결과 입력'), ('enroll_info', '등록: 종류·명판'), ('enroll_photo', '등록: 녹음 위치'), ('enroll_record', '등록: 정상 녹음'),
        ('enroll_verify', '등록: 기준 검증'), ('sync', '오프라인 동기화')], REPORT / 'fig5_app_more.png', cols=5)
