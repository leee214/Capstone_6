# Factory Guardian — 휴대폰 녹음 기반 설비 소리 진단 서비스

> 고객 공장을 방문해 설비를 등록하고, 현장 담당자가 휴대폰으로 10초 녹음하면
> **정상·이상 판정과 점검 추세**를 주고, 수리 피드백으로 불량 소리가 쌓이면 **원인 후보**까지 주는 1:1 맞춤형 서비스.

- 상태(2026-11-09): 진단 엔진·공개 데이터 실험·중간 보고서 완료. 현장 앱(안드로이드)은 녹음·품질 검사·휴대폰 내 판정·로컬 저장·업로드 대기열·QR·명판 인식·등록 모드까지 구현. 서비스 서버·관리자 웹은 미구현.
- 데이터: 모두 공개 **실측** 데이터. 소리를 만들어 학습·평가에 쓰지 않는다. 데이터 파일은 저장소에 없다 → [docs/DATA.md](docs/DATA.md)

## 1. 개요

휴대폰 10초 녹음 → 설비별 정상 기준(Hotelling T² 관리도) 이상 탐지 → 데이터가 쌓이면 원인 분류.
설계는 [docs/B_SOUND_DESIGN.md](docs/B_SOUND_DESIGN.md), 결과는 [중간 리포트](docs/report/).

## 2. 서비스 단계

| 단계 | 시점 | 제공 | 필요한 데이터 |
|---|---|---|---|
| 1 | 설비 등록 직후 | 정상·이상 판정, 추세, 달라진 주파수 대역, 기본 점검 항목 | 정상 소리(운전 조건별) |
| 2 | 운영 중 | 수리할 때마다 실제 원인·수리 전후 녹음 축적 | 수리 피드백 |
| 3 | 원인별 데이터가 기준을 채운 때 | 원인 분류기 자동 학습·검증 후 적용 | 원인별 불량 소리 |

## 3. 주요 결과 (중간 리포트 기준)

| 데이터 | 실험 | 결과 |
|---|---|---|
| 공기압축기(정상 + 불량 7종, 1,800개) | 원인 8종 분류(녹음 번호 구간 분할) | 로지스틱 회귀 100.0%, 랜덤 포레스트 99.3% |
| 공기압축기 | 정상만 학습한 이상 탐지 | T² AUC 1.000, 정상 오경보 8.8% (X̄-R 29.4%) |
| DCASE 2025 팬·기어박스(공장 소음 섞임) | 새 운전 조건 등록(정상 10개) | 팬 새 조건 정상 오경보 100% → 0% |
| DCASE 2025 팬·기어박스 | 이상 탐지 | T² AUC 0.55~0.65, 관리한계 기준 검출률 0~6% → 소음에 강한 특징 필요 |

## 4. 폴더 구조

```
README.md               이 문서
CLAUDE.md, AGENTS.md    AI 도구용 작업 지침(내용 동일)
requirements.txt        파이썬 패키지
docs/
  B_SOUND_DESIGN.md     설계서(서비스·시스템·엔진·데이터·평가·시연·일정)
  DATA.md               데이터 출처·다운로드·검증 방법
  TEAM_AGENT_GUIDE.md   팀원·AI 도구 작업 규칙
  RERECORD_TEST.md      휴대폰 재녹음 시험 절차
  team.md               개발 역할 분담
  CHANGELOG.md          날짜별 변경 기록(무엇을/어떻게/결과/왜)
  report/               중간 보고서 공통본(중간_보고서_공통: 팀 구성안, _공통: 2단 테크니컬 리포트)
  reports/              조사 자료(공개 소리 데이터 조사)
data/sound/             다운로드 기록(크기·해시). 데이터 파일 자체는 없음
scripts/                데이터 다운로드·검증 스크립트
sound/                  진단 엔진·실험·그림·보고서 생성 코드
reports/b-sound/        실험 결과 JSON, 보고서 그림
android/                현장 앱(Kotlin, Compose, Room, WorkManager, CameraX, ML Kit). 빌드는 ASCII 경로에서(art/build_install.ps1)
  tools/                개발용 동기화 시험 서버
```

## 5. 실행 방법

```bash
pip install -r requirements.txt
python scripts/download_sound_data.py      # 공기압축기 171 MB
python scripts/download_dcase2025.py       # DCASE 팬·기어박스 약 690 MB
python sound/run_experiments.py            # 공기압축기 실험 → reports/b-sound/results.json (CPU 약 25초)
python sound/dcase_experiments.py          # DCASE 기법 비교 → dcase-results.json
python sound/dcase_engine_select.py        # DCASE 엔진 후보·새 조건 등록 → dcase-engine.json (약 2분)
python sound/make_figures.py               # 보고서 그림
python sound/build_report.py               # docs/report/*_공통.docx (PDF는 Word로 내보내기)
python sound/build_team_report.py          # docs/report/중간_보고서_공통.docx
python sound/rerecord_playlist.py          # 휴대폰 재녹음 시험 재생 파일 → <FG_DATA_SOUND>/rerecord (절차: docs/RERECORD_TEST.md)
python sound/rerecord_compare.py --in <폴더>  # 재녹음 결과를 원본 판정과 비교
python sound/export_app_models.py          # 앱 정상 기준·원인 분류기(assets/engine), Kotlin 시험 기준값
```

- 앱 엔진 단위 시험(Kotlin 대 Python, 원본 데이터 필요): `android`에서 `gradlew :app:testDebugUnitTest`
- 데이터 기본 위치는 `<홈>/fg-data/sound`. 다른 곳이면 환경 변수 `FG_DATA_SOUND`로 지정한다.
- Windows 콘솔에서 한글이 깨지면 `PYTHONIOENCODING=utf-8`을 설정한다.

| 코드 | 역할 |
|---|---|
| `sound/features.py` | 데이터 읽기, STFT·로그 멜 특징(129차원), Welch 스펙트럼 |
| `sound/run_experiments.py` | 공기압축기: 상태별 스펙트럼(S1), 녹음 순서 의존성(S2), 원인 분류(S3), 이상 탐지 T²·X̄-R·PCA·오토인코더(S4) |
| `sound/dcase_experiments.py` | DCASE: 이상 탐지 기법 비교(D1) |
| `sound/dcase_engine_select.py` | DCASE: 특징×탐지기 후보 비교와 새 운전 조건 등록(D2) |
| `sound/make_figures.py`, `sound/build_report.py` | 보고서 그림·Word 문서 생성(수치는 결과 JSON에서 자동으로 읽음) |

## 6. 저장소에 넣지 않는 것

| 항목 | 이유 | 어디서 |
|---|---|---|
| 소리 데이터(zip·wav) | 용량, 라이선스(DCASE는 비상업) | [docs/DATA.md](docs/DATA.md)의 스크립트로 받는다 |
| 과목 안내서·원래 명세서 PDF | 과목 자료 | 팀 공유 드라이브 |
| `__pycache__`, 가상환경, Word 임시 파일 | 생성물 | — |
| 개인 리포트 포함판, `sound/personal_report.py` | 개인 제출물 | 각자 로컬 |

## 7. 남은 작업

1. 소음에 강한 특징(사전학습 음향 임베딩) 비교
2. 서비스 서버·DB·관리자 웹(앱 업로드 API는 `docs/team.md`), 실제 휴대폰에서 앱 시험(UNPROCESSED 지원 기기, QR 스티커)
3. 휴대폰 재녹음 실측 시험 세트, 실제 설비 녹음
4. 확신도 보정·판단 보류·미등록 유형 판별
5. 소음 강건성: 실제 배경 소음 SNR 증강 학습과 GAN 작동음 복원 비교(설계 완료, 실험 미실시)

역할 분담은 [docs/team.md](docs/team.md).
