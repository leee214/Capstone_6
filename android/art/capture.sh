#!/usr/bin/env bash
# 에뮬레이터에서 앱 화면을 경로별로 캡처한다(디버그 빌드의 route 인자 사용).
# 사용법: bash android/art/capture.sh [출력 폴더] [경로:대기초 ...]
ADB="/c/Users/rhksd/AppData/Local/Android/Sdk/platform-tools/adb.exe"
OUT="${1:-C:/Users/rhksd/fg-android/art/screens}"
shift || true
mkdir -p "$OUT"
ROUTES=("$@")
if [ ${#ROUTES[@]} -eq 0 ]; then
  ROUTES=(login:2 home:3 scan:3.5 machine/AC-01:3 model/AC-01:4 model/FN-12:4 model/GB-07:4 guide/AC-01:4 record/AC-01:5 quality/AC-01:2 analyzing/AC-01:1.4
          result/AC-01:3 result/AC-02:3 result/FN-12:3 trend/AC-01:3 repair/AC-01:2 sync:2 settings:2
          enroll/info:2 enroll/photo:2 enroll/condition:2 enroll/record:2 enroll/verify:2)
fi
"$ADB" shell cmd statusbar collapse >/dev/null 2>&1
for item in "${ROUTES[@]}"; do
  route="${item%%:*}"; wait="${item##*:}"
  name=$(echo "$route" | tr '/' '_')
  "$ADB" shell am force-stop com.factoryguardian.sound.resnet18.integration
  if [ "$route" = "login" ]; then
    "$ADB" shell am start -W -n com.factoryguardian.sound.resnet18.integration/com.factoryguardian.sound.MainActivity >/dev/null
  else
    "$ADB" shell am start -W -n com.factoryguardian.sound.resnet18.integration/com.factoryguardian.sound.MainActivity --es route "$route" >/dev/null
  fi
  sleep "$wait"
  "$ADB" shell cmd statusbar collapse >/dev/null 2>&1
  "$ADB" exec-out screencap -p > "$OUT/$name.png"
  echo "$name"
done
