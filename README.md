<div align="center">

# 🏭 Factory Guardian

**휴대폰 10초 녹음으로 설비 소리를 진단하는 현장 점검 서비스**

설비를 등록하고 현장 담당자가 휴대폰으로 녹음하면, 휴대폰이 바로 **정상·이상 판정**과 **원인 후보**를 보여 줍니다.

[![Android](https://img.shields.io/badge/Android-26%2B-3DDC84?logo=android&logoColor=white)](android/)
[![Kotlin](https://img.shields.io/badge/Kotlin-Jetpack%20Compose-7F52FF?logo=kotlin&logoColor=white)](android/)
[![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)](sound/)
[![ONNX Runtime](https://img.shields.io/badge/ONNX%20Runtime-ResNet--18-005CED?logo=onnx&logoColor=white)](android/app/src/main/java/com/factoryguardian/sound/engine/CompressorResNet.kt)
[![CI](https://github.com/leee214/Capstone_6/actions/workflows/ci.yml/badge.svg)](https://github.com/leee214/Capstone_6/actions/workflows/ci.yml)

[주요 기능](#-주요-기능) · [시스템 구성](#-시스템-구성) · [결과](#-주요-결과) · [시작하기](#-시작하기) · [문서](#-문서)

<img src="reports/b-sound/app_result/slide_result_main.png" alt="점검 결과 화면: 정상일 때와 이상일 때" width="900">

</div>

## 📌 개요

설비 고장은 소리로 먼저 나타나지만, 현장에서는 숙련자의 귀에 의존합니다. Factory Guardian은 **설비마다 정상 소리 기준을 만들고**, 이후 녹음이 그 기준에서 얼마나 벗어났는지를 통계적 관리도(Hotelling T²)로 판정합니다. 수리 기록이 쌓이면 원인별 고장 소리로 **원인 분류기**를 학습해 원인 후보까지 알려 줍니다.

| 단계 | 시점 | 제공 | 필요한 데이터 |
|---|---|---|---|
| 1 | 설비 등록 직후 | 정상·이상 판정, 추세, 달라진 주파수 대역, 기본 점검 항목 | 정상 소리(운전 조건별) |
| 2 | 운영 중 | 수리할 때마다 실제 원인·수리 전후 녹음 축적 | 수리 피드백 |
| 3 | 원인별 데이터가 기준을 채운 때 | 원인 분류기 자동 학습·검증 후 적용 | 원인별 고장 소리 |

## 🎬 시연 영상

휴대폰으로 공기압축기 소리를 10초 녹음해 판정과 원인 후보를 보여 주는 실제 시연입니다(2분 44초). 이미지를 누르면 영상이 열립니다.

<a href="시연/시연영상.mp4"><img src="시연/thumbnail.jpg" alt="시연 영상: 휴대폰 녹음으로 설비 소리를 진단하는 장면" width="900"></a>

## ✨ 주요 기능

- **휴대폰 안에서 판정**: 인터넷 없이 녹음 → 품질 검사 → T² 판정 → 원인 분류까지 1초 안에 끝냅니다.
- **현장 등록**: 새 설비는 그 자리에서 정상 소리 20개를 녹음해 설비 전용 기준을 만듭니다.
- **녹음 품질 검사**: 길이·소리 크기·클리핑·끊김·흔들림을 검사해 판정에 쓸 수 없는 녹음은 다시 녹음하게 합니다.
- **3D 결과 화면**: 의심 부위를 설비 3D 모델에 빨갛게 표시하고, 할 일을 한 문장으로 알려 줍니다.
- **원인 분류**: 설비별 랜덤 포레스트, 공기압축기는 ResNet-18(ONNX)로 원인 8종 확률을 냅니다.
- **오프라인 우선 동기화**: 결과·녹음은 업로드 대기열에 쌓였다가 연결되면 서버로 올라가고, 서버가 학습한 기준·분류기를 내려받습니다.

<img src="reports/b-sound/app_screens/slide_1_inspection_flow.png" alt="현장 점검 흐름: QR 선택부터 결과 표시까지" width="100%">

## 🧩 시스템 구성

```mermaid
flowchart LR
    subgraph Phone["📱 현장 앱 (android/)"]
        R[10초 원본 녹음] --> Q[품질 검사]
        Q --> F[로그 멜 129차원 특징]
        F --> T[Hotelling T²<br/>정상·이상 판정]
        F --> C[원인 분류<br/>랜덤 포레스트 · ResNet-18]
        T --> UI[결과 화면 · 3D 표시]
        C --> UI
        UI --> DB[(Room DB<br/>업로드 대기열)]
    end
    subgraph Lab["🔬 엔진·실험 (sound/)"]
        D[(공개 실측 데이터<br/>IIT 압축기 · DCASE)] --> X[특징·탐지기 실험]
        X --> M[정상 기준 · 분류기<br/>JSON 내보내기]
    end
    M -- assets --> T
    DB -- 결과·녹음 --> S[(서비스 서버)]
    S -- 설비별 기준·분류기 --> T
```

| 구성 | 기술 |
|---|---|
| 현장 앱 | Kotlin, Jetpack Compose, Hilt, Room, WorkManager, Retrofit, CameraX, ML Kit, SceneView, ONNX Runtime |
| 진단 엔진 | STFT·로그 멜 특징, Hotelling T²(Ledoit-Wolf 공분산), 랜덤 포레스트, ResNet-18 |
| 실험·보고서 | Python 3.13, NumPy, SciPy, scikit-learn, PyTorch, Pillow, python-docx |
| 3D 모델 | Blender(Python 스크립트로 생성, GLB) |

## 📊 주요 결과

모든 수치는 공개 **실측** 데이터로 얻었습니다. 소리를 만들어 학습·평가에 쓰지 않았고, 시험 데이터는 학습·관리한계 설정에 쓰지 않았습니다.

| 데이터 | 시험 | 결과 |
|---|---|---|
| 공기압축기(정상 + 고장 7종, 1,800개) | 원인 8종 분류(녹음 번호 구간 분할) | 로지스틱 회귀 100.0%, 랜덤 포레스트 99.3% |
| 공기압축기 | 정상만 학습한 이상 탐지 | T² AUC 1.000, 정상 오경보 8.8% (X̄-R 29.4%) |
| DCASE 2025 팬·기어박스(공장 소음 섞임) | 새 운전 조건 등록(정상 10개) | 팬 새 조건 정상 오경보 100% → 0% |
| DCASE 2025 팬·기어박스 | 이상 탐지 | T² AUC 0.55~0.65 → 소음에 강한 특징이 과제 |
| 휴대폰 실측(스피커 재생 → 갤럭시 S24+) | 현장 등록 후 시험 구간 14개 | 판정한 13개 정상·이상 13/13, 고장 원인 7/7(1개는 품질 검사 불합격) |

- 원본 녹음으로 만든 기준은 휴대폰 녹음 경로에서 정상도 이상으로 판정합니다. 그래서 **설치 현장에서 등록**하는 방식을 씁니다.
- 등록한 장소·배치가 바뀌면 정상도 관리한계를 넘습니다. 장소가 바뀌면 다시 등록해야 합니다.

자세한 방법과 결과는 [설계서](docs/B_SOUND_DESIGN.md), [휴대폰 재녹음 시험](docs/RERECORD_TEST.md), [중간 보고서](docs/report/)에 있습니다.

## 🚀 시작하기

### 1. 엔진·실험(Python)

```bash
pip install -r requirements.txt
python scripts/download_sound_data.py      # 공기압축기 데이터 171 MB
python scripts/download_dcase2025.py       # DCASE 팬·기어박스 약 690 MB
python sound/run_experiments.py            # 공기압축기 실험 → reports/b-sound/results.json
python sound/dcase_engine_select.py        # DCASE 엔진 후보·새 조건 등록
python sound/export_app_models.py          # 앱 정상 기준·원인 분류기 내보내기
```

- 데이터 기본 위치는 `<홈>/fg-data/sound`이며, 다른 곳이면 환경 변수 `FG_DATA_SOUND`로 지정합니다.
- Windows 콘솔에서 한글이 깨지면 `PYTHONIOENCODING=utf-8`을 설정합니다.

### 2. 현장 앱(Android)

```powershell
cd android
.\gradlew.bat :app:assembleResnetDebug       # APK: app/build/outputs/apk/resnet/debug/
.\gradlew.bat :app:testResnetDebugUnitTest   # 엔진 단위 시험(Kotlin 대 Python)
```

JDK 17 이상과 Android SDK 35가 필요합니다. 한글 경로에서는 빌드가 되지 않으므로 영문 경로에서 빌드합니다. 자세한 내용은 [android/README.md](android/README.md)를 보세요.

## 📁 저장소 구조

```
├── android/            현장 앱(Kotlin) · 화면 캡처·3D 모델 스크립트(art/) · 개발 서버·시연 도구(tools/)
├── sound/              진단 엔진·실험·그림·보고서 생성 코드(Python)
├── scripts/            공개 데이터 다운로드·검증
├── data/sound/         다운로드 기록(크기·해시). 데이터 파일은 저장소에 없음
├── reports/b-sound/    실험 결과 JSON, 보고서·발표 그림, 앱 화면
├── docs/               설계서, 데이터 출처, 시험·시연 절차, 변경 기록
│   ├── report/         중간 보고서(공통본)
│   ├── research/       공개 소리 데이터 조사
│   └── pm/             일정(Gantt Chart)
├── notices/            데이터 이용조건 고지
├── .github/            CI(앱 빌드·시험), PR·이슈 템플릿
└── requirements.txt    Python 패키지
```

| 코드 | 역할 |
|---|---|
| `sound/features.py` | 데이터 읽기, STFT·로그 멜 특징(129차원), Welch 스펙트럼 |
| `sound/run_experiments.py` | 공기압축기: 상태별 스펙트럼, 녹음 순서 의존성, 원인 분류, 이상 탐지(T²·X̄-R·PCA·오토인코더) |
| `sound/dcase_experiments.py`, `sound/dcase_engine_select.py` | DCASE: 이상 탐지 기법 비교, 특징×탐지기 후보 선택과 새 운전 조건 등록 |
| `sound/export_app_models.py` | 앱용 정상 기준·원인 분류기 JSON과 Kotlin 시험 기준값 |
| `sound/rerecord_*.py`, `sound/phone_cause_model.py` | 휴대폰 재녹음 시험 재생 파일·비교, 휴대폰 경로 원인 분류기 |
| `android/app/.../engine/` | 앱 진단 엔진(DSP, T², 현장 등록, 품질 검사, ResNet-18) |

## 📚 문서

| 문서 | 내용 |
|---|---|
| [B_SOUND_DESIGN.md](docs/B_SOUND_DESIGN.md) | 설계서: 서비스·시스템·엔진·데이터·평가·시연·일정 |
| [DATA.md](docs/DATA.md) | 데이터 출처·다운로드·검증 방법 |
| [RERECORD_TEST.md](docs/RERECORD_TEST.md) | 휴대폰 재녹음 시험 절차와 결과 |
| [DEMO_LIVE.md](docs/DEMO_LIVE.md), [DEMO_VIDEO.md](docs/DEMO_VIDEO.md) | 실시간 시연·시연 영상 절차 |
| [team.md](docs/team.md) | 역할 분담과 앱·서버 연결 규칙 |
| [TEAM_AGENT_GUIDE.md](docs/TEAM_AGENT_GUIDE.md), [CONTRIBUTING.md](CONTRIBUTING.md) | 작업·브랜치·커밋 규칙 |
| [research/](docs/research/audio_dataset_survey_2026-10-24.md) | 공개 소리 데이터 조사 |
| [pm/](docs/pm/Factory_Guardian_Gantt.pdf) | 일정(Gantt Chart) |
| [CHANGELOG.md](docs/CHANGELOG.md) | 날짜별 변경 기록 |

## 🗂 데이터와 이용조건

소리 데이터는 용량과 라이선스 때문에 저장소에 넣지 않고, [docs/DATA.md](docs/DATA.md)의 스크립트로 받습니다.

- IIT 칸푸르 공기압축기 데이터: N. K. Verma, R. K. Sevakula, S. Dixit, A. Salour, "Intelligent Condition Based Monitoring using Acoustic Signals for Air Compressors," *IEEE Trans. Reliability*, 65(1), 2016. 이용조건은 [notices/](notices/IIT-Air-Compressor-Dataset.txt)
- DCASE 2025 Task 2 개발 데이터: 비상업 이용 조건

## 👥 팀

캡스톤 디자인 6조. 역할과 담당은 [docs/team.md](docs/team.md)에 있습니다.
