#!/usr/bin/env bash
# 발표용 앱 화면 캡처(공기압축기 중심). result_scenario.sh로 기본 시나리오(지난 점검 7회 + 오늘 흡입 밸브 누설, 2호기 정상)를 만든 뒤 실행한다.
# 디버그 빌드의 시연 입력(MainActivity.applyDemoFeed)을 쓴다:
#   카메라 화면 → 녹음 위치 사진·QR 스티커 그림, 녹음 화면 → 시험 정상 녹음 WAV를 실시간으로 흘려 넣음, 등록 화면 → 입력값 미리 채움.
# 사용법: bash android/art/app_screens.sh <part: base|gallery|all> [출력 폴더]
export MSYS_NO_PATHCONV=1
ADB="${ADB:-/c/Users/rhksd/AppData/Local/Android/Sdk/platform-tools/adb.exe}"
PART="${1:-all}"
OUT="${2:-$(dirname "$0")/screens/app}"
PKG=com.factoryguardian.sound.resnet18.integration  # 디버그 빌드 앱 ID
F=/data/user/0/$PKG/files/test
mkdir -p "$OUT"
for c in "enter" "clock -e hhmm 0912" "battery -e level 100 -e plugged false" "network -e wifi show -e level 4" "notifications -e visible false"; do
  "$ADB" shell am broadcast -a com.android.systemui.demo -e command $c >/dev/null
done
"$ADB" shell cmd alarm set-timezone Asia/Seoul
"$ADB" shell settings put global heads_up_notifications_enabled 0
ts() { python -c "import datetime as d; print(int(d.datetime($1, tzinfo=d.timezone(d.timedelta(hours=9))).timestamp()*1000))"; }

go() { # 이름 대기초 [am start 인자...]
  local name="$1" wait="$2"; shift 2
  "$ADB" shell am force-stop $PKG
  "$ADB" shell am start -W -n $PKG/com.factoryguardian.sound.MainActivity "$@" >/dev/null
  sleep "$wait"
  "$ADB" exec-out screencap -p > "$OUT/$name.png"
  echo "$name $(stat -c %s "$OUT/$name.png")"
}

if [ "$PART" = "gallery" ]; then
  # 원인별 3D 부위 표시: 2호기에 고장 시험 녹음을 차례로 판정(이후 result_scenario.sh로 초기화)
  m=0
  for f in LOV NRV Piston Flywheel Riderbelt Bearing; do
    m=$((m + 1))
    go "gallery_$f" 9 --es analyze $F/${f}_R192.wav --es machine AC-02 --el at "$(ts "2026,11,11,10,$m")"
  done
  exit 0
fi

go 01_login 3
go 02_home 5 --es route home
go 03_scan 5 --es route scan --es demoCamera tag --es demoQr FG:AC-01
go 04_machine 8 --es route machine/AC-01
go 05_model3d 8 --es route model/AC-01
go 06_guide 6 --es route guide/AC-01 --es demoCamera spot --ef demoAlign 0.87
go 07_record 8 --es route record/AC-01 --es demoMic $F/demo_mic_healthy.wav
go 08_analyzing 1 --es analyze $F/Healthy_R199.wav --es machine AC-02 --el at "$(ts "2026,11,11,9,20")"
go 09_quality 16 --es route record/AC-01
go 10_result_anomaly 9 --es route result/AC-01
go 11_result_normal 9 --es route result/AC-02
go 12_trend 4 --es route trend/AC-01
go 14_repair 4 --es route repair/AC-01
go 15_sync 4 --es route sync
go 16_settings 4 --es route settings
go 17_enroll_info 4 --es route enroll/info --ez demoEnroll true
go 18_enroll_photo 4 --es route enroll/photo --ez demoEnroll true
go 19_enroll_condition 4 --es route enroll/condition --ez demoEnroll true
go 20_enroll_record 4 --es route enroll/record --ez demoEnroll true
go 21_machine_fan 8 --es route machine/FN-12
go 22_machine_gearbox 8 --es route machine/GB-07
"$ADB" shell am force-stop $PKG
