#!/usr/bin/env bash
# 결과 화면 발표용 캡처: 공기압축기 시험 구간 실제 녹음을 앱 엔진으로 차례로 판정하고 화면을 찍는다.
#  - 지난 점검 7회: 정상 녹음 192~198번(녹음 번호 순서 그대로, 매주 1회로 날짜만 정함)
#  - 오늘 점검: 흡입 밸브 누설(LIV) 192번 → 1호기 이상 결과
#  - 2호기: 정상 199번 → 정상 결과
# 판정값(T², 원인 확률)은 모두 앱 엔진이 실제 녹음으로 계산한 값이다. 날짜·시각만 시연용으로 정한다.
# 사용법: bash android/art/result_scenario.sh <WAV 폴더(Healthy_R192.wav … LIV_R192.wav)> [출력 폴더]
set -e
export MSYS_NO_PATHCONV=1
ADB="${ADB:-/c/Users/rhksd/AppData/Local/Android/Sdk/platform-tools/adb.exe}"
WAV="$1"
OUT="${2:-$(dirname "$0")/screens/result}"
PKG=com.factoryguardian.sound.resnet18.integration  # 디버그 빌드 앱 ID
mkdir -p "$OUT"
ts() { python -c "import datetime as d; print(int(d.datetime($1, tzinfo=d.timezone(d.timedelta(hours=9))).timestamp()*1000))"; }

"$ADB" shell cmd alarm set-timezone Asia/Seoul
"$ADB" shell settings put global heads_up_notifications_enabled 0   # 이상 알림 배너가 캡처를 가리지 않게
"$ADB" shell pm clear $PKG >/dev/null
"$ADB" shell pm grant $PKG android.permission.POST_NOTIFICATIONS
"$ADB" shell pm grant $PKG android.permission.CAMERA
"$ADB" shell pm grant $PKG android.permission.RECORD_AUDIO
"$ADB" shell am start -W -n $PKG/com.factoryguardian.sound.MainActivity --es route home >/dev/null; sleep 3; "$ADB" shell am force-stop $PKG
"$ADB" shell mkdir -p /data/local/tmp/fg
"$ADB" shell run-as $PKG mkdir -p files/test
for f in "$WAV"/*.wav; do
  n=$(basename "$f")
  "$ADB" push "$f" /data/local/tmp/fg/ >/dev/null
  "$ADB" shell "run-as $PKG sh -c 'cat /data/local/tmp/fg/$n > files/test/$n'"
done

# 상태 표시줄 시연 모드(시계 9:12, 배터리 가득, 알림 숨김)
"$ADB" shell settings put global sysui_demo_allowed 1
for c in "enter" "clock -e hhmm 0912" "battery -e level 100 -e plugged false" "network -e wifi show -e level 4" "notifications -e visible false"; do
  "$ADB" shell am broadcast -a com.android.systemui.demo -e command $c >/dev/null
done

run() {
  "$ADB" shell am force-stop $PKG
  "$ADB" shell am start -W -n $PKG/com.factoryguardian.sound.MainActivity --es analyze /data/user/0/$PKG/files/test/$1 --es machine $2 --el at $3 >/dev/null
  sleep 6
  echo "판정: $1 → $2"
}
i=0
for day in "2026,9,23,9,8" "2026,9,30,9,15" "2026,10,7,9,6" "2026,10,14,9,11" "2026,10,21,9,9" "2026,10,28,9,14" "2026,11,4,9,10"; do
  run Healthy_R$((192 + i)).wav AC-01 "$(ts "$day")"; i=$((i + 1))
done
run LIV_R192.wav AC-01 "$(ts "2026,11,11,9,12")"
run Healthy_R199.wav AC-02 "$(ts "2026,11,11,9,20")"

# 캡처: 보통 화면(첫 화면) + 세로로 긴 화면(전체 스크롤 내용)
shot() { # route name wait
  "$ADB" shell am force-stop $PKG
  "$ADB" shell am start -W -n $PKG/com.factoryguardian.sound.MainActivity --es route "$1" >/dev/null
  sleep "$3"
  "$ADB" exec-out screencap -p > "$OUT/$2.png"
  echo "캡처: $2"
}
shot result/AC-01 result_anomaly 5
shot result/AC-02 result_normal 5
"$ADB" shell wm size 1080x8200
shot result/AC-01 result_anomaly_full 6
shot result/AC-02 result_normal_full 6
"$ADB" shell wm size reset
"$ADB" shell am force-stop $PKG
