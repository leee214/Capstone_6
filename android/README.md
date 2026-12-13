# Factory Guardian 현장 앱 (Android)

현장 담당자가 휴대폰으로 설비 소리를 10초 녹음하면, **휴대폰 안에서** 정상·이상 판정과 원인 후보를 보여 주는 안드로이드 앱입니다.
서버가 없어도 판정까지 끝나고, 결과와 녹음은 업로드 대기열에 쌓였다가 연결되면 서버로 올라갑니다.

| 항목 | 내용 |
|---|---|
| 언어·UI | Kotlin, Jetpack Compose(Material 3) |
| 구조 | Hilt(의존성 주입), Room(로컬 DB), DataStore(설정), WorkManager(업로드 대기열), Retrofit·OkHttp(동기화) |
| 장치 기능 | 원본 녹음(`UNPROCESSED`), CameraX + ML Kit(QR·명판 인식), SceneView(설비 3D 모델) |
| 진단 엔진 | 로그 멜 129차원 특징 + Hotelling T²(Ledoit-Wolf) 관리도, 랜덤 포레스트 원인 분류, 공기압축기 ResNet-18(ONNX Runtime) |
| 최소·대상 SDK | 26 / 35 |

## 화면 흐름

```mermaid
flowchart LR
    A[QR로 설비 선택] --> B[녹음 위치 안내<br/>3D 모델]
    B --> C[10초 원본 녹음]
    C --> D{녹음 품질 검사}
    D -- 불합격 --> C
    D -- 합격 --> E[휴대폰 안 판정<br/>T² · 원인 분류]
    E --> F[결과 화면<br/>할 일 · 근거 · 추세]
    F --> G[수리 결과 입력]
    G -. 업로드 대기열 .-> S[(서비스 서버)]
    R[설비 등록 모드<br/>정상 20개] --> E
```

## 진단 흐름

1. **특징 추출**(`engine/Dsp.kt`): 16 kHz 녹음을 창으로 나눠 STFT → 로그 멜 129차원.
2. **이상 판정**(`engine/Engine.kt`): 설비·운전 조건별 정상 기준으로 T²를 구하고 관리한계(UCL)와 비교.
3. **현장 등록**(`engine/Enrollment.kt`): 새 설비는 휴대폰으로 정상 20개를 녹음해 기준을 만든다. 관리한계는 각 등록 녹음을 빼고 다시 맞춘 T²로 구한다.
4. **원인 분류**
   - 기본: 설비별 랜덤 포레스트(`fg-random-forest` JSON). 서버에서 `GET machines/{id}/cause-model`로 받는다.
   - 공기압축기(IIT 기준): ResNet-18(`engine/CompressorResNet.kt`, epoch 11 가중치)이 원인 8종 확률을 낸다. 기본 조건 T² 경보 뒤에는 정상 확률과 주변 소음 기준(`baseline_compressor_ambient_v1`)으로 한 번 더 확인한다.
5. **저장·업로드**(`data/`, `sync/`): Room에 저장하고, WorkManager가 서버 규칙(`docs/team.md`)대로 올린다.

## 빌드

준비물: JDK 17 이상, Android SDK Platform 35, Build-Tools 35.0.0.

> Android Gradle Plugin은 한글이 들어간 경로에서 빌드를 거부합니다. 저장소가 한글 경로에 있으면 영문 경로의 정션(예: `mklink /J C:\fg-android <저장소>\android`)에서 빌드하세요.

```powershell
cd android
.\gradlew.bat :app:assembleResnetDebug        # APK 빌드
.\gradlew.bat :app:testResnetDebugUnitTest    # 단위 시험
```

| 빌드 | 앱 ID | APK 위치 |
|---|---|---|
| 디버그 | `com.factoryguardian.sound.resnet18.integration` | `app/build/outputs/apk/resnet/debug/app-resnet-debug.apk` |
| 릴리스 | `com.factoryguardian.sound.resnet18` | `app/build/outputs/apk/resnet/release/` |

- 디버그 빌드는 동기화 서버 기본값이 `http://localhost:18080/api/`입니다. 실제 휴대폰은 `adb reverse tcp:18080 tcp:18080`으로 PC 서버에 연결합니다.
- 개발용 동기화 서버: `python android/tools/dev_sync_server.py --port 18080`(앱 업로드·모델 내려받기 시험용).
- 엔진 회귀 시험(Kotlin 대 Python 값 일치)은 원본 데이터 ZIP이 `FG_DATA_SOUND`(기본 `<홈>/fg-data/sound`)에 있을 때만 실행되고, 없으면 건너뜁니다.

## 폴더 구조

```
android/
├── app/src/main/java/com/factoryguardian/sound/
│   ├── audio/        원본 녹음(AudioRecord, UNPROCESSED)
│   ├── camera/       CameraX, QR·명판 인식, 녹음 위치 맞추기
│   ├── data/         Repository, 점검 파이프라인, 정상 기준 저장소, Room DB
│   ├── engine/       DSP·T² 엔진·현장 등록·품질 검사·ResNet-18·WAV
│   ├── sync/         서버 API(Retrofit), 업로드 작업(WorkManager)
│   ├── ui/           Compose 화면·컴포넌트·3D 뷰어·테마
│   └── di/           Hilt 모듈
├── app/src/main/assets/
│   ├── engine/       설비별 정상 기준(fg-baseline JSON)
│   └── models/       설비 3D 모델(GLB, Blender로 제작)
├── app/src/resnet/assets/engine/   ResNet-18 ONNX 가중치, 압축기 원인 분류 목록
├── app/src/test/     엔진 단위 시험(Python 결과와 비교)
├── art/              화면 캡처·발표 그림·Blender 모델 스크립트
└── tools/            개발용 동기화 서버, 시연 재생·시연 영상 도구
```

## 데이터 출처

앱에 들어 있는 공기압축기 정상 기준과 ResNet-18 가중치는 IIT 칸푸르 공기압축기 공개 데이터로 만들었습니다.
이용조건과 인용 정보는 [데이터 출처 고지](../notices/IIT-Air-Compressor-Dataset.txt)에 있습니다.
