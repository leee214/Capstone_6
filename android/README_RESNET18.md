# Factory Guardian ResNet-18

공기압축기 음향 점검용 Android 앱입니다. 2026년 11월 27일 ResNet-18 비교 시연 앱을 기준으로 분리했습니다. 이 폴더의 내용을 GitHub 저장소 루트에 두면 됩니다.

## 빌드

JDK 17, Android SDK Platform 35, Android SDK Build-Tools 35.0.0이 필요합니다. Android Studio에서 이 폴더를 열거나 SDK 경로를 설정한 뒤 이 폴더에서 Gradle Wrapper를 실행합니다.

Windows PowerShell

~~~powershell
.\gradlew.bat :app:assembleResnetDebug
~~~

macOS 또는 Linux

~~~sh
sh ./gradlew :app:assembleResnetDebug
~~~

APK는 app/build/outputs/apk/resnet/debug/app-resnet-debug.apk에 생성됩니다. 디버그 앱 ID는 com.factoryguardian.sound.resnet18.integration입니다.

## 주요 파일

- app/src/main/java/com/factoryguardian/sound/data/InspectionPipeline.kt에 녹음과 진단 흐름이 있습니다.
- app/src/main/java/com/factoryguardian/sound/engine/CompressorResNet.kt에 ResNet-18 전처리와 ONNX 추론 코드가 있습니다.
- app/src/resnet/assets/engine/compressor-resnet18-e11.onnx는 앱에 포함되는 epoch 11 가중치입니다.

단위시험은 Gradle의 :app:testResnetDebugUnitTest 태스크로 실행합니다. 일부 엔진 회귀시험은 FG_DATA_SOUND 아래에 외부 원본 데이터 ZIP이 있을 때 실행됩니다.

## 데이터 출처

IIT 공기압축기 데이터의 이용조건과 인용 정보는 [데이터 출처 고지](notices/IIT-Air-Compressor-Dataset.txt)에 있습니다.
