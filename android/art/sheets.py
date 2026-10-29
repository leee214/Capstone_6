"""캡처한 화면을 5열 접촉 시트로 묶는다(검토용). 사용법: python sheets.py"""
from pathlib import Path

from PIL import Image

BASE = Path(__file__).resolve().parent / 'screens'
GROUPS = {
    'sheet1': ['login', 'home', 'scan', 'machine_AC-01', 'guide_AC-01', 'record_AC-01', 'quality_AC-01', 'analyzing_AC-01', 'result_AC-01', 'result_AC-02'],
    'sheet2': ['result_FN-12', 'trend_AC-01', 'repair_AC-01', 'sync', 'settings', 'enroll_info', 'enroll_photo', 'enroll_condition', 'enroll_record', 'enroll_verify'],
}
for name, files in GROUPS.items():
    s = Image.new('RGB', (368 * 5, 1620), 'white')
    for i, f in enumerate(files):
        p = BASE / f'{f}.png'
        if p.exists():
            s.paste(Image.open(p).convert('RGB').resize((360, 800)), ((i % 5) * 368, (i // 5) * 810))
    s.save(BASE / f'{name}.png')
print('ok')
