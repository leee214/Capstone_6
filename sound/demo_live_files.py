"""휴대폰 실시간 시연용 재생 파일을 한 폴더에 모은다(새로 만들지 않고 기존 재생 파일을 복사).

규칙(녹음 전에 고정)
 - 1_등록: speaker_enroll_playlist.py --n 22 --dir enroll_demo 의 E01~E22(학습 구간 정상). 앱 새 설비 등록에 20개 쓴다.
 - 2_사전점검: 검증 구간 정상 4개(V_Healthy_00·10·20·29)와 역지 밸브 1개(V_NRV_00). 시연 전 통과 여부 확인용.
 - 3_시연: 재녹음 시험 재생 파일(시험 구간) 중 정답표 순서로 정상 앞 2개, 역지 밸브 앞 2개, 토출 밸브 앞 1개.
   정상과 고장을 번갈아 튼다. 역지 밸브는 시연 음원 문서에서 '쉬운 음원'으로 정한 고장이다.

출력: <FG_DATA_SOUND>/demo_live/ (소리는 저장소 밖), manifest.json
"""
import csv
import hashlib
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import features as F  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RR = F.DATA_ROOT / 'rerecord'
OUT = F.DATA_ROOT / 'demo_live'
CHECK = [('V_Healthy_00', '정상'), ('V_Healthy_10', '정상'), ('V_Healthy_20', '정상'),
         ('V_Healthy_29', '정상'), ('V_NRV_00', '역지밸브')]
DEMO = [('Healthy', 0, '정상'), ('NRV', 0, '역지밸브'), ('Healthy', 1, '정상'), ('NRV', 1, '역지밸브'), ('LOV', 0, '토출밸브')]


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    key = list(csv.DictReader(open(ROOT / 'reports/b-sound/rerecord-answer-key.csv', encoding='utf-8-sig')))
    plan = []
    for f in sorted((RR / 'enroll_demo').glob('E*.wav')):
        plan.append(('1_등록', f.name, f, '정상(학습 구간)'))
    for i, (stem, name) in enumerate(CHECK, 1):
        plan.append(('2_사전점검', f'{i}_{name}.wav', RR / 'valcheck' / f'{stem}.wav', f'{name}(검증 구간, {stem})'))
    for i, (state, k, name) in enumerate(DEMO, 1):
        row = [r for r in key if r['state'] == state][k]
        plan.append(('3_시연', f'{i}_{name}.wav', RR / 'playlist' / row['file'],
                     f"{name}(시험 구간, 재생 파일 {row['file']}, 녹음 번호 {row['readings']})"))
    if OUT.exists():
        shutil.rmtree(OUT)
    items = []
    for folder, name, src, note in plan:
        dst = OUT / folder / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
        items.append(dict(file=f'{folder}/{name}', source=str(src.relative_to(F.DATA_ROOT)), note=note, sha256=sha(dst)))
        if folder != '1_등록':
            print(f'{folder}/{name}: {note}')
    (OUT / 'manifest.json').write_text(json.dumps(dict(rule=__doc__.split('출력')[0].strip(), items=items),
                                                  ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'{OUT}: 등록 {sum(i["file"].startswith("1_") for i in items)}개, 사전점검 {len(CHECK)}개, 시연 {len(DEMO)}개')


if __name__ == '__main__':
    main()
